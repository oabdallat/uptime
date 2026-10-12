from __future__ import annotations

from dataclasses import dataclass


@dataclass
class MonitoringSettings:
    check_run_retention_days: int = 30
    default_endpoint_timeout_seconds: float = 30.0
