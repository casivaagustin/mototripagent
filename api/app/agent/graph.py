"""Grafo del agente (ADR-0014): LLM ⇄ tools hasta responder o pausar en un interrupt (HITL)."""

import datetime as dt
import json
from pathlib import Path
from typing import Annotated

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage
from langgraph.graph import END, START, MessagesState, StateGraph
from langgraph.prebuilt import ToolNode

from app import config
from app.agent.tools import PLANNING_TOOLS, ask_approval, can_propose

SKILLS = Path(__file__).resolve().parents[1] / "skills"


def merge_pois(old: dict | None, new: dict | None) -> dict:
    """Varias tools en paralelo pueden sumar POIs en el mismo paso; None = ruta nueva, se vacía."""
    return {} if new is None else {**(old or {}), **new}


def add_entries(old: list | None, new: list | None) -> list:
    """Borradores de la bitácora: varias tools en paralelo suman; None = ya se decidieron, se vacía."""
    return [] if new is None else [*(old or []), *new]


class AgentState(MessagesState):
    profile: dict | None
    bike: dict | None
    route: dict | None
    pois: Annotated[dict, merge_pois]
    draft: dict | None
    approved_plan: dict | None
    trip: dict | None  # contexto del viaje que inyecta el backend (bitácora, en viaje)
    entries: Annotated[list, add_entries]  # borradores de la bitácora pendientes de confirmar


def make_model():
    from langchain_openai import ChatOpenAI

    return ChatOpenAI(
        model=config.LLM_MODEL,
        base_url="https://openrouter.ai/api/v1",
        api_key=config.OPENROUTER_API_KEY or "falta-OPENROUTER_API_KEY",  # arranca igual; el turno falla con 401
        temperature=0,
    )


def _tool_calls_this_turn(messages) -> int:
    n = 0
    for m in reversed(messages):
        if isinstance(m, HumanMessage):
            break
        n += len(getattr(m, "tool_calls", None) or [])
    return n


def _close_orphan_tool_calls(messages) -> list:
    """Un turno cortado a mitad de una tool (reinicio, desconexión) deja en el checkpoint un tool_call sin
    ToolMessage, y el proveedor rechaza ese historial con 400 en todos los turnos siguientes. Lo cerramos
    con un error para que el LLM pueda volver a llamar la herramienta."""
    answered = {m.tool_call_id for m in messages if isinstance(m, ToolMessage)}
    out = []
    for m in messages:
        out.append(m)
        for tc in getattr(m, "tool_calls", None) or []:
            if tc["id"] not in answered:
                out.append(ToolMessage('{"error": "la herramienta se interrumpió; volvé a llamarla si hace falta"}',
                                       tool_call_id=tc["id"], name=tc["name"]))
    return out


def _system(state, skill: str | list[str]) -> SystemMessage:
    ctx = {"hoy": dt.date.today().isoformat(), "perfil": state.get("profile"), "moto": state.get("bike")}
    if state.get("trip"):
        ctx["viaje"] = {k: v for k, v in state["trip"].items() if k in ("id", "status", "stage_index", "position")}
    text = "\n\n".join((SKILLS / f"{s}.md").read_text() for s in ([skill] if isinstance(skill, str) else skill))
    return SystemMessage(f"{text}\n\n## Contexto\n```json\n{json.dumps(ctx, ensure_ascii=False)}\n```")


def build_graph(model=None, checkpointer=None, tools=PLANNING_TOOLS, skill="planificacion_moto"):
    model = model or make_model()
    with_tools = model.bind_tools(tools)

    def agent(state: AgentState):
        msgs = [_system(state, skill), *_close_orphan_tool_calls(state["messages"])]
        if _tool_calls_this_turn(state["messages"]) >= config.MAX_TOOL_CALLS:
            note = SystemMessage("Se agotó el presupuesto de pasos de este turno. Presentá lo que tenés y avisá qué quedó sin verificar.")
            return {"messages": [model.invoke([*msgs, note])]}
        return {"messages": [with_tools.invoke(msgs)]}

    def route(state: AgentState):
        if state["messages"][-1].tool_calls:
            return "tools"
        # HITL garantizado: un plan válido sin proponer va a aprobación aunque el LLM no llame a propose_plan;
        # los borradores de la bitácora también, salvo que el agente esté preguntando algo
        if can_propose(state.get("draft")):
            return "propose"
        if state.get("entries") and not str(state["messages"][-1].content).rstrip().endswith("?"):
            return "propose"
        return END

    def propose(state: AgentState):
        if can_propose(state.get("draft")):
            action, text, updates = ask_approval(state["draft"])
            if action == "approve":
                return {**updates, "messages": [AIMessage("¡Plan aprobado! Ya quedó como plan vigente del viaje.")]}
            return {**updates, "messages": [HumanMessage(f"[decisión sobre el plan] {text}")]}
        from app.agent.logbook import ask_entries

        text, updates = ask_entries(state)
        return {**updates, "messages": [HumanMessage(f"[decisión sobre los borradores] {text}")]}

    g = StateGraph(AgentState)
    g.add_node("agent", agent)
    g.add_node("tools", ToolNode(tools))
    g.add_node("propose", propose)
    g.add_edge(START, "agent")
    g.add_conditional_edges("agent", route, ["tools", "propose", END])
    g.add_edge("tools", "agent")
    # aprobado → fin; cambios o rechazo → el agente responde
    g.add_conditional_edges("propose", lambda s: END if s["messages"][-1].type == "ai" else "agent", ["agent", END])
    return g.compile(checkpointer=checkpointer)
