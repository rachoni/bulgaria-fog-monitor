"""Open-Meteo visibility and PM2.5 source.

Note: Open-Meteo visibility is a model value, not a ground measurement.
Observation sources (e.g. airport METAR) should be added later to confirm it.
"""

from __future__ import annotations

import logging
import time
from datetime import datetime

import requests

from app.config import (
    HTTP_TIMEOUT_S,
    OPEN_METEO_AIR_QUALITY_URL,
    OPEN_METEO_FORECAST_URL,
)
from app.sources.base import VisibilityReading, VisibilitySource

logger = logging.getLogger(__name__)


def _current_hour_key() -> str:
    """Current UTC hour in the same format Open-Meteo uses, e.g. 2026-11-29T17:00."""
    return datetime.now(datetime.utc).strftime("%Y-%m-%dT%H:00")


def _value_for_current_hour(hourly: dict, variable: str) -> float | None:
    """Pick the value that matches the current hour, or None if unavailable."""
    times = hourly.get("time", [])
    values = hourly.get(variable, [])
    try:
        idx = times.index(_current_hour_key())
    except ValueError:
        return None
    if idx >= len(values) or values[idx] is None:
        return None
    return float(values[idx])


class OpenMeteoSource(VisibilitySource):
    name = "open-meteo"

    def fetch(self, lat: float, lon: float) -> VisibilityReading:
        visibility_m: float | None = None
        error: str | None = None

        try:
            resp = requests.get(
                OPEN_METEO_FORECAST_URL,
                params={
                    "latitude": lat,
                    "longitude": lon,
                    "hourly": "visibility",
                    "forecast_days": 1,
                    "timezone": "UTC",  # makes the hourly timestamps predictable
                },
                timeout=HTTP_TIMEOUT_S,
            )
            resp.raise_for_status()
            visibility_m = _value_for_current_hour(resp.json().get("hourly", {}), "visibility")
            if visibility_m is None:
                error = "Open-Meteo returned no visibility value for the current hour"
        except (requests.RequestException, ValueError) as exc:
            # RequestException: network/HTTP errors; ValueError: invalid JSON or number
            error = f"{type(exc).__name__}: {exc}"
            logger.warning("Open-Meteo visibility request failed: %s", error)

        return VisibilityReading(
            lat=lat,
            lon=lon,
            visibility_m=visibility_m,
            timestamp=time.time(),
            source=self.name,
            pm2_5_ugm3=self._fetch_pm2_5(lat, lon),
            error=error,
        )

    @staticmethod
    def _fetch_pm2_5(lat: float, lon: float) -> float | None:
        """PM2.5 is optional: any failure simply returns None."""
        try:
            resp = requests.get(
                OPEN_METEO_AIR_QUALITY_URL,
                params={
                    "latitude": lat,
                    "longitude": lon,
                    "hourly": "pm2_5",
                    "forecast_days": 1,
                    "timezone": "UTC",
                },
                timeout=HTTP_TIMEOUT_S,
            )
            resp.raise_for_status()
            return _value_for_current_hour(resp.json().get("hourly", {}), "pm2_5")
        except (requests.RequestException, ValueError) as exc:
            logger.warning("Open-Meteo PM2.5 request failed: %s", exc)
            return None