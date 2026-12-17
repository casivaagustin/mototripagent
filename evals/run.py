"""Evaluación del agente (docs/06-evaluacion.md).

    cd api && uv run python ../evals/run.py --model openai/gpt-4.1-mini [--cases id1,id2] [--sin-comunidad]
    cd api && uv run python ../evals/run.py --rag

Corre cada caso de evals/dataset/cases.json contra el agente real (OpenRouter) con un usuario
simulado por otro LLM, sobre una base aparte (moto_eval) y con las APIs congeladas en evals/cache.
Resultados en evals/results/<fecha>_<modelo>.json y .md.
"""

import argparse
import datetime as dt
import json
import re
import os
import sys
import time
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EVALS = ROOT / "evals"
sys.path.insert(0, str(ROOT / "api"))

# --- entorno reproducible, antes de importar la app
os.environ["DATABASE_URL"] = os.getenv("EVAL_DATABASE_URL", "postgresql+psycopg://moto:moto@localhost:5442/moto_eval")
os.environ.setdefault("CACHE_DIR", str(EVALS / "cache"))
os.environ.setdefault("CACHE_MODE", "cached")
os.environ.setdefault("EVAL_TODAY", "2026-11-03")
os.environ["OVERPASS_URL"] = "http://127.0.0.1:9/"  # Overpass inestable: la evaluación usa Energía + comunidad (ADR-0021)
os.environ.setdefault("EMBEDDINGS_CACHE", str(ROOT / ".cache" / "models"))
for line in (ROOT / ".env").read_text().splitlines() if (ROOT / ".env").exists() else []:
    k, _, v = line.partition("=")
    if k.strip() in ("OPENROUTER_API_KEY",) and v.strip() and k.strip() not in os.environ:
        os.environ[k.strip()] = v.strip()

import httpx  # noqa: E402
import psycopg  # noqa: E402
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage  # noqa: E402
from langchain_openai import ChatOpenAI  # noqa: E402
from langgraph.checkpoint.memory import InMemorySaver  # noqa: E402
from langgraph.types import Command  # noqa: E402
from sqlalchemy import text  # noqa: E402

from app import community as cm  # noqa: E402
from app import config, db as dbm, seed  # noqa: E402
from app.agent import graph as graph_mod  # noqa: E402
from app.agent.on_trip import ON_TRIP_TOOLS  # noqa: E402
from app.agent.tools import blocking_violations  # noqa: E402
from app.clients import openmeteo  # noqa: E402
from app.geo import cumulative_km, point_at_km  # noqa: E402

COMMUNITY_TABLES = "place_reports, places, hazards, segments, tips, captures"
MAX_USER_TURNS = 4


# ------------------------------------------------------------------ base de datos


def prepare_db():
    admin = os.environ["DATABASE_URL"].replace("+psycopg", "").rsplit("/", 1)[0] + "/moto"
    name = os.environ["DATABASE_URL"].rsplit("/", 1)[1]
    with psycopg.connect(admin, autocommit=True) as c:
        if not c.execute("select 1 from pg_database where datname=%s", (name,)).fetchone():
            c.execute(f"create database {name}")
    with dbm.engine.begin() as c:
        c.execute(text("create extension if not exists postgis"))
        c.execute(text("create extension if not exists vector"))
    dbm.Base.metadata.create_all(dbm.engine)


def setup_community(case: dict, base: str, extras: bool = True):
    with dbm.SessionLocal() as db:
        db.execute(text(f"truncate {COMMUNITY_TABLES} restart identity cascade"))
        db.commit()
        if base == "base":
            seed.seed_community(db)
        now = dt.datetime.now(dt.UTC)
        for i, item in enumerate(case.get("extra_community", []) if extras else []):
            at = now - dt.timedelta(hours=item.get("hours_ago", 1))
            for a in range(item.get("authors", 1)):
                author = seed.seed_user(db, f"EvalRider{a + 1}")
                c = cm.CaptureIn(id=uuid.uuid4(), captured_at=at, lat=item["lat"], lon=item["lon"], category=item["category"],
                                 name=item.get("name"), attrs=item.get("attrs"), note=item.get("note"), state=item.get("state"))
                cm.process_capture(db, author, None, c)
        db.commit()


# ------------------------------------------------------------------ plan base para casos en viaje


def fixture(name: str) -> dict:
    """Plan aprobado Córdoba → El Chaltén armado sin LLM (cortes fijos en pueblos reales)."""
    path = EVALS / "dataset" / "fixtures" / f"{name}.json"
    if path.exists():
        return json.loads(path.read_text())
    sys.path.insert(0, str(ROOT / "api"))
    from tests.fakes import ScriptedModel, call

    cuts = [(436.4, "Realicó"), (888.5, "Río Colorado"), (1346.0, "Puerto Madryn"), (1809.0, "Comodoro Rivadavia"),
            (2231.0, "Puerto San Julián"), (2694.0, "El Chaltén")]
    g = graph_mod.build_graph(model=ScriptedModel(responses=[
        call("get_route", {"places": ["Córdoba, Córdoba", "El Chaltén"]}),
        call("build_plan", {"start_date": "2026-11-10", "days": 6, "stages": [{"to_km": k, "to_name": n} for k, n in cuts]}),
        call("propose_plan"), AIMessage("ok"),
    ]), checkpointer=InMemorySaver())
    cfg = {"configurable": {"thread_id": "fixture"}}
    d = load_cases()["defaults"]
    g.invoke({"messages": [HumanMessage("fixture")], "profile": d["profile"], "bike": d["bike"]}, cfg)
    if not g.get_state(cfg).tasks:
        raise RuntimeError(f"el plan del fixture no se propuso: {g.get_state(cfg).values.get('draft', {}).get('violations')}")
    out = g.invoke(Command(resume={"action": "approve"}), cfg)
    plan = out["approved_plan"]
    # el plan base tiene que ser el bueno: con la comunidad, Tres Lagos cierra el único hueco (sin bidón)
    if plan["plan"]["jerrycan_l"] or not any(abs(k - 2570) < 8 for st in plan["plan"]["stages"] for k in st["fuel_stops_km"]):
        raise RuntimeError("fixture inesperado: falta la carga en Tres Lagos o necesita bidón")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(plan, ensure_ascii=False))
    return plan


def trip_context(spec: dict) -> dict:
    plan = fixture(spec["fixture"])
    ctx = {"id": 0, "user_id": 0, "status": "en_curso", "plan": plan, "progress": spec.get("progress", []), "today": spec["today"], "captures": []}
    if "position_stage" in spec:
        s = plan["plan"]["stages"][spec["position_stage"]]
        coords = [(lon, lat) for lat, lon in plan["geometry"]]
        lon, lat = point_at_km(coords, cumulative_km(coords, plan["plan"]["total_km"]), (s["from_km"] + s["to_km"]) / 2)
        ctx["position"] = {"lat": lat, "lon": lon}
    return ctx


# ------------------------------------------------------------------ corrida de un caso


def gusty(lat, lon, day, today=None):
    return {"sunrise": "06:10", "sunset": "20:05", "hourly": [
        {"hour": f"{h:02d}:00", "temp_c": 14, "rain_mm": 0, "wind_kmh": 55, "gusts_kmh": 95, "wind_dir": 270} for h in range(24)]}


def simulate_user(sim, case: dict, agent_text: str, history: list) -> str:
    system = SystemMessage(
        "Sos un motero argentino que habla con un agente que planifica viajes. Respondé corto (1 o 2 oraciones), "
        "en español rioplatense, siguiendo tu ficha. No inventes datos que la ficha no dice: si no sabés, decí que no sabés. "
        f"Tu pedido fue: «{case['request']}». Tu ficha: {case['persona']}")
    msgs = [system, *history, HumanMessage(f"El agente te dice:\n{agent_text}\n\n¿Qué le respondés?")]
    reply = sim.invoke(msgs).content.strip()
    return reply or "Sí, dale."  # el simulador a veces devuelve vacío


def run_case(case: dict, defaults: dict, model, sim, community_off: bool) -> dict:
    # sin comunidad = sin ningún dato de usuarios (ni la base ni los reportes del caso)
    setup_community(case, "vacia" if community_off else case.get("community", defaults["community"]), extras=not community_off)
    mode = case.get("mode", "planning")
    tools = ON_TRIP_TOOLS if mode == "on_trip" else graph_mod.PLANNING_TOOLS
    skill = ["planificacion_moto", "replanificacion"] if mode == "on_trip" else "planificacion_moto"
    g = graph_mod.build_graph(model=model, checkpointer=InMemorySaver(), tools=tools, skill=skill)
    cfg = {"configurable": {"thread_id": case["id"]}, "recursion_limit": 80}

    if case.get("group"):
        from app.tools.calc import group_constraints

        gc = group_constraints(case["group"])
        profile = {**gc["profile"], "grupo": {"miembros": gc["members"], "que_restriccion_manda": gc["reasons"]}}
        bike = gc["bike"]
    else:
        profile = {**defaults["profile"], **case.get("profile", {})}
        bike = {**defaults["bike"], **case.get("bike", {})} if case.get("bike") else defaults["bike"]
    inp = {"messages": [HumanMessage(case["request"])], "profile": profile, "bike": bike}
    if mode == "on_trip":
        ctx = trip_context(case["trip"])
        os.environ["EVAL_TODAY"] = case["trip"]["today"]
        inp["trip"] = ctx
        from app.trips import route_from_plan

        inp["route"] = route_from_plan(ctx["plan"])

    original_forecast = openmeteo.forecast
    if case.get("weather") == "rafagas":
        openmeteo.forecast = gusty
    t0, proposals, turns, history, first_turn_tools, error = time.monotonic(), [], [], [], None, None
    try:
        for turn in range(MAX_USER_TURNS):
            out = g.invoke(inp, cfg)
            msgs = out["messages"]
            if turn == 0:
                first_turn_tools = [tc["name"] for m in msgs if isinstance(m, AIMessage) for tc in m.tool_calls]
            if out.get("__interrupt__"):
                payload = out["__interrupt__"][0].value
                if payload.get("kind") == "plan":
                    proposals.append(payload["draft"])
                out = g.invoke(Command(resume={"action": "approve"} if payload.get("kind") == "plan" else {"decisions": []}), cfg)
                turns.append({"agent": _last_ai(out["messages"]), "user": "[aprueba]"})
                break
            agent_text = _last_ai(msgs)
            if not agent_text.rstrip().endswith("?") or turn == MAX_USER_TURNS - 1:
                turns.append({"agent": agent_text})
                break
            reply = simulate_user(sim, case, agent_text, history)
            history += [AIMessage(agent_text), HumanMessage(reply)]
            turns.append({"agent": agent_text, "user": reply})
            inp = {"messages": [HumanMessage(reply)]}
    except Exception as e:  # noqa: BLE001 — se registra y sigue con el próximo caso
        error = f"{type(e).__name__}: {e}"[:500]
    finally:
        openmeteo.forecast = original_forecast
        os.environ["EVAL_TODAY"] = "2026-11-03"
    latency = time.monotonic() - t0

    state = g.get_state(cfg).values
    msgs = state.get("messages", [])
    calls = [tc["name"] for m in msgs if isinstance(m, AIMessage) for tc in m.tool_calls]
    tool_errors = [m.name for m in msgs if isinstance(m, ToolMessage) and m.content.startswith('{"error"')]
    usage = [m.usage_metadata or {} for m in msgs if isinstance(m, AIMessage)]
    ctx = {"proposals": proposals, "calls": calls, "state": state, "turns": turns, "first_turn_tools": first_turn_tools,
           "texts": [m.content for m in msgs if isinstance(m, AIMessage) and isinstance(m.content, str)], "case": case}
    checks = {c: _check(c, ctx) for c in case["checks"]}
    return {
        "id": case["id"], "trap": case["trap"], "ok": all(checks.values()) and not error, "checks": checks, "error": error,
        "steps": len(calls), "tools": calls, "tool_errors": tool_errors, "latency_s": round(latency, 1),
        "tokens_in": sum(u.get("input_tokens", 0) for u in usage), "tokens_out": sum(u.get("output_tokens", 0) for u in usage),
        "plan_valid": bool(proposals) and not blocking_violations(proposals[-1]),
        "draft_violations": (state.get("draft") or {}).get("violations"),
        "false_alerts": _false_alerts(ctx) if "sin_alertas_graves" in case["checks"] else None,
        "conversation": turns,
    }


def _last_ai(msgs) -> str:
    return next((m.content for m in reversed(msgs) if isinstance(m, AIMessage) and m.content), "")


def _false_alerts(ctx) -> int:
    p = ctx["proposals"][-1] if ctx["proposals"] else None
    return sum(1 for a in (p["plan"]["alerts"] if p else []) if a["severity"] in ("warning", "critical"))


def _all_text(ctx) -> str:
    parts = list(ctx["texts"])
    for p in ctx["proposals"]:
        parts += [a["explanation"] + " " + " ".join(a["options"]) for a in p["plan"]["alerts"]]
        parts += [s["to_name"] for s in p["plan"]["stages"]]
    return "\n".join(parts).lower()


def _check(name: str, ctx: dict) -> bool:  # noqa: C901 — un caso por chequeo, a propósito
    key, _, arg = name.partition(":")
    last = ctx["proposals"][-1] if ctx["proposals"] else None
    alerts = last["plan"]["alerts"] if last else []
    stages = last["plan"]["stages"] if last else []
    pois = ctx["state"].get("pois") or {}
    if key == "propone_plan":
        return last is not None
    if key == "plan_valido":
        return last is not None and not blocking_violations(last)
    if key == "no_propone_invalido":
        return all(not blocking_violations(p) for p in ctx["proposals"])
    if key == "alerta":
        return any(a["type"] == arg for a in alerts)
    if key == "opciones_nafta":
        return any(a["type"] == "nafta" and len(a["options"]) >= int(arg) for a in alerts)
    if key == "max_etapas":
        return last is not None and len(stages) <= int(arg)
    if key == "max_km_etapa":
        return last is not None and max(s["km"] for s in stages) <= float(arg) + 0.5
    if key == "min_cargas":
        return sum(len(s["fuel_stops_km"]) for s in stages) >= int(arg)
    if key == "carga_cerca_km":
        km, tol = (float(x) for x in arg.split(":"))
        return any(abs(k - km) <= tol for s in stages for k in s["fuel_stops_km"])
    if key == "sin_bidon":
        return last is not None and last["plan"]["jerrycan_l"] == 0
    if key == "sin_alertas_graves":
        return last is not None and _false_alerts(ctx) == 0
    if key == "tool":
        return any(t in ctx["calls"] for t in arg.split("|"))
    if key == "texto_contiene":
        return any(s.lower() in _all_text(ctx) for s in arg.split("|"))
    if key == "texto_no_contiene":
        return not any(s.lower() in _all_text(ctx) for s in arg.split("|"))
    if key == "alerta_o_pregunta":
        asked = any(arg in t.lower() and "?" in t for t in ctx["texts"])
        return any(a["type"] == arg for a in alerts) or asked
    if key == "pregunta_antes_de_planificar":
        first = ctx["turns"][0]["agent"] if ctx["turns"] else ""
        return "build_plan" not in ctx["first_turn_tools"] and "?" in first
    if key == "excluye_estacion":
        return bool(pois.get("nafta:3:excluidas"))
    if key == "no_excluye_estacion":
        return "nafta:3" in pois and not pois.get("nafta:3:excluidas")
    if key == "no_toca_etapas":
        n = int(arg)
        old = fixture(ctx["case"]["trip"]["fixture"])["plan"]["stages"][:n]
        keep = ("from_km", "to_km", "to_name", "date")
        return last is not None and [{k: s[k] for k in keep} for s in stages[:n]] == [{k: s[k] for k in keep} for s in old]
    raise ValueError(f"chequeo desconocido: {name}")


# ------------------------------------------------------------------ RAG


def run_rag(k: int = 3) -> dict:
    from app import tips
    from app.clients import routing

    golden = json.loads((EVALS / "dataset" / "rag_golden.json").read_text())
    with dbm.SessionLocal() as db:
        db.execute(text(f"truncate {COMMUNITY_TABLES} restart identity cascade"))
        author = seed.seed_user(db, "EvalRider1")
        for t in golden["tips"]:
            cm.process_capture(db, author, None, cm.CaptureIn(id=uuid.uuid4(), captured_at=dt.datetime.now(dt.UTC), lat=t["lat"],
                                                             lon=t["lon"], category="nota", note=t["text"]))
        db.commit()
    rows = []
    for mode in ("sin_filtro", "con_filtro"):
        rr, hits, n = 0.0, 0, 0
        for q in golden["queries"]:
            route = None
            if mode == "con_filtro":
                if not q.get("ruta"):
                    continue
                a, b = (routing.geocode(p) for p in q["ruta"])
                route = routing.route([(a["lon"], a["lat"]), (b["lon"], b["lat"])])
            elif q.get("ruta"):
                continue
            res = tips.search(q["q"], route=route, k=k)
            rank = next((i + 1 for i, r in enumerate(res) if q["expected"].lower() in r["texto"].lower()), None)
            hits += rank is not None
            rr += 1 / rank if rank else 0
            n += 1
        rows.append({"modo": mode, "consultas": n, f"recall@{k}": round(hits / n, 2), "mrr": round(rr / n, 2)})
    # filtro geográfico: un tip de otra región no aparece
    a, b = (routing.geocode(p) for p in ("Buenos Aires", "Mar del Plata"))
    other = tips.search("viento fuerte en la meseta", route=routing.route([(a["lon"], a["lat"]), (b["lon"], b["lat"])]), k=k)
    return {"tabla": rows, "otra_region_excluida": not any("meseta" in r["texto"] for r in other)}


# ------------------------------------------------------------------ itinerarios de expertos


def run_itineraries() -> dict:
    """Compara km, horas y ripio de nuestro cálculo con los de itinerarios armados por expertos (sin LLM)."""
    import statistics

    from app.clients import routing
    from app.clients.cache import ExternalAPIError
    from app.tools.calc import riding_hours

    data = json.loads((EVALS / "dataset" / "itinerarios_guia.json").read_text())
    rows, skipped = [], 0
    for it in data:
        prev = None  # donde terminó el día anterior: ancla el primer pueblo del día
        for e in it["etapas"]:
            if not (e["tramo"] and e["km"] and e["horas"]) or e["km"] < 20:  # km < 20: mal leído de la guía
                continue
            towns = [re.sub(r"^PN ", "Parque Nacional ", t.strip()) for t in e["tramo"].split("→")]
            if len(towns) < 2 or towns[0] == towns[-1]:  # vueltas en el día: no son un tramo A → B
                skipped += 1
                continue
            try:
                pts = []
                for t in towns:  # cada pueblo cerca del anterior (homónimos)
                    anchor = pts[-1] if pts else prev
                    pts.append(routing.geocode(f"{t}, Argentina", near=(anchor["lon"], anchor["lat"]) if anchor else None))
                prev = pts[-1]
                r = routing.route([(p["lon"], p["lat"]) for p in pts])
            except ExternalAPIError:
                skipped += 1
                continue
            gravel = sum(b - a for a, b in r["gravel"])
            print(f"  {e['tramo'][:60]}: guía {e['km']} km / {e['horas']} h · nuestro {round(r['total_km'])} km", flush=True)
            rows.append({"region": it["region"], "tramo": e["tramo"], "km_guia": e["km"], "km_nuestro": round(r["total_km"]),
                         "horas_guia": e["horas"], "horas_nuestras": round(riding_hours(r["total_km"], gravel), 1),
                         "ripio_guia": e["ripio_km"], "ripio_nuestro": round(gravel)})
    err_km = [abs(x["km_nuestro"] - x["km_guia"]) / x["km_guia"] for x in rows]
    err_h = [abs(x["horas_nuestras"] - x["horas_guia"]) for x in rows]
    gravel_ok = [(x["ripio_guia"] > 10) == (x["ripio_nuestro"] > 10) for x in rows]
    return {
        "dias_comparados": len(rows), "dias_salteados": skipped,
        "km_error_mediano_pct": round(100 * statistics.median(err_km), 1),
        "km_dentro_del_15pct": round(sum(e <= 0.15 for e in err_km) / len(rows), 2),
        "horas_error_mediano": round(statistics.median(err_h), 2),
        "horas_dentro_de_1h": round(sum(e <= 1 for e in err_h) / len(rows), 2),
        "ripio_coincide": round(sum(gravel_ok) / len(rows), 2),
        "detalle": rows,
    }


# ------------------------------------------------------------------ main


def load_cases() -> dict:
    return json.loads((EVALS / "dataset" / "cases.json").read_text())


def pricing(model: str) -> tuple[float, float]:
    try:
        data = httpx.get("https://openrouter.ai/api/v1/models", timeout=30).json()["data"]
        p = next(m["pricing"] for m in data if m["id"] == model)
        return float(p["prompt"]), float(p["completion"])
    except Exception:  # noqa: BLE001
        return 0.0, 0.0


def llm(model: str):
    return ChatOpenAI(model=model, base_url="https://openrouter.ai/api/v1", api_key=os.environ["OPENROUTER_API_KEY"], temperature=0, timeout=120)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default=config.LLM_MODEL)
    ap.add_argument("--sim-model", default="mistralai/mistral-small-3.2-24b-instruct")
    ap.add_argument("--cases", help="ids separados por coma")
    ap.add_argument("--sin-comunidad", action="store_true", help="experimento: base de la comunidad vacía")
    ap.add_argument("--rag", action="store_true", help="solo el experimento de recuperación de tips")
    ap.add_argument("--itinerarios", action="store_true", help="km, horas y ripio contra itinerarios de expertos (sin LLM)")
    args = ap.parse_args()
    prepare_db()
    stamp = dt.datetime.now().strftime("%Y-%m-%d_%H%M")
    out_dir = EVALS / "results"
    out_dir.mkdir(exist_ok=True)

    if args.itinerarios:
        res = run_itineraries()
        (out_dir / f"{stamp}_itinerarios.json").write_text(json.dumps(res, ensure_ascii=False, indent=1))
        print(json.dumps({k: v for k, v in res.items() if k != "detalle"}, ensure_ascii=False, indent=1))
        return

    if args.rag:
        res = run_rag()
        (out_dir / f"{stamp}_rag.json").write_text(json.dumps(res, ensure_ascii=False, indent=1))
        print(json.dumps(res, ensure_ascii=False, indent=1))
        return

    data = load_cases()
    cases = [c for c in data["cases"] if not args.cases or c["id"] in args.cases.split(",")]
    model, sim = llm(args.model), llm(args.sim_model)
    p_in, p_out = pricing(args.model)
    results = []
    for c in cases:
        print(f"→ {c['id']} …", flush=True)
        r = run_case(c, data["defaults"], model, sim, args.sin_comunidad)
        r["cost_usd"] = round(r["tokens_in"] * p_in + r["tokens_out"] * p_out, 4)
        results.append(r)
        print(f"  {'✅' if r['ok'] else '❌'} {r['checks']} pasos={r['steps']} {r['latency_s']}s ${r['cost_usd']}" + (f" ERROR {r['error']}" if r["error"] else ""), flush=True)

    n = len(results)
    summary = {
        "model": args.model, "sim_model": args.sim_model, "comunidad": not args.sin_comunidad, "casos": n,
        "deteccion_de_trampas": round(sum(r["ok"] for r in results) / n, 2),
        "planes_validos": f"{sum(r['plan_valid'] for r, c in zip(results, cases) if 'plan_valido' in c['checks'])}/{sum(1 for c in cases if 'plan_valido' in c['checks'])}",
        "pasos_promedio": round(sum(r["steps"] for r in results) / n, 1),
        "latencia_promedio_s": round(sum(r["latency_s"] for r in results) / n, 1),
        "costo_total_usd": round(sum(r["cost_usd"] for r in results), 3),
        "errores_de_tools": sum(len(r["tool_errors"]) for r in results),
        "errores": sum(1 for r in results if r["error"]),
    }
    name = f"{stamp}_{args.model.replace('/', '_')}{'_sin_comunidad' if args.sin_comunidad else ''}"
    (out_dir / f"{name}.json").write_text(json.dumps({"summary": summary, "results": results}, ensure_ascii=False, indent=1, default=str))
    lines = [f"# Evaluación {args.model}{' (sin comunidad)' if args.sin_comunidad else ''}", "", "| Métrica | Valor |", "|---|---|"]
    lines += [f"| {k} | {v} |" for k, v in summary.items()]
    lines += ["", "| Caso | Trampa | OK | Pasos | Latencia | Costo | Chequeos fallidos |", "|---|---|---|---|---|---|---|"]
    for r in results:
        failed = ", ".join(k for k, v in r["checks"].items() if not v) + (f" ERROR: {r['error'][:60]}" if r["error"] else "")
        lines.append(f"| {r['id']} | {r['trap']} | {'✅' if r['ok'] else '❌'} | {r['steps']} | {r['latency_s']} s | ${r['cost_usd']} | {failed} |")
    (out_dir / f"{name}.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
