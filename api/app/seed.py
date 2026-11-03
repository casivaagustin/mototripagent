"""Usuario de demo (F-01). Idempotente: se corre en cada arranque del contenedor."""

import datetime as dt
import json
import uuid
from pathlib import Path

from sqlalchemy import func, select

from app import community as cm
from app.auth import hasher
from app.db import Bike, Place, RiderProfile, SessionLocal, User

DEMO_EMAIL, DEMO_PASSWORD = "demo@mototripagent.local", "demo-moto-2026"


# Base inicial de la comunidad (F-06): datos reales de la ruta Córdoba → El Chaltén por RN3 y RP288.
# (categoría, lat, lon, días atrás, extra) — extra: name, state, attrs, note, autores
H = 1 / 24
SEED = [
    ("nafta", -49.5990, -71.4450, 2, {"name": "YPF Tres Lagos", "attrs": {"combustibles": ["super", "diesel"]}, "autores": 3}),
    ("nafta", -49.3315, -72.8860, 5, {"name": "YPF El Chaltén", "autores": 2}),
    ("nafta", -49.9790, -68.9150, 4, {"name": "YPF Piedra Buena", "autores": 2}),
    ("nafta", -47.0300, -67.2500, 20, {"name": "Estación Fitz Roy", "autores": 1, "state": "solo_super"}),
    ("camping", -49.6000, -71.4400, 10, {"name": "Camping municipal Tres Lagos", "attrs": {"servicios": ["agua", "duchas"]}, "autores": 2}),
    ("hotel", -49.9760, -68.9100, 30, {"name": "Hostería Piedra Buena", "attrs": {"cochera": True}, "autores": 1}),
    ("hotel", -49.3300, -72.8850, 12, {"name": "Hostel con cochera para motos", "attrs": {"cochera": True}, "autores": 2}),
    ("parada_motera", -49.5980, -71.4470, 15, {"name": "Parador de Tres Lagos (moteros)", "autores": 3}),
    ("gomeria", -49.9800, -68.9200, 40, {"name": "Gomería Piedra Buena", "attrs": {"motos": True}, "autores": 1}),
    ("comida", -47.0310, -67.2520, 25, {"name": "Parrilla en Fitz Roy", "autores": 1}),
    ("radar_fijo", -46.4420, -67.5200, 45, {"name": "Radar entrada Caleta Olivia", "attrs": {"max_speed": 60}, "autores": 2}),
    ("lomo", -41.6000, -65.3500, 55, {"name": "Lomos de burro Sierra Grande", "autores": 1}),
    ("turistico", -49.5800, -71.0000, 58, {"name": "Mirador de la meseta", "autores": 1}),
    ("bache", -43.4000, -65.5000, 10, {"note": "pozo grande en el carril derecho", "autores": 2}),
    ("radar_movil", -45.8600, -67.4800, 2 * H, {"attrs": {"max_speed": 80}, "autores": 1}),
    ("control", -36.6200, -64.2900, 8 * H, {"note": "control de Gendarmería", "autores": 1}),  # vencido (6 h)
    ("peligro", -49.5500, -70.0000, 1, {"note": "guanacos sobre la ruta al atardecer", "autores": 1}),
    ("nota", -49.5500, -70.5000, 6, {"note": "En la meseta el viento afloja antes de las 10: salí temprano."}),
    ("nota", -49.5990, -71.4450, 3, {"note": "Cargá en Tres Lagos aunque te sobre: hasta El Chaltén no hay nada y el ripio consume más."}),
    ("nota", -45.8600, -67.4800, 20, {"note": "En Comodoro el viento cruzado en la costanera es muy fuerte a la tarde."}),
    ("nota", -43.2500, -65.3000, 30, {"note": "Entre Trelew y Garayalde hay 160 km sin nada: llevá agua."}),
    ("nota", -34.6037, -58.3816, 50, {"note": "Para salir de Buenos Aires un domingo temprano evitás todo el tráfico."}),
]
SEGMENT = ("ripio", (-49.5504, -69.6840), (-49.5878, -71.4022), 7, {"estado": "suelto"})  # RP288, km 2436 → 2567


def seed_user(db, alias: str) -> User:
    """Usuario de la comunidad sin login (get-or-create: el seed se puede correr de nuevo)."""
    email = f"{alias.lower()}@seed.mototripagent.local"
    u = db.scalar(select(User).where(User.email == email))
    if not u:
        u = User(email=email, alias=alias, password_hash="!")
        db.add(u)
        db.flush()
    return u


def seed_community(db):
    if db.scalar(select(func.count()).select_from(Place)):
        return
    riders = [seed_user(db, alias) for alias in ("Ruta40Rider", "LaPatagonica", "MotoViajero")]
    now = dt.datetime.now(dt.UTC)
    for category, lat, lon, days, extra in SEED:
        at = now - dt.timedelta(days=days)
        base = dict(lat=lat, lon=lon, category=category, name=extra.get("name"), attrs=extra.get("attrs"), note=extra.get("note"))
        first = cm.process_capture(db, riders[0], None, cm.CaptureIn(id=uuid.uuid4(), captured_at=at, **base))
        for rider in riders[1 : extra.get("autores", 1)]:  # confirmaciones de otros autores
            cm.process_capture(db, rider, None, cm.CaptureIn(id=uuid.uuid4(), captured_at=at, **base))
        if extra.get("state"):
            cm.process_capture(db, riders[1], None, cm.CaptureIn(id=uuid.uuid4(), captured_at=at, state=extra["state"],
                                                                 place_id=first["place_id"], **base))
    category, (la1, lo1), (la2, lo2), days, attrs = SEGMENT
    at = now - dt.timedelta(days=days)
    start = cm.CaptureIn(id=uuid.uuid4(), captured_at=at, lat=la1, lon=lo1, category=category, segment="start", attrs=attrs)
    cm.process_capture(db, riders[1], None, start)
    cm.process_capture(db, riders[1], None, cm.CaptureIn(id=uuid.uuid4(), captured_at=at, lat=la2, lon=lo2, category=category,
                                                         segment="end", segment_start_id=start.id))
    db.commit()
    print(f"seed: {len(SEED) + 1} datos de la comunidad")


GUIDE = Path(__file__).resolve().parent / "data" / "guia_lugares.json"


def seed_guide(db):
    """Lugares, campings y miradores de guías de viaje (scripts/ingest_guides.py): datos, no textos."""
    author = seed_user(db, "GuiaDeViaje")
    if db.scalar(select(func.count()).select_from(Place).where(Place.created_by == author.id)) or not GUIDE.exists():
        return
    at = dt.datetime.now(dt.UTC) - dt.timedelta(days=1)
    n = 0
    for g in json.loads(GUIDE.read_text()):
        attrs = {k: v for k, v in g["attrs"].items() if v not in (None, [], "")} | {"fuente": "guia", "provincia": g["province"]}
        try:
            cm.process_capture(db, author, None, cm.CaptureIn(id=uuid.uuid4(), captured_at=at, lat=g["lat"], lon=g["lon"],
                                                              category=g["category"], name=g["name"], attrs=attrs))
            n += 1
        except cm.CaptureError:
            pass  # fuera de Argentina u otra validación: se ignora
    db.commit()
    print(f"seed: {n} lugares de la guía")


def seed_no_signal(db):
    """Tramos sin señal de celular (scripts/build_no_signal.py) como tramos que no vencen."""
    from app.db import Segment

    path = Path(__file__).resolve().parent / "data" / "sin_senal.json"
    author = seed_user(db, "GuiaDeViaje")
    if not path.exists() or db.scalar(select(func.count()).select_from(Segment).where(Segment.category == "sin_senal")):
        return
    for t in json.loads(path.read_text()):
        line = "SRID=4326;LINESTRING(" + ", ".join(f"{lon} {lat}" for lon, lat in t["coords"]) + ")"
        attrs = {k: v for k, v in t.items() if k != "coords"} | {"fuente": "guia"}
        db.add(Segment(category="sin_senal", geom=line, attrs=attrs, author_id=author.id, observed_at=dt.datetime.now(dt.UTC),
                       expires_at=None, status="cerrado"))
    db.commit()
    print(f"seed: {len(json.loads(path.read_text()))} tramos sin señal")


def run():
    with SessionLocal() as db:
        seed_community(db)
        seed_guide(db)
        seed_no_signal(db)
        try:
            from app.tips import embed_missing

            if n := embed_missing(db):
                print(f"seed: {n} embeddings de tips calculados")
        except Exception as e:  # noqa: BLE001 — sin modelo los tips se guardan igual
            print(f"seed: embeddings pendientes ({e})")
        if db.scalar(select(User).where(User.email == DEMO_EMAIL)):
            return
        user = User(email=DEMO_EMAIL, alias="Demo", password_hash=hasher.hash(DEMO_PASSWORD))
        user.profile = RiderProfile(max_km_day=550, max_hours_day=8, gravel_tolerance="tramos_cortos", night_riding=False, lodging_pref="hostel")
        user.bikes.append(Bike(model="Yamaha Tenere 700", tank_l=16, declared_kml=22, gravel_ok=True, is_primary=True))
        db.add(user)
        db.commit()
        print(f"seed: usuario demo {DEMO_EMAIL} / {DEMO_PASSWORD}")


if __name__ == "__main__":
    run()
