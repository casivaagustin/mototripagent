"""Open-Meteo: pronóstico por hora y atardecer."""

import datetime as dt

from app import config
from app.clients.cache import fetch

URL = "https://api.open-meteo.com/v1/forecast"
TZ = "America/Argentina/Buenos_Aires"
FORECAST_DAYS = 16


def forecast(lat: float, lon: float, day: dt.date, today: dt.date | None = None) -> dict | None:
    """Clima del día en el punto, o None si está fuera del horizonte del pronóstico."""
    today = today or config.today()
    if not (today <= day < today + dt.timedelta(days=FORECAST_DAYS)):
        return None
    body = fetch("GET", URL, params={
        "latitude": round(lat, 3), "longitude": round(lon, 3), "timezone": TZ,
        "start_date": day.isoformat(), "end_date": day.isoformat(),
        "hourly": "temperature_2m,precipitation,wind_speed_10m,wind_gusts_10m,wind_direction_10m",
        "daily": "sunrise,sunset",
    })
    h = body["hourly"]
    return {
        "sunrise": body["daily"]["sunrise"][0][-5:],
        "sunset": body["daily"]["sunset"][0][-5:],
        "hourly": [
            {"hour": t[-5:], "temp_c": h["temperature_2m"][i], "rain_mm": h["precipitation"][i],
             "wind_kmh": h["wind_speed_10m"][i], "gusts_kmh": h["wind_gusts_10m"][i], "wind_dir": h["wind_direction_10m"][i]}
            for i, t in enumerate(h["time"])
        ],
    }
