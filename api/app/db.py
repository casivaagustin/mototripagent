"""Modelo de datos completo (05-arquitectura). Se diseña entero desde el inicio para que
F-10/F-11/F-12 no obliguen a migrar lo ya hecho."""

import datetime as dt
import uuid

from geoalchemy2 import Geometry
from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    create_engine,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship, sessionmaker

from app import config

EMBEDDING_DIM = 384  # paraphrase-multilingual-MiniLM-L12-v2 (ADR-0012)

engine = create_engine(config.DATABASE_URL, pool_pre_ping=True)
SessionLocal = sessionmaker(engine, expire_on_commit=False)


def get_db():
    with SessionLocal() as db:
        yield db


class Base(DeclarativeBase):
    type_annotation_map = {dict: JSONB, dt.datetime: DateTime(timezone=True)}


def _now():
    return mapped_column(DateTime(timezone=True), server_default=func.now())


def _fk(target: str, nullable=False, **kw):
    return mapped_column(ForeignKey(target, ondelete="CASCADE"), nullable=nullable, index=True, **kw)


# ------------------------------------------------------------- usuarios


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(254), unique=True)
    alias: Mapped[str] = mapped_column(String(40))
    password_hash: Mapped[str]
    created_at: Mapped[dt.datetime] = _now()
    approved_at: Mapped[dt.datetime | None]  # vacío: espera la aprobación del administrador (ADR-0023)
    is_admin: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")  # recibe y aprueba los pedidos de cuenta
    profile: Mapped["RiderProfile | None"] = relationship(back_populates="user", uselist=False)
    bikes: Mapped[list["Bike"]] = relationship(back_populates="user", order_by="Bike.id")


class RiderProfile(Base):
    __tablename__ = "rider_profiles"
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    max_km_day: Mapped[float] = mapped_column(Float, default=500)
    max_hours_day: Mapped[float] = mapped_column(Float, default=8)
    gravel_tolerance: Mapped[str] = mapped_column(String(20), default="tramos_cortos")
    night_riding: Mapped[bool] = mapped_column(Boolean, default=False)
    lodging_pref: Mapped[str] = mapped_column(String(20), default="hostel")
    daily_budget: Mapped[float | None] = mapped_column(Float)
    user: Mapped[User] = relationship(back_populates="profile")


class Bike(Base):
    __tablename__ = "bikes"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = _fk("users.id")
    model: Mapped[str] = mapped_column(String(100))
    tank_l: Mapped[float]
    declared_kml: Mapped[float]
    real_kml: Mapped[float | None]
    gravel_ok: Mapped[bool] = mapped_column(default=True)
    is_primary: Mapped[bool] = mapped_column(default=False)
    user: Mapped[User] = relationship(back_populates="bikes")


class FuelLog(Base):
    __tablename__ = "fuel_logs"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = _fk("users.id")
    bike_id: Mapped[int] = _fk("bikes.id")
    liters: Mapped[float]
    km_since_last: Mapped[float]
    observed_at: Mapped[dt.datetime] = _now()


# ---------------------------------------------------------------- viajes


class Trip(Base):
    __tablename__ = "trips"
    id: Mapped[int] = mapped_column(primary_key=True)
    owner_id: Mapped[int] = _fk("users.id")
    # borrador | planificando | esperando_aprobacion | aprobado | en_curso | realizado
    status: Mapped[str] = mapped_column(String(30), default="borrador")
    title: Mapped[str] = mapped_column(String(200), default="Viaje nuevo")
    origin: Mapped[str | None] = mapped_column(String(200))
    destination: Mapped[str | None] = mapped_column(String(200))
    start_date: Mapped[dt.date | None]
    days: Mapped[int | None]
    current_plan_version: Mapped[int | None]
    created_at: Mapped[dt.datetime] = _now()
    members: Mapped[list["TripMember"]] = relationship(back_populates="trip", cascade="all, delete-orphan")


class TripMember(Base):
    __tablename__ = "trip_members"
    trip_id: Mapped[int] = mapped_column(ForeignKey("trips.id", ondelete="CASCADE"), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    bike_id: Mapped[int | None] = mapped_column(ForeignKey("bikes.id", ondelete="SET NULL"))
    role: Mapped[str] = mapped_column(String(10), default="owner")  # owner | member
    trip: Mapped[Trip] = relationship(back_populates="members")


class TripInvite(Base):
    __tablename__ = "trip_invites"
    id: Mapped[int] = mapped_column(primary_key=True)
    trip_id: Mapped[int] = _fk("trips.id")
    email: Mapped[str] = mapped_column(String(254))
    invited_user_id: Mapped[int | None] = _fk("users.id", nullable=True)
    token: Mapped[str] = mapped_column(String(64), unique=True)
    status: Mapped[str] = mapped_column(String(10), default="pending")  # pending | accepted | declined | expired
    expires_at: Mapped[dt.datetime]
    used_at: Mapped[dt.datetime | None]
    email_status: Mapped[str] = mapped_column(String(10), default="queued")  # queued | sent | failed
    email_sent_at: Mapped[dt.datetime | None]


class PlanVersion(Base):
    __tablename__ = "plan_versions"
    __table_args__ = (UniqueConstraint("trip_id", "version"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    trip_id: Mapped[int] = _fk("trips.id")
    version: Mapped[int]
    plan: Mapped[dict]
    reason: Mapped[str | None] = mapped_column(Text)
    approved_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    approved_at: Mapped[dt.datetime | None]


class TripShare(Base):
    __tablename__ = "trip_shares"
    id: Mapped[int] = mapped_column(primary_key=True)
    trip_id: Mapped[int] = _fk("trips.id")
    token: Mapped[str] = mapped_column(String(64), unique=True)
    created_at: Mapped[dt.datetime] = _now()
    revoked_at: Mapped[dt.datetime | None]


class LogbookEntry(Base):
    __tablename__ = "logbook_entries"
    id: Mapped[int] = mapped_column(primary_key=True)
    trip_id: Mapped[int] = _fk("trips.id")
    author_id: Mapped[int] = _fk("users.id")
    stage_index: Mapped[int | None]  # null = relato completo
    text: Mapped[str] = mapped_column(Text)
    created_at: Mapped[dt.datetime] = _now()


class TripEvent(Base):
    __tablename__ = "trip_events"
    id: Mapped[int] = mapped_column(primary_key=True)
    trip_id: Mapped[int] = _fk("trips.id")
    type: Mapped[str] = mapped_column(String(20))  # message | tool_call | decision
    payload: Mapped[dict]
    created_at: Mapped[dt.datetime] = _now()


class Trace(Base):
    __tablename__ = "traces"
    id: Mapped[int] = mapped_column(primary_key=True)
    trip_id: Mapped[int | None] = _fk("trips.id", nullable=True)
    run_id: Mapped[str] = mapped_column(String(64))
    model: Mapped[str] = mapped_column(String(100))
    steps: Mapped[int] = mapped_column(Integer, default=0)
    tokens_in: Mapped[int] = mapped_column(Integer, default=0)
    tokens_out: Mapped[int] = mapped_column(Integer, default=0)
    cost_usd: Mapped[float | None]
    latency_ms: Mapped[int] = mapped_column(Integer, default=0)
    tool_calls: Mapped[dict] = mapped_column(default=dict)
    created_at: Mapped[dt.datetime] = _now()


# ------------------------------------------------------------ comunidad (ADR-0015)


class Place(Base):
    __tablename__ = "places"
    id: Mapped[int] = mapped_column(primary_key=True)
    category: Mapped[str] = mapped_column(String(30))  # nafta | alojamiento | gomeria | ...
    name: Mapped[str] = mapped_column(String(200))
    geom = mapped_column(Geometry("POINT", srid=4326, spatial_index=True), nullable=False)
    attrs: Mapped[dict] = mapped_column(default=dict)
    osm_id: Mapped[str | None] = mapped_column(String(40), index=True)
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[dt.datetime] = _now()
    status: Mapped[str] = mapped_column(String(20), default="activo")  # activo | dado_de_baja


class PlaceReport(Base):
    __tablename__ = "place_reports"
    id: Mapped[int] = mapped_column(primary_key=True)
    place_id: Mapped[int] = _fk("places.id")
    author_id: Mapped[int] = _fk("users.id")
    trip_id: Mapped[int | None] = _fk("trips.id", nullable=True)
    kind: Mapped[str] = mapped_column(String(20))  # alta | confirmacion | estado | baja
    state: Mapped[dict] = mapped_column(default=dict)  # ej. {"fuel": "sin_nafta"}
    observed_at: Mapped[dt.datetime]
    expires_at: Mapped[dt.datetime | None]
    source: Mapped[str] = mapped_column(String(20), default="carga")  # carga | bitacora


class Hazard(Base):
    __tablename__ = "hazards"
    id: Mapped[int] = mapped_column(primary_key=True)
    category: Mapped[str] = mapped_column(String(20))  # bache | control | peligro
    geom = mapped_column(Geometry("POINT", srid=4326, spatial_index=True), nullable=False)
    author_id: Mapped[int] = _fk("users.id")
    trip_id: Mapped[int | None] = _fk("trips.id", nullable=True)
    note: Mapped[str | None] = mapped_column(Text)
    observed_at: Mapped[dt.datetime]
    expires_at: Mapped[dt.datetime | None]
    confirmations: Mapped[int] = mapped_column(default=0)


class Segment(Base):
    __tablename__ = "segments"
    id: Mapped[int] = mapped_column(primary_key=True)
    category: Mapped[str] = mapped_column(String(20))  # ripio | obra | peligroso
    geom = mapped_column(Geometry("LINESTRING", srid=4326, spatial_index=True), nullable=False)
    attrs: Mapped[dict] = mapped_column(default=dict)
    author_id: Mapped[int] = _fk("users.id")
    trip_id: Mapped[int | None] = _fk("trips.id", nullable=True)
    observed_at: Mapped[dt.datetime]
    expires_at: Mapped[dt.datetime | None]
    status: Mapped[str] = mapped_column(String(10), default="abierto")  # abierto | cerrado


class Capture(Base):
    """Cargas sincronizadas desde el celular (ADR-0016). El id lo genera el celular: idempotencia."""

    __tablename__ = "captures"
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)
    user_id: Mapped[int] = _fk("users.id")
    trip_id: Mapped[int] = _fk("trips.id")
    payload: Mapped[dict]
    captured_at: Mapped[dt.datetime]
    synced_at: Mapped[dt.datetime] = _now()


class Tip(Base):
    __tablename__ = "tips"
    id: Mapped[int] = mapped_column(primary_key=True)
    author_id: Mapped[int] = _fk("users.id")
    trip_id: Mapped[int | None] = _fk("trips.id", nullable=True)
    logbook_entry_id: Mapped[int | None] = _fk("logbook_entries.id", nullable=True)
    text: Mapped[str] = mapped_column(Text)
    geom = mapped_column(Geometry("POINT", srid=4326, spatial_index=True), nullable=True)
    embedding = mapped_column(Vector(EMBEDDING_DIM), nullable=True)
    created_at: Mapped[dt.datetime] = _now()
    status: Mapped[str] = mapped_column(String(20), default="activo")
