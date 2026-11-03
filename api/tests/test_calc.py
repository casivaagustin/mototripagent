from datetime import date, time

from app.models import Alert, Bike, Plan, RiderProfile
from app.tools.calc import check_fuel_gaps, estimate_costs, split_stages, validate_plan

TENERE = Bike(model="Yamaha Tenere 700", tank_l=16, declared_kml=22)  # útil: 281.6 km
PROFILE = RiderProfile(max_km_day=550, max_hours_day=8)


def make_plan(stages, total_km, alerts=()):
    return Plan(origin="Córdoba", destination="El Chaltén", total_km=total_km, stages=stages, alerts=list(alerts))


def test_useful_range_uses_real_kml_only_with_enough_logs():
    assert round(TENERE.useful_range_km, 1) == 281.6
    assert Bike(model="x", tank_l=10, declared_kml=20, real_kml=10, fuel_logs=2).useful_range_km == 160
    assert Bike(model="x", tank_l=10, declared_kml=20, real_kml=10, fuel_logs=3).useful_range_km == 80


def test_split_stages_respects_km_and_hours():
    stages = split_stages(2700, 30, 550, 8, start_date=date(2026, 12, 1))
    # tope por horas: 8 h * 90 km/h = 720; tope por km: 550 -> 5 etapas de 540
    assert len(stages) == 5
    assert all(s.km <= 550 and s.hours <= 8 for s in stages)
    assert stages[0].from_km == 0 and stages[-1].to_km == 2700
    assert stages[-1].date == date(2026, 12, 5)


def test_split_stages_uses_available_days_and_flags_impossible():
    assert len(split_stages(2700, 30, 550, 8, days=6)) == 6
    assert len(split_stages(3000, 33, 550, 8, days=2)) == 6  # más que days: pedido imposible


def test_split_stages_hours_can_be_the_binding_limit():
    stages = split_stages(1000, 20, 600, 6)  # 50 km/h -> tope 300 km/día
    assert len(stages) == 4 and all(s.hours <= 6 for s in stages)


def test_fuel_gaps_detects_ruta_40_hole():
    gaps = check_fuel_gaps(1000, [200, 450, 800], TENERE.useful_range_km)
    assert [(g.from_km, g.to_km) for g in gaps] == [(450, 800)]
    assert check_fuel_gaps(1000, [200, 450, 700, 900], TENERE.useful_range_km) == []


def test_valid_plan_has_no_violations():
    stages = split_stages(500, 6, 550, 8)
    stages[0].fuel_stops_km = [250]
    stages[0].departure, stages[0].sunset = time(8), time(20)
    assert validate_plan(make_plan(stages, 500), PROFILE, TENERE) == []


def test_validator_catches_each_rule():
    stages = split_stages(1200, 12, 700, 12)  # 2 etapas de 600 km / 6 h
    stages[0].departure, stages[0].sunset = time(15), time(20)  # llega 21:00
    stages[1].from_km = 650  # hueco
    stages[1].gravel_km = 80
    rules = {v.rule for v in validate_plan(make_plan(stages, 1200), RiderProfile(max_km_day=550, max_hours_day=5, gravel_tolerance="ninguna"), TENERE)}
    assert rules == {"km_dia", "horas", "luz", "ripio", "autonomia", "consistencia"}


def test_accepted_gravel_alert_and_night_riding_are_allowed():
    stages = split_stages(300, 4, 550, 8)
    stages[0].fuel_stops_km = [150]
    stages[0].gravel_km = 80
    stages[0].departure, stages[0].sunset = time(18), time(20)
    alert = Alert(type="ripio", severity="warning", stage_index=0, explanation="80 km de ripio", evidence="get_route", accepted=True)
    profile = RiderProfile(max_km_day=550, max_hours_day=8, gravel_tolerance="ninguna", night_riding=True)
    assert validate_plan(make_plan(stages, 300, [alert]), profile, TENERE) == []


def test_jerrycan_closes_fuel_gap():
    stages = split_stages(1000, 12, 550, 8)
    stages[0].fuel_stops_km, stages[1].fuel_stops_km = [200, 450], [800]
    assert {v.rule for v in validate_plan(make_plan(stages, 1000), PROFILE, TENERE)} == {"autonomia"}
    assert validate_plan(make_plan(stages, 1000).model_copy(update={"jerrycan_l": 4}), PROFILE, TENERE) == []


def test_more_stages_than_days_is_a_violation():
    stages = split_stages(500, 6, 550, 8, days=2)
    stages[0].fuel_stops_km = [250]
    plan = make_plan(stages, 500).model_copy(update={"days": 1})
    assert [v.rule for v in validate_plan(plan, PROFILE, TENERE)] == ["dias"]


def test_estimate_costs():
    est = estimate_costs(split_stages(440, 5, 550, 8, days=2), kml=22, fuel_price_l=1500, lodging_per_night=40000)
    assert est.fuel_l == 20
    assert [c.lodging_cost for c in est.stages] == [40000, 0]
    assert est.total == 20 * 1500 + 40000


def test_plan_fuel_stops_greedy_and_leaves_real_gaps():
    from app.tools.calc import plan_fuel_stops

    assert plan_fuel_stops(1000, [100, 250, 300, 500, 560, 780, 900], 282) == [250, 500, 780]
    # hueco real (300 → 700): carga en 300, salta a 700; validate_plan lo marca
    stops = plan_fuel_stops(1000, [200, 300, 700, 900], 282)
    assert stops == [200, 300, 700, 900]
    assert check_fuel_gaps(1000, stops, 282)[0].from_km == 300
    assert plan_fuel_stops(250, [100], 282) == []


def test_trip_progress_signals_and_contradiction():
    from datetime import date as d

    from app.tools.calc import trip_progress

    stages = [{"index": i, "from_km": i * 400, "to_km": (i + 1) * 400, "date": f"2026-12-0{i + 1}"} for i in range(6)]
    # fecha dice etapa 4 (índice 3), ubicación dice etapa 3 (índice 2): contradicción, manda la ubicación
    p = trip_progress(stages, [], 900, d(2026, 12, 4))
    assert p["senales"] == {"ubicacion": 2, "fecha": 3} and p["contradiccion"] and p["etapa_estimada"] == 2
    # la indicación del motero manda siempre
    p = trip_progress(stages, [{"event": "end_stage", "stage_index": 2}], 900, d(2026, 12, 4))
    assert p["etapa_estimada"] == 3 and p["etapas_hechas"] == [0, 1, 2]
    p = trip_progress(stages, [{"event": "start_day", "stage_index": 1}], None, d(2026, 12, 2))
    assert p["etapa_estimada"] == 1 and not p["contradiccion"]
    assert trip_progress(stages, [{"event": "end_stage", "stage_index": 5}], None, d(2026, 12, 6))["terminado"]


def test_group_constraints_strictest_with_reasons():
    from app.tools.calc import group_constraints

    p = lambda km, gravel="sin_problema", night=True: {"max_km_day": km, "max_hours_day": 9, "gravel_tolerance": gravel,  # noqa: E731
                                                       "night_riding": night, "lodging_pref": "hotel", "daily_budget": None}
    juan = {"alias": "Juan", "owner": True, "profile": p(600), "bike": {"model": "GS", "tank_l": 20, "declared_kml": 18}}
    ana = {"alias": "Ana", "profile": {**p(400, "tramos_cortos", False), "lodging_pref": "camping"}, "bike": {"model": "XR 12L", "tank_l": 12, "declared_kml": 25}}
    g = group_constraints([juan, ana])
    assert g["profile"]["max_km_day"] == 400 and g["profile"]["night_riding"] is False
    assert g["profile"]["gravel_tolerance"] == "tramos_cortos" and g["profile"]["lodging_pref"] == "hotel"
    assert g["bike"]["model"] == "XR 12L"  # 12 × 25 × 0,8 = 240 < 20 × 18 × 0,8 = 288
    assert "Ana" in g["reasons"]["km_por_dia"] and "Ana" in g["reasons"]["autonomia"] and "camping" in g["reasons"]["alojamiento"]


def test_riding_hours_by_road_type_and_daylight_with_stops():
    from app.tools.calc import riding_hours, with_stops

    assert riding_hours(300) == 4  # 300 km de asfalto a 75 km/h
    assert riding_hours(300, 80) == 220 / 75 + 80 / 40  # 2,9 h + 2 h de ripio
    assert with_stops(6) == 8  # 1 h de paradas cada 3 h
    # 6 h de manejo saliendo 12:00 → con paradas llega 20:00: con atardecer 19:30 es de noche
    stages = split_stages(450, 6, 550, 8)
    stages[0].fuel_stops_km = [225]
    stages[0].departure, stages[0].sunset = time(12), time(19, 30)
    assert [v.rule for v in validate_plan(make_plan(stages, 450), PROFILE, TENERE)] == ["luz"]
