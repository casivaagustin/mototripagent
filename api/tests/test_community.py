import datetime as dt
import itertools
import uuid

import pytest

from app import community as cm
from app.db import SessionLocal, Trip, User
from tests.fakes import fake_route

_n = itertools.count()
NOW = dt.datetime.now(dt.UTC)
# fake_route: línea recta desde (-65, -30) hacia el sur; km k ≈ lat -30 - k/111.2
ROUTE = fake_route(1000, 12)


def at_km(km, east_m=0):
    return -30 - km / 111.2, -65 + east_m / 96_000


@pytest.fixture
def db(engine):
    with SessionLocal() as s:
        yield s
        s.rollback()


def user(db):
    u = User(email=f"c{next(_n)}-{uuid.uuid4().hex[:6]}@t.local", alias=f"m{next(_n)}", password_hash="x")
    db.add(u)
    db.flush()
    return u


def cap(category, km, ago=dt.timedelta(0), east_m=0, **kw):
    lat, lon = at_km(km, east_m)
    return cm.CaptureIn(id=uuid.uuid4(), captured_at=NOW - ago, lat=lat, lon=lon, category=category, **kw)


def knowledge(db):
    db.commit()  # along_route abre su propia sesión
    return cm.along_route(ROUTE)


def test_confidence_saturates_and_decays():
    assert cm.confidence([(1, NOW)] * 5) == 0.33  # mismo autor no infla
    assert cm.confidence([(1, NOW), (2, NOW), (3, NOW), (4, NOW)]) == 1.0
    assert cm.confidence([(1, NOW - dt.timedelta(days=60))]) == 0.1


def test_place_dedupe_confirm_and_idempotency(db):
    a, b = user(db), user(db)
    c1 = cap("nafta", 500.123, name="YPF Test")
    r = cm.process_capture(db, a, None, c1)
    assert r["status"] == "creada"
    assert cm.process_capture(db, a, None, c1)["status"] == "ya_cargado"  # sin trip no hay registro de carga: deduplica contra el propio
    assert cm.process_capture(db, b, None, cap("nafta", 500.123, east_m=80))["status"] == "confirmada"
    assert cm.process_capture(db, a, None, cap("nafta", 500.123, east_m=50))["status"] == "ya_cargado"  # no se autoconfirma
    assert cm.process_capture(db, b, None, cap("nafta", 500.123, east_m=400))["status"] == "creada"  # a 400 m es otra


def test_capture_with_trip_is_idempotent(db):
    a = user(db)
    trip = Trip(owner_id=a.id)
    db.add(trip)
    db.flush()
    c = cap("bache", 300)
    assert cm.process_capture(db, a, trip, c)["status"] == "creada"
    assert cm.process_capture(db, a, trip, c)["status"] == "duplicada"


def test_validation(db):
    a = user(db)
    with pytest.raises(cm.CaptureError, match="velocidad"):
        cm.process_capture(db, a, None, cap("radar_movil", 100))
    with pytest.raises(cm.CaptureError, match="Argentina"):
        cm.process_capture(db, a, None, cm.CaptureIn(id=uuid.uuid4(), captured_at=NOW, lat=40.4, lon=-3.7, category="nafta"))
    with pytest.raises(cm.CaptureError, match="categoría"):
        cm.process_capture(db, a, None, cap("ovni", 100))


def test_station_closed_needs_consensus(db):
    owner, r1, r2, r3 = user(db), user(db), user(db), user(db)
    p1 = cm.process_capture(db, owner, None, cap("nafta", 610.3, name="Una sola queja"))["place_id"]
    p2 = cm.process_capture(db, owner, None, cap("nafta", 620.7, name="Tres quejas"))["place_id"]
    cm.process_capture(db, r1, None, cap("nafta", 610.3, state="sin_nafta", place_id=p1, ago=dt.timedelta(days=1)))
    for r in (r1, r2, r3):
        cm.process_capture(db, r, None, cap("nafta", 620.7, state="cerrado", place_id=p2, ago=dt.timedelta(hours=5)))
    add, exclude = cm.fuel_effect(knowledge(db))
    assert p2 in [p["id"] for p in exclude]
    assert p1 in [p["id"] for p in add]  # un reporte aislado no saca la estación
    km = next(p for p in add if p["id"] == p1)["km"]
    assert abs(km - 610.3) < 3


def test_expired_states_and_hazards_disappear(db):
    a, b = user(db), user(db)
    pid = cm.process_capture(db, a, None, cap("nafta", 700.4, name="Vieja queja"))["place_id"]
    cm.process_capture(db, b, None, cap("nafta", 700.4, state="cerrado", place_id=pid, ago=dt.timedelta(days=50)))
    old = cm.process_capture(db, a, None, cap("control", 710.2, ago=dt.timedelta(hours=8)))["hazard_id"]
    fresh = cm.process_capture(db, a, None, cap("radar_movil", 720.9, attrs={"max_speed": 80}))["hazard_id"]
    k = knowledge(db)
    place = next(p for p in k["places"] if p["id"] == pid)
    assert place["states"] == []  # el "cerrado" de hace 50 días venció (14 días)
    ids = [h["id"] for h in k["hazards"]]
    assert fresh in ids and old not in ids
    assert "80" in next(h for h in k["hazards"] if h["id"] == fresh)["note"]


def test_gravel_segment_start_end(db):
    a = user(db)
    start = cap("ripio", 800, segment="start", attrs={"estado": "suelto"})
    assert cm.process_capture(db, a, None, start)["status"] == "tramo_abierto"
    end = cap("ripio", 830, segment="end", segment_start_id=start.id)
    r = cm.process_capture(db, a, None, end)
    assert r["status"] == "tramo_cerrado" and 28 < r["km"] < 32
    seg = next(s for s in knowledge(db)["segments"] if s["id"] == r["segment_id"])
    assert abs(seg["from_km"] - 800) < 3 and abs(seg["to_km"] - 830) < 3 and seg["attrs"]["estado"] == "suelto"
