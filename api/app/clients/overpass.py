"""Overpass (OSM): puntos de interés y servicios cerca de la ruta."""

import time

from app import config
from app.clients.cache import ExternalAPIError, fetch
from app.geo import near_route

URL = config.OVERPASS_URL
FILTERS = {
    "nafta": ['nwr["amenity"="fuel"]'],
    "alojamiento": ['nwr["tourism"~"^(hotel|hostel|motel|guest_house|apartment|chalet|alpine_hut)$"]'],
    "camping": ['nwr["tourism"~"^(camp_site|caravan_site)$"]'],
    "comida": ['nwr["amenity"~"^(restaurant|cafe|fast_food|food_court)$"]'],
    "turistico": [
        'nwr["tourism"~"^(attraction|viewpoint|museum|gallery|zoo|theme_park|aquarium)$"]',
        'nwr["historic"~"^(monument|memorial|castle|ruins|archaeological_site|fort)$"]',
        'nwr["natural"~"^(waterfall|peak|cave_entrance|hot_spring)$"]',
    ],
}


CHUNK_KM = 150  # bbox chicas: con consultas pesadas Overpass devuelve 0 elementos sin avisar


# Overpass es complemento (ADR-0021): nunca puede trabar un turno del agente.
# Presupuesto total por consulta; si se pasa o falla, circuito abierto por un rato.
BUDGET_S = 45
COOLDOWN_S = 600
_down_until = 0.0


def along_route(route: dict, kind: str, radius_km: float = 3) -> list[dict]:
    global _down_until
    if time.monotonic() < _down_until:
        raise ExternalAPIError("Overpass no responde (se reintenta en unos minutos)")
    try:
        return _along_route(route, kind, radius_km)
    except ExternalAPIError:
        _down_until = time.monotonic() + COOLDOWN_S
        raise


def _along_route(route: dict, kind: str, radius_km: float) -> list[dict]:
    coords, cum = route["coords"], route["cum_km"]
    found: dict[str, dict] = {}
    start, t0 = 0, time.monotonic()
    for i, k in enumerate(cum):
        if k - cum[start] < CHUNK_KM and i < len(cum) - 1:
            continue
        if time.monotonic() - t0 > BUDGET_S:  # lo ya consultado queda en caché para la próxima
            raise ExternalAPIError("Overpass demasiado lento")
        seg = coords[start : i + 1]
        start = i
        # bbox del tramo + radio (≈ 1° = 111 km): barato para Overpass; el filtro fino por distancia es local
        pad = radius_km / 111 * 1.5
        bbox = f"{min(c[1] for c in seg) - pad:.4f},{min(c[0] for c in seg) - pad:.4f},{max(c[1] for c in seg) + pad:.4f},{max(c[0] for c in seg) + pad:.4f}"
        q = "".join(f"{f}({bbox});" for f in FILTERS[kind])
        body = fetch("POST", URL, data={"data": f"[out:json][timeout:25];({q});out center tags;"}, timeout=30, min_interval_s=1.0, waits=())
        if body.get("remark"):
            raise ExternalAPIError(f"Overpass: {body['remark']}")
        for el in body.get("elements", []):
            found[f"{el['type']}/{el['id']}"] = el
    els = [e for e in found.values() if (e.get("lat") or e.get("center", {}).get("lat")) is not None]
    pts = [(e.get("lon") or e["center"]["lon"], e.get("lat") or e["center"]["lat"]) for e in els]
    out = []
    for j, km, off in near_route(coords, cum, pts, radius_km):
        el, (lon, lat) = els[j], pts[j]
        tags = el.get("tags", {})
        out.append({
            "osm_id": f"{el['type']}/{el['id']}",
            "name": tags.get("name") or tags.get("brand") or ("Estación" if kind == "nafta" else "Alojamiento"),
            "type": tags.get("tourism") or tags.get("amenity") or tags.get("historic") or tags.get("natural"),
            "km": round(km, 1),
            "off_route_km": round(off, 1),
            "lat": lat,
            "lon": lon,
            "source": "osm",
        })
    return sorted(out, key=lambda p: p["km"])
