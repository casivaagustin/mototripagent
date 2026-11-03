"""Geometría sobre la ruta: distancias y posiciones en km desde el origen."""

import math
from bisect import bisect_left

Coord = tuple[float, float]  # (lon, lat), como GeoJSON


def haversine_km(a: Coord, b: Coord) -> float:
    lon1, lat1, lon2, lat2 = map(math.radians, (*a, *b))
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    return 6371 * 2 * math.asin(math.sqrt(h))


def cumulative_km(coords: list[Coord], total_km: float | None = None) -> list[float]:
    """Km acumulados por vértice; si se da `total_km` se escala para coincidir con el ruteador."""
    cum = [0.0]
    for a, b in zip(coords, coords[1:]):
        cum.append(cum[-1] + haversine_km(a, b))
    if total_km and cum[-1] > 0:
        f = total_km / cum[-1]
        cum = [c * f for c in cum]
    return cum


def point_at_km(coords: list[Coord], cum: list[float], km: float) -> Coord:
    i = min(max(bisect_left(cum, km), 0), len(coords) - 1)
    return coords[i]


def project(coords: list[Coord], cum: list[float], p: Coord) -> tuple[float, float]:
    """(km sobre la ruta del vértice más cercano, distancia a la ruta en km).

    ponytail: vértice más cercano, O(n); proyectar sobre segmentos si hace falta más precisión.
    """
    i = min(range(len(coords)), key=lambda j: haversine_km(coords[j], p))
    return cum[i], haversine_km(coords[i], p)


def sample(coords: list[Coord], cum: list[float], every_km: float) -> list[Coord]:
    out, next_km = [], 0.0
    for c, k in zip(coords, cum):
        if k >= next_km:
            out.append(c)
            next_km = k + every_km
    if out[-1] != coords[-1]:
        out.append(coords[-1])
    return out


def decode_polyline(s: str, precision: int = 6) -> list[Coord]:
    """Polyline codificada (Valhalla usa precisión 6) → [(lon, lat)]."""
    coords, idx, lat, lon, f = [], 0, 0, 0, 10**precision
    while idx < len(s):
        vals = []
        for _ in range(2):
            shift = result = 0
            while True:
                b = ord(s[idx]) - 63
                idx += 1
                result |= (b & 0x1F) << shift
                shift += 5
                if b < 0x20:
                    break
            vals.append(~(result >> 1) if result & 1 else result >> 1)
        lat += vals[0]
        lon += vals[1]
        coords.append((lon / f, lat / f))
    return coords


def near_route(coords: list[Coord], cum: list[float], points: list[Coord], radius_km: float) -> list[tuple[int, float, float]]:
    """Para cada punto a menos de `radius_km` de la ruta: (índice del punto, km sobre la ruta, distancia).

    Grilla de celdas de 0.1° sobre vértices muestreados cada ~1 km: evita comparar todo contra todo.
    """
    cell = 0.1
    grid: dict[tuple[int, int], list[int]] = {}
    last = -1.0
    for i, (lon, lat) in enumerate(coords):
        if cum[i] - last >= 1 or i == len(coords) - 1:
            grid.setdefault((int(lon // cell), int(lat // cell)), []).append(i)
            last = cum[i]
    reach = int(radius_km / 11) + 1  # 0.1° ≈ 11 km
    out = []
    for j, p in enumerate(points):
        cx, cy = int(p[0] // cell), int(p[1] // cell)
        best = None
        for dx in range(-reach, reach + 1):
            for dy in range(-reach, reach + 1):
                for i in grid.get((cx + dx, cy + dy), ()):
                    d = haversine_km(coords[i], p)
                    if best is None or d < best[1]:
                        best = (i, d)
        if best and best[1] <= radius_km:
            out.append((j, cum[best[0]], best[1]))
    return out
