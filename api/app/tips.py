"""Búsqueda semántica de tips (F-09): similitud con pgvector + filtro geográfico con PostGIS."""

from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app import embeddings
from app.db import SessionLocal, Tip, User
from app.geo import near_route, sample

MIN_SIMILARITY = 0.35  # por debajo, el tip no tiene que ver con la consulta
DUPLICATE = 0.9  # tips casi iguales se agrupan y suman consenso


def search(query: str, route: dict | None = None, k: int = 5, radius_km: float = 30, db: Session | None = None) -> list[dict]:
    """Tips más parecidos a `query`. Con ruta: solo los que no tienen ubicación o quedan cerca de ella."""
    qv = embeddings.embed(query)
    own = db is None
    db = db or SessionLocal()
    try:
        sim = (1 - Tip.embedding.cosine_distance(qv)).label("sim")
        q = select(Tip, sim, User.alias).join(User, User.id == Tip.author_id).where(Tip.status == "activo", Tip.embedding.is_not(None))
        if route:
            pts = sample(route["coords"], route["cum_km"], 5)
            line = "SRID=4326;LINESTRING(" + ", ".join(f"{lon:.4f} {lat:.4f}" for lon, lat in pts) + ")"
            q = q.where(Tip.geom.is_(None) | func.ST_DWithin(func.Geography(Tip.geom), func.Geography(func.ST_GeomFromEWKT(line)), radius_km * 1000))
        rows = db.execute(q.order_by(text("sim DESC")).limit(k * 4)).all()
    finally:
        if own:
            db.close()

    groups: list[dict] = []
    for tip, s, alias in rows:
        if s < MIN_SIMILARITY:
            continue
        vec = list(tip.embedding)
        same = next((g for g in groups if _cos(g["_vec"], vec) >= DUPLICATE), None)
        if same:
            same["consenso"] += 1
            continue
        lonlat = None
        if tip.geom is not None:
            from geoalchemy2.shape import to_shape

            p = to_shape(tip.geom)
            lonlat = (p.x, p.y)
        groups.append({"id": tip.id, "texto": tip.text, "similitud": round(float(s), 2), "consenso": 1, "autor": alias,
                       "fecha": tip.created_at.date().isoformat(), "_vec": vec, "_lonlat": lonlat})
    out = groups[:k]
    if route:
        located = [g for g in out if g["_lonlat"]]
        for j, km, _ in near_route(route["coords"], route["cum_km"], [g["_lonlat"] for g in located], radius_km):
            located[j]["km"] = round(km)
    for g in out:
        g.pop("_vec")
        g.pop("_lonlat")
    return out


def _cos(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    na = sum(x * x for x in a) ** 0.5
    nb = sum(y * y for y in b) ** 0.5
    return dot / (na * nb) if na and nb else 0.0


def embed_missing(db: Session) -> int:
    """Calcula los embeddings que falten (ej. tips cargados sin el modelo disponible)."""
    tips = db.scalars(select(Tip).where(Tip.embedding.is_(None))).all()
    for t in tips:
        t.embedding = embeddings.embed(t.text)
    db.commit()
    return len(tips)
