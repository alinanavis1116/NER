"""Turns weather + terrain + field incidents into live corridor state (pure, no database).

Pipeline per corridor:
  1. build the model feature vector (rain from both end hubs, terrain, asset condition,
     recent incidents, monsoon flag);
  2. predict 24 h disruption probability and top SHAP factors;
  3. apply confirmed field incidents (severe = blocked, moderate = risk floor);
  4. derive status and a travel-time delay factor used by routing.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Callable, Optional

import numpy as np

from ..ml.risk_model import FEATURE_CAUSE
from .routing import STATUS_AT_RISK, STATUS_BLOCKED, STATUS_HIGH, STATUS_OPEN
from .weather import Weather

AT_RISK_THRESHOLD = 0.30
HIGH_RISK_THRESHOLD = 0.60
BLOCK_SEVERITY = 4  # unresolved incident of this severity (1-5) or more closes the corridor
RECENT_WINDOW_H = 72
MAX_DELAY_FACTOR = 4.0

Predictor = Callable[[np.ndarray], tuple[np.ndarray, list[list[dict]]]]


@dataclass
class CorridorStatic:
    id: int
    code: str
    name: str
    u: int
    v: int
    slope_deg: float
    landslide_susceptibility: float
    flood_prone: bool
    road_condition: float
    bridge_condition: float
    traffic_index: float


@dataclass
class IncidentInfo:
    corridor_id: Optional[int]
    type: str
    severity: int
    resolved: bool
    reported_at: datetime


@dataclass
class CorridorState:
    risk: float
    status: str
    delay_factor: float
    cause: Optional[str]
    factors: list = field(default_factory=list)
    rain_24h: float = 0.0
    rain_48h_forecast: float = 0.0


def monsoon_flag(now: datetime) -> float:
    return 1.0 if now.month in (6, 7, 8, 9) else 0.0


def _aware(dt: datetime) -> datetime:
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)


def build_features(c: CorridorStatic, wu: Weather, wv: Weather, recent: int, monsoon: float) -> list[float]:
    """Order must match ml.risk_model.FEATURES."""
    return [
        (wu.rain_24h + wv.rain_24h) / 2.0,
        (wu.rain_48h_forecast + wv.rain_48h_forecast) / 2.0,
        c.slope_deg,
        c.landslide_susceptibility,
        1.0 if c.flood_prone else 0.0,
        c.road_condition,
        c.bridge_condition,
        c.traffic_index,
        float(min(recent, 6)),
        monsoon,
    ]


def status_for(risk: float) -> str:
    if risk >= HIGH_RISK_THRESHOLD:
        return STATUS_HIGH
    if risk >= AT_RISK_THRESHOLD:
        return STATUS_AT_RISK
    return STATUS_OPEN


def incident_effect(open_incidents: list[IncidentInfo]) -> tuple[float, bool, Optional[str], int]:
    """(risk floor, blocked, cause, max severity) implied by unresolved incidents."""
    if not open_incidents:
        return 0.0, False, None, 0
    top = max(open_incidents, key=lambda i: i.severity)
    if top.severity >= BLOCK_SEVERITY:
        return 0.97, True, top.type, top.severity
    if top.severity == 3:
        return 0.65, False, top.type, 3
    if top.severity == 2:
        return 0.35, False, top.type, 2
    return 0.0, False, None, top.severity


def delay_for(risk: float, blocked: bool, max_severity: int) -> float:
    if blocked:
        return MAX_DELAY_FACTOR
    extra = 0.1 * max(0, min(max_severity, 3) - 1)
    return round(min(MAX_DELAY_FACTOR, 1.0 + 1.2 * risk**2 + extra), 3)


def cause_from_factors(factors: list[dict]) -> str:
    for f in factors:
        if f.get("impact", 0.0) > 0:
            return FEATURE_CAUSE.get(f["feature"], "weather_terrain")
    return "weather_terrain"


def evaluate_corridors(
    predict: Predictor,
    statics: list[CorridorStatic],
    weather: dict[int, Weather],
    incidents: list[IncidentInfo],
    now: datetime,
) -> dict[int, CorridorState]:
    if not statics:
        return {}
    now = _aware(now)
    cutoff = now - timedelta(hours=RECENT_WINDOW_H)
    none = Weather(0.0, 0.0, "unknown")

    recent: dict[int, int] = {}
    open_by_corridor: dict[int, list[IncidentInfo]] = {}
    for inc in incidents:
        if inc.corridor_id is None:
            continue
        if _aware(inc.reported_at) >= cutoff:
            recent[inc.corridor_id] = recent.get(inc.corridor_id, 0) + 1
        if not inc.resolved:
            open_by_corridor.setdefault(inc.corridor_id, []).append(inc)

    monsoon = monsoon_flag(now)
    rows = [
        build_features(c, weather.get(c.u, none), weather.get(c.v, none), recent.get(c.id, 0), monsoon)
        for c in statics
    ]
    X = np.array(rows, dtype=float)
    probs, factor_lists = predict(X)

    out: dict[int, CorridorState] = {}
    for i, c in enumerate(statics):
        model_risk = float(probs[i])
        floor, blocked, inc_cause, max_sev = incident_effect(open_by_corridor.get(c.id, []))
        risk = max(model_risk, floor)
        status = STATUS_BLOCKED if blocked else status_for(risk)
        factors = list(factor_lists[i])
        if blocked or floor > model_risk:
            cause: Optional[str] = inc_cause
        elif risk >= AT_RISK_THRESHOLD:
            cause = cause_from_factors(factors)
        else:
            cause = None
        out[c.id] = CorridorState(
            risk=round(risk, 3),
            status=status,
            delay_factor=delay_for(risk, blocked, max_sev),
            cause=cause,
            factors=factors,
            rain_24h=round(float(rows[i][0]), 1),
            rain_48h_forecast=round(float(rows[i][1]), 1),
        )
    return out
