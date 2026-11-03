"""Endpoints de la comunidad: sincronización de cargas en viaje (F-10), "¿es este punto?" y mapa (F-08)."""

import datetime as dt
import uuid
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from geoalchemy2.shape import to_shape
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import auth, community as cm
from app.db import Hazard, Place, PlaceReport, Segment, Tip, User, get_db
from app.trips import load_trip

router = APIRouter()


class CaptureBody(BaseModel):
    id: uuid.UUID  # generado en el celular: idempotencia (ADR-0016)
    captured_at: dt.datetime
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)
    category: str = Field(max_length=30)
    name: str | None = Field(None, max_length=200)
    attrs: dict | None = None
    note: str | None = Field(None, max_length=1000)
    state: str | None = Field(None, max_length=30)
    place_id: int | None = None
    segment: Literal["start", "end"] | None = None
    segment_start_id: uuid.UUID | None = None


class CapturesIn(BaseModel):
    captures: list[CaptureBody] = Field(max_length=200)


@router.post("/trips/{trip_id}/captures")
def sync_captures(trip_id: int, data: CapturesIn, user: User = Depends(auth.current_user), db: Session = Depends(get_db)):
    """Lote de cargas hechas en viaje. Cada una se aplica sola: un error no frena las demás."""
    trip = load_trip(db, user, trip_id)
    results = []
    for c in sorted(data.captures, key=lambda c: c.captured_at):  # el fin de un tramo después de su inicio
        captured_at = c.captured_at if c.captured_at.tzinfo else c.captured_at.replace(tzinfo=dt.UTC)
        try:
            with db.begin_nested():
                results.append(cm.process_capture(db, user, trip, cm.CaptureIn(**{**c.model_dump(), "captured_at": captured_at})))
        except cm.CaptureError as e:
            results.append({"id": str(c.id), "status": "rechazada", "error": str(e)})
    db.commit()
    return {"results": results}


@router.get("/community/nearby")
def nearby(lat: float, lon: float, category: str, user: User = Depends(auth.current_user), db: Session = Depends(get_db)):
    """Puntos de la misma categoría a menos de 150 m, para ofrecer confirmar en vez de duplicar."""
    if category not in cm.PLACES:
        return []
    dist = func.ST_Distance(func.Geography(Place.geom), func.Geography(cm._point(lat, lon)))
    rows = db.execute(
        select(Place, dist, User.alias).join(User, User.id == Place.created_by, isouter=True)
        .where(Place.category == category, Place.status == "activo", cm._near(Place.geom, lat, lon, cm.DEDUP_M)).order_by(dist)
    ).all()
    return [{"id": p.id, "name": p.name, "distance_m": round(d), "author": alias, "own": p.created_by == user.id} for p, d, alias in rows]


def _bbox(bbox: str):
    try:
        w, s, e, n = (float(x) for x in bbox.split(","))
    except ValueError:
        raise HTTPException(422, "bbox = oeste,sur,este,norte")
    if not (w < e and s < n) or (e - w) * (n - s) > 400:
        raise HTTPException(422, "bbox inválida o demasiado grande")
    return func.ST_MakeEnvelope(w, s, e, n, 4326)


@router.get("/community/map")
def community_map(bbox: str, categories: str | None = Query(None), user: User = Depends(auth.current_user), db: Session = Depends(get_db)):
    """Lugares, peligros y tramos vigentes dentro del recuadro, con confianza y autor (alias, nunca email)."""
    env = _bbox(bbox)
    wanted = set(categories.split(",")) if categories else None
    ok = lambda cat: wanted is None or cat in wanted  # noqa: E731
    aliases = dict(db.execute(select(User.id, User.alias)).all())
    now = cm.now()

    places = db.scalars(select(Place).where(Place.status == "activo", func.ST_Intersects(Place.geom, env))).all()
    reports = db.execute(
        select(PlaceReport.place_id, PlaceReport.kind, PlaceReport.state, PlaceReport.author_id, PlaceReport.observed_at)
        .where(PlaceReport.place_id.in_([p.id for p in places]), cm._active(PlaceReport.expires_at))
    ).all()
    by_place: dict[int, list] = {}
    for r in reports:
        by_place.setdefault(r.place_id, []).append(r)
    out = []
    for p in places:
        rs = by_place.get(p.id, [])
        exist = [(r.author_id, r.observed_at) for r in rs if r.kind in ("alta", "confirmacion")]
        if not exist or not ok(p.category):
            continue
        shp = to_shape(p.geom)
        states = sorted((r for r in rs if r.kind == "estado"), key=lambda r: r.observed_at, reverse=True)
        out.append({"kind": "lugar", "id": p.id, "category": p.category, "name": p.name, "lat": shp.y, "lon": shp.x,
                    "attrs": p.attrs, "confidence": cm.confidence(exist, now), "reports": len(exist), "author": aliases.get(p.created_by),
                    "last_report": max(o for _, o in exist), "state": states[0].state.get("estado") if states else None})
    for h in db.scalars(select(Hazard).where(func.ST_Intersects(Hazard.geom, env), cm._active(Hazard.expires_at))):
        if ok(h.category):
            shp = to_shape(h.geom)
            out.append({"kind": "peligro", "id": h.id, "category": h.category, "lat": shp.y, "lon": shp.x, "note": h.note,
                        "confirmations": h.confirmations, "author": aliases.get(h.author_id), "last_report": h.observed_at})
    for s in db.scalars(select(Segment).where(Segment.status == "cerrado", func.ST_Intersects(Segment.geom, env), cm._active(Segment.expires_at))):
        if ok(s.category):
            out.append({"kind": "tramo", "id": s.id, "category": s.category, "coords": [[lat, lon] for lon, lat in to_shape(s.geom).coords],
                        "attrs": {k: v for k, v in s.attrs.items() if k != "start_capture"}, "author": aliases.get(s.author_id),
                        "last_report": s.observed_at})
    if ok("nota"):
        for t in db.scalars(select(Tip).where(Tip.status == "activo", Tip.geom.is_not(None), func.ST_Intersects(Tip.geom, env)).limit(300)):
            shp = to_shape(t.geom)
            out.append({"kind": "nota", "id": t.id, "category": "nota", "lat": shp.y, "lon": shp.x, "note": t.text,
                        "author": aliases.get(t.author_id), "last_report": t.created_at})
    return out


@router.get("/community/tips")
def search_tips(q: str = Query(min_length=3, max_length=300), user: User = Depends(auth.current_user)):
    """Búsqueda semántica de tips (F-09)."""
    from app import tips

    return tips.search(q, k=10)
