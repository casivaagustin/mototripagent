import itertools

import pytest
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage
from langgraph.checkpoint.memory import InMemorySaver
from sqlalchemy import select, text

from app import auth, config
from app.agent.graph import build_graph
from app.agent.logbook import LOGBOOK_TOOLS
from app.agent.on_trip import ON_TRIP_TOOLS
from app.db import SessionLocal, User
from tests.fakes import ScriptedModel, call
from tests.test_agent import no_network  # noqa: F401  (fixture autouse)

_n = itertools.count()


@pytest.fixture
def make_client(engine):
    from app.main import app

    def make(responses=(), logbook=(), on_trip=()):
        saver = InMemorySaver()
        app.state.graphs = {
            "planning": build_graph(model=ScriptedModel(responses=list(responses)), checkpointer=saver),
            "logbook": build_graph(model=ScriptedModel(responses=list(logbook)), checkpointer=saver, tools=LOGBOOK_TOOLS, skill="bitacora"),
            "on_trip": build_graph(model=ScriptedModel(responses=list(on_trip)), checkpointer=saver, tools=ON_TRIP_TOOLS, skill=["planificacion_moto", "replanificacion"]),
        }
        return TestClient(app)

    yield make
    app.state.graphs = None


def register(c, email=None):
    email = email or f"u{next(_n)}@test.local"
    r = c.post("/auth/register", json={"email": email, "alias": "Moto", "password": "una-clave-larga"})
    assert r.status_code == 202, r.text
    with SessionLocal() as db:  # aprobación directa; el flujo por correo tiene su test
        uid = db.scalar(select(User.id).where(User.email == email))
    assert c.post(f"/auth/approve/{auth.make_approval_token(uid)}").status_code == 200
    assert c.post("/auth/login", json={"email": email, "password": "una-clave-larga"}).status_code == 200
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


def test_account_needs_admin_approval(make_client, outbox):
    c = make_client()
    cred = {"email": "nueva@test.local", "password": "una-clave-larga"}
    assert c.post("/auth/register", json={**cred, "alias": "Nueva"}).status_code == 202
    assert c.get("/me").status_code == 401  # registrarse no abre sesión
    assert c.post("/auth/login", json=cred).status_code == 403
    assert c.post("/auth/login", json={**cred, "password": "mala-clave-xx"}).status_code == 401  # no revela que existe

    (to, _, body), = outbox
    assert to == config.ADMIN_EMAIL and "nueva@test.local" in body
    token = body.split("/aprobar/")[1].split()[0]
    outsider = TestClient(c.app, cookies={"session": token})
    assert outsider.get("/me").status_code == 401  # el link no sirve como sesión
    with SessionLocal() as db:
        session = auth.make_token(db.scalar(select(User).where(User.email == cred["email"])))
    assert c.post(f"/auth/approve/{session}").status_code == 404  # ni la sesión como link

    assert c.get(f"/auth/approve/{token}").status_code == 405  # abrir el link sin confirmar no aprueba
    assert c.post(f"/auth/approve/{token}").json() == {"email": "nueva@test.local", "alias": "Nueva"}
    assert c.post(f"/auth/approve/{token}").status_code == 404  # un solo uso
    assert [m[0] for m in outbox] == [config.ADMIN_EMAIL, "nueva@test.local"]
    assert c.post("/auth/login", json=cred).status_code == 200


def test_admin_account_gets_the_requests(make_client, outbox):
    from scripts.admin import make_admin

    c = make_client()
    make_admin("Jefa@test.local", "Jefa", "clave-de-la-jefa")
    try:
        assert c.post("/auth/login", json={"email": "jefa@test.local", "password": "clave-de-la-jefa"}).json()["is_admin"]
        # nadie se hace administrador al registrarse
        c.post("/auth/register", json={"email": "vivo@test.local", "alias": "Vivo", "password": "una-clave-larga", "is_admin": True})
        with SessionLocal() as db:
            assert not db.scalar(select(User.is_admin).where(User.email == "vivo@test.local"))
        assert [m[0] for m in outbox] == ["jefa@test.local"]
    finally:
        with SessionLocal() as db:  # la base se comparte entre tests
            db.scalar(select(User).where(User.email == "jefa@test.local")).is_admin = False
            db.commit()


def test_forgot_and_reset_password(make_client, outbox):
    c = make_client()
    addr = register(c)
    outbox.clear()
    other = TestClient(c.app)
    r = [other.post("/auth/forgot", json={"email": e}) for e in (addr, "nadie@test.local")]
    assert [x.status_code for x in r] == [202, 202] and r[0].json() == r[1].json()  # no revela si la cuenta existe
    (to, _, body), = outbox
    token = body.split("/restablecer#")[1].split()[0]
    assert to == addr
    assert TestClient(c.app, cookies={"session": token}).get("/me").status_code == 401  # no sirve como sesión
    assert other.post("/auth/reset", json={"token": c.cookies["session"], "password": "clave-nueva-larga"}).status_code == 404  # ni al revés
    assert other.post("/auth/reset", json={"token": token, "password": "corta"}).status_code == 422

    for _ in range(5):
        other.post("/auth/login", json={"email": addr, "password": "mala-clave-xx"})
    assert other.post("/auth/reset", json={"token": token, "password": "clave-nueva-larga"}).status_code == 204
    assert other.post("/auth/reset", json={"token": token, "password": "otra-clave-larga"}).status_code == 404  # un solo uso
    assert c.get("/me").status_code == 401  # cierra las sesiones abiertas
    assert other.post("/auth/login", json={"email": addr, "password": "una-clave-larga"}).status_code == 401
    assert other.post("/auth/login", json={"email": addr, "password": "clave-nueva-larga"}).status_code == 200


def test_forgot_ignores_pending_accounts(make_client, outbox):
    c = make_client()
    c.post("/auth/register", json={"email": "espera@test.local", "alias": "Espera", "password": "una-clave-larga"})
    outbox.clear()
    assert c.post("/auth/forgot", json={"email": "espera@test.local"}).status_code == 202
    assert outbox == []


def test_edit_account_and_change_password(make_client):
    c = make_client()
    addr = register(c)
    elsewhere = TestClient(c.app)
    elsewhere.post("/auth/login", json={"email": addr, "password": "una-clave-larga"})
    assert c.put("/me/account", json={"alias": "Nuevo Alias"}).json()["alias"] == "Nuevo Alias"
    assert c.put("/me/account", json={"alias": "x"}).status_code == 422
    assert c.post("/me/password", json={"current": "mala-clave-xx", "password": "clave-nueva-larga"}).status_code == 400
    assert c.post("/me/password", json={"current": "una-clave-larga", "password": "clave-nueva-larga"}).status_code == 204
    assert c.get("/me").json()["alias"] == "Nuevo Alias"  # esta sesión sigue
    assert elsewhere.get("/me").status_code == 401  # las otras no
    assert elsewhere.post("/auth/login", json={"email": addr, "password": "clave-nueva-larga"}).status_code == 200


def test_register_rate_limit(make_client):
    c = make_client()
    codes = [c.post("/auth/register", json={"email": f"spam{i}@test.local", "alias": "Spam", "password": "una-clave-larga"}).status_code for i in range(6)]
    assert codes == [202] * 5 + [429]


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
    shared = anon.get(f"/shared/{share['token']}").json()
    assert shared["plan"]["plan"]["total_km"] == 1000 and "costs" not in shared["plan"]  # sin costos (F-13)
    assert "messages" not in shared and "members" not in shared
    assert c.get("/trips").json()[0]["total_km"] == 1000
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


def test_logbook_drafts_need_confirmation(make_client, engine):
    stages = [{"to_km": 500, "to_name": "A"}, {"to_km": 1000, "to_name": "B"}]
    c = make_client(
        [call("get_route", {"places": ["Origen", "Destino"]}), call("build_plan", {"start_date": "2026-12-01", "stages": stages}), AIMessage("Listo.")],
        logbook=[
            call("get_trip"),
            AIMessage("", tool_calls=[
                {"name": "draft_observation", "args": {"category": "nafta", "km": 450, "name": "YPF km 450", "estado": "sin_nafta", "stage_index": 0}, "id": "o1"},
                {"name": "draft_tip", "args": {"text": "Cargá en el km 200 aunque te sobre", "km": 200}, "id": "t1"},
                {"name": "draft_fuel_log", "args": {"liters": 14, "km_since_last": 290}, "id": "f1"},
            ]),
            AIMessage("Te dejo los borradores para que los revises."),
            AIMessage("¡Gracias! Guardé lo que confirmaste."),
        ],
    )
    register(c)
    c.post("/me/bikes", json={"model": "Tenere 700", "tank_l": 16, "declared_kml": 22})
    trip = c.post("/trips", json={}).json()
    tid = trip["id"]
    c.post(f"/trips/{tid}/messages", json={"text": "plan"})
    c.post(f"/trips/{tid}/decision", json={"action": "approve"})
    assert c.post(f"/trips/{tid}/logbook/messages", json={"text": "hoy", "stage_index": 0}).status_code == 409  # todavía no arrancó
    c.post(f"/trips/{tid}/start")

    r = c.post(f"/trips/{tid}/logbook/messages", json={"text": "En el km 450 no había nafta, cargué 14 L con 290 km", "stage_index": 0})
    evs = events(r)
    pending = next(__import__("json").loads(d) for e, d in evs if e == "pending_decision")
    assert pending["kind"] == "entries" and [e["tipo"] for e in pending["entries"]] == ["observacion", "tip", "carga_nafta"]
    ids = {e["tipo"]: e["id"] for e in pending["entries"]}

    r = c.post(f"/trips/{tid}/entries/decision", json={"decisions": [
        {"id": ids["observacion"], "action": "confirm"},
        {"id": ids["tip"], "action": "discard"},
        {"id": ids["carga_nafta"], "action": "confirm"},
    ]})
    assert events(r)[-1][0] == "done"
    log = c.get(f"/trips/{tid}/logbook").json()
    assert log["entries"][0]["stage_index"] == 0 and log["pending_decision"] is None
    assert log["messages"][-1]["text"] == "¡Gracias! Guardé lo que confirmaste."
    with engine.connect() as conn:
        q = lambda sql: conn.execute(text(sql), {"t": tid}).scalar()  # noqa: E731
        assert q("select count(*) from place_reports where trip_id=:t and kind='estado' and source='bitacora'") == 1
        assert q("select count(*) from tips where trip_id=:t") == 0  # descartado
        assert q("select count(*) from fuel_logs f join trip_members m on m.user_id=f.user_id where m.trip_id=:t") == 1


def test_captures_sync_is_idempotent_and_partial(make_client):
    import datetime as dt
    import uuid

    c = make_client()
    register(c)
    trip = c.post("/trips", json={}).json()
    now = dt.datetime.now(dt.UTC)
    station = {"id": str(uuid.uuid4()), "captured_at": (now - dt.timedelta(hours=3)).isoformat(), "lat": -49.60123, "lon": -71.44789, "category": "nafta", "name": "YPF prueba"}
    radar_bad = {"id": str(uuid.uuid4()), "captured_at": now.isoformat(), "lat": -49.7, "lon": -71.5, "category": "radar_movil"}  # sin velocidad
    start = {"id": str(uuid.uuid4()), "captured_at": (now - dt.timedelta(hours=2)).isoformat(), "lat": -49.55, "lon": -69.7, "category": "ripio", "segment": "start", "attrs": {"estado": "serrucho"}}
    end = {"id": str(uuid.uuid4()), "captured_at": (now - dt.timedelta(hours=1)).isoformat(), "lat": -49.58, "lon": -70.1, "category": "ripio", "segment": "end", "segment_start_id": start["id"]}
    # el fin llega antes que el inicio en el lote: se ordena por hora de carga
    r = c.post(f"/trips/{trip['id']}/captures", json={"captures": [end, station, radar_bad, start]}).json()["results"]
    status = {x["id"]: x["status"] for x in r}
    assert status[station["id"]] == "creada" and status[radar_bad["id"]] == "rechazada"
    assert status[start["id"]] == "tramo_abierto" and status[end["id"]] == "tramo_cerrado"
    again = c.post(f"/trips/{trip['id']}/captures", json={"captures": [station]}).json()["results"]
    assert again[0]["status"] == "duplicada"

    near = c.get("/community/nearby", params={"lat": -49.6013, "lon": -71.4480, "category": "nafta"}).json()
    assert near[0]["name"] == "YPF prueba" and near[0]["own"] is True and near[0]["distance_m"] < 50
    items = c.get("/community/map", params={"bbox": "-72,-50,-69,-49"}).json()
    kinds = {(i["kind"], i["category"]) for i in items}
    assert ("lugar", "nafta") in kinds and ("tramo", "ripio") in kinds
    assert all("@" not in str(i.get("author")) for i in items)
    assert c.get("/community/map", params={"bbox": "-80,-60,-50,-20"}).status_code == 422  # demasiado grande

    other = TestClient(c.app)
    register(other)
    assert other.post(f"/trips/{trip['id']}/captures", json={"captures": [station]}).status_code == 404


def test_replanning_keeps_done_stages_and_creates_version(make_client):
    stages = [{"to_km": 500, "to_name": "Pueblo A"}, {"to_km": 1000, "to_name": "Destino"}]
    new = [{"to_km": 500, "to_name": "Pueblo C"}, {"to_km": 1000, "to_name": "Destino"}]  # perfil por defecto: 500 km/día
    c = make_client(
        [call("get_route", {"places": ["Origen", "Destino"]}), call("build_plan", {"start_date": "2026-12-01", "stages": stages, "days": 2}), AIMessage("ok")],
        on_trip=[
            call("get_trip_progress"),
            call("get_route", {"places": ["Pueblo A", "Destino"]}),
            call("build_plan", {"start_date": "2026-12-03", "stages": new, "days": 3, "keep_stages": 1}),
            AIMessage("Te reacomodé lo que falta en dos etapas."),
            AIMessage("Listo, plan nuevo aprobado."),
        ],
    )
    register(c)
    c.post("/me/bikes", json={"model": "Tenere 700", "tank_l": 16, "declared_kml": 22})
    tid = c.post("/trips", json={}).json()["id"]
    c.post(f"/trips/{tid}/messages", json={"text": "plan"})
    c.post(f"/trips/{tid}/decision", json={"action": "approve"})
    assert c.post(f"/trips/{tid}/live/messages", json={"text": "x"}).status_code == 409  # sin "Arranco el viaje"
    assert c.post(f"/trips/{tid}/progress", json={"event": "end_stage", "stage_index": 0}).status_code == 409
    c.post(f"/trips/{tid}/start")
    assert c.post(f"/trips/{tid}/progress", json={"event": "end_stage", "stage_index": 0}).status_code == 201

    evs = events(c.post(f"/trips/{tid}/live/messages", json={"text": "Perdí un día por la lluvia"}))
    assert any(e == "pending_decision" for e, _ in evs)
    progress = next(m for m in c.get(f"/trips/{tid}").json()["live"]["messages"] if m["role"] == "tool")
    assert progress["name"] == "get_trip_progress"

    evs = events(c.post(f"/trips/{tid}/decision", json={"action": "approve"}))
    assert evs[-1][0] == "done"
    t = c.get(f"/trips/{tid}").json()
    v = c.get(f"/trips/{tid}/versions").json()
    assert t["status"] == "en_curso" and t["current_plan_version"] == 2 and len(v) == 2
    assert v[1]["reason"] == "replanificación en viaje"
    old, new_plan = v[0]["plan"]["plan"], v[1]["plan"]["plan"]
    assert new_plan["stages"][0] == old["stages"][0]  # la etapa hecha no se toca
    assert [s["to_name"] for s in new_plan["stages"]] == ["Pueblo A", "Pueblo C", "Destino"]
    assert new_plan["stages"][1]["from_km"] == old["stages"][0]["to_km"] and new_plan["total_km"] == 1500
    assert new_plan["stages"][1]["date"] == "2026-12-03"


def test_group_invites_permissions_and_constraints(make_client, engine, monkeypatch):
    from app import email

    sent = []
    monkeypatch.setattr(email, "send", lambda to, subject, body: "te invitó" in subject and sent.append((to, body)))
    owner = make_client([call("get_rider_profile", id="gp"), AIMessage("ok")])
    register(owner)
    owner.post("/me/bikes", json={"model": "GS 20L", "tank_l": 20, "declared_kml": 18})
    tid = owner.post("/trips", json={"title": "Grupo al sur"}).json()["id"]

    ana = TestClient(owner.app)
    ana_email = register(ana)
    ana.put("/me/profile", json={"max_km_day": 400, "max_hours_day": 7, "gravel_tolerance": "tramos_cortos", "night_riding": False, "lodging_pref": "camping"})
    ana_bike = ana.post("/me/bikes", json={"model": "XR 12L", "tank_l": 12, "declared_kml": 25}).json()["id"]

    r1 = owner.post(f"/trips/{tid}/invites", json={"email": ana_email})
    r2 = owner.post(f"/trips/{tid}/invites", json={"email": "nadie@nuevo.local"})
    assert r1.status_code == r2.status_code == 202 and r1.json() == r2.json()  # no revela si el email existe
    assert [to for to, _ in sent] == [ana_email, "nadie@nuevo.local"]
    assert "/unirse/" not in sent[0][1] and "/unirse/" in sent[1][1]
    token = sent[1][1].split("/unirse/")[1].split()[0]

    # Ana: invitación pendiente hasta que acepta
    assert ana.get(f"/trips/{tid}").status_code == 404
    inv = ana.get("/me/invites").json()[0]
    assert ana.post(f"/invites/{inv['id']}/accept", json={"bike_id": ana_bike}).json() == {"trip_id": tid}
    t = ana.get(f"/trips/{tid}").json()
    assert {m["alias"] for m in t["members"]} >= {"Moto"}
    assert ana.post(f"/trips/{tid}/messages", json={"text": "hola"}).status_code == 403  # solo el organizador habla con el agente
    assert ana.post(f"/trips/{tid}/captures", json={"captures": []}).status_code == 200  # pero carga sus puntos

    # link para no usuarios: un solo uso
    nuevo = TestClient(owner.app)
    register(nuevo, "nadie@nuevo.local")
    assert nuevo.post(f"/join/{token}").json() == {"trip_id": tid}
    assert TestClient(owner.app).post(f"/join/{token}").status_code in (401, 404)
    otro = TestClient(owner.app)
    register(otro)
    assert otro.post(f"/join/{token}").status_code == 404  # ya usado
    assert otro.get(f"/trips/{tid}").status_code == 404

    # link vencido no suma a nadie
    owner.post(f"/trips/{tid}/invites", json={"email": "tarde@nuevo.local"})
    late = sent[-1][1].split("/unirse/")[1].split()[0]
    with engine.begin() as conn:
        conn.execute(text("update trip_invites set expires_at = now() - interval '1 day' where token = :t"), {"t": late})
    assert otro.post(f"/join/{late}").status_code == 404
    assert "expired" in {i["status"] for i in owner.get(f"/trips/{tid}/invites").json()}

    # envío fallido → se puede reenviar
    def boom(*a):
        raise OSError("smtp caído")

    monkeypatch.setattr(email, "send", boom)
    owner.post(f"/trips/{tid}/invites", json={"email": "falla@nuevo.local"})
    failed = next(i for i in owner.get(f"/trips/{tid}/invites").json() if i["email"] == "falla@nuevo.local")
    assert failed["email_status"] == "failed"
    monkeypatch.setattr(email, "send", lambda to, subject, body: "te invitó" in subject and sent.append((to, body)))
    assert owner.post(f"/trips/{tid}/invites/{failed['id']}/resend").status_code == 202
    assert next(i for i in owner.get(f"/trips/{tid}/invites").json() if i["id"] == failed["id"])["email_status"] == "sent"

    # el agente recibe la restricción más estricta y quién la define
    events(owner.post(f"/trips/{tid}/messages", json={"text": "planifiquemos"}))
    st = owner.app.state.graphs["planning"].get_state({"configurable": {"thread_id": f"{tid}:planning"}}).values
    profile_msg = next(m.content for m in st["messages"] if getattr(m, "tool_call_id", None) == "gp")
    assert '"max_km_day": 400' in profile_msg and "XR 12L" in profile_msg and "que_restriccion_manda" in profile_msg

    # cambiar de moto con plan aprobado → a revisar (sin plan todavía: no)
    assert ana.put(f"/trips/{tid}/me/bike", json={"bike_id": None}).json() == {"bike_id": None}
    assert owner.get(f"/trips/{tid}").json()["plan_to_review"] is False


def test_agent_completes_rider_data_from_chat(make_client):
    c = make_client([
        AIMessage("¿Qué moto usás?"),
        call("save_rider_data", {"bike_model": "Yamaha Tenere 700", "tank_l": 16, "declared_kml": 22, "lodging_pref": "camping"}),
        AIMessage("Listo, guardé tu moto."),
        call("save_rider_data", {"bike_model": "tenere 700", "tank_l": 18}, id="b"),  # corrige la que ya tiene
        AIMessage("Corregido."),
        call("save_rider_data", {"bike_model": "Honda XR 150"}, id="c"),  # nueva e incompleta
        AIMessage("¿Cuántos litros y qué consumo?"),
        call("save_rider_data", {"bike_model": "Honda XR 150", "tank_l": 500, "declared_kml": 30}, id="d"),  # fuera de rango
        AIMessage("Ese tanque no puede ser."),
        call("save_rider_data", {"bike_model": "Honda XR 150", "tank_l": 12, "km_per_tank": 360}, id="e"),
        AIMessage("Guardada."),
    ])
    register(c)
    other = TestClient(c.app)
    register(other)
    tid = c.post("/trips", json={}).json()["id"]
    say = lambda t: events(c.post(f"/trips/{tid}/messages", json={"text": t}))  # noqa: E731
    say("Quiero ir a Bariloche")
    assert any(e == "tool_result" and '"ok": true' in d for e, d in say("Una Tenere 700, 16 litros, 22 km/L, duermo en camping"))
    me = c.get("/me").json()
    assert [(b["model"], b["tank_l"], b["is_primary"]) for b in me["bikes"]] == [("Yamaha Tenere 700", 16, True)]
    assert me["profile"]["lodging_pref"] == "camping" and me["profile"]["max_km_day"] == 500  # el resto no cambia
    say("Perdón, el tanque es de 18")
    for text_ in ("Voy con la XR 150", "500 litros y 30 km/L"):
        assert any(e == "tool_result" and '"ok": false' in d for e, d in say(text_))
    assert [(b["model"], b["tank_l"], b["declared_kml"]) for b in c.get("/me").json()["bikes"]] == [("Yamaha Tenere 700", 18, 22)]
    say("12 litros y hago 360 km por tanque")
    xr = c.get("/me").json()["bikes"][1]
    assert (xr["model"], xr["tank_l"], xr["declared_kml"], xr["is_primary"]) == ("Honda XR 150", 12, 30, False)
    assert c.get(f"/trips/{tid}").json()["members"][0]["bike_id"] == xr["id"]  # el viaje va con la que nombró
    assert other.get("/me").json()["bikes"] == []  # solo la cuenta del dueño del viaje
