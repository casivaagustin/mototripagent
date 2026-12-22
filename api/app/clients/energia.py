"""Estaciones de servicio y precios oficiales (Secretaría de Energía, Res. 314/2016, datos.gob.ar).

Fuente base de estaciones (ADR-0021): un CSV nacional, se baja una vez por día y se filtra local.
"""

import csv
import datetime as dt
import functools
import statistics

import httpx

from app import config
from app.clients.cache import USER_AGENT, ExternalAPIError
from app.geo import near_route

# el archivo cambia de nombre y de dirección en cada publicación: la vigente se pide al catálogo
CATALOG = "https://datos.energia.gob.ar/api/3/action/package_show?id=precios-en-surtidor"
TIMEOUT = httpx.Timeout(60, connect=10)  # desde afuera del país el sitio no responde: no trabar el turno del agente
PRODUCTS = {"2": "super", "3": "premium", "19": "gasoil"}


def _path():
    return config.CACHE_DIR / "energia-surtidor.csv"


def csv_url(catalog: dict) -> str:
    """Dirección del CSV de precios vigentes (el paquete trae también los históricos)."""
    for r in catalog["result"]["resources"]:
        if r["name"].lower().startswith("precios en surtidor"):
            return r["url"]
    raise ExternalAPIError("el catálogo de Energía ya no trae los precios en surtidor")


def check(content: bytes) -> None:
    """Un archivo cortado o con otro formato no puede pisar al bueno."""
    rows = list(csv.DictReader(content.decode("utf-8-sig").splitlines()))
    ok = [r for r in rows if r.get("idproducto") in PRODUCTS and r.get("tipohorario") and r.get("precio") and r.get("latitud") and r.get("longitud")]
    if len({r.get("idempresa") for r in ok}) < 3000:  # hay unas 4600 estaciones
        raise ExternalAPIError("el dataset de Energía vino incompleto o cambió de formato")


def download(path) -> None:
    try:
        with httpx.Client(headers={"User-Agent": USER_AGENT}, timeout=TIMEOUT, follow_redirects=True) as c:
            catalog = c.get(CATALOG).raise_for_status().json()
            content = c.get(csv_url(catalog)).raise_for_status().content
        check(content)
    except (httpx.HTTPError, ValueError, KeyError) as e:
        raise ExternalAPIError(f"dataset de Energía: {e}") from e
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_bytes(content)
    tmp.replace(path)


def _download_if_needed():
    path = _path()
    fresh = path.exists() and dt.date.fromtimestamp(path.stat().st_mtime) == dt.date.today()
    if path.exists() and (config.CACHE_MODE != "live" or fresh):
        return
    if config.CACHE_MODE == "offline":
        raise ExternalAPIError("sin caché del dataset de Energía (modo offline)")
    try:
        download(path)
    except ExternalAPIError:
        if not path.exists():  # si hay datos de ayer, mejor eso que nada
            raise


@functools.cache
def _stations(mtime: float) -> list[dict]:
    by_id: dict[str, dict] = {}
    with _path().open(encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            if not row["latitud"] or not row["longitud"]:
                continue
            s = by_id.setdefault(row["idempresa"], {
                "id": f"energia/{row['idempresa']}",
                "name": f"{row['empresabandera'].title()} {row['localidad'].title()}".strip(),
                "address": row["direccion"].title(),
                "town": row["localidad"].title(),
                "province": row["provincia"],
                "lat": float(row["latitud"]),
                "lon": float(row["longitud"]),
                "prices": {},
            })
            product = PRODUCTS.get(row["idproducto"])
            if product and row["tipohorario"] == "Diurno" and row["precio"]:
                s["prices"][product] = float(row["precio"])
    return list(by_id.values())


def stations() -> list[dict]:
    _download_if_needed()
    return _stations(_path().stat().st_mtime)


def along_route(route: dict, radius_km: float = 3) -> list[dict]:
    all_st = stations()
    hits = near_route(route["coords"], route["cum_km"], [(s["lon"], s["lat"]) for s in all_st], radius_km)
    out = [
        {
            "osm_id": s["id"], "name": s["name"], "type": "fuel", "km": round(km, 1), "off_route_km": round(off, 1),
            "lat": s["lat"], "lon": s["lon"], "source": "energia", "price_super": s["prices"].get("super"), "town": s["town"], "province": s.get("province"),
        }
        for j, km, off in hits
        for s in [all_st[j]]
    ]
    return sorted(out, key=lambda p: p["km"])


def median_super_price(pois: list[dict]) -> float | None:
    prices = [p["price_super"] for p in pois if p.get("price_super")]
    return statistics.median(prices) if prices else None
