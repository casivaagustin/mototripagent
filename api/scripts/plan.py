"""Planificar desde la terminal, sin web ni DB (hito de la semana 1).

    uv run python -m scripts.plan "Quiero ir de Córdoba a El Chaltén, salgo el 5/12, 6 días"

Usa el perfil y la moto del usuario demo. Necesita OPENROUTER_API_KEY (el ruteo usa Valhalla y Nominatim, sin key).
"""

import json
import sys
import uuid

from langchain_core.messages import AIMessage, HumanMessage
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command

from app.agent.graph import build_graph

PROFILE = {"max_km_day": 550, "max_hours_day": 8, "gravel_tolerance": "tramos_cortos", "night_riding": False, "lodging_pref": "hostel"}
BIKE = {"model": "Yamaha Tenere 700", "tank_l": 16, "declared_kml": 22, "gravel_ok": True}


def run(graph, payload, cfg):
    for upd in graph.stream(payload, cfg, stream_mode="updates"):
        for node, data in upd.items():
            if node == "__interrupt__":
                continue
            for m in (data or {}).get("messages", []) if isinstance(data, dict) else []:
                if isinstance(m, AIMessage):
                    for tc in m.tool_calls:
                        print(f"  🔧 {tc['name']}({json.dumps(tc['args'], ensure_ascii=False)[:150]})")
                    if m.content:
                        print(f"\n🤖 {m.content}\n")
    state = graph.get_state(cfg)
    return next((i.value for t in state.tasks for i in t.interrupts), None)


def main():
    graph = build_graph(checkpointer=InMemorySaver())
    cfg = {"configurable": {"thread_id": str(uuid.uuid4())}}
    text = " ".join(sys.argv[1:]) or input("🏍️  ¿Qué viaje querés hacer? ")
    pending = run(graph, {"messages": [HumanMessage(text)], "profile": PROFILE, "bike": BIKE}, cfg)
    while True:
        if pending:
            d = pending["draft"]
            print(json.dumps({"etapas": [(s["to_name"], s["km"], s["hours"]) for s in d["plan"]["stages"]],
                              "alertas": d["plan"]["alerts"], "violaciones": d["violations"], "total_ars": d["costs"]["total"]},
                             ensure_ascii=False, indent=1))
            ans = input("[a]probar / [e]ditar / [r]echazar: ").strip().lower()[:1]
            decision = {"action": {"a": "approve", "r": "reject"}.get(ans, "edit")}
            if decision["action"] != "approve":
                decision["comment"] = input("Comentario: ")
            pending = run(graph, Command(resume=decision), cfg)
            if decision["action"] == "approve":
                return
        else:
            text = input("vos> ").strip()
            if not text:
                return
            pending = run(graph, {"messages": [HumanMessage(text)]}, cfg)


if __name__ == "__main__":
    main()
