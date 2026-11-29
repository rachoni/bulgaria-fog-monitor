"""Orchestrates the pipeline: road network + visibility source + risk scoring."""

from __future__ import annotations

import time
from dataclasses import dataclass

from app.geo import BridgeNode, LocalRoadEngine, RoadSegment
from app.risk import RiskLevel, apply_risk
from app.sources.base import VisibilitySource
from app.sources.open_meteo import OpenMeteoSource


@dataclass
class LocalHazardReport:
    user_lat: float
    user_lon: float
    radius_m: int
    visibility_m: float | None  # None when no source could provide data
    risk_level: RiskLevel
    bridges: list[BridgeNode]
    segments: list[RoadSegment]
    timestamp: float
    pm2_5_ugm3: float | None = None
    data_source: str = "open-meteo"
    data_error: str | None = None


class LocalFogEngine:
    def __init__(self, visibility_source: VisibilitySource | None = None) -> None:
        self.roads = LocalRoadEngine()
        # Swappable: later this becomes a list of sources combined by fusion.py
        self.visibility_source = visibility_source or OpenMeteoSource()

    def analyze_location(
        self, lat: float, lon: float, radius_m: int = 5000
    ) -> LocalHazardReport:
        bridges, segments = self.roads.analyze(lat, lon, radius_m)
        reading = self.visibility_source.fetch(lat, lon)
        level = apply_risk(reading.visibility_m, bridges, segments)
        return LocalHazardReport(
            user_lat=lat,
            user_lon=lon,
            radius_m=radius_m,
            visibility_m=reading.visibility_m,
            risk_level=level,
            bridges=bridges,
            segments=segments,
            timestamp=time.time(),
            pm2_5_ugm3=reading.pm2_5_ugm3,
            data_source=reading.source,
            data_error=reading.error,
        )