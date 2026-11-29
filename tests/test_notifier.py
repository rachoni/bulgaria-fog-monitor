"""Tests for dispatch rules in the notification gateway."""

import time

import pytest

from app import notifier
from app.engine import LocalHazardReport
from app.notifier import Channel, NotificationGateway
from app.risk import RiskLevel


class _FakeResponse:
    status_code = 200


def _report(level: RiskLevel, visibility_m: float | None) -> LocalHazardReport:
    return LocalHazardReport(
        user_lat=42.0,
        user_lon=25.0,
        radius_m=5000,
        visibility_m=visibility_m,
        risk_level=level,
        bridges=[],
        segments=[],
        timestamp=time.time(),
    )


@pytest.fixture
def posted(monkeypatch):
    """Fake webhook URLs and capture every POST instead of sending it."""
    monkeypatch.setattr(
        notifier, "WEBHOOK_MAP", {ch: f"http://test/{ch.value}" for ch in Channel}
    )
    calls = []

    def fake_post(url, json, timeout):
        calls.append(url)
        return _FakeResponse()

    monkeypatch.setattr(notifier.requests, "post", fake_post)
    return calls


@pytest.mark.parametrize("level", [RiskLevel.UNKNOWN, RiskLevel.NOMINAL, RiskLevel.YELLOW])
def test_no_alert_below_orange(posted, level):
    records = NotificationGateway().dispatch(_report(level, 800.0))

    assert records == []
    assert posted == []


def test_orange_notifies_two_channels(posted):
    records = NotificationGateway().dispatch(_report(RiskLevel.ORANGE, 100.0))

    assert {r.channel for r in records} == {Channel.API, Channel.MUNICIPALITY}
    assert len(posted) == 2


def test_red_notifies_all_channels(posted):
    records = NotificationGateway().dispatch(_report(RiskLevel.RED, 20.0))

    assert len(records) == len(Channel)
    assert all(r.success for r in records)


def test_missing_webhook_url_is_reported_as_error(monkeypatch):
    monkeypatch.setattr(notifier, "WEBHOOK_MAP", {ch: "" for ch in Channel})
    records = NotificationGateway().dispatch(_report(RiskLevel.RED, 20.0))

    assert all(not r.success for r in records)
    assert all(r.error == "webhook URL not configured" for r in records)


def test_headline_contains_visibility(posted):
    records = NotificationGateway().dispatch(_report(RiskLevel.RED, 35.0))

    assert "35" in records[0].payload["info"]["headline"]