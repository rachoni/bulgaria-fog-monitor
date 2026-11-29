"""Tests for visibility thresholds and risk escalation."""

from dataclasses import dataclass

import pytest

from app.risk import RiskLevel, apply_risk, escalate, risk_from_visibility


@pytest.mark.parametrize(
    ("visibility_m", "expected"),
    [
        (None, RiskLevel.UNKNOWN),   # missing data must never look safe
        (0, RiskLevel.RED),
        (49.9, RiskLevel.RED),
        (50, RiskLevel.ORANGE),      # boundaries belong to the safer level
        (149.9, RiskLevel.ORANGE),
        (150, RiskLevel.YELLOW),
        (499.9, RiskLevel.YELLOW),
        (500, RiskLevel.NOMINAL),
        (10_000, RiskLevel.NOMINAL),
    ],
)
def test_risk_from_visibility(visibility_m, expected):
    assert risk_from_visibility(visibility_m) == expected


@pytest.mark.parametrize(
    ("level", "expected"),
    [
        (RiskLevel.NOMINAL, RiskLevel.YELLOW),
        (RiskLevel.YELLOW, RiskLevel.ORANGE),
        (RiskLevel.ORANGE, RiskLevel.RED),
        (RiskLevel.RED, RiskLevel.RED),          # cannot go above RED
        (RiskLevel.UNKNOWN, RiskLevel.UNKNOWN),  # unknown stays unknown
    ],
)
def test_escalate(level, expected):
    assert escalate(level) == expected


@dataclass
class _Item:
    """Minimal stand-in for BridgeNode / RoadSegment."""

    risk_level: RiskLevel = RiskLevel.UNKNOWN


def test_apply_risk_bridges_are_one_level_higher():
    bridges, segments = [_Item()], [_Item(), _Item()]
    base = apply_risk(200, bridges, segments)  # 200 m -> YELLOW

    assert base == RiskLevel.YELLOW
    assert all(s.risk_level == RiskLevel.YELLOW for s in segments)
    assert bridges[0].risk_level == RiskLevel.ORANGE


def test_apply_risk_without_data_marks_everything_unknown():
    bridges, segments = [_Item()], [_Item()]
    base = apply_risk(None, bridges, segments)

    assert base == RiskLevel.UNKNOWN
    assert bridges[0].risk_level == RiskLevel.UNKNOWN
    assert segments[0].risk_level == RiskLevel.UNKNOWN