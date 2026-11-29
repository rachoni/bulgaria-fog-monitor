"""Risk levels and visibility thresholds.

This module must not import from app.geo, to avoid circular imports.
"""

from __future__ import annotations

from collections.abc import Iterable
from enum import Enum
from typing import Any

from app.config import VIS_CRITICAL_M, VIS_HIGH_M, VIS_MEDIUM_M


class RiskLevel(str, Enum):
    UNKNOWN = "unknown"  # no usable data: must never be shown as "safe"
    NOMINAL = "nominal"
    YELLOW = "yellow"
    ORANGE = "orange"
    RED = "red"


# Ordered scale used when escalating (UNKNOWN is deliberately not part of it)
_SCALE = [RiskLevel.NOMINAL, RiskLevel.YELLOW, RiskLevel.ORANGE, RiskLevel.RED]


def risk_from_visibility(visibility_m: float | None) -> RiskLevel:
    """Map a visibility value in meters to a risk level."""
    if visibility_m is None:
        return RiskLevel.UNKNOWN
    if visibility_m < VIS_CRITICAL_M:
        return RiskLevel.RED
    if visibility_m < VIS_HIGH_M:
        return RiskLevel.ORANGE
    if visibility_m < VIS_MEDIUM_M:
        return RiskLevel.YELLOW
    return RiskLevel.NOMINAL


def escalate(level: RiskLevel) -> RiskLevel:
    """Raise the level by one step (bridges over rivers are more fog-prone)."""
    if level not in _SCALE:
        return level  # UNKNOWN stays UNKNOWN
    return _SCALE[min(_SCALE.index(level) + 1, len(_SCALE) - 1)]


def apply_risk(
    visibility_m: float | None,
    bridges: Iterable[Any],
    segments: Iterable[Any],
) -> RiskLevel:
    """Set risk_level on every bridge and segment, return the base level.

    Bridges and segments only need a mutable `risk_level` attribute.
    """
    base_level = risk_from_visibility(visibility_m)
    for bridge in bridges:
        bridge.risk_level = escalate(base_level)
    for segment in segments:
        segment.risk_level = base_level
    return base_level