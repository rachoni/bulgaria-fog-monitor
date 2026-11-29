"""Central configuration, read once from environment variables (.env)."""

import os

from dotenv import load_dotenv

load_dotenv()

# Visibility thresholds in meters: below each value the risk level rises
VIS_CRITICAL_M: float = float(os.getenv("CRITICAL_VISIBILITY_THRESHOLD_METERS", "50"))
VIS_HIGH_M: float = float(os.getenv("HIGH_VISIBILITY_THRESHOLD_METERS", "150"))
VIS_MEDIUM_M: float = float(os.getenv("MEDIUM_VISIBILITY_THRESHOLD_METERS", "500"))

# External APIs
OPEN_METEO_FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
OPEN_METEO_AIR_QUALITY_URL = "https://air-quality-api.open-meteo.com/v1/air-quality"

# Network timeout for outgoing HTTP requests, in seconds
HTTP_TIMEOUT_S: float = float(os.getenv("HTTP_TIMEOUT_SECONDS", "15"))