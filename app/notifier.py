"""Institutional dispatch gateway for fog hazard alerts.

Generates CAP v1.2-compliant JSON payloads and posts them to webhook
URLs configured via environment variables. BG-ALERT payloads respect
the 600-character content limit per Bulgarian regulation.
"""

from __future__ import annotations

import hashlib
import logging
import os
import time
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum

import requests
from dotenv import load_dotenv

from app.engine import LocalHazardReport
from app.risk import RiskLevel

load_dotenv()

logger = logging.getLogger(__name__)

# Timeout for webhook calls, in seconds
WEBHOOK_TIMEOUT_S = 5


class Channel(str, Enum):
    API = "api"
    MUNICIPALITY = "municipality"
    BG_ALERT = "bg_alert"
    PBZN = "pbzn"


WEBHOOK_MAP: dict[Channel, str] = {
    Channel.API: os.getenv("API_ROAD_AGENCY_WEBHOOK", ""),
    Channel.MUNICIPALITY: os.getenv("MUNICIPALITY_DISPATCH_WEBHOOK", ""),
    Channel.BG_ALERT: os.getenv("BG_ALERT_GATEWAY_WEBHOOK", ""),
    Channel.PBZN: os.getenv("FIRE_SAFETY_WEBHOOK", ""),
}


@dataclass
class DispatchRecord:
    dispatch_id: str
    channel: Channel
    severity: str
    visibility_m: float
    payload: dict
    timestamp: float
    success: bool = False
    error: str | None = None


class NotificationGateway:
    def __init__(self) -> None:
        self._log: list[DispatchRecord] = []

    def dispatch(self, report: LocalHazardReport) -> list[DispatchRecord]:
        # Only ORANGE and RED trigger alerts; UNKNOWN never does
        if report.risk_level not in (RiskLevel.RED, RiskLevel.ORANGE):
            return []

        # Defensive: RED/ORANGE always come from a real visibility value
        if report.visibility_m is None:
            return []

        channels = (
            list(Channel) if report.risk_level == RiskLevel.RED
            else [Channel.API, Channel.MUNICIPALITY]
        )

        records: list[DispatchRecord] = []
        for ch in channels:
            payload = self._build_payload(report, ch)
            rec = self._send_webhook(ch, payload, report)
            records.append(rec)

        self._log.extend(records)
        return records

    def _send_webhook(
        self, channel: Channel, payload: dict, report: LocalHazardReport
    ) -> DispatchRecord:
        dispatch_id = hashlib.sha256(
            f"{report.timestamp}:{channel.value}:{uuid.uuid4().hex}".encode()
        ).hexdigest()[:16]
        url = WEBHOOK_MAP.get(channel, "")
        success = False
        error: str | None = None

        if not url:
            error = "webhook URL not configured"
        else:
            try:
                resp = requests.post(url, json=payload, timeout=WEBHOOK_TIMEOUT_S)
                success = resp.status_code < 400
                if not success:
                    error = f"HTTP {resp.status_code}"
            except requests.RequestException as exc:
                # Covers timeouts, connection errors and invalid URLs
                error = f"{type(exc).__name__}: {exc}"

        if error:
            logger.warning("Dispatch %s via %s failed: %s", dispatch_id, channel.value, error)

        return DispatchRecord(
            dispatch_id=dispatch_id, channel=channel,
            severity=report.risk_level.value,
            visibility_m=round(report.visibility_m, 1),
            payload=payload, timestamp=time.time(),
            success=success, error=error,
        )

    def _build_payload(self, report: LocalHazardReport, channel: Channel) -> dict:
        bridge_names = ", ".join({b.road_name for b in report.bridges[:2]})
        return {
            "identifier": f"BG-FOG-{uuid.uuid4().hex[:8]}",
            "sender": "fog-monitor@system.bg",
            "sent": datetime.now(timezone.utc).isoformat(),
            "status": "Actual", "msgType": "Alert", "scope": "Public",
            "info": {
                "category": "Met", "event": "Dense Fog",
                "urgency": "Immediate",
                "severity": "Extreme" if report.risk_level == RiskLevel.RED else "Severe",
                "certainty": "Observed",
                "headline": (
                    f"Гъста мъгла: видимост {report.visibility_m:.0f}м. "
                    f"Dense fog: visibility {report.visibility_m:.0f}m."
                )[:600],
                "area": {
                    "areaDesc": "Local road corridor",
                    "circle": f"{report.user_lat:.5f},{report.user_lon:.5f} 5",
                },
            },
            "_channel": channel.value,
            "_visibility_m": round(report.visibility_m, 1),
            "_risk_level": report.risk_level.value,
            "_bridges": bridge_names or "none",
        }

    @property
    def log(self) -> list[DispatchRecord]:
        return list(self._log)