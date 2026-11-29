"""Shared test setup.

Thresholds are pinned here so the tests do not depend on a local .env file.
This module is loaded before any test imports app.config.
"""

import os

os.environ["CRITICAL_VISIBILITY_THRESHOLD_METERS"] = "50"
os.environ["HIGH_VISIBILITY_THRESHOLD_METERS"] = "150"
os.environ["MEDIUM_VISIBILITY_THRESHOLD_METERS"] = "500"