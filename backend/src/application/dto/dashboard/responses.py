from uuid import UUID

from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel

from src.application.dto.check_run.responses import CheckRunListItemDTO


class EndpointUptimeDTO(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)

    endpoint_id: UUID
    name: str
    uptime_day: float | None
    uptime_week: float | None
    uptime_month: float | None
    avg_latency_ms: int | None
    latency_by_hour: list[int | None]


class DashboardSummaryDTO(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)

    total_projects: int
    active_projects: int
    total_endpoints: int
    healthy_count: int
    corrupted_count: int
    unreachable_count: int
    unknown_count: int
    enabled_cron_jobs: int
    recent_check_runs: list[CheckRunListItemDTO]
    endpoint_uptime: list[EndpointUptimeDTO]
