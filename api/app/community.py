"""Base de conocimiento de la comunidad (ADR-0015, F-06, F-10).

Tres clases de dato con ciclos de vida distintos: lugares (+ reportes y estados), peligros
puntuales y tramos. Las cargas llegan del celular (idempotentes por id) o de la bitácora.
"""

import datetime as dt
import uuid
from dataclasses import dataclass

from geoalchemy2.shape import to_shape
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db import Capture, Hazard, Place, PlaceReport, Segment, SessionLocal, Tip, Trip, User
from app.geo import haversine_km, near_route, sample

H, D = dt.timedelta(hours=1), dt.timedelta(days=1)
YEAR = 365 * D

# Catálogo de F-10: es configuración, no código disperso
PLACES = {
    "nafta": YEAR, "hotel": YEAR, "camping": YEAR, "parada_motera": YEAR, "comida": YEAR,
    "gomeria": YEAR, "turistico": None, "radar_fijo": YEAR, "lomo": YEAR,
}
HAZARDS = {"bache": 30 * D, "radar_movil": 6 * H, "control": 6 * H, "peligro": 2 * D}
SEGMENTS = {"ripio": 60 * D, "obra": 30 * D, "peligroso": YEAR, "sin_senal": None}
STATES = {"sin_nafta": 3 * D, "solo_super": 7 * D, "sin_super": 7 * D, "solo_diesel": 3 * D,
          "cerrado": 14 * D, "cerrado_noche": 14 * D, "abierto": 14 * D}
NEGATIVE_FUEL = {"sin_nafta", "cerrado", "solo_diesel"}  # "solo diésel" = sin nafta para una moto
NEEDS_SPEED = {"radar_fijo", "radar_movil"}
CATEGORIES = set(PLACES) | set(HAZARDS) | set(SEGMENTS) | {"nota"}

DEDUP_M = 150
EXCLUDE_CONFIDENCE = 0.6  # un estado negativo saca una estación del cálculo con 2+ autores recientes
ARG_LAT, ARG_LON = (-56.0, -21.0), (-74.0, -53.0)


class CaptureError(ValueError):
    pass


def now() -> dt.datetime:
    return dt.datetime.now(dt.UTC)


def confidence(reports: list[tuple[int, dt.datetime]], at: dt.datetime | None = None) -> float:
    """Consenso por autores distintos ponderado por recencia; satura en 3 autores (F-06).

    reports: [(author_id, observed_at)] ya filtrados por vigencia.
    """
    at = at or now()
    best: dict[int, float] = {}
    for author, observed in reports:
        age = at - observed
        w = 1.0 if age < 7 * D else 0.6 if age < 30 * D else 0.3
        best[author] = max(best.get(author, 0), w)
    return round(min(1.0, sum(best.values()) / 3), 2)


def _point(lat: float, lon: float):
    return func.ST_SetSRID(func.ST_MakePoint(lon, lat), 4326)


def _near(col, lat: float, lon: float, meters: float):
    return func.ST_DWithin(func.Geography(col), func.Geography(_point(lat, lon)), meters)


def _expires(ttl: dt.timedelta | None, at: dt.datetime) -> dt.datetime | None:
    return at + ttl if ttl else None


def _active(col):
    return (col.is_(None)) | (col > now())


# ---------------------------------------------------------------- cargas


@dataclass
class CaptureIn:
    id: uuid.UUID
    captured_at: dt.datetime
    lat: float
    lon: float
    category: str
    name: str | None = None
    attrs: dict | None = None
    note: str | None = None
    state: str | None = None  # estado de un lugar ("sin_nafta", ...)
    place_id: int | None = None  # confirmar / cambiar estado de un lugar existente
    segment: str | None = None  # "start" | "end"
    segment_start_id: uuid.UUID | None = None  # para "end": id de la carga que abrió el tramo


def validate(c: CaptureIn):
    if not (ARG_LAT[0] <= c.lat <= ARG_LAT[1] and ARG_LON[0] <= c.lon <= ARG_LON[1]):
        raise CaptureError("la ubicación tiene que estar en Argentina")
    if c.category not in CATEGORIES:
        raise CaptureError(f"categoría desconocida: {c.category}")
    if c.category in NEEDS_SPEED and not (c.attrs or {}).get("max_speed"):
        raise CaptureError("los radares necesitan la velocidad máxima")
    if c.state and c.state not in STATES:
        raise CaptureError(f"estado desconocido: {c.state}")
    if c.captured_at > now() + 10 * dt.timedelta(minutes=1) or c.captured_at < now() - 60 * D:
        raise CaptureError("fecha de carga fuera de rango")
    if c.category in SEGMENTS and c.segment not in ("start", "end"):
        raise CaptureError("un tramo se carga con inicio y fin")


def process_capture(db: Session, user: User, trip: Trip | None, c: CaptureIn, source: str = "carga") -> dict:
    """Aplica una carga. Idempotente por id: reintentar no duplica (ADR-0016)."""
    if db.get(Capture, c.id):
        return {"id": str(c.id), "status": "duplicada"}
    validate(c)
    result = _apply(db, user, trip, c, source)
    if trip:
        db.add(Capture(id=c.id, user_id=user.id, trip_id=trip.id, captured_at=c.captured_at, payload={
            "category": c.category, "lat": c.lat, "lon": c.lon, "name": c.name, "attrs": c.attrs, "note": c.note,
            "state": c.state, "place_id": c.place_id, "segment": c.segment, "result": result,
            "segment_start_id": str(c.segment_start_id) if c.segment_start_id else None,
        }))
    db.flush()
    return {"id": str(c.id), **result}


def _apply(db: Session, user: User, trip: Trip | None, c: CaptureIn, source: str) -> dict:
    at, trip_id = c.captured_at, trip.id if trip else None
    if c.category == "nota":
        tip = Tip(author_id=user.id, trip_id=trip_id, text=(c.note or c.name or "")[:2000], geom=_point(c.lat, c.lon))
        db.add(tip)
        db.flush()
        _embed_later(tip)
        return {"status": "nota", "tip_id": tip.id}

    if c.category in HAZARDS:
        h = db.scalar(select(Hazard).where(Hazard.category == c.category, _near(Hazard.geom, c.lat, c.lon, DEDUP_M), _active(Hazard.expires_at)))
        if h and h.author_id != user.id:
            h.confirmations += 1
            h.observed_at, h.expires_at = at, _expires(HAZARDS[c.category], at)
            return {"status": "confirmada", "hazard_id": h.id}
        if h:
            return {"status": "ya_reportada", "hazard_id": h.id}
        h = Hazard(category=c.category, geom=_point(c.lat, c.lon), author_id=user.id, trip_id=trip_id, note=_note(c),
                   observed_at=at, expires_at=_expires(HAZARDS[c.category], at), confirmations=0)
        db.add(h)
        db.flush()
        return {"status": "creada", "hazard_id": h.id}

    if c.category in SEGMENTS:
        return _segment(db, user, trip, c)

    # lugares
    place = db.get(Place, c.place_id) if c.place_id else db.scalar(
        select(Place).where(Place.category == c.category, Place.status == "activo", _near(Place.geom, c.lat, c.lon, DEDUP_M))
        .order_by(func.ST_Distance(func.Geography(Place.geom), func.Geography(_point(c.lat, c.lon))))
    )
    if place and c.state:
        db.add(PlaceReport(place_id=place.id, author_id=user.id, trip_id=trip_id, kind="estado", state={"estado": c.state},
                           observed_at=at, expires_at=_expires(STATES[c.state], at), source=source))
        return {"status": "estado", "place_id": place.id}
    if place:
        if place.created_by == user.id:  # no se puede confirmar lo propio (no infla el consenso)
            place.attrs = {**place.attrs, **(c.attrs or {})}
            return {"status": "ya_cargado", "place_id": place.id}
        db.add(PlaceReport(place_id=place.id, author_id=user.id, trip_id=trip_id, kind="confirmacion", state=c.attrs or {},
                           observed_at=at, expires_at=_expires(PLACES[place.category], at), source=source))
        return {"status": "confirmada", "place_id": place.id}
    place = Place(category=c.category, name=(c.name or c.category.replace("_", " ").title())[:200], geom=_point(c.lat, c.lon),
                  attrs={**(c.attrs or {}), **({"nota": c.note[:500]} if c.note else {})}, created_by=user.id)
    db.add(place)
    db.flush()
    db.add(PlaceReport(place_id=place.id, author_id=user.id, trip_id=trip_id, kind="alta", state=c.attrs or {},
                       observed_at=at, expires_at=_expires(PLACES[c.category], at), source=source))
    if c.state:
        db.add(PlaceReport(place_id=place.id, author_id=user.id, trip_id=trip_id, kind="estado", state={"estado": c.state},
                           observed_at=at, expires_at=_expires(STATES[c.state], at), source=source))
    return {"status": "creada", "place_id": place.id}


def _note(c: CaptureIn) -> str | None:
    parts = [c.note or "", f"máx {c.attrs['max_speed']} km/h" if (c.attrs or {}).get("max_speed") else ""]
    return " · ".join(p for p in parts if p)[:500] or None


def _segment(db: Session, user: User, trip: Trip | None, c: CaptureIn) -> dict:
    if c.segment == "start":
        seg = Segment(category=c.category, geom=f"SRID=4326;LINESTRING({c.lon} {c.lat}, {c.lon} {c.lat})",
                      attrs={**(c.attrs or {}), "start_capture": str(c.id)}, author_id=user.id,
                      trip_id=trip.id if trip else None, observed_at=c.captured_at,
                      expires_at=_expires(SEGMENTS[c.category], c.captured_at), status="abierto")
        db.add(seg)
        db.flush()
        return {"status": "tramo_abierto", "segment_id": seg.id}
    seg = db.scalar(select(Segment).where(Segment.attrs["start_capture"].astext == str(c.segment_start_id), Segment.author_id == user.id))
    if not seg:
        raise CaptureError("no encontré el inicio del tramo")
    start = to_shape(seg.geom).coords[0]
    line = _route_slice(db, trip, (start[0], start[1]), (c.lon, c.lat))
    seg.geom = "SRID=4326;LINESTRING(" + ", ".join(f"{lon} {lat}" for lon, lat in line) + ")"
    seg.status = "cerrado"
    seg.attrs = {**seg.attrs, **(c.attrs or {})}
    km = sum(haversine_km(a, b) for a, b in zip(line, line[1:]))
    return {"status": "tramo_cerrado", "segment_id": seg.id, "km": round(km, 1)}


def _route_slice(db: Session, trip: Trip | None, a: tuple, b: tuple) -> list[tuple]:
    """Porción de la ruta planificada entre a y b; línea recta si no hay plan o quedan lejos (F-10)."""
    from app.db import PlanVersion

    pv = trip and trip.current_plan_version and db.scalar(
        select(PlanVersion).where(PlanVersion.trip_id == trip.id, PlanVersion.version == trip.current_plan_version))
    geometry = (pv.plan.get("geometry") if pv else None) or []
    if geometry:
        coords = [(lon, lat) for lat, lon in geometry]
        ia = min(range(len(coords)), key=lambda i: haversine_km(coords[i], a))
        ib = min(range(len(coords)), key=lambda i: haversine_km(coords[i], b))
        if haversine_km(coords[ia], a) < 2 and haversine_km(coords[ib], b) < 2 and ia != ib:
            part = coords[min(ia, ib) : max(ia, ib) + 1]
            return part if ia < ib else part[::-1]
    return [a, b]


def _embed_later(tip: Tip):
    """Calcula el embedding del tip si el modelo está disponible (F-09)."""
    try:
        from app import embeddings

        tip.embedding = embeddings.embed(tip.text)
    except Exception:  # noqa: BLE001 — sin modelo el tip se guarda igual; se puede recalcular
        pass


# ------------------------------------------------------- conocimiento para el agente


def along_route(route: dict, radius_km: float = 2.0, at: dt.datetime | None = None) -> dict:
    """Lugares, estados, peligros y tramos vigentes cerca de la ruta, con km y confianza."""
    at = at or now()
    coords, cum = route["coords"], route["cum_km"]
    pts = sample(coords, cum, 2)
    line = "SRID=4326;LINESTRING(" + ", ".join(f"{lon:.5f} {lat:.5f}" for lon, lat in pts) + ")"
    near_line = lambda col: func.ST_DWithin(func.Geography(col), func.Geography(func.ST_GeomFromEWKT(line)), radius_km * 1000)  # noqa: E731

    with SessionLocal() as db:
        places = db.scalars(select(Place).where(Place.status == "activo", near_line(Place.geom))).all()
        reports = db.execute(
            select(PlaceReport.place_id, PlaceReport.kind, PlaceReport.state, PlaceReport.author_id, PlaceReport.observed_at)
            .where(PlaceReport.place_id.in_([p.id for p in places]), _active(PlaceReport.expires_at))
        ).all()
        hazards = db.scalars(select(Hazard).where(near_line(Hazard.geom), _active(Hazard.expires_at))).all()
        segments = db.scalars(select(Segment).where(Segment.status == "cerrado", near_line(Segment.geom), _active(Segment.expires_at))).all()
        aliases = dict(db.execute(select(User.id, User.alias)).all())

        by_place: dict[int, list] = {}
        for r in reports:
            by_place.setdefault(r.place_id, []).append(r)
        out_places = []
        for p in places:
            rs = by_place.get(p.id, [])
            existence = [(r.author_id, r.observed_at) for r in rs if r.kind in ("alta", "confirmacion")]
            if not existence:  # sin reportes vigentes: venció
                continue
            states: dict[str, list] = {}
            for r in rs:
                if r.kind == "estado":
                    states.setdefault(r.state.get("estado"), []).append((r.author_id, r.observed_at))
            shp = to_shape(p.geom)
            out_places.append({
                "id": p.id, "category": p.category, "name": p.name, "lat": shp.y, "lon": shp.x, "attrs": p.attrs,
                "confidence": confidence(existence, at),
                "states": [{"estado": s, "reportes": len(v), "confianza": confidence(v, at),
                            "ultimo": max(o for _, o in v).date().isoformat()} for s, v in states.items()],
                "last_report": max(o for _, o in existence).date().isoformat(),
            })
        out_hazards = []
        for h in hazards:
            shp = to_shape(h.geom)
            out_hazards.append({"id": h.id, "category": h.category, "lat": shp.y, "lon": shp.x, "note": h.note,
                                "confirmaciones": h.confirmations, "observado": h.observed_at.isoformat(timespec="minutes"),
                                "autor": aliases.get(h.author_id)})
        out_segments = []
        for s in segments:
            line_coords = list(to_shape(s.geom).coords)
            out_segments.append({"id": s.id, "category": s.category, "attrs": {k: v for k, v in s.attrs.items() if k != "start_capture"},
                                 "coords": line_coords, "observado": s.observed_at.date().isoformat()})

    # posición sobre la ruta (km desde el origen)
    for items in (out_places, out_hazards):
        hits = {j: km for j, km, _ in near_route(coords, cum, [(i["lon"], i["lat"]) for i in items], radius_km)}
        for j, item in enumerate(items):
            item["km"] = round(hits[j], 1) if j in hits else None
    for s in out_segments:
        # todos los puntos del tramo que caen sobre la ruta (los extremos pueden ser centros de pueblo, fuera de la ruta)
        kms = sorted(km for _, km, _ in near_route(coords, cum, s["coords"], radius_km))
        s["from_km"], s["to_km"] = (round(kms[0], 1), round(kms[-1], 1)) if len(kms) >= 2 and kms[-1] - kms[0] > 10 else (None, None)  # solo tocarse en un pueblo no cuenta
        del s["coords"]
    return {
        "places": [p for p in out_places if p["km"] is not None],
        "hazards": [h for h in out_hazards if h["km"] is not None],
        "segments": [s for s in out_segments if s["from_km"] is not None],
    }


def fuel_effect(knowledge: dict) -> tuple[list[dict], list[dict]]:
    """(estaciones de la comunidad que suman, estaciones a excluir por estado negativo con consenso)."""
    add, exclude = [], []
    for p in knowledge["places"]:
        if p["category"] != "nafta":
            continue
        neg = [s for s in p["states"] if s["estado"] in NEGATIVE_FUEL]
        if any(s["confianza"] >= EXCLUDE_CONFIDENCE for s in neg):
            exclude.append(p)
        else:
            add.append(p)
    return add, exclude
