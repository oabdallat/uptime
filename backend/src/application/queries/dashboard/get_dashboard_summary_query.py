from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from uuid import UUID

from src.application.dto.check_run.responses import CheckRunListItemDTO
from src.application.dto.dashboard.responses import DashboardSummaryDTO, EndpointUptimeDTO
from src.domain.enums.endpoint_status_enum import EndpointStatusEnum
from src.domain.entities.aggregates.endpoint.endpoint import Endpoint
from src.domain.interfaces.i_check_run_repository import ICheckRunRepository
from src.domain.interfaces.i_cron_job_repository import ICronJobRepository
from src.domain.interfaces.i_endpoint_check_result_repository import (
    EndpointUptimeCounts,
    IEndpointCheckResultRepository,
)
from src.domain.interfaces.i_endpoint_repository import IEndpointRepository
from src.domain.interfaces.i_project_repository import IProjectRepository

_RECENT_CHECK_RUNS_LIMIT = 5
_LATENCY_BUCKETS = 24  # hourly, newest last


@dataclass(frozen=True)
class GetDashboardSummaryQuery:
    pass


class GetDashboardSummaryQueryHandler:
    def __init__(
        self,
        project_repository: IProjectRepository,
        endpoint_repository: IEndpointRepository,
        cron_job_repository: ICronJobRepository,
        check_run_repository: ICheckRunRepository,
        check_result_repository: IEndpointCheckResultRepository,
    ) -> None:
        self._projects = project_repository
        self._endpoints = endpoint_repository
        self._cron_jobs = cron_job_repository
        self._check_runs = check_run_repository
        self._check_results = check_result_repository

    async def handle(self, _query: GetDashboardSummaryQuery) -> DashboardSummaryDTO:
        _, total_projects = await self._projects.list_paginated(1, 1, capability="monitoring")
        active_projects = await self._projects.count_active_monitoring()

        _, total_endpoints = await self._endpoints.list_paginated(1, 1)
        active_endpoints = await self._endpoints.list_active()

        recent_runs, _ = await self._check_runs.list_paginated(1, _RECENT_CHECK_RUNS_LIMIT)

        return DashboardSummaryDTO(
            total_projects=total_projects,
            active_projects=active_projects,
            total_endpoints=total_endpoints,
            healthy_count=sum(1 for e in active_endpoints if e.status == EndpointStatusEnum.HEALTHY),
            corrupted_count=sum(1 for e in active_endpoints if e.status == EndpointStatusEnum.CORRUPTED),
            unreachable_count=sum(
                1 for e in active_endpoints if e.status == EndpointStatusEnum.UNREACHABLE
            ),
            unknown_count=sum(1 for e in active_endpoints if e.status == EndpointStatusEnum.UNKNOWN),
            enabled_cron_jobs=await self._cron_jobs.count_enabled(),
            endpoint_uptime=await self._endpoint_uptime(active_endpoints),
            recent_check_runs=[
                CheckRunListItemDTO(
                    id=cr.id,
                    cron_job_id=cr.cron_job_id,
                    started_at=cr.started_at,
                    finished_at=cr.finished_at,
                    total_count=cr.total_count,
                    healthy_count=cr.healthy_count,
                    corrupted_count=cr.corrupted_count,
                    unreachable_count=cr.unreachable_count,
                    skipped_locked_count=cr.skipped_locked_count,
                )
                for cr in recent_runs
            ],
        )

    async def _endpoint_uptime(self, endpoints: list[Endpoint]) -> list[EndpointUptimeDTO]:
        now = datetime.now(timezone.utc)
        counts = await self._check_results.uptime_counts(now)
        buckets: dict[UUID, list[list[int]]] = {}
        for endpoint_id, hours_ago, total_ms, samples in await self._check_results.hourly_duration_totals(
            now, _LATENCY_BUCKETS
        ):
            if 0 <= hours_ago < _LATENCY_BUCKETS:
                buckets.setdefault(endpoint_id, [[0, 0] for _ in range(_LATENCY_BUCKETS)])[
                    _LATENCY_BUCKETS - 1 - hours_ago
                ] = [total_ms, samples]

        rows = []
        for endpoint in endpoints:
            c = counts.get(endpoint.id)
            endpoint_buckets = buckets.get(endpoint.id, [])
            hourly = [round(total / count) if count else None for total, count in endpoint_buckets]
            total_ms = sum(total for total, _ in endpoint_buckets)
            total_samples = sum(count for _, count in endpoint_buckets)
            rows.append(
                EndpointUptimeDTO(
                    endpoint_id=endpoint.id,
                    name=endpoint.name,
                    uptime_day=_percent(c, "24h"),
                    uptime_week=_percent(c, "7d"),
                    uptime_month=_percent(c, "30d"),
                    avg_latency_ms=round(total_ms / total_samples) if total_samples else None,
                    latency_by_hour=hourly or [None] * _LATENCY_BUCKETS,
                )
            )
        return sorted(rows, key=lambda r: (r.uptime_day is None, r.uptime_day or 0.0, r.name))


def _percent(counts: EndpointUptimeCounts | None, window: str) -> float | None:
    if counts is None:
        return None
    checks, healthy = getattr(counts, f"checks_{window}"), getattr(counts, f"healthy_{window}")
    return round(100 * healthy / checks, 1) if checks else None
