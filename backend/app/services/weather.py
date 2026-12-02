"""Weather inputs for the risk model.

Live mode calls the free Open-Meteo forecast API (no API key) once for all hubs.
If the API is unreachable, or WEATHER_MODE=simulated, a deterministic simulator that
varies smoothly with time is used so the platform keeps working offline / in demos.
"""
from __future__ import annotations

import logging
import math
import time
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Optional

from .routing import Hub

log = logging.getLogger("ner.weather")

IST = timezone(timedelta(hours=5, minutes=30))
OPEN_METEO_URL = "https://api.open-meteo.com/v1/forecast"

# Rough relative wetness of each hub area, used only by the simulator.
WET_BIAS = {"SHL": 1.5, "SLC": 1.3, "GTK": 1.3, "AGT": 1.1, "AZL": 1.2, "GHY": 1.0, "TZP": 1.0, "BMD": 1.1}


@dataclass
class Weather:
    rain_24h: float
    rain_48h_forecast: float
    source: str  # "live" | "simulated"


def parse_open_meteo(payload: dict, now_ist: datetime) -> Weather:
    """Sum the previous 24 h and the next 48 h of hourly precipitation (mm)."""
    times = payload["hourly"]["time"]
    values = [float(v or 0.0) for v in payload["hourly"]["precipitation"]]
    key = now_ist.strftime("%Y-%m-%dT%H:00")
    try:
        idx = times.index(key)
    except ValueError:
        idx = min(len(values) - 1, 24 + now_ist.hour)
    past = values[max(0, idx - 23) : idx + 1]
    future = values[idx + 1 : idx + 49]
    return Weather(round(sum(past), 1), round(sum(future), 1), "live")


def simulate(hub: Hub, now: datetime) -> Weather:
    seed = sum(ord(c) for c in hub.code)
    phase = (seed % 24) / 24.0 * 2 * math.pi
    hours = now.timestamp() / 3600.0
    wet = WET_BIAS.get(hub.code, 0.8)

    def wave(offset_h: float) -> float:
        return 0.5 + 0.5 * math.sin((hours + offset_h) / 18.0 + phase)

    rain24 = max(0.0, 95.0 * wet * wave(0) ** 3 - 3.0)
    rain48 = max(0.0, 150.0 * wet * (0.5 * wave(24) ** 3 + 0.5 * wave(48) ** 3) - 3.0)
    return Weather(round(rain24, 1), round(rain48, 1), "simulated")


class WeatherService:
    def __init__(self, mode: str = "live", ttl_seconds: int = 900):
        self.mode = mode
        self.ttl = ttl_seconds
        self.latest: dict[int, Weather] = {}
        self._fetched_at = 0.0
        self._retry_after = 0.0

    @property
    def source(self) -> str:
        sources = {w.source for w in self.latest.values()}
        return sources.pop() if len(sources) == 1 else ("mixed" if sources else "unknown")

    def get_all(self, hubs: list[Hub]) -> dict[int, Weather]:
        now = time.monotonic()
        ids = {h.id for h in hubs}
        live_ok = self.mode == "live"
        if live_ok and self.latest and now - self._fetched_at < self.ttl and ids <= set(self.latest) and self.source == "live":
            return self.latest
        if live_ok and now >= self._retry_after:
            try:
                self.latest = self._fetch_live(hubs)
                self._fetched_at = now
                return self.latest
            except Exception as exc:
                self._retry_after = now + self.ttl
                log.warning("Live weather unavailable (%s); using simulated data for %ss", exc, self.ttl)
        stamp = datetime.now(IST)
        self.latest = {h.id: simulate(h, stamp) for h in hubs}
        return self.latest

    def _fetch_live(self, hubs: list[Hub]) -> dict[int, Weather]:
        import httpx

        params = {
            "latitude": ",".join(f"{h.lat:.4f}" for h in hubs),
            "longitude": ",".join(f"{h.lng:.4f}" for h in hubs),
            "hourly": "precipitation",
            "past_days": 1,
            "forecast_days": 3,
            "timezone": "Asia/Kolkata",
        }
        resp = httpx.get(OPEN_METEO_URL, params=params, timeout=10.0)
        resp.raise_for_status()
        data = resp.json()
        items = data if isinstance(data, list) else [data]
        if len(items) != len(hubs):
            raise ValueError(f"expected {len(hubs)} locations, got {len(items)}")
        now_ist = datetime.now(IST)
        return {h.id: parse_open_meteo(item, now_ist) for h, item in zip(hubs, items)}

    def for_hub(self, hub_id: int) -> Optional[Weather]:
        return self.latest.get(hub_id)
