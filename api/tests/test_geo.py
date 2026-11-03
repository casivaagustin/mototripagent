from app.geo import cumulative_km, haversine_km, project, sample


def test_haversine_one_degree_latitude():
    assert round(haversine_km((-65, -30), (-65, -31))) == 111


def test_cumulative_scales_to_router_total_and_projects_points():
    coords = [(-65, -30 - i * 0.1) for i in range(11)]
    cum = cumulative_km(coords, total_km=120)
    assert cum[0] == 0 and round(cum[-1]) == 120
    km, off = project(coords, cum, (-64.95, -30.5))  # cerca del vértice 5, ~4.8 km al este
    assert round(km) == 60 and 4 < off < 6
    assert sample(coords, cum, 50)[-1] == coords[-1]


def test_decode_polyline6():
    from app.geo import decode_polyline

    # ejemplo de la doc de Google escalado a precisión 6
    assert decode_polyline("_izlhA~rlgdF_{geC~ywl@_kwzCn`{nI", 6) == [(-120.2, 38.5), (-120.95, 40.7), (-126.453, 43.252)]


def test_near_route_grid_matches_brute_force():
    from app.geo import near_route

    coords = [(-65, -30 - i * 0.01) for i in range(1001)]  # ~1100 km hacia el sur
    cum = cumulative_km(coords)
    pts = [(-65.02, -32.0), (-64.5, -33.0), (-65.0, -40.5)]  # cerca (~2 km), lejos (~47 km), fuera del extremo
    hits = near_route(coords, cum, pts, radius_km=3)
    assert [j for j, _, _ in hits] == [0]
    assert abs(hits[0][1] - 222) < 2 and hits[0][2] < 3
