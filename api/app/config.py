"""Configuración por variables de entorno (ver .env.example)."""

import os
from pathlib import Path

ENV = os.getenv("ENV", "dev")
DATABASE_URL = os.getenv("DATABASE_URL", "postgresql+psycopg://moto:moto@localhost:5442/moto")
SECRET_KEY = (os.getenv("SECRET_KEY") or "dev-only-secret-not-for-production-use")
if ENV == "prod" and SECRET_KEY.startswith("dev-only"):
    raise RuntimeError("definí SECRET_KEY en producción")
# recibe los pedidos de cuenta nueva mientras no haya un usuario administrador (ADR-0023)
ADMIN_EMAIL = os.getenv("ADMIN_EMAIL") or "admin@mototripagent.local"
if ENV == "prod" and ADMIN_EMAIL.endswith(".local"):
    raise RuntimeError("definí ADMIN_EMAIL en producción")
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY", "")
LLM_MODEL = (os.getenv("LLM_MODEL") or "qwen/qwen3-235b-a22b-2507")  # elegido por la evaluación (06-evaluacion)
OVERPASS_URL = os.getenv("OVERPASS_URL") or "https://overpass-api.de/api/interpreter"  # mirror: https://overpass.private.coffee/api/interpreter
CACHE_MODE = (os.getenv("CACHE_MODE") or "cached")  # live | cached | offline (ADR-0009)
# caché de desarrollo; la evaluación usa evals/cache, versionada (ADR-0009)
CACHE_DIR = Path(os.getenv("CACHE_DIR") or Path(__file__).resolve().parents[2] / ".cache")
MAX_TOOL_CALLS = int(os.getenv("MAX_TOOL_CALLS", "25"))

# ponytail: alojamiento por tabla fija; nafta solo como fallback (el precio real sale de Energía, ADR-0021)
FUEL_PRICE_ARS = float((os.getenv("FUEL_PRICE_ARS") or "1500"))
LODGING_ARS = {
    "camping": float(os.getenv("LODGING_CAMPING_ARS", "15000")),
    "hostel": float(os.getenv("LODGING_HOSTEL_ARS", "30000")),
    "hotel": float(os.getenv("LODGING_HOTEL_ARS", "70000")),
}


def today():
    """Fecha "de hoy". La evaluación la fija (EVAL_TODAY) para que el clima de la caché sea reproducible."""
    import datetime as dt

    v = os.getenv("EVAL_TODAY")
    return dt.date.fromisoformat(v) if v else dt.date.today()
