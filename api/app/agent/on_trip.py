"""Modo en viaje (F-11): replanificar lo que falta a partir de dónde está el motero."""

import datetime as dt

from langchain_core.tools import tool
from langgraph.types import Command

from app import config
from app.agent.logbook import get_trip
from app.agent.tools import PLANNING_TOOLS, CallId, State, ToolError, _reply, safe
from app.geo import cumulative_km, near_route
from app.tools import calc


@tool
@safe
def get_trip_progress(state: State, call_id: CallId) -> Command:
    """En qué etapa está el motero según su indicación, su ubicación y la fecha, y si se contradicen.
    Si hay contradicción, preguntale en vez de asumir."""
    t = state.get("trip") or {}
    if not t.get("plan"):
        raise ToolError("sin_plan_vigente", "el viaje no tiene plan aprobado")
    plan = t["plan"]
    stages = plan["plan"]["stages"]
    position_km = None
    if t.get("position") and plan.get("geometry"):
        coords = [(lon, lat) for lat, lon in plan["geometry"]]
        hits = near_route(coords, cumulative_km(coords, plan["plan"]["total_km"]), [(t["position"]["lon"], t["position"]["lat"])], 50)
        position_km = hits[0][1] if hits else None
    today = dt.date.fromisoformat(t["today"]) if t.get("today") else config.today()
    p = calc.trip_progress(stages, t.get("progress") or [], position_km, today)
    if t.get("position") and position_km is None:
        p["aviso"] = "la ubicación está a más de 50 km de la ruta planificada"
    if position_km is not None:
        p["posicion_km"] = round(position_km)
    return _reply(call_id, p)


ON_TRIP_TOOLS = [*PLANNING_TOOLS, get_trip, get_trip_progress]
