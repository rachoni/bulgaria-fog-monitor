"""Common interface for all visibility data sources."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass
class VisibilityReading:
    lat: float
    lon: float
    visibility_m: float | None  # None means "no usable data"
    timestamp: float
    source: str
    pm2_5_ugm3: float | None = None
    error: str | None = None  # human-readable reason when data is missing


class VisibilitySource(ABC):
    """Every source (Open-Meteo, METAR, METER.AC...) implements fetch()."""

    name: str = "unknown"

    @abstractmethod
    def fetch(self, lat: float, lon: float) -> VisibilityReading:
        """Return a reading. Must not raise: report problems via `error`."""