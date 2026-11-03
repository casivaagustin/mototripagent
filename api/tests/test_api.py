import itertools

import pytest
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage
from langgraph.checkpoint.memory import InMemorySaver
from sqlalchemy import text

from app.agent.graph import build_graph
from tests.fakes import ScriptedModel, call
from tests.test_agent import no_network  # noqa: F401  (fixture autouse)

_n = itertools.count()


@pytest.fixture
def make_client(engine):
    from app.main import app

    def make(responses=()):
        app.state.graph = build_graph(model=ScriptedModel(responses=list(responses)), checkpointer=InMemorySaver())
        return TestClient(app)

    yield make
    app.state.graph = None


def register(c, email=None):
    email = email or f"u{next(_n)}@test.local"
    r = c.post("/auth/register", json={"email": email, "alias": "Moto", "password": "una-clave-larga"})
    assert r.status_code == 201, r.text
    return email


def events(resp) -> list[tuple[str, str]]:
    out, ev = [], None
    for line in resp.text.splitlines():
        if line.startswith("event: "):
            ev = line[7:]
        elif line.startswith("data: "):
            out.append((ev, line[6:]))
    return out


def test_register_logout_login_and_401(make_client, engine):
    c = make_client()
    email = register(c)
    assert c.get("/me").json()["email"] == email
    c.post("/auth/logout")
    assert c.get("/me").status_code == 401
    assert c.post("/auth/login", json={"email": email, "password": "mala-clave-xx"}).status_code == 401
    assert c.post("/auth/login", json={"email": email, "password": "una-clave-larga"}).status_code == 200
    assert c.get("/me").status_code == 200
    # duplicado: error genérico
    assert c.post("/auth/register", json={"email": email, "alias": "x2", "password": "una-clave-larga"}).status_code == 400
    with engine.connect() as conn:
        stored = conn.execute(text("select password_hash from users where email=:e"), {"e": email}).scalar()
    assert stored.startswith("$argon2")


def test_login_rate_limit(make_client):
    c = make_client()
    email = register(c)
    codes = [c.post("/auth/login", json={"email": email, "password": "mala-clave-xx"}).status_code for _ in range(6)]
    assert codes[:5] == [401] * 5 and codes[5] == 429


def test_bikes_primary_and_isolation(make_client):
    a = make_client()
    register(a)
    b1 = a.post("/me/bikes", json={"model": "Tenere 700", "tank_l": 16, "declared_kml": 22}).json()
    b2 = a.post("/me/bikes", json={"model": "XR 150", "tank_l": 12, "declared_kml": 30, "is_primary": True}).json()
    assert b1["is_primary"] and b2["is_primary"]  # b1 era principal al crearse
    bikes = {b["id"]: b["is_primary"] for b in a.get("/me/bikes").json()}
    assert bikes == {b1["id"]: False, b2["id"]: True}

    trip = a.post("/trips", json={"title": "Sur"}).json()
    other = TestClient(a.app)
    register(other)
    assert other.get(f"/trips/{trip['id']}").status_code == 404
    assert other.post(f"/trips/{trip['id']}/messages", json={"text": "hola"}).status_code == 404
    assert other.delete(f"/me/bikes/{b1['id']}").status_code == 404


def test_plan_hitl_flow_end_to_end(make_client):
    stages = [
        {"to_km": 500, "to_name": "Pueblo A", "fuel_stops_km": [200, 450]},
        {"to_km": 1000, "to_name": "Destino", "fuel_stops_km": [800]},
    ]
    c = make_client([
        call("get_route", {"places": ["Origen", "Destino"]}),
        call("build_plan", {"start_date": "2026-12-01", "stages": stages, "jerrycan_l": 4}),
        call("propose_plan"),
        AIMessage("Plan aprobado, ¡buen viaje!"),
    ])
    register(c)
    c.post("/me/bikes", json={"model": "Tenere 700", "tank_l": 16, "declared_kml": 22})
    trip = c.post("/trips", json={}).json()

    r = c.post(f"/trips/{trip['id']}/messages", json={"text": "Origen a Destino, 2 días desde el 1/12"})
    evs = events(r)
    assert [e for e, _ in evs if e == "tool_call"] == ["tool_call"] * 3
    assert evs[-2][0] == "pending_decision" and evs[-1] == ("done", '{"status": "esperando_aprobacion"}')
    assert c.get(f"/trips/{trip['id']}").json()["plan"] is None  # sin aprobar no es vigente
    assert c.post(f"/trips/{trip['id']}/messages", json={"text": "otra"}).status_code == 409

    r = c.post(f"/trips/{trip['id']}/decision", json={"action": "approve"})
    assert events(r)[-1] == ("done", '{"status": "aprobado"}')
    t = c.get(f"/trips/{trip['id']}").json()
    assert t["current_plan_version"] == 1 and t["plan"]["plan"]["total_km"] == 1000
    assert t["messages"][-1] == {"role": "assistant", "text": "Plan aprobado, ¡buen viaje!"}
    assert len(c.get(f"/trips/{trip['id']}/traces").json()) == 2

    share = c.post(f"/trips/{trip['id']}/shares").json()
    anon = TestClient(c.app)
    assert anon.get(f"/shared/{share['token']}").json()["plan"]["plan"]["total_km"] == 1000
    c.delete(f"/trips/{trip['id']}/shares/{share['id']}")
    assert anon.get(f"/shared/{share['token']}").status_code == 404

    assert c.post(f"/trips/{trip['id']}/start").json()["status"] == "en_curso"
    assert c.post(f"/trips/{trip['id']}/finish").json()["status"] == "realizado"


def test_reject_returns_to_draft(make_client):
    stages = [{"to_km": 500, "to_name": "A", "fuel_stops_km": [200, 450]}, {"to_km": 1000, "to_name": "B", "fuel_stops_km": [800]}]
    c = make_client([
        call("get_route", {"places": ["A", "B"]}),
        call("build_plan", {"start_date": "2026-12-01", "stages": stages, "jerrycan_l": 4}),
        call("propose_plan"),
        AIMessage("¿Qué querés cambiar?"),
    ])
    register(c)
    c.post("/me/bikes", json={"model": "Tenere 700", "tank_l": 16, "declared_kml": 22})
    trip = c.post("/trips", json={}).json()
    c.post(f"/trips/{trip['id']}/messages", json={"text": "plan"})
    r = c.post(f"/trips/{trip['id']}/decision", json={"action": "reject", "comment": "muy largo"})
    assert events(r)[-1] == ("done", '{"status": "borrador"}')
