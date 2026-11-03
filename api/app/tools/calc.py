"""Tools de cálculo determinísticas (ADR-0004: el LLM decide, el código calcula)."""

import math
from datetime import date, datetime, timedelta

from app.models import (
    Bike,
    CostEstimate,
    FuelGap,
    Plan,
    RiderProfile,
    Stage,
    StageCost,
    Violation,
)

EPS = 0.5  # km de tolerancia para comparar posiciones
# ponytail: umbral fijo para "tramos cortos" de ripio; pasarlo al perfil si hace falta
SHORT_GRAVEL_KM = 30


# Velocidades promedio de manejo en moto (guía de planificación): asfalto 75 km/h, ripio 40 km/h,
# más 1 h de paradas (comer, cargar, fotos) cada 3 h de manejo.
ASPHALT_KMH, GRAVEL_KMH, STOP_RATIO = 75, 40, 1 / 3


def riding_hours(km: float, gravel_km: float = 0) -> float:
    """Horas de manejo, sin paradas."""
    gravel_km = min(max(gravel_km, 0), km)
    return (km - gravel_km) / ASPHALT_KMH + gravel_km / GRAVEL_KMH


def with_stops(hours: float) -> float:
    """Horas totales del día, con paradas: para saber a qué hora se llega."""
    return hours * (1 + STOP_RATIO)


def split_stages(
    total_km: float,
    total_hours: float,
    max_km_day: float,
    max_hours_day: float,
    days: int | None = None,
    start_date: date | None = None,
) -> list[Stage]:
    """Corta la ruta en etapas parejas que respetan km y horas máximas por día.

    Si `days` alcanza, usa esa cantidad de etapas; si no alcanza, devuelve las
    mínimas necesarias (más que `days`: el agente lo informa como pedido imposible).
    """
    if total_km <= 0 or total_hours <= 0:
        raise ValueError("la ruta tiene que tener km y horas positivos")
    speed = total_km / total_hours
    day_cap = min(max_km_day, max_hours_day * speed)
    needed = math.ceil(total_km / day_cap - 1e-9)
    n = days if days and days >= needed else needed
    # ponytail: corte parejo por km; el agente ajusta al pueblo con alojamiento y nafta
    km = total_km / n
    return [
        Stage(
            index=i,
            from_km=round(i * km, 1),
            to_km=round(total_km if i == n - 1 else (i + 1) * km, 1),
            km=round(km, 1),
            hours=round(km / speed, 2),
            date=start_date + timedelta(days=i) if start_date else None,
        )
        for i in range(n)
    ]


def check_fuel_gaps(
    total_km: float, station_kms: list[float], useful_range_km: float
) -> list[FuelGap]:
    """Tramos entre cargas (salida con tanque lleno) más largos que la autonomía útil."""
    points = [0.0, *sorted(s for s in station_kms if 0 < s < total_km), total_km]
    return [
        FuelGap(from_km=a, to_km=b, km=round(b - a, 1), excess_km=round(b - a - useful_range_km, 1))
        for a, b in zip(points, points[1:])
        if b - a > useful_range_km + 1e-9
    ]


def plan_fuel_stops(total_km: float, station_kms: list[float], useful_range_km: float) -> list[float]:
    """Paradas de carga: desde cada carga, la estación más lejana dentro de la autonomía útil.
    Si no hay ninguna al alcance, salta a la siguiente (el hueco lo marca validate_plan)."""
    stations = sorted({s for s in station_kms if 0 < s < total_km})
    stops, pos = [], 0.0
    while total_km - pos > useful_range_km:
        ahead = [s for s in stations if s > pos]
        if not ahead:
            break
        reachable = [s for s in ahead if s <= pos + useful_range_km]
        pos = max(reachable) if reachable else ahead[0]
        stops.append(pos)
    return stops


def validate_plan(plan: Plan, profile: RiderProfile, bike: Bike) -> list[Violation]:
    """Reglas de F-03. Lista vacía = plan válido. También es la métrica principal de la evaluación."""
    v: list[Violation] = []
    stages = plan.stages

    if not stages:
        return [Violation(rule="consistencia", detail="el plan no tiene etapas")]

    # Consistencia: contiguas, desde 0 hasta el total, km coherentes
    if abs(stages[0].from_km) > EPS:
        v.append(Violation(rule="consistencia", stage_index=0, detail="la primera etapa no arranca en el origen"))
    if abs(stages[-1].to_km - plan.total_km) > EPS:
        v.append(Violation(rule="consistencia", stage_index=stages[-1].index, detail="la última etapa no llega al destino"))
    for prev, cur in zip(stages, stages[1:]):
        if abs(cur.from_km - prev.to_km) > EPS:
            v.append(Violation(rule="consistencia", stage_index=cur.index, detail=f"hueco o solapamiento con la etapa {prev.index}"))
    for s in stages:
        if abs(s.km - (s.to_km - s.from_km)) > EPS:
            v.append(Violation(rule="consistencia", stage_index=s.index, detail="los km no coinciden con desde/hasta"))

    if plan.days and len(stages) > plan.days:
        v.append(Violation(rule="dias", detail=f"{len(stages)} etapas para {plan.days} días pedidos"))

    gravel_accepted = {a.stage_index for a in plan.alerts if a.type == "ripio" and a.accepted}
    for s in stages:
        if s.km > profile.max_km_day + EPS:
            v.append(Violation(rule="km_dia", stage_index=s.index, detail=f"{s.km:.0f} km > {profile.max_km_day:.0f} km máximos"))
        if s.hours > profile.max_hours_day + 1e-9:
            v.append(Violation(rule="horas", stage_index=s.index, detail=f"{s.hours:.1f} h > {profile.max_hours_day:.1f} h máximas"))
        if not profile.night_riding and s.departure and s.sunset:
            arrival = datetime.combine(date.min, s.departure) + timedelta(hours=with_stops(s.hours))
            if arrival.time() > s.sunset or arrival.date() > date.min:
                v.append(Violation(rule="luz", stage_index=s.index, detail=f"llega {arrival:%H:%M}, atardece {s.sunset:%H:%M}"))
        gravel_limit = {"ninguna": 0, "tramos_cortos": SHORT_GRAVEL_KM, "sin_problema": math.inf}[profile.gravel_tolerance]
        if s.gravel_km > gravel_limit and s.index not in gravel_accepted:
            v.append(Violation(rule="ripio", stage_index=s.index, detail=f"{s.gravel_km:.0f} km de ripio con tolerancia '{profile.gravel_tolerance}'"))

    stops = [km for s in stages for km in s.fuel_stops_km]
    rng = bike.range_with(plan.jerrycan_l)
    for gap in check_fuel_gaps(plan.total_km, stops, rng):
        v.append(Violation(rule="autonomia", detail=f"{gap.km:.0f} km sin cargar entre km {gap.from_km:.0f} y {gap.to_km:.0f} (autonomía útil {rng:.0f} km)"))

    return v


def estimate_costs(
    stages: list[Stage], kml: float, fuel_price_l: float, lodging_per_night: float
) -> CostEstimate:
    """Nafta por consumo y una noche de alojamiento por etapa salvo la última."""
    out = []
    for i, s in enumerate(stages):
        liters = s.km / kml
        lodging = lodging_per_night if i < len(stages) - 1 else 0
        out.append(StageCost(
            stage_index=s.index,
            fuel_l=round(liters, 1),
            fuel_cost=round(liters * fuel_price_l),
            lodging_cost=round(lodging),
            total=round(liters * fuel_price_l + lodging),
        ))
    return CostEstimate(
        stages=out,
        fuel_l=round(sum(s.km for s in stages) / kml, 1),
        total=sum(c.total for c in out),
    )


def trip_progress(stages: list[dict], events: list[dict], position_km: float | None, today: date) -> dict:
    """Etapa actual combinando señales (F-11): indicación del motero > ubicación > fecha.

    stages: etapas del plan ({index, from_km, to_km, date}); events: [{event: start_day|end_stage, stage_index}]
    en orden; position_km: posición sobre la ruta (None si no hay ubicación).
    """
    n = len(stages)
    by_user = None
    if events:
        last = events[-1]
        by_user = last["stage_index"] + 1 if last["event"] == "end_stage" else last["stage_index"]
        by_user = min(by_user, n)  # n = terminó todas
    by_location = None
    if position_km is not None:
        by_location = next((s["index"] for s in stages if s["from_km"] <= position_km <= s["to_km"]), n - 1)
    by_date = None
    dates = [s.get("date") for s in stages]
    if all(dates):
        first = date.fromisoformat(str(dates[0]))
        by_date = max(0, min((today - first).days, n - 1))
    signals = {k: v for k, v in (("motero", by_user), ("ubicacion", by_location), ("fecha", by_date)) if v is not None}
    estimated = by_user if by_user is not None else by_location if by_location is not None else by_date
    return {
        "etapa_estimada": estimated,
        "senales": signals,
        "contradiccion": len(set(signals.values())) > 1,
        "etapas_hechas": list(range(estimated)) if estimated is not None else [],
        "terminado": estimated == n,
    }


GRAVEL_ORDER = ["ninguna", "tramos_cortos", "sin_problema"]


def group_constraints(members: list[dict]) -> dict:
    """Restricción más estricta del grupo (F-12) y quién la define.

    members: [{alias, profile: {...}, bike: {model, tank_l, declared_kml, real_kml, fuel_logs, gravel_ok}, owner: bool}]
    """
    from app.models import Bike

    def rng(m):
        return Bike(**m["bike"]).useful_range_km

    with_bike = [m for m in members if m.get("bike")]
    by_km = min(members, key=lambda m: m["profile"]["max_km_day"])
    by_hours = min(members, key=lambda m: m["profile"]["max_hours_day"])
    by_gravel = min(members, key=lambda m: GRAVEL_ORDER.index(m["profile"]["gravel_tolerance"]))
    by_range = min(with_bike, key=rng) if with_bike else None
    owner = next((m for m in members if m.get("owner")), members[0])
    no_night = [m["alias"] for m in members if not m["profile"]["night_riding"]]
    unfit = [m["alias"] for m in with_bike if not m["bike"].get("gravel_ok", True)]
    profile = {
        **owner["profile"],
        "max_km_day": by_km["profile"]["max_km_day"],
        "max_hours_day": by_hours["profile"]["max_hours_day"],
        "gravel_tolerance": "ninguna" if unfit else by_gravel["profile"]["gravel_tolerance"],
        "night_riding": not no_night,
    }
    reasons = {
        "km_por_dia": f"{by_km['profile']['max_km_day']:g} km, perfil de {by_km['alias']}",
        "horas_por_dia": f"{by_hours['profile']['max_hours_day']:g} h, perfil de {by_hours['alias']}",
        "ripio": f"motos no aptas para ripio: {', '.join(unfit)}" if unfit else f"tolerancia '{profile['gravel_tolerance']}' de {by_gravel['alias']}",
        "noche": f"no se rueda de noche por {', '.join(no_night)}" if no_night else "todos aceptan rodar de noche",
        "alojamiento": f"preferencia del organizador ({owner['alias']}): {owner['profile']['lodging_pref']}",
    }
    if by_range:
        reasons["autonomia"] = f"{rng(by_range):.0f} km útiles, {by_range['bike']['model']} de {by_range['alias']}"
    others = sorted({m["profile"]["lodging_pref"] for m in members} - {owner["profile"]["lodging_pref"]})
    if others:
        reasons["alojamiento"] += f" (otros prefieren: {', '.join(others)})"
    return {
        "profile": profile,
        "bike": by_range["bike"] if by_range else None,
        "reasons": reasons,
        "members": [{"alias": m["alias"], "moto": m["bike"]["model"] if m.get("bike") else None,
                     "autonomia_util_km": round(rng(m)) if m.get("bike") else None, "km_dia": m["profile"]["max_km_day"]} for m in members],
    }
