from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from src.application.common.failure import Failure
from src.application.dto.check_run.responses import CheckRunDetailsDTO, EndpointCheckResultDTO
from src.domain.interfaces.i_check_run_repository import ICheckRunRepository
from src.i18n.keys import Keys


@dataclass(frozen=True)
class GetCheckRunQuery:
    check_run_id: UUID


class GetCheckRunQueryHandler:
    def __init__(self, check_run_repository: ICheckRunRepository) -> None:
        self._check_runs = check_run_repository

    async def handle(self, query: GetCheckRunQuery) -> CheckRunDetailsDTO | Failure:
        check_run = await self._check_runs.get_by_id(query.check_run_id)
        if check_run is None:
            return Failure.not_found(Keys.check_run.not_found)

        return CheckRunDetailsDTO(
            id=check_run.id,
            cron_job_id=check_run.cron_job_id,
            started_at=check_run.started_at,
            finished_at=check_run.finished_at,
            total_count=check_run.total_count,
            healthy_count=check_run.healthy_count,
            corrupted_count=check_run.corrupted_count,
            unreachable_count=check_run.unreachable_count,
            skipped_locked_count=check_run.skipped_locked_count,
            results=[
                EndpointCheckResultDTO(
                    id=r.id,
                    check_run_id=r.check_run_id,
                    endpoint_id=r.endpoint_id,
                    status=r.status,
                    http_status=r.http_status,
                    duration_ms=r.duration_ms,
                    error=r.error,
                    created_at=r.created_at,
                )
                for r in check_run.results
            ],
        )
