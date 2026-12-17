"""Ruteo sin API key (ADR-0020): Nominatim (geocoding), OSRM (ruta; el servidor público
no tiene tope de distancia) y Valhalla de FOSSGIS (superficie del camino por tramos)."""

from app.clients.cache import ExternalAPIError, fetch
from app.geo import cumulative_km, decode_polyline

NOMINATIM = "https://nominatim.openstreetmap.org/search"
OSRM = "https://router.project-osrm.org/route/v1/driving"
VALHALLA = "https://valhalla1.openstreetmap.de"
TRACE_CHUNK_KM = 300  # el Valhalla público limita la distancia por pedido


SETTLEMENTS = {"city", "town", "village", "hamlet", "locality", "suburb", "neighbourhood"}


def geocode(text: str, near: tuple[float, float] | None = None, radius_deg: float = 4) -> dict:
    """Lugar por nombre. Con `near` (lon, lat) se prefiere el homónimo cercano: hay varias «Mercedes» en el país."""
    base = {"q": text, "countrycodes": "ar", "format": "jsonv2", "limit": 10}
    body = None
    if near:
        lon, lat = near
        box = f"{lon - radius_deg},{lat + radius_deg},{lon + radius_deg},{lat - radius_deg}"
        body = fetch("GET", NOMINATIM, params={**base, "viewbox": box, "bounded": 1}, min_interval_s=1.1)
    if not body:
        body = fetch("GET", NOMINATIM, params=base, min_interval_s=1.1)
    if not body:
        raise ExternalAPIError(f"no encontré '{text}'")
    # «Corrientes» es la ciudad, no la provincia ni una calle: primero lo que sea un pueblo o ciudad
    hit = next((h for h in body if h.get("addresstype") in SETTLEMENTS), body[0])
    return {"name": hit.get("name") or hit["display_name"].split(",")[0], "lat": float(hit["lat"]), "lon": float(hit["lon"])}


def route(points: list[tuple[float, float]]) -> dict:
    """points: [(lon, lat), ...]. Devuelve geometría, km acumulados, horas y tramos de ripio."""
    path = ";".join(f"{lon:.6f},{lat:.6f}" for lon, lat in points)
    body = fetch("GET", f"{OSRM}/{path}", params={"overview": "full", "geometries": "polyline6"}, min_interval_s=1.1)
    if body.get("code") != "Ok":
        raise ExternalAPIError(f"OSRM no encontró ruta: {body.get('message', body.get('code'))}")
    best = body["routes"][0]
    coords = decode_polyline(best["geometry"])
    total_km = best["distance"] / 1000
    cum = cumulative_km(coords, total_km)
    # Valhalla edge_walk no sabe recorrer una vuelta en U (ida y vuelta por el mismo camino): cortamos en cada waypoint
    wps = [w["location"] for w in body.get("waypoints", [])]
    breaks = {i for i, (lon, lat) in enumerate(coords) if any(abs(lon - w[0]) < 1e-5 and abs(lat - w[1]) < 1e-5 for w in wps)}
    return {
        "coords": coords,
        "cum_km": cum,
        "total_km": total_km,
        "total_hours": best["duration"] / 3600,
        "gravel": _unpaved(coords, cum, breaks, unverified := []),
        "surface_unverified": unverified,
    }


def _unpaved(coords, cum, breaks=frozenset(), unverified: list | None = None) -> list[tuple[float, float]]:
    """Tramos sin pavimentar [(desde_km, hasta_km)], vía trace_attributes por pedazos (cortando también en `breaks`).
    Los pedazos que Valhalla no pudo resolver se agregan a `unverified`."""
    gravel: list[tuple[float, float]] = []
    unverified = unverified if unverified is not None else []
    bounds, start = [], 0
    for i, k in enumerate(cum):
        if i > start and (k - cum[start] >= TRACE_CHUNK_KM or i in breaks or i == len(cum) - 1):
            bounds.append((start, i))
            start = i
    for start, end in bounds:
        chunk = coords[start : end + 1]
        try:
            body = fetch("POST", f"{VALHALLA}/trace_attributes", min_interval_s=1.1, timeout=120, json_body={
                "shape": [{"lon": lon, "lat": lat} for lon, lat in chunk],
                "shape_match": "walk_or_snap", "costing": "motorcycle",
                "filters": {"attributes": ["edge.unpaved", "edge.begin_shape_index", "edge.end_shape_index"], "action": "include"},
            })
        except ExternalAPIError:  # la superficie de ese pedazo queda sin verificar; la ruta sigue
            unverified.append((cum[start], cum[end]))
            continue
        for e in body.get("edges", []):
            if not e.get("unpaved"):
                continue
            a = cum[min(start + e["begin_shape_index"], len(cum) - 1)]
            b = cum[min(start + e["end_shape_index"], len(cum) - 1)]
            if gravel and abs(gravel[-1][1] - a) < 0.01:
                gravel[-1] = (gravel[-1][0], b)
            else:
                gravel.append((a, b))
    return gravel
