"""Tools del modo bitácora (F-06): el agente pregunta, propone observaciones/tips/cargas de
nafta y el motero confirma, corrige o descarta cada una (HITL) antes de guardarlas."""

import datetime as dt
import json
import uuid
from typing import Literal

from langchain_core.tools import tool
from langgraph.types import Command, interrupt

from app import community
from app.agent.tools import CallId, State, ToolError, _reply, _route, get_community_knowledge, safe, search_tips
from app.db import FuelLog, SessionLocal, Tip, Trip, User
from app.geo import point_at_km


def _trip(state) -> dict:
    if not state.get("trip"):
        raise ToolError("sin_viaje", "no hay viaje cargado")
    return state["trip"]


def _add(state, call_id, entry: dict) -> Command:
    entry = {"id": uuid.uuid4().hex[:8], **entry}
    return _reply(call_id, {"borrador": entry, "nota": "se guarda solo si el motero lo confirma"}, entries=[entry])


@tool
@safe
def get_trip(state: State, call_id: CallId) -> Command:
    """Plan vigente del viaje (etapas con fechas, cargas y pernocte) y lo que el motero cargó en viaje."""
    t = _trip(state)
    plan = t["plan"]["plan"]
    return _reply(call_id, {
        "estado": t["status"],
        "etapas": [{"indice": s["index"], "fecha": s["date"], "desde": s["from_name"], "hasta": s["to_name"],
                    "desde_km": s["from_km"], "hasta_km": s["to_km"],
                    "cargas": [{"km": k, "donde": n} for k, n in zip(s["fuel_stops_km"], s.get("fuel_stop_names") or [None] * len(s["fuel_stops_km"]))]}
                   for s in plan["stages"]],
        "cargas_en_viaje": t.get("captures", []),
        "etapa_de_esta_entrada": t.get("stage_index"),
    })


Category = Literal[
    "nafta", "hotel", "camping", "parada_motera", "comida", "gomeria", "turistico", "radar_fijo", "lomo",
    "bache", "radar_movil", "control", "peligro",
]


@tool
@safe
def draft_observation(category: Category, km: float, state: State, call_id: CallId, name: str | None = None,
                      estado: Literal["sin_nafta", "solo_super", "sin_super", "solo_diesel", "cerrado", "cerrado_noche", "abierto"] | None = None,
                      max_speed: int | None = None, place_id: int | None = None, stage_index: int | None = None) -> Command:
    """Propone UN hecho del relato como dato estructurado (sin guardar). `km` es la posición sobre la
    ruta del plan: sacala de get_trip (cargas con su pueblo) o de get_community_knowledge, nunca la estimes.
    `place_id` si confirma o actualiza un lugar existente de la comunidad. Estados: sin_nafta, solo_super,
    sin_super (hay nafta pero no súper), solo_diesel, cerrado, cerrado_noche, abierto."""
    r = _route(state)
    if not 0 <= km <= r["total_km"] + 1:
        raise ToolError("km_fuera_de_ruta", f"km tiene que estar entre 0 y {round(r['total_km'])}")
    if category in community.NEEDS_SPEED and not max_speed:
        raise ToolError("falta_velocidad", "un radar necesita la velocidad máxima: preguntásela al motero")
    lon, lat = point_at_km(r["coords"], r["cum_km"], km)
    return _add(state, call_id, {"tipo": "observacion", "category": category, "km": km, "lat": lat, "lon": lon, "name": name,
                                 "estado": estado, "max_speed": max_speed, "place_id": place_id, "stage_index": stage_index})


@tool
@safe
def draft_tip(text: str, state: State, call_id: CallId, km: float | None = None, stage_index: int | None = None) -> Command:
    """Propone un consejo útil para otros moteros (sin guardar). Solo consejos, no opiniones sin contenido."""
    r = _route(state)
    lon, lat = point_at_km(r["coords"], r["cum_km"], km) if km is not None else (None, None)
    return _add(state, call_id, {"tipo": "tip", "text": text[:1000], "km": km, "lat": lat, "lon": lon, "stage_index": stage_index})


@tool
@safe
def draft_fuel_log(liters: float, km_since_last: float, state: State, call_id: CallId) -> Command:
    """Propone una carga de nafta privada (litros y km desde la carga anterior) para calcular el consumo real."""
    if not (0 < liters < 60 and 0 < km_since_last < 1500):
        raise ToolError("carga_invalida", "litros o km fuera de rango")
    return _add(state, call_id, {"tipo": "carga_nafta", "liters": liters, "km_since_last": km_since_last,
                                 "kml": round(km_since_last / liters, 1)})


def ask_entries(state) -> tuple[str, dict]:
    """Interrupt con los borradores; guarda los confirmados. Devuelve (texto para el agente, updates)."""
    entries = state.get("entries") or []
    resume = interrupt({"kind": "entries", "entries": entries})
    decisions = {d["id"]: d for d in resume.get("decisions", [])}
    saved, discarded = [], 0
    t = state["trip"]
    with SessionLocal() as db:
        user, trip = db.get(User, t["user_id"]), db.get(Trip, t["id"])
        for e in entries:
            d = decisions.get(e["id"], {"action": "discard"})
            if d["action"] == "discard":
                discarded += 1
                continue
            e = {**e, **(d.get("data") or {})} if d["action"] == "edit" else e
            saved.append(_persist(db, user, trip, e))
        db.commit()
    text = f"Guardados {len(saved)}, descartados {discarded}: {json.dumps(saved, ensure_ascii=False)}"
    return text, {"entries": None}


def _persist(db, user: User, trip: Trip, e: dict) -> dict:
    if e["tipo"] == "carga_nafta":
        member = next(m for m in trip.members if m.user_id == user.id)
        bike_id = member.bike_id or next((b.id for b in user.bikes if b.is_primary), None)
        if not bike_id:
            return {"tipo": "carga_nafta", "status": "sin_moto"}
        db.add(FuelLog(user_id=user.id, bike_id=bike_id, liters=e["liters"], km_since_last=e["km_since_last"]))
        return {"tipo": "carga_nafta", "status": "guardada"}
    when = dt.datetime.now(dt.UTC)
    if e["tipo"] == "tip" and e["lat"] is None:  # tip sin ubicación
        tip = Tip(author_id=user.id, trip_id=trip.id, text=e["text"])
        db.add(tip)
        db.flush()
        community._embed_later(tip)
        return {"tipo": "tip", "status": "guardado", "tip_id": tip.id}
    if e["tipo"] == "tip":
        c = community.CaptureIn(id=uuid.uuid4(), captured_at=when, lat=e["lat"], lon=e["lon"], category="nota", note=e["text"])
    else:
        c = community.CaptureIn(id=uuid.uuid4(), captured_at=when, lat=e["lat"], lon=e["lon"], category=e["category"],
                                name=e.get("name"), state=e.get("estado"), place_id=e.get("place_id"),
                                attrs={"max_speed": e["max_speed"]} if e.get("max_speed") else None)
    try:
        return {"tipo": e["tipo"], **community.process_capture(db, user, trip, c, source="bitacora")}
    except community.CaptureError as err:
        return {"tipo": e["tipo"], "status": "invalida", "error": str(err)}


@tool
@safe
def propose_entries(state: State, call_id: CallId) -> Command:
    """Muestra los borradores al motero para que confirme, corrija o descarte cada uno (HITL)."""
    if not state.get("entries"):
        raise ToolError("sin_borradores", "no hay observaciones ni tips para proponer")
    text, updates = ask_entries(state)
    return _reply(call_id, text, **updates)


LOGBOOK_TOOLS = [get_trip, get_community_knowledge, search_tips, draft_observation, draft_tip, draft_fuel_log, propose_entries]
