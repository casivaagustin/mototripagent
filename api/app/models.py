"""Modelos Pydantic compartidos por las tools, el agente y la API.

Las posiciones sobre la ruta se expresan en km desde el origen (`*_km`).
"""

import datetime as dt
from typing import Literal

from pydantic import BaseModel, Field

SAFETY_MARGIN = 0.8  # F-02: autonomía útil = 80% de la teórica
MIN_FUEL_LOGS_FOR_REAL_KML = 3  # F-02: cargas necesarias para usar el consumo real

GravelTolerance = Literal["ninguna", "tramos_cortos", "sin_problema"]


class RiderProfile(BaseModel):
    max_km_day: float = Field(gt=0)
    max_hours_day: float = Field(gt=0)
    gravel_tolerance: GravelTolerance = "tramos_cortos"
    night_riding: bool = False
    lodging_pref: Literal["camping", "hostel", "hotel"] = "hostel"
    daily_budget: float | None = None


class Bike(BaseModel):
    model: str
    tank_l: float = Field(gt=0)
    declared_kml: float = Field(gt=0)
    real_kml: float | None = Field(default=None, gt=0)
    fuel_logs: int = 0
    gravel_ok: bool = True

    @property
    def kml(self) -> float:
        if self.real_kml and self.fuel_logs >= MIN_FUEL_LOGS_FOR_REAL_KML:
            return self.real_kml
        return self.declared_kml

    @property
    def useful_range_km(self) -> float:
        return self.range_with(0)

    def range_with(self, jerrycan_l: float) -> float:
        return (self.tank_l + jerrycan_l) * self.kml * SAFETY_MARGIN


class Alert(BaseModel):
    type: Literal["nafta", "clima", "noche", "ripio", "peligro", "sin_datos"]
    severity: Literal["info", "warning", "critical"]
    stage_index: int | None = None
    explanation: str
    evidence: str  # qué tool la respalda (ADR-0004: sin evidencia no hay alerta)
    options: list[str] = []
    accepted: bool = False


class Stage(BaseModel):
    index: int
    from_name: str = ""
    to_name: str = ""
    from_km: float
    to_km: float
    km: float
    hours: float  # de manejo, sin paradas
    date: dt.date | None = None
    departure: dt.time | None = None
    sunset: dt.time | None = None
    gravel_km: float = 0
    fuel_stops_km: list[float] = []  # posiciones absolutas sobre la ruta
    fuel_stop_names: list[str] = []  # pueblo o estación de cada carga (mismo orden)
    recommendations: dict[str, list[dict]] = Field(default_factory=dict)
    weather: dict | None = None  # resumen de get_weather para la ventana de manejo


class Plan(BaseModel):
    origin: str
    destination: str
    start_date: dt.date | None = None
    total_km: float
    stages: list[Stage]
    alerts: list[Alert] = []
    jerrycan_l: float = Field(default=0, ge=0)  # bidón: suma autonomía en todo el viaje
    days: int | None = None  # días que pidió el motero


class FuelGap(BaseModel):
    from_km: float
    to_km: float
    km: float
    excess_km: float


class Violation(BaseModel):
    rule: Literal["km_dia", "horas", "autonomia", "luz", "ripio", "consistencia", "dias"]
    stage_index: int | None = None
    detail: str


class StageCost(BaseModel):
    stage_index: int
    fuel_l: float
    fuel_cost: float
    lodging_cost: float
    total: float


class CostEstimate(BaseModel):
    stages: list[StageCost]
    fuel_l: float
    total: float
