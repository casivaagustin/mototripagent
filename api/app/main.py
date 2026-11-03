"""API de MotoTripAgent: auth, perfil, motos y viajes (los viajes y el agente en trips.py)."""

from contextlib import asynccontextmanager
from typing import Literal

from fastapi import Depends, FastAPI, HTTPException, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import auth, community_routes, config, groups, trips
from app.db import Bike, FuelLog, RiderProfile, User, get_db


@asynccontextmanager
async def lifespan(app: FastAPI):
    if getattr(app.state, "graphs", None):  # tests inyectan sus grafos
        yield
        return
    from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
    from psycopg_pool import AsyncConnectionPool

    from app.agent.graph import build_graph
    from app.agent.logbook import LOGBOOK_TOOLS
    from app.agent.on_trip import ON_TRIP_TOOLS

    url = config.DATABASE_URL.replace("+psycopg", "")
    async with AsyncConnectionPool(url, kwargs={"autocommit": True, "prepare_threshold": 0}) as pool:
        saver = AsyncPostgresSaver(pool)
        await saver.setup()
        app.state.graphs = {
            "planning": build_graph(checkpointer=saver),
            "logbook": build_graph(checkpointer=saver, tools=LOGBOOK_TOOLS, skill="bitacora"),
            "on_trip": build_graph(checkpointer=saver, tools=ON_TRIP_TOOLS, skill=["planificacion_moto", "replanificacion"]),
        }
        yield


app = FastAPI(title="MotoTripAgent", lifespan=lifespan)
app.include_router(trips.router)
app.include_router(community_routes.router)
app.include_router(groups.router)


# ----------------------------------------------------------------- auth


# ponytail: chequeo de forma; sin verificación de email en v1 (F-01). EmailStr rechaza .local (usuarios demo)
Email = Field(pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$", max_length=254)


class RegisterIn(BaseModel):
    email: str = Email
    alias: str = Field(min_length=2, max_length=40)
    password: str = Field(min_length=10, max_length=200)


class LoginIn(BaseModel):
    email: str = Email
    password: str


@app.post("/auth/register", status_code=201)
def register(data: RegisterIn, response: Response, db: Session = Depends(get_db)):
    user = User(email=data.email.lower(), alias=data.alias, password_hash=auth.hasher.hash(data.password))
    user.profile = RiderProfile()
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        raise HTTPException(400, "no se pudo registrar con esos datos")  # genérico: no revela si el email existe
    auth.set_session(response, user.id)
    return me_out(user, db)


@app.post("/auth/login")
def login(data: LoginIn, request: Request, response: Response, db: Session = Depends(get_db)):
    key = f"{request.client.host if request.client else '-'}:{data.email.lower()}"
    auth.check_rate_limit(key)
    user = db.scalar(select(User).where(User.email == data.email.lower()))
    if not user or not auth.hasher.verify(data.password, user.password_hash):
        auth.record_fail(key)
        raise HTTPException(401, "credenciales inválidas")
    auth.set_session(response, user.id)
    return me_out(user, db)


@app.post("/auth/logout", status_code=204)
def logout(response: Response):
    response.delete_cookie(auth.COOKIE)


# --------------------------------------------------------------- perfil


class ProfileIO(BaseModel):
    max_km_day: float = Field(gt=0, le=2000)
    max_hours_day: float = Field(gt=0, le=24)
    gravel_tolerance: Literal["ninguna", "tramos_cortos", "sin_problema"]
    night_riding: bool
    lodging_pref: Literal["camping", "hostel", "hotel"]
    daily_budget: float | None = Field(default=None, ge=0)


class BikeIO(BaseModel):
    model: str = Field(min_length=1, max_length=100)
    tank_l: float = Field(gt=0, le=60)
    declared_kml: float = Field(gt=0, le=80)
    gravel_ok: bool = True
    is_primary: bool = False


def bike_out(bike: Bike, db: Session) -> dict:
    """Moto con el consumo real calculado de las cargas (F-02: necesita 3 o más)."""
    n, liters, km = db.execute(
        select(func.count(), func.sum(FuelLog.liters), func.sum(FuelLog.km_since_last)).where(FuelLog.bike_id == bike.id)
    ).one()
    real = round(km / liters, 1) if n and liters else None
    return {
        "id": bike.id, "model": bike.model, "tank_l": bike.tank_l, "declared_kml": bike.declared_kml,
        "real_kml": real, "fuel_logs": n, "gravel_ok": bike.gravel_ok, "is_primary": bike.is_primary,
    }


def me_out(user: User, db: Session) -> dict:
    p = user.profile
    return {
        "id": user.id, "email": user.email, "alias": user.alias,
        "profile": ProfileIO.model_validate(p, from_attributes=True).model_dump() if p else None,
        "bikes": [bike_out(b, db) for b in user.bikes],
    }


@app.get("/me")
def get_me(user: User = Depends(auth.current_user), db: Session = Depends(get_db)):
    return me_out(user, db)


@app.put("/me/profile")
def put_profile(data: ProfileIO, user: User = Depends(auth.current_user), db: Session = Depends(get_db)):
    p = user.profile or RiderProfile(user_id=user.id)
    for k, v in data.model_dump().items():
        setattr(p, k, v)
    db.add(p)
    db.commit()
    return data


def _set_primary(db: Session, user: User, bike: Bike):
    if bike.is_primary or not any(b.is_primary for b in user.bikes if b.id != bike.id):
        for b in user.bikes:
            b.is_primary = b.id == bike.id


@app.get("/me/bikes")
def list_bikes(user: User = Depends(auth.current_user), db: Session = Depends(get_db)):
    return [bike_out(b, db) for b in user.bikes]


@app.post("/me/bikes", status_code=201)
def create_bike(data: BikeIO, user: User = Depends(auth.current_user), db: Session = Depends(get_db)):
    bike = Bike(user_id=user.id, **data.model_dump())
    db.add(bike)
    db.flush()
    db.refresh(user)
    _set_primary(db, user, bike)
    db.commit()
    return bike_out(bike, db)


def _own_bike(db: Session, user: User, bike_id: int) -> Bike:
    bike = db.get(Bike, bike_id)
    if not bike or bike.user_id != user.id:
        raise HTTPException(404, "moto no encontrada")
    return bike


@app.put("/me/bikes/{bike_id}")
def update_bike(bike_id: int, data: BikeIO, user: User = Depends(auth.current_user), db: Session = Depends(get_db)):
    bike = _own_bike(db, user, bike_id)
    for k, v in data.model_dump().items():
        setattr(bike, k, v)
    _set_primary(db, user, bike)
    db.commit()
    return bike_out(bike, db)


@app.delete("/me/bikes/{bike_id}", status_code=204)
def delete_bike(bike_id: int, user: User = Depends(auth.current_user), db: Session = Depends(get_db)):
    db.delete(_own_bike(db, user, bike_id))
    db.commit()
