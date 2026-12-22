"""Viajes, chat con el agente (SSE), HITL, versiones del plan y links compartidos."""

import datetime as dt
import json
import logging
import secrets
import time
import uuid
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import StreamingResponse
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langgraph.types import Command
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import auth, config
from app.agent.graph import _contains_code
from app.db import Bike, LogbookEntry, PlanVersion, SessionLocal, Trace, Trip, TripEvent, TripMember, TripShare, User, get_db

log = logging.getLogger(__name__)
router = APIRouter()


class TripIn(BaseModel):
    title: str = Field("Viaje nuevo", max_length=200)
    origin: str | None = Field(None, max_length=200)
    destination: str | None = Field(None, max_length=200)
    start_date: dt.date | None = None
    days: int | None = Field(None, ge=1, le=60)
    bike_id: int | None = None


class MessageIn(BaseModel):
    text: str = Field(min_length=1, max_length=4000)


class DecisionIn(BaseModel):
    action: Literal["approve", "edit", "reject"]
    comment: str | None = Field(None, max_length=2000)
    option_id: str | None = Field(None, max_length=200)


# ------------------------------------------------------------ helpers


def load_trip(db: Session, user: User, trip_id: int, owner_only=False) -> Trip:
    """404 tanto si no existe como si no es miembro: no revela viajes ajenos.
    `owner_only`: los miembros ven, pero solo el organizador decide (F-12) → 403."""
    trip = db.get(Trip, trip_id)
    member = trip and next((m for m in trip.members if m.user_id == user.id), None)
    if not member:
        raise HTTPException(404, "viaje no encontrado")
    if owner_only and member.role != "owner":
        raise HTTPException(403, "solo el organizador puede hacer esto")
    return trip


def current_plan(db: Session, trip: Trip) -> dict | None:
    if trip.current_plan_version is None:
        return None
    pv = db.scalar(select(PlanVersion).where(PlanVersion.trip_id == trip.id, PlanVersion.version == trip.current_plan_version))
    return pv.plan if pv else None


def plan_to_review(db: Session, trip: Trip) -> bool:
    """Un miembro cambió de moto después de la última aprobación (F-12)."""
    pv = trip.current_plan_version and db.scalar(select(PlanVersion).where(PlanVersion.trip_id == trip.id, PlanVersion.version == trip.current_plan_version))
    if not pv or not pv.approved_at:
        return False
    return bool(db.scalar(select(func.count()).select_from(TripEvent).where(
        TripEvent.trip_id == trip.id, TripEvent.type == "bike_change", TripEvent.created_at > pv.approved_at)))


def trip_out(db: Session, trip: Trip) -> dict:
    return {
        "id": trip.id, "title": trip.title, "status": trip.status, "origin": trip.origin,
        "destination": trip.destination, "start_date": trip.start_date, "days": trip.days,
        "current_plan_version": trip.current_plan_version, "plan": current_plan(db, trip),
        "members": [{"user_id": m.user_id, "alias": db.get(User, m.user_id).alias, "role": m.role, "bike_id": m.bike_id} for m in trip.members],
        "plan_to_review": plan_to_review(db, trip),
    }


def _member_data(db: Session, m: TripMember) -> dict:
    from app.main import bike_out

    u = db.get(User, m.user_id)
    bike = db.get(Bike, m.bike_id) if m.bike_id else next((b for b in u.bikes if b.is_primary), None)
    p = u.profile
    profile = None if not p else {
        "max_km_day": p.max_km_day, "max_hours_day": p.max_hours_day, "gravel_tolerance": p.gravel_tolerance,
        "night_riding": p.night_riding, "lodging_pref": p.lodging_pref, "daily_budget": p.daily_budget,
    }
    return {"alias": u.alias, "owner": m.role == "owner", "profile": profile, "bike": bike_out(bike, db) if bike else None}


def agent_context(db: Session, trip: Trip, user: User) -> dict:
    """Perfil y moto que el backend inyecta al agente (el LLM nunca elige user_id).
    En grupo (F-12): la restricción más estricta de todos los miembros y quién la define."""
    from app.tools.calc import group_constraints

    me = next(m for m in trip.members if m.user_id == user.id)
    if len(trip.members) == 1:
        d = _member_data(db, me)
        return {"profile": d["profile"], "bike": d["bike"]}
    members = [d for d in (_member_data(db, m) for m in trip.members) if d["profile"]]
    g = group_constraints(members)
    return {"profile": {**g["profile"], "grupo": {"miembros": g["members"], "que_restriccion_manda": g["reasons"]}}, "bike": g["bike"]}


def thread(trip_id: int, mode: str = "planning") -> dict:
    return {"configurable": {"thread_id": f"{trip_id}:{mode}"}}


def pending_of(state) -> dict | None:
    for task in state.tasks:
        for intr in task.interrupts:
            return intr.value
    return None


def sse(event: str, data) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False, default=str)}\n\n"


def _messages(update) -> list:
    items = update if isinstance(update, list) else [update]
    return [m for u in items if isinstance(u, dict) for m in (u.get("messages") or [])]


# ------------------------------------------------------------ agente


def stream_agent(request: Request, trip_id: int, user_id: int, graph_input, mode: str = "planning") -> StreamingResponse:
    graph = request.app.state.graphs[mode]
    cfg = thread(trip_id, mode)
    cfg["configurable"] |= {"user_id": user_id, "trip_id": trip_id}  # para las tools que guardan datos del motero

    async def gen():
        t0, tool_calls, tok_in, tok_out = time.monotonic(), [], 0, 0
        try:
            async for kind, data in graph.astream(graph_input, cfg, stream_mode=["messages", "updates"]):
                if kind == "messages":
                    # No exponer tokens antes de que el nodo termine: el agente
                    # aplica sus filtros de alcance y contenido en su respuesta final.
                    continue
                for node, upd in data.items():
                    for m in _messages(upd):
                        if isinstance(m, AIMessage):
                            usage = m.usage_metadata or {}
                            tok_in += usage.get("input_tokens", 0)
                            tok_out += usage.get("output_tokens", 0)
                            if isinstance(m.content, str) and m.content:
                                yield sse("token", {"text": m.content})
                            for tc in m.tool_calls:
                                tool_calls.append({"name": tc["name"], "args": tc["args"]})
                                yield sse("tool_call", {"name": tc["name"], "args": tc["args"]})
                        elif isinstance(m, ToolMessage):
                            failed = m.content.startswith('{"error"')
                            if tool_calls:
                                tool_calls[-1]["ok"] = not failed
                            yield sse("tool_result", {"name": m.name, "ok": not failed})
        except Exception:
            log.exception("falló el turno del agente")
            yield sse("error", {"message": "El agente tuvo un error. Probá de nuevo: se retoma desde el último paso guardado."})

        state = await graph.aget_state(cfg)
        pending = pending_of(state)
        approved = state.values.get("approved_plan")
        with SessionLocal() as db:
            trip = db.get(Trip, trip_id)
            if approved:
                version = (db.scalar(select(func.max(PlanVersion.version)).where(PlanVersion.trip_id == trip_id)) or 0) + 1
                reason = "replanificación en viaje" if mode == "on_trip" else "aprobado por el motero"
                db.add(PlanVersion(trip_id=trip_id, version=version, plan=approved, reason=reason,
                                   approved_by=user_id, approved_at=dt.datetime.now(dt.UTC)))
                trip.current_plan_version = version
                plan = approved["plan"]
                trip.origin, trip.destination = plan["origin"], plan["destination"]
                trip.start_date = dt.date.fromisoformat(plan["start_date"]) if plan.get("start_date") else trip.start_date
                trip.days = len(plan["stages"])
                await graph.aupdate_state(cfg, {"approved_plan": None})
            if mode == "planning" and trip.status not in ("en_curso", "realizado"):
                trip.status = "esperando_aprobacion" if pending else ("aprobado" if trip.current_plan_version else "borrador")
            db.add(Trace(trip_id=trip_id, run_id=str(uuid.uuid4()), model=config.LLM_MODEL, steps=len(tool_calls),
                         tokens_in=tok_in, tokens_out=tok_out, latency_ms=int((time.monotonic() - t0) * 1000),
                         tool_calls={"calls": tool_calls}))
            db.commit()
            status = trip.status
        if pending:
            yield sse("pending_decision", pending)
        yield sse("done", {"status": status})

    return StreamingResponse(gen(), media_type="text/event-stream", headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


# ------------------------------------------------------------ rutas


@router.get("/trips")
def list_trips(user: User = Depends(auth.current_user), db: Session = Depends(get_db)):
    trips = db.scalars(select(Trip).join(TripMember).where(TripMember.user_id == user.id).order_by(Trip.id.desc()))
    out = []
    for t in trips:
        d = trip_out(db, t)
        d["total_km"] = d["plan"]["plan"]["total_km"] if d["plan"] else None
        out.append({k: v for k, v in d.items() if k != "plan"})
    return out


@router.post("/trips", status_code=201)
def create_trip(data: TripIn, user: User = Depends(auth.current_user), db: Session = Depends(get_db)):
    if data.bike_id and not any(b.id == data.bike_id for b in user.bikes):
        raise HTTPException(404, "moto no encontrada")
    trip = Trip(owner_id=user.id, **data.model_dump(exclude={"bike_id"}))
    trip.members.append(TripMember(user_id=user.id, role="owner", bike_id=data.bike_id))
    db.add(trip)
    db.commit()
    return trip_out(db, trip)


@router.get("/trips/{trip_id}")
async def get_trip(trip_id: int, request: Request, user: User = Depends(auth.current_user), db: Session = Depends(get_db)):
    trip = load_trip(db, user, trip_id)
    state = await request.app.state.graphs["planning"].aget_state(thread(trip_id))
    out = {**trip_out(db, trip), "messages": chat_messages(state), "pending_decision": pending_of(state)}
    if trip.status in ("en_curso", "realizado"):
        live = await request.app.state.graphs["on_trip"].aget_state(thread(trip_id, "on_trip"))
        out["live"] = {"messages": chat_messages(live), "pending_decision": pending_of(live)}
    return out


def chat_messages(state) -> list[dict]:
    messages = []
    for m in (state.values or {}).get("messages", []):
        # decisiones sobre el plan: se muestran como lo que dijo el motero, no como el texto para el agente
        if shown := m.additional_kwargs.get("shown"):
            messages.append({"role": "user", "text": shown})
        elif isinstance(m, HumanMessage):
            if not str(m.content).startswith(("[decisión sobre el plan]", "[decisión sobre los borradores]")):
                messages.append({"role": "user", "text": m.content})
        elif isinstance(m, AIMessage):
            if m.content:
                text = m.content
                if _contains_code(text):
                    text = "Puedo ayudarte con tu viaje en moto por Argentina. ¿Qué ruta o aspecto del viaje querés planificar?"
                messages.append({"role": "assistant", "text": text})
            messages.extend({"role": "tool", "name": tc["name"]} for tc in m.tool_calls)
    return messages


@router.post("/trips/{trip_id}/messages")
def post_message(trip_id: int, data: MessageIn, request: Request, user: User = Depends(auth.current_user), db: Session = Depends(get_db)):
    trip = load_trip(db, user, trip_id, owner_only=True)
    if trip.status == "esperando_aprobacion":
        raise HTTPException(409, "hay un plan esperando tu decisión")
    ctx = agent_context(db, trip, user)
    trip.status = "planificando" if trip.status in ("borrador", "aprobado") else trip.status
    db.commit()
    return stream_agent(request, trip.id, user.id, {"messages": [HumanMessage(data.text)], **ctx})


@router.post("/trips/{trip_id}/decision")
def post_decision(trip_id: int, data: DecisionIn, request: Request, user: User = Depends(auth.current_user), db: Session = Depends(get_db)):
    trip = load_trip(db, user, trip_id, owner_only=True)
    if trip.status == "en_curso":  # replanificación en viaje (F-11)
        db.add(TripEvent(trip_id=trip.id, type="decision", payload={**data.model_dump(), "user_id": user.id, "mode": "on_trip"}))
        db.commit()
        return stream_agent(request, trip.id, user.id, Command(resume=data.model_dump()), mode="on_trip")
    if trip.status != "esperando_aprobacion":
        raise HTTPException(409, "no hay un plan esperando decisión")
    db.add(TripEvent(trip_id=trip.id, type="decision", payload={**data.model_dump(), "user_id": user.id}))
    trip.status = "planificando"
    db.commit()
    return stream_agent(request, trip.id, user.id, Command(resume=data.model_dump()))


# ------------------------------------------------------- bitácora (F-06)


class LogbookIn(MessageIn):
    stage_index: int | None = Field(None, ge=0, le=60)  # null = relato completo


class EntriesDecisionIn(BaseModel):
    decisions: list[dict] = Field(max_length=100)  # [{id, action: confirm|edit|discard, data?}]


def route_from_plan(plan: dict) -> dict:
    """Ruta liviana a partir de la geometría guardada en el plan aprobado."""
    from app.geo import cumulative_km

    coords = [(lon, lat) for lat, lon in plan.get("geometry") or []]
    total = plan["plan"]["total_km"]
    return {"coords": coords, "cum_km": cumulative_km(coords, total), "total_km": total,
            "total_hours": sum(s["hours"] for s in plan["plan"]["stages"]), "gravel": [],
            "places": [{"name": plan["plan"]["origin"]}, {"name": plan["plan"]["destination"]}]}


def trip_context(db: Session, trip: Trip, user: User, stage_index: int | None = None) -> dict:
    from app.db import Capture

    caps = db.scalars(select(Capture).where(Capture.trip_id == trip.id, Capture.user_id == user.id).order_by(Capture.captured_at))
    return {
        "id": trip.id, "user_id": user.id, "status": trip.status, "plan": current_plan(db, trip), "stage_index": stage_index,
        "captures": [{"fecha": c.captured_at.isoformat(timespec="minutes"), "categoria": c.payload["category"],
                      "nombre": c.payload.get("name"), "resultado": (c.payload.get("result") or {}).get("status")} for c in caps],
    }


@router.post("/trips/{trip_id}/logbook/messages")
def post_logbook(trip_id: int, data: LogbookIn, request: Request, user: User = Depends(auth.current_user), db: Session = Depends(get_db)):
    trip = load_trip(db, user, trip_id)
    plan = current_plan(db, trip)
    if not plan or trip.status not in ("en_curso", "realizado"):
        raise HTTPException(409, "la bitácora se escribe durante o después del viaje")
    if data.stage_index is not None and data.stage_index >= len(plan["plan"]["stages"]):
        raise HTTPException(422, "esa etapa no existe")
    db.add(LogbookEntry(trip_id=trip.id, author_id=user.id, stage_index=data.stage_index, text=data.text))
    db.commit()
    label = f"[Etapa {data.stage_index + 1}]" if data.stage_index is not None else "[Relato completo]"
    payload = {"messages": [HumanMessage(f"{label} {data.text}")], "trip": trip_context(db, trip, user, data.stage_index),
               "route": route_from_plan(plan), **agent_context(db, trip, user)}
    return stream_agent(request, trip.id, user.id, payload, mode="logbook")


@router.post("/trips/{trip_id}/entries/decision")
def post_entries_decision(trip_id: int, data: EntriesDecisionIn, request: Request, user: User = Depends(auth.current_user), db: Session = Depends(get_db)):
    load_trip(db, user, trip_id)
    db.add(TripEvent(trip_id=trip_id, type="decision", payload={"entries": data.decisions, "user_id": user.id}))
    db.commit()
    return stream_agent(request, trip_id, user.id, Command(resume=data.model_dump()), mode="logbook")


@router.get("/trips/{trip_id}/logbook")
async def get_logbook(trip_id: int, request: Request, user: User = Depends(auth.current_user), db: Session = Depends(get_db)):
    trip = load_trip(db, user, trip_id)
    rows = db.scalars(select(LogbookEntry).where(LogbookEntry.trip_id == trip.id).order_by(LogbookEntry.id))
    state = await request.app.state.graphs["logbook"].aget_state(thread(trip_id, "logbook"))
    return {
        "entries": [{"stage_index": e.stage_index, "text": e.text, "created_at": e.created_at} for e in rows],
        "messages": chat_messages(state),
        "pending_decision": pending_of(state),
    }


# ------------------------------------------------------- en viaje (F-11)


class ProgressIn(BaseModel):
    event: Literal["start_day", "end_stage"]
    stage_index: int = Field(ge=0, le=60)
    lat: float | None = Field(None, ge=-90, le=90)
    lon: float | None = Field(None, ge=-180, le=180)


class LiveIn(MessageIn):
    lat: float | None = Field(None, ge=-90, le=90)
    lon: float | None = Field(None, ge=-180, le=180)


def progress_events(db: Session, trip_id: int) -> list[dict]:
    rows = db.scalars(select(TripEvent).where(TripEvent.trip_id == trip_id, TripEvent.type == "progress").order_by(TripEvent.id))
    return [r.payload for r in rows]


@router.post("/trips/{trip_id}/progress", status_code=201)
def post_progress(trip_id: int, data: ProgressIn, user: User = Depends(auth.current_user), db: Session = Depends(get_db)):
    """Indicación del motero: arranca el día / terminó la etapa (la señal que manda para saber dónde está)."""
    trip = load_trip(db, user, trip_id)
    if trip.status != "en_curso":
        raise HTTPException(409, "el viaje no está en curso")
    plan = current_plan(db, trip)
    if data.stage_index >= len(plan["plan"]["stages"]):
        raise HTTPException(422, "esa etapa no existe")
    db.add(TripEvent(trip_id=trip.id, type="progress", payload={**data.model_dump(), "user_id": user.id}))
    db.commit()
    return {"progress": progress_events(db, trip.id)}


@router.post("/trips/{trip_id}/live/messages")
def post_live(trip_id: int, data: LiveIn, request: Request, user: User = Depends(auth.current_user), db: Session = Depends(get_db)):
    """Pedido de replanificación en viaje (F-11)."""
    trip = load_trip(db, user, trip_id, owner_only=True)
    if trip.status != "en_curso":
        raise HTTPException(409, "la replanificación es con el viaje en curso: tocá \"Arranco el viaje\"")
    ctx = trip_context(db, trip, user)
    ctx["progress"] = progress_events(db, trip.id)
    ctx["today"] = config.today().isoformat()
    text = data.text
    if data.lat is not None and data.lon is not None:
        ctx["position"] = {"lat": data.lat, "lon": data.lon}
        text += f"\n[ubicación actual: {data.lat:.5f},{data.lon:.5f}]"
    # la ruta del plan vigente queda cargada: comunidad y clima de lo que falta sin recalcular nada
    payload = {"messages": [HumanMessage(text)], "trip": ctx, "route": route_from_plan(ctx["plan"]), "pois": None, **agent_context(db, trip, user)}
    return stream_agent(request, trip.id, user.id, payload, mode="on_trip")


@router.get("/trips/{trip_id}/versions")
def list_versions(trip_id: int, user: User = Depends(auth.current_user), db: Session = Depends(get_db)):
    trip = load_trip(db, user, trip_id)
    rows = db.scalars(select(PlanVersion).where(PlanVersion.trip_id == trip.id).order_by(PlanVersion.version))
    return [{"version": v.version, "reason": v.reason, "approved_at": v.approved_at, "plan": v.plan} for v in rows]


@router.get("/trips/{trip_id}/traces")
def list_traces(trip_id: int, user: User = Depends(auth.current_user), db: Session = Depends(get_db)):
    trip = load_trip(db, user, trip_id)
    rows = db.scalars(select(Trace).where(Trace.trip_id == trip.id).order_by(Trace.id))
    return [{"model": t.model, "steps": t.steps, "tokens_in": t.tokens_in, "tokens_out": t.tokens_out,
             "latency_ms": t.latency_ms, "tool_calls": t.tool_calls["calls"], "created_at": t.created_at} for t in rows]


def _transition(db: Session, user: User, trip_id: int, src: str, dst: str):
    trip = load_trip(db, user, trip_id, owner_only=True)
    if trip.status != src:
        raise HTTPException(409, f"el viaje tiene que estar '{src}'")
    trip.status = dst
    db.commit()
    return trip_out(db, trip)


@router.post("/trips/{trip_id}/start")
def start_trip(trip_id: int, user: User = Depends(auth.current_user), db: Session = Depends(get_db)):
    return _transition(db, user, trip_id, "aprobado", "en_curso")


@router.post("/trips/{trip_id}/finish")
def finish_trip(trip_id: int, user: User = Depends(auth.current_user), db: Session = Depends(get_db)):
    return _transition(db, user, trip_id, "en_curso", "realizado")


# ------------------------------------------------------- compartir (F-13)


@router.post("/trips/{trip_id}/shares", status_code=201)
def create_share(trip_id: int, user: User = Depends(auth.current_user), db: Session = Depends(get_db)):
    trip = load_trip(db, user, trip_id, owner_only=True)
    share = TripShare(trip_id=trip.id, token=secrets.token_urlsafe(24))
    db.add(share)
    db.commit()
    return {"id": share.id, "token": share.token}


@router.delete("/trips/{trip_id}/shares/{share_id}", status_code=204)
def revoke_share(trip_id: int, share_id: int, user: User = Depends(auth.current_user), db: Session = Depends(get_db)):
    trip = load_trip(db, user, trip_id, owner_only=True)
    share = db.get(TripShare, share_id)
    if not share or share.trip_id != trip.id:
        raise HTTPException(404, "link no encontrado")
    share.revoked_at = dt.datetime.now(dt.UTC)
    db.commit()


@router.get("/shared/{token}")
def shared_trip(token: str, db: Session = Depends(get_db)):
    share = db.scalar(select(TripShare).where(TripShare.token == token, TripShare.revoked_at.is_(None)))
    if not share:
        raise HTTPException(404, "link no encontrado")
    trip = db.get(Trip, share.trip_id)
    out = {k: trip_out(db, trip)[k] for k in ("title", "status", "origin", "destination", "start_date", "days", "plan")}
    if out["plan"]:  # F-13: sin conversación, costos ni datos personales
        out["plan"] = {"plan": out["plan"]["plan"], "geometry": out["plan"].get("geometry")}
    return out
