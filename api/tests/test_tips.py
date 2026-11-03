import itertools
import uuid

from sqlalchemy import text

from app import tips
from app.db import SessionLocal, Tip, User
from tests.conftest import fake_embed
from tests.fakes import fake_route

_n = itertools.count()
ROUTE = fake_route(1000, 12)  # recta al sur desde (-65, -30)


def add(db, author, txt, lat=None, lon=None):
    t = Tip(author_id=author.id, text=txt, embedding=fake_embed(txt),
            geom=f"SRID=4326;POINT({lon} {lat})" if lat is not None else None)
    db.add(t)
    return t


def test_search_filters_by_route_and_groups_duplicates(engine):
    with SessionLocal() as db:
        db.execute(text("delete from tips"))
        a, b = (User(email=f"tip{next(_n)}-{uuid.uuid4().hex[:6]}@t.local", alias=f"t{next(_n)}", password_hash="x") for _ in range(2))
        db.add_all([a, b])
        db.flush()
        add(db, a, "En la meseta el viento afloja temprano, salí antes de las diez", -34.5, -65.0)  # sobre la ruta, km ~500
        add(db, b, "En la meseta el viento afloja temprano, salí antes de las diez!", -34.6, -65.01)  # duplicado
        add(db, a, "En la meseta el viento afloja temprano en Santa Cruz", -49.5, -70.5)  # otra región, lejos de la ruta
        add(db, a, "Cargá nafta siempre que puedas")  # sin ubicación: vale en cualquier ruta
        db.commit()

    hits = tips.search("meseta viento temprano", route=ROUTE)
    assert hits[0]["consenso"] == 2 and abs(hits[0]["km"] - 500) < 15
    assert not any("Santa Cruz" in h["texto"] for h in hits)
    everywhere = tips.search("meseta viento temprano")
    assert any("Santa Cruz" in h["texto"] for h in everywhere)
    assert tips.search("nafta cargá siempre", route=ROUTE)[0]["texto"].startswith("Cargá nafta")
