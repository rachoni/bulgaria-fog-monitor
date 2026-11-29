"""Tests for the Open-Meteo source, with all HTTP calls faked."""

import requests

from app.sources import open_meteo
from app.sources.open_meteo import OpenMeteoSource, _value_for_current_hour

HOURS = [f"2026-11-29T{h:02d}:00" for h in range(24)]


class _FakeResponse:
    def __init__(self, payload):
        self._payload = payload

    def raise_for_status(self):
        return None

    def json(self):
        return self._payload


def test_picks_value_of_current_hour_not_last_hour(monkeypatch):
    # Regression test: the old code used the LAST value of the day (23:00)
    monkeypatch.setattr(open_meteo, "_current_hour_key", lambda: "2026-11-29T17:00")
    hourly = {"time": HOURS, "visibility": [float(h) for h in range(24)]}

    assert _value_for_current_hour(hourly, "visibility") == 17.0


def test_returns_none_when_hour_is_missing(monkeypatch):
    monkeypatch.setattr(open_meteo, "_current_hour_key", lambda: "2030-01-01T00:00")
    hourly = {"time": HOURS, "visibility": [100.0] * 24}

    assert _value_for_current_hour(hourly, "visibility") is None


def test_returns_none_when_value_is_null(monkeypatch):
    monkeypatch.setattr(open_meteo, "_current_hour_key", lambda: "2026-11-29T05:00")
    values = [100.0] * 24
    values[5] = None
    hourly = {"time": HOURS, "visibility": values}

    assert _value_for_current_hour(hourly, "visibility") is None


def test_fetch_success(monkeypatch):
    monkeypatch.setattr(open_meteo, "_current_hour_key", lambda: "2026-11-29T17:00")

    def fake_get(url, params, timeout):
        variable = params["hourly"]
        return _FakeResponse({"hourly": {"time": HOURS, variable: [42.0] * 24}})

    monkeypatch.setattr(open_meteo.requests, "get", fake_get)
    reading = OpenMeteoSource().fetch(42.0, 25.0)

    assert reading.visibility_m == 42.0
    assert reading.pm2_5_ugm3 == 42.0
    assert reading.error is None


def test_fetch_failure_reports_no_data_instead_of_safe_value(monkeypatch):
    # Regression test: the old code returned 10 000 m ("all clear") on failure
    def fake_get(url, params, timeout):
        raise requests.ConnectionError("network down")

    monkeypatch.setattr(open_meteo.requests, "get", fake_get)
    reading = OpenMeteoSource().fetch(42.0, 25.0)

    assert reading.visibility_m is None
    assert reading.pm2_5_ugm3 is None
    assert "ConnectionError" in reading.error