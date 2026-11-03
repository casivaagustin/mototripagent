"""Viajes en grupo (F-12): invitaciones por email, link de un solo uso y elección de moto."""

import datetime as dt
import logging
import secrets

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app import auth, email
from app.db import Bike, SessionLocal, Trip, TripEvent, TripInvite, TripMember, User, get_db
from app.trips import load_trip

log = logging.getLogger(__name__)
router = APIRouter()
INVITE_DAYS = 7
EMAIL_RE = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"


class InviteIn(BaseModel):
    email: str = Field(pattern=EMAIL_RE, max_length=254)


class AcceptIn(BaseModel):
    bike_id: int | None = None


def _status(inv: TripInvite) -> str:
    if inv.status == "pending" and inv.expires_at < dt.datetime.now(dt.UTC):
        return "expired"
    return inv.status


def send_invite(invite_id: int):
    """En segundo plano: si falla, la invitación existe igual y queda 'failed' para reenviar."""
    with SessionLocal() as db:
        inv = db.get(TripInvite, invite_id)
        trip, owner = db.get(Trip, inv.trip_id), None
        owner = db.get(User, trip.owner_id)
        where = f"{trip.origin} → {trip.destination}" if trip.origin and trip.destination else trip.title
        if inv.invited_user_id:
            body = (f"{owner.alias} te invitó a su viaje en moto \"{where}\".\n\n"
                    f"Entrá a MotoTripAgent para aceptar o rechazar la invitación: {email.APP_URL}/\n")
        else:
            body = (f"{owner.alias} te invitó a su viaje en moto \"{where}\".\n\n"
                    f"Sumate con este link (vence en {INVITE_DAYS} días y sirve una sola vez):\n"
                    f"{email.APP_URL}/unirse/{inv.token}\n\nSi no tenés cuenta, te vas a poder registrar.\n")
        try:
            email.send(inv.email, f"{owner.alias} te invitó a un viaje en moto", body)
            inv.email_status, inv.email_sent_at = "sent", dt.datetime.now(dt.UTC)
        except Exception:  # noqa: BLE001
            log.exception("no se pudo mandar la invitación %s", invite_id)
            inv.email_status = "failed"
        db.commit()


@router.post("/trips/{trip_id}/invites", status_code=202)
def invite(trip_id: int, data: InviteIn, bg: BackgroundTasks, user: User = Depends(auth.current_user), db: Session = Depends(get_db)):
    """Misma respuesta sea o no usuario el email: la app no revela qué emails están registrados."""
    trip = load_trip(db, user, trip_id, owner_only=True)
    addr = data.email.lower()
    invited = db.scalar(select(User).where(User.email == addr))
    already = invited and any(m.user_id == invited.id for m in trip.members)
    pending = db.scalar(select(TripInvite).where(TripInvite.trip_id == trip.id, TripInvite.email == addr, TripInvite.status == "pending",
                                                 TripInvite.expires_at > dt.datetime.now(dt.UTC)))
    if not already and not pending:
        inv = TripInvite(trip_id=trip.id, email=addr, invited_user_id=invited.id if invited else None, token=secrets.token_urlsafe(32),
                         expires_at=dt.datetime.now(dt.UTC) + dt.timedelta(days=INVITE_DAYS))
        db.add(inv)
        db.commit()
        bg.add_task(send_invite, inv.id)
    return {"status": "invitación enviada"}


@router.get("/trips/{trip_id}/invites")
def list_invites(trip_id: int, user: User = Depends(auth.current_user), db: Session = Depends(get_db)):
    trip = load_trip(db, user, trip_id, owner_only=True)
    rows = db.scalars(select(TripInvite).where(TripInvite.trip_id == trip.id).order_by(TripInvite.id.desc()))
    return [{"id": i.id, "email": i.email, "status": _status(i), "email_status": i.email_status, "expires_at": i.expires_at} for i in rows]


@router.post("/trips/{trip_id}/invites/{invite_id}/resend", status_code=202)
def resend(trip_id: int, invite_id: int, bg: BackgroundTasks, user: User = Depends(auth.current_user), db: Session = Depends(get_db)):
    trip = load_trip(db, user, trip_id, owner_only=True)
    inv = db.get(TripInvite, invite_id)
    if not inv or inv.trip_id != trip.id or inv.status != "pending":
        raise HTTPException(404, "invitación no encontrada")
    inv.expires_at = dt.datetime.now(dt.UTC) + dt.timedelta(days=INVITE_DAYS)  # reenviar renueva el plazo
    inv.email_status = "queued"
    db.commit()
    bg.add_task(send_invite, inv.id)
    return {"status": "invitación reenviada"}


@router.get("/me/invites")
def my_invites(user: User = Depends(auth.current_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(TripInvite).where(
        or_(TripInvite.invited_user_id == user.id, TripInvite.email == user.email), TripInvite.status == "pending",
        TripInvite.expires_at > dt.datetime.now(dt.UTC)))
    out = []
    for i in rows:
        trip = db.get(Trip, i.trip_id)
        out.append({"id": i.id, "trip_id": trip.id, "title": trip.title, "origin": trip.origin, "destination": trip.destination,
                    "start_date": trip.start_date, "owner": db.get(User, trip.owner_id).alias})
    return out


def _join(db: Session, inv: TripInvite, user: User, bike_id: int | None):
    if bike_id and not any(b.id == bike_id for b in user.bikes):
        raise HTTPException(404, "moto no encontrada")
    trip = db.get(Trip, inv.trip_id)
    if not any(m.user_id == user.id for m in trip.members):
        trip.members.append(TripMember(user_id=user.id, role="member", bike_id=bike_id))
    inv.status, inv.used_at, inv.invited_user_id = "accepted", dt.datetime.now(dt.UTC), user.id
    db.commit()
    return {"trip_id": trip.id}


def _own_invite(db: Session, user: User, invite_id: int) -> TripInvite:
    inv = db.get(TripInvite, invite_id)
    if not inv or (inv.invited_user_id != user.id and inv.email != user.email) or _status(inv) != "pending":
        raise HTTPException(404, "invitación no encontrada")
    return inv


@router.post("/invites/{invite_id}/accept")
def accept(invite_id: int, data: AcceptIn, user: User = Depends(auth.current_user), db: Session = Depends(get_db)):
    return _join(db, _own_invite(db, user, invite_id), user, data.bike_id)


@router.post("/invites/{invite_id}/decline", status_code=204)
def decline(invite_id: int, user: User = Depends(auth.current_user), db: Session = Depends(get_db)):
    inv = _own_invite(db, user, invite_id)
    inv.status, inv.used_at = "declined", dt.datetime.now(dt.UTC)
    db.commit()


@router.post("/join/{token}")
def join(token: str, data: AcceptIn | None = None, user: User = Depends(auth.current_user), db: Session = Depends(get_db)):
    """Link de invitación: un solo uso, vence a los 7 días. Abrirlo con sesión cuenta como aceptación."""
    inv = db.scalar(select(TripInvite).where(TripInvite.token == token))
    if not inv or _status(inv) != "pending" or (inv.invited_user_id and inv.invited_user_id != user.id):
        raise HTTPException(404, "el link no existe, venció o ya se usó")
    return _join(db, inv, user, data.bike_id if data else None)


@router.put("/trips/{trip_id}/me/bike")
def choose_bike(trip_id: int, data: AcceptIn, user: User = Depends(auth.current_user), db: Session = Depends(get_db)):
    """Cada miembro elige con qué moto va; si ya había plan aprobado, queda 'a revisar'."""
    trip = load_trip(db, user, trip_id)
    if data.bike_id and not db.scalar(select(func.count()).select_from(Bike).where(Bike.id == data.bike_id, Bike.user_id == user.id)):
        raise HTTPException(404, "moto no encontrada")
    member = next(m for m in trip.members if m.user_id == user.id)
    if member.bike_id != data.bike_id:
        member.bike_id = data.bike_id
        db.add(TripEvent(trip_id=trip.id, type="bike_change", payload={"user_id": user.id, "bike_id": data.bike_id}))
    db.commit()
    return {"bike_id": member.bike_id}
