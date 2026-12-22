import os

os.environ.setdefault("DATABASE_URL", "postgresql+psycopg://moto:moto@localhost:5442/moto_test")
os.environ["ENV"] = "test"
os.environ["CACHE_MODE"] = "offline"

import psycopg  # noqa: E402
import pytest  # noqa: E402
from sqlalchemy import text  # noqa: E402


@pytest.fixture(scope="session")
def engine():
    from app import db

    admin = os.environ["DATABASE_URL"].replace("+psycopg", "").rsplit("/", 1)[0] + "/moto"
    with psycopg.connect(admin, autocommit=True) as c:
        if not c.execute("select 1 from pg_database where datname='moto_test'").fetchone():
            c.execute("create database moto_test")
    with db.engine.begin() as c:
        c.execute(text("create extension if not exists postgis"))
        c.execute(text("create extension if not exists vector"))
    db.Base.metadata.drop_all(db.engine)
    db.Base.metadata.create_all(db.engine)
    return db.engine


def fake_embed(text: str) -> list[float]:
    """Bolsa de palabras hasheada a 384 dimensiones: determinística y sin bajar el modelo."""
    import hashlib
    import re

    v = [0.0] * 384
    for w in re.findall(r"\w+", text.lower()):
        if len(w) > 3:
            v[int(hashlib.md5(w.encode()).hexdigest(), 16) % 384] += 1.0
    return v if any(v) else [1.0] + [0.0] * 383


@pytest.fixture(autouse=True)
def outbox(monkeypatch):
    """Correos "enviados" (destino, asunto, cuerpo) y límite de intentos en cero para cada test."""
    from app import auth, email

    sent = []
    monkeypatch.setattr(email, "send", lambda *a: sent.append(a))
    auth._fails.clear()
    return sent


@pytest.fixture(autouse=True)
def _no_model(monkeypatch):
    from app import embeddings

    monkeypatch.setattr(embeddings, "embed", fake_embed)
