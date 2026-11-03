"""Caché en disco de las APIs externas (ADR-0009). Modo por CACHE_MODE: live | cached | offline."""

import hashlib
import json
import time

import httpx

from app import config


USER_AGENT = "MotoTripAgent/0.1 (TFI ITBA; https://github.com/casivaagustin/mototripagent)"


class ExternalAPIError(Exception):
    pass


_last_call: dict[str, float] = {}


def fetch(method: str, url: str, *, params=None, json_body=None, headers=None, data=None, timeout=60, min_interval_s=0.0, waits=(5, 15)) -> dict:
    """Request JSON con caché. Las headers (API keys) no forman parte de la clave.
    `min_interval_s`: espera entre llamadas reales a la misma URL (políticas de uso de Nominatim/FOSSGIS)."""
    key = hashlib.sha256(json.dumps([method, url, params, json_body, data], sort_keys=True).encode()).hexdigest()
    path = config.CACHE_DIR / f"{key}.json"
    if config.CACHE_MODE != "live" and path.exists():
        return json.loads(path.read_text())
    if config.CACHE_MODE == "offline":
        raise ExternalAPIError(f"sin caché para {method} {url} (modo offline)")
    if min_interval_s:
        time.sleep(max(0.0, _last_call.get(url, 0) + min_interval_s - time.monotonic()))
        _last_call[url] = time.monotonic()
    for wait in (*waits, None):  # reintentos ante errores transitorios (429/5xx, red)
        try:
            r = httpx.request(method, url, params=params, json=json_body, data=data, headers={"User-Agent": USER_AGENT, **(headers or {})}, timeout=timeout)
            if r.status_code not in (429, 502, 503, 504) or wait is None:
                break
        except httpx.TransportError as e:
            if wait is None:
                raise ExternalAPIError(f"{url}: {e}") from e
        time.sleep(wait)
    if r.is_error:
        raise ExternalAPIError(f"{url}: HTTP {r.status_code} {r.text[:200]}")
    body = r.json()
    if isinstance(body, dict) and body.get("remark"):  # Overpass: error en 200, no cachear
        return body
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(body))
    return body
