import pytest
from langchain_core.messages import AIMessage, HumanMessage
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command

from app.agent import graph as graph_mod
from app.agent import tools
from tests.fakes import ScriptedModel, call, fake_route, fake_station

PROFILE = {"max_km_day": 550, "max_hours_day": 8, "night_riding": False}
TENERE = {"model": "Tenere 700", "tank_l": 16, "declared_kml": 22}  # útil 281.6 km


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    monkeypatch.setattr(tools.routing, "geocode", lambda q: {"name": q, "lat": 0, "lon": 0})
    monkeypatch.setattr(tools.routing, "route", lambda pts: fake_route(1000, 12))
    monkeypatch.setattr(tools.overpass, "along_route", lambda r, kind, radius: [fake_station(k) for k in (200, 450, 800)] if kind == "nafta" else [])
    monkeypatch.setattr(tools.openmeteo, "forecast", lambda lat, lon, day: None)
    monkeypatch.setattr(tools.energia, "along_route", lambda r, radius: [])


def run(responses):
    model = ScriptedModel(responses=responses)
    g = graph_mod.build_graph(model=model, checkpointer=InMemorySaver())
    cfg = {"configurable": {"thread_id": "t1"}}
    return g, cfg


def test_plan_detects_fuel_gap_then_hitl_approval():
    stages = [
        {"to_km": 500, "to_name": "Pueblo A", "departure": "08:00", "fuel_stops_km": [200, 450]},
        {"to_km": 1000, "to_name": "Destino", "departure": "08:00", "fuel_stops_km": [800]},
    ]
    g, cfg = run([
        call("get_route", {"places": ["Origen", "Destino"]}),
        call("check_fuel_gaps"),
        call("build_plan", {"start_date": "2026-12-01", "stages": stages}, id="b0"),
        call("build_plan", {"start_date": "2026-12-01", "stages": stages, "jerrycan_l": 4}, id="b1"),
        call("propose_plan"),
        AIMessage("¡Listo, plan aprobado!"),
    ])
    out = g.invoke({"messages": [HumanMessage("Origen a Destino en 2 días")], "profile": PROFILE, "bike": TENERE}, cfg)

    gaps_msg = next(m for m in out["messages"] if getattr(m, "name", None) == "check_fuel_gaps")
    assert '"from_km": 450' in gaps_msg.content
    assert out["draft"]["violations"] == [] and out["draft"]["attempt"] == 2
    assert out["__interrupt__"][0].value["kind"] == "plan"

    out = g.invoke(Command(resume={"action": "approve"}), cfg)
    assert out["approved_plan"]["plan"]["total_km"] == 1000
    assert out["messages"][-1].content == "¡Listo, plan aprobado!"


def test_invalid_plan_cannot_be_proposed():
    stages = [{"to_km": 1000, "to_name": "Destino", "fuel_stops_km": []}]  # 1000 km en un día, sin cargas
    g, cfg = run([
        call("get_route", {"places": ["Origen", "Destino"]}),
        call("build_plan", {"start_date": "2026-12-01", "stages": stages}),
        call("propose_plan"),
        AIMessage("No puedo proponer ese plan."),
    ])
    out = g.invoke({"messages": [HumanMessage("todo en un día")], "profile": PROFILE, "bike": TENERE}, cfg)
    rules = {v["rule"] for v in out["draft"]["violations"]}
    assert {"km_dia", "horas"} <= rules  # la autonomía la cierra el bidón automático
    assert "plan_invalido" in out["messages"][-2].content
    assert "__interrupt__" not in out


def test_tool_budget_stops_the_loop(monkeypatch):
    monkeypatch.setattr(graph_mod.config, "MAX_TOOL_CALLS", 2)
    g, cfg = run([call("get_route", {"places": ["A", "B"]}, id="1"), call("get_route", {"places": ["A", "B"]}, id="2"), AIMessage("Me quedé sin pasos.")])
    out = g.invoke({"messages": [HumanMessage("x")], "profile": PROFILE, "bike": TENERE}, cfg)
    assert out["messages"][-1].content == "Me quedé sin pasos."


def test_fuel_sources_merge_and_degrade(monkeypatch):
    from app.clients.cache import ExternalAPIError
    from tests.fakes import fake_route

    official = [{**fake_station(450.2), "osm_id": "energia/1", "source": "energia", "price_super": 1700},
                {**fake_station(800), "osm_id": "energia/2", "source": "energia", "price_super": 1900}]
    monkeypatch.setattr(tools.energia, "along_route", lambda r, radius: official)
    state = {"route": fake_route(1000, 12)}
    merged, cache = tools._pois(state, "nafta", 3)
    # 450 (osm) y 450.2 (energía) son la misma; queda la oficial
    assert [(p["km"], p["source"]) for p in merged] == [(200, "osm"), (450.2, "energia"), (800, "energia")]
    assert tools.energia.median_super_price(merged) == 1800

    def down(*a):
        raise ExternalAPIError("504")

    monkeypatch.setattr(tools.overpass, "along_route", down)
    merged, cache = tools._pois(state, "nafta", 3)
    assert len(merged) == 2 and tools._missing_note(cache, "nafta", 3)["aviso"].startswith("fuentes sin respuesta: osm")


def test_gravel_needs_alert_and_is_accepted_on_approval(monkeypatch):
    monkeypatch.setattr(tools.routing, "route", lambda pts: fake_route(1000, 12, gravel=[(600, 680)]))
    stages = [{"to_km": 500, "to_name": "A"}, {"to_km": 1000, "to_name": "B"}]
    alert = {"type": "ripio", "severity": "warning", "stage_index": 1, "explanation": "80 km de ripio", "evidence": "get_route", "options": ["aceptar", "ruta por asfalto"]}
    g, cfg = run([
        call("get_route", {"places": ["A", "B"]}),
        call("build_plan", {"start_date": "2026-12-01", "stages": stages, "jerrycan_l": 4}, id="b1"),
        call("propose_plan", id="p1"),
        call("build_plan", {"start_date": "2026-12-01", "stages": stages, "jerrycan_l": 4, "alerts": [alert]}, id="b2"),
        call("propose_plan", id="p2"),
        AIMessage("ok"),
    ])
    profile = {**PROFILE, "gravel_tolerance": "ninguna"}
    out = g.invoke({"messages": [HumanMessage("x")], "profile": profile, "bike": TENERE}, cfg)
    refused = next(m for m in out["messages"] if getattr(m, "tool_call_id", None) == "p1")
    assert "plan_invalido" in refused.content and "ripio" in refused.content
    assert out["draft"]["plan"]["stages"][0]["fuel_stops_km"]  # cargas automáticas
    assert out["__interrupt__"]

    out = g.invoke(Command(resume={"action": "approve"}), cfg)
    assert out["approved_plan"]["plan"]["alerts"][0]["accepted"] is True
    assert out["approved_plan"]["violations"] == []


def test_valid_plan_goes_to_approval_even_if_llm_forgets_propose():
    stages = [{"to_km": 500, "to_name": "A"}, {"to_km": 1000, "to_name": "B"}]
    g, cfg = run([
        call("get_route", {"places": ["A", "B"]}),
        call("build_plan", {"start_date": "2026-12-01", "stages": stages}),
        AIMessage("¿Querés que te lo proponga?"),  # el LLM no llama a propose_plan
        AIMessage("Dale, acorto la etapa 1."),  # respuesta al pedido de cambios
    ])
    out = g.invoke({"messages": [HumanMessage("x")], "profile": PROFILE, "bike": TENERE}, cfg)
    assert out["__interrupt__"][0].value["draft"]["plan"]["jerrycan_l"] == 4  # bidón automático: hueco 450→800
    out = g.invoke(Command(resume={"action": "edit", "comment": "etapa 1 más corta"}), cfg)
    assert "etapa 1 más corta" in out["messages"][-2].content and out["messages"][-1].content == "Dale, acorto la etapa 1."
    assert "__interrupt__" not in out  # el mismo borrador no se vuelve a proponer


def test_turno_cortado_no_rompe_el_historial():
    # checkpoint con un get_route sin ToolMessage (turno cortado) y un mensaje nuevo del usuario después
    class Spy(ScriptedModel):
        seen: list = []
        def _generate(self, messages, stop=None, run_manager=None, **kw):
            self.seen.append(messages)
            return super()._generate(messages, stop, run_manager, **kw)

    model = Spy(responses=[AIMessage("Sigo con la ruta.")])
    g = graph_mod.build_graph(model=model, checkpointer=InMemorySaver())
    cfg = {"configurable": {"thread_id": "t"}}
    g.update_state(cfg, {"messages": [HumanMessage("Mendoza a Bariloche"), call("get_route", {"places": []}, id="c1")]}, as_node="agent")
    g.invoke({"messages": [HumanMessage("hola")]}, cfg)
    sent = model.seen[0]
    i = next(i for i, m in enumerate(sent) if getattr(m, "tool_calls", None))
    assert sent[i + 1].type == "tool" and sent[i + 1].tool_call_id == "c1"


def test_parallel_tool_calls_merge_pois():
    from langchain_core.messages import AIMessage as AI

    both = AI("", tool_calls=[
        {"name": "check_fuel_gaps", "args": {}, "id": "c1"},
        {"name": "find_along_route", "args": {"kind": "alojamiento"}, "id": "c2"},
    ])
    g, cfg = run([call("get_route", {"places": ["A", "B"]}), both, AIMessage("ok")])
    out = g.invoke({"messages": [HumanMessage("x")], "profile": PROFILE, "bike": TENERE}, cfg)
    assert {"nafta:3", "alojamiento:3"} <= set(out["pois"])
