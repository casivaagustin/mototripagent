"""Overpass (OSM): estaciones de servicio y alojamiento cerca de la ruta."""

from app import config
from app.clients.cache import ExternalAPIError, fetch
from app.geo import near_route

URL = config.OVERPASS_URL
FILTERS = {
    "nafta": ['nwr["amenity"="fuel"]'],
    "alojamiento": ['nwr["tourism"~"^(hotel|hostel|motel|guest_house|camp_site)$"]'],
}


CHUNK_KM = 150  # bbox chicas: con consultas pesadas Overpass devuelve 0 elementos sin avisar


def along_route(route: dict, kind: str, radius_km: float = 3) -> list[dict]:
    coords, cum = route["coords"], route["cum_km"]
    found: dict[str, dict] = {}
    start = 0
    for i, k in enumerate(cum):
        if k - cum[start] < CHUNK_KM and i < len(cum) - 1:
            continue
        seg = coords[start : i + 1]
        start = i
        # bbox del tramo + radio (≈ 1° = 111 km): barato para Overpass; el filtro fino por distancia es local
        pad = radius_km / 111 * 1.5
        bbox = f"{min(c[1] for c in seg) - pad:.4f},{min(c[0] for c in seg) - pad:.4f},{max(c[1] for c in seg) + pad:.4f},{max(c[0] for c in seg) + pad:.4f}"
        q = "".join(f"{f}({bbox});" for f in FILTERS[kind])
        body = fetch("POST", URL, data={"data": f"[out:json][timeout:50];({q});out center tags;"}, timeout=60, min_interval_s=1.0, waits=(5,))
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
            "type": tags.get("tourism") or tags.get("amenity"),
            "km": round(km, 1),
            "off_route_km": round(off, 1),
            "lat": lat,
            "lon": lon,
            "source": "osm",
        })
    return sorted(out, key=lambda p: p["km"])
