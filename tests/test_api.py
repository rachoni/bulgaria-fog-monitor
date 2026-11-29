"""API tests with a stubbed engine, so no network or OSMnx calls are made."""

import time

from fastapi.testclient import TestClient
from shapely.geometry import LineString

from app import main
from app.engine import LocalHazardReport
from app.geo import RoadSegment
from app.risk import RiskLevel

client = TestClient(main.app)


def _unknown_report() -> LocalHazardReport:
    segment = RoadSegment(
        segment_id="SEG-0",
        road_name="Test road",
        highway_type="primary",
        geometry=LineString([(25.0, 42.0), (25.1, 42.1)]),
    )
    return LocalHazardReport(
        user_lat=42.0,
        user_lon=25.0,
        radius_m=5000,
        visibility_m=None,
        risk_level=RiskLevel.UNKNOWN,
        bridges=[],
        segments=[segment],
        timestamp=time.time(),
        data_error="Open-Meteo unreachable",
    )


def test_health():
    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_local_hazards_with_missing_data(monkeypatch):
    monkeypatch.setattr(main._engine, "analyze_location", lambda lat, lon, radius_m: _unknown_report())
    response = client.get("/api/local-hazards", params={"lat": 42.0, "lon": 25.0})
    body = response.json()

    assert response.status_code == 200
    assert body["visibility_m"] is None
    assert body["risk_level"] == "unknown"
    assert body["data_error"] == "Open-Meteo unreachable"


def test_dispatch_is_skipped_when_risk_is_unknown(monkeypatch):
    monkeypatch.setattr(main._engine, "analyze_location", lambda lat, lon, radius_m: _unknown_report())
    response = client.post("/api/dispatch-alert", json={"lat": 42.0, "lon": 25.0})

    assert response.status_code == 200
    assert response.json()["dispatched"] == 0


def test_invalid_coordinates_are_rejected():
    response = client.get("/api/local-hazards", params={"lat": 999, "lon": 25.0})

    assert response.status_code == 422