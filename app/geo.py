"""Road network and bridge detection around a point (OSMnx).

Responsibilities:
1. Fetch the local road graph via OSMnx.
2. Detect road-river intersections and flag them as bridge nodes.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass

import geopandas as gpd
import osmnx as ox
from shapely.geometry import LineString
from shapely.ops import unary_union

from app.risk import RiskLevel

logger = logging.getLogger(__name__)


@dataclass
class BridgeNode:
    bridge_id: str
    lat: float
    lon: float
    road_name: str
    river_name: str
    risk_level: RiskLevel = RiskLevel.UNKNOWN  # set later by risk.apply_risk


@dataclass
class RoadSegment:
    segment_id: str
    road_name: str
    highway_type: str
    geometry: LineString
    risk_level: RiskLevel = RiskLevel.UNKNOWN  # set later by risk.apply_risk


class LocalRoadEngine:
    """Fetches and analyzes the road network around given coordinates."""

    def __init__(self) -> None:
        # In-memory cache keyed by rounded coordinates and radius
        self._cache: dict[str, tuple[list[BridgeNode], list[RoadSegment]]] = {}

    def analyze(
        self, lat: float, lon: float, radius_m: int = 5000
    ) -> tuple[list[BridgeNode], list[RoadSegment]]:
        cache_key = f"{lat:.4f}:{lon:.4f}:{radius_m}"
        if cache_key in self._cache:
            return self._cache[cache_key]

        edges = self._fetch_edges(lat, lon, radius_m)
        river_union = self._fetch_river_union(lat, lon, radius_m)
        bridges = self._find_bridges(edges, river_union)
        segments = self._build_segments(edges)

        self._cache[cache_key] = (bridges, segments)
        return bridges, segments

    @staticmethod
    def _fetch_edges(lat: float, lon: float, radius_m: int) -> gpd.GeoDataFrame:
        try:
            graph = ox.graph_from_point(
                (lat, lon), dist=radius_m, network_type="drive", simplify=True
            )
            _, edges = ox.graph_to_gdfs(graph)
            return edges.reset_index()
        except Exception as exc:  # noqa: BLE001  # pylint: disable=broad-exception-caught
            # OSMnx raises many exception types (network, parsing, empty result,
            # version-specific errors). Missing road data must not crash the
            # analysis, so we log it and continue with an empty result.
            logger.warning("OSMnx road graph request failed: %s", exc)
            return gpd.GeoDataFrame()

    @staticmethod
    def _fetch_river_union(lat: float, lon: float, radius_m: int):
        try:
            waterways = ox.features_from_point(
                (lat, lon),
                dist=radius_m,
                tags={"waterway": ["river", "stream", "canal"]},
            )
            river_lines = waterways[
                waterways.geometry.type.isin(["LineString", "MultiLineString"])
            ]
            if river_lines.empty:
                return None
            return unary_union(river_lines.geometry.tolist())
        except Exception as exc:  # noqa: BLE001  # pylint: disable=broad-exception-caught
            # Same reasoning as above: no waterway data simply means no bridges
            logger.warning("OSMnx waterway request failed: %s", exc)
            return None

    @staticmethod
    def _find_bridges(edges: gpd.GeoDataFrame, river_union) -> list[BridgeNode]:
        bridges: list[BridgeNode] = []
        if river_union is None or edges.empty:
            return bridges
        for _, row in edges.iterrows():
            geom = row.geometry
            if geom is None or not geom.intersects(river_union):
                continue
            intersection = geom.intersection(river_union)
            if intersection.is_empty:
                continue
            point = intersection.centroid
            bridges.append(
                BridgeNode(
                    bridge_id=f"BR-{len(bridges):04d}",
                    lat=point.y,
                    lon=point.x,
                    road_name=str(row.get("name", "unnamed road")),
                    river_name="waterway",
                )
            )
        return bridges

    @staticmethod
    def _build_segments(edges: gpd.GeoDataFrame) -> list[RoadSegment]:
        segments: list[RoadSegment] = []
        for idx, row in edges.iterrows():
            geom = row.geometry
            if geom is None:
                continue
            segments.append(
                RoadSegment(
                    segment_id=f"SEG-{idx}",
                    road_name=str(row.get("name", "unnamed")),
                    highway_type=str(row.get("highway", "unknown")),
                    geometry=geom,
                )
            )
        return segments