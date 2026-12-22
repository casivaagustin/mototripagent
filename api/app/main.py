"""API de MotoTripAgent: auth, perfil, motos y viajes (los viajes y el agente en trips.py)."""

import logging
from contextlib import asynccontextmanager
from typing import Literal

from fastapi import BackgroundTasks, Depends, FastAPI, HTTPException, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import auth, community_routes, config, email, groups, trips
from app.db import Bike, FuelLog, RiderProfile, SessionLocal, User, get_db

log = logging.getLogger(__name__)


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


Alias = Field(min_length=2, max_length=40)
Password = Field(min_length=10, max_length=200)


class RegisterIn(BaseModel):
    email: str = Email
    alias: str = Alias
    password: str = Password


class LoginIn(BaseModel):
    email: str = Email
    password: str


def send_approval_request(user_id: int):
    """Pedido de cuenta al administrador. Si falla: `python -m scripts.pendientes <email>` lo reenvía."""
    with SessionLocal() as db:
        user = db.get(User, user_id)
        admins = db.scalars(select(User.email).where(User.is_admin)).all() or [config.ADMIN_EMAIL]
    body = (f"{user.alias} ({user.email}) pidió una cuenta en MotoTripAgent.\n\n"
            f"Para aprobarla, abrí este link (sirve una sola vez y vence en {auth.APPROVAL_DAYS} días):\n"
            f"{email.APP_URL}/aprobar/{auth.make_approval_token(user.id)}\n\n"
            "Si no la querés aprobar, ignorá este correo: sin aprobación no puede entrar.\n")
    for to in admins:
        try:
            email.send(to, "Pedido de cuenta nueva en MotoTripAgent", body)
        except Exception:  # noqa: BLE001 — la cuenta queda pendiente igual
            log.exception("no se pudo mandar el pedido de aprobación del usuario %s", user_id)


def send_approved(to: str, alias: str):
    try:
        email.send(to, "Tu cuenta de MotoTripAgent fue aprobada",
                   f"Hola {alias}:\n\nTu cuenta ya está aprobada. Entrá con tu email y contraseña: {email.APP_URL}/\n\n¡Buenas rutas!\n")
    except Exception:  # noqa: BLE001 — la cuenta ya quedó aprobada
        log.exception("no se pudo avisar la aprobación")


@app.post("/auth/register", status_code=202)
def register(data: RegisterIn, request: Request, bg: BackgroundTasks, db: Session = Depends(get_db)):
    """Deja la cuenta pendiente: no abre sesión hasta que el administrador la aprueba (ADR-0023)."""
    key = f"register:{request.client.host if request.client else '-'}"
    auth.check_rate_limit(key)  # cada pedido manda un correo
    auth.record_fail(key)
    user = User(email=data.email.lower(), alias=data.alias, password_hash=auth.hasher.hash(data.password))
    user.profile = RiderProfile()
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        raise HTTPException(400, "no se pudo registrar con esos datos")  # genérico: no revela si el email existe
    bg.add_task(send_approval_request, user.id)
    return {"status": "pendiente de aprobación"}


@app.post("/auth/approve/{token}")
def approve(token: str, bg: BackgroundTasks, db: Session = Depends(get_db)):
    """Link del correo al administrador. El UPDATE condicional lo hace de un solo uso."""
    user_id = auth.read_approval_token(token)
    row = user_id and db.execute(
        update(User).where(User.id == user_id, User.approved_at.is_(None)).values(approved_at=func.now()).returning(User.email, User.alias)
    ).first()
    db.commit()
    if not row:
        raise HTTPException(404, "este link ya se usó o venció")
    bg.add_task(send_approved, row.email, row.alias)
    return {"email": row.email, "alias": row.alias}


@app.post("/auth/login")
def login(data: LoginIn, request: Request, response: Response, db: Session = Depends(get_db)):
    key = f"{request.client.host if request.client else '-'}:{data.email.lower()}"
    auth.check_rate_limit(key)
    user = db.scalar(select(User).where(User.email == data.email.lower()))
    if not user or user.password_hash == "!" or not auth.hasher.verify(data.password, user.password_hash):
        auth.record_fail(key)
        raise HTTPException(401, "credenciales inválidas")
    if not user.approved_at:  # recién después de validar la contraseña: no revela qué emails existen
        raise HTTPException(403, "tu cuenta está pendiente de aprobación: te avisamos por email")
    auth.set_session(response, user)
    return me_out(user, db)


class ForgotIn(BaseModel):
    email: str = Email


class ResetIn(BaseModel):
    token: str = Field(max_length=1000)
    password: str = Password


def send_reset(user_id: int):
    with SessionLocal() as db:
        user = db.get(User, user_id)
    # el token va en el # para que no quede en los logs del servidor
    body = (f"Hola {user.alias}:\n\nPara elegir una contraseña nueva, abrí este link "
            f"(sirve una sola vez y vence en {auth.RESET_MINUTES} minutos):\n"
            f"{email.APP_URL}/restablecer#{auth.make_reset_token(user)}\n\n"
            "Si no lo pediste, ignorá este correo: tu contraseña no cambia.\n")
    try:
        email.send(user.email, "Recuperá tu contraseña de MotoTripAgent", body)
    except Exception:  # noqa: BLE001
        log.exception("no se pudo mandar la recuperación del usuario %s", user_id)


@app.post("/auth/forgot", status_code=202)
def forgot(data: ForgotIn, request: Request, bg: BackgroundTasks, db: Session = Depends(get_db)):
    """Misma respuesta exista o no la cuenta (ADR-0024)."""
    addr = data.email.lower()
    for key in (f"forgot-ip:{request.client.host if request.client else '-'}", f"forgot:{addr}"):
        auth.check_rate_limit(key)
        auth.record_fail(key)
    user = db.scalar(select(User).where(User.email == addr))
    if user and user.approved_at and user.password_hash != "!":
        bg.add_task(send_reset, user.id)
    return {"status": "si la cuenta existe, te mandamos un correo"}


@app.post("/auth/reset", status_code=204)
def reset(data: ResetIn, db: Session = Depends(get_db)):
    user = auth.read_reset_token(data.token, db)
    if not user:
        raise HTTPException(404, "este link ya se usó o venció: pedí uno nuevo")
    user.password_hash = auth.hasher.hash(data.password)
    db.commit()
    auth.clear_fails(user.email)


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
        "id": user.id, "email": user.email, "alias": user.alias, "is_admin": user.is_admin,
        "profile": ProfileIO.model_validate(p, from_attributes=True).model_dump() if p else None,
        "bikes": [bike_out(b, db) for b in user.bikes],
    }


@app.get("/me")
def get_me(user: User = Depends(auth.current_user), db: Session = Depends(get_db)):
    return me_out(user, db)


class AccountIn(BaseModel):
    alias: str = Alias


class PasswordIn(BaseModel):
    current: str = Field(max_length=200)
    password: str = Password


@app.put("/me/account")
def put_account(data: AccountIn, user: User = Depends(auth.current_user), db: Session = Depends(get_db)):
    user.alias = data.alias
    db.commit()
    return me_out(user, db)


@app.post("/me/password", status_code=204)
def change_password(data: PasswordIn, response: Response, user: User = Depends(auth.current_user), db: Session = Depends(get_db)):
    """Cierra las demás sesiones; la actual sigue con una cookie nueva (ADR-0024)."""
    key = f"password:{user.email}"
    auth.check_rate_limit(key)
    if not auth.hasher.verify(data.current, user.password_hash):
        auth.record_fail(key)
        raise HTTPException(400, "la contraseña actual no es correcta")
    user.password_hash = auth.hasher.hash(data.password)
    db.commit()
    auth.set_session(response, user)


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
