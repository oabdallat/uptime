from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from src.application.dto.check_run.responses import CheckRunListItemDTO
from src.application.dto.paged_response_dto import PagedResponseDTO
from src.domain.interfaces.i_check_run_repository import ICheckRunRepository


@dataclass(frozen=True)
class ListCheckRunsQuery:
    page_no: int = 1
    page_size: int = 20
    cron_job_id: UUID | None = None


class ListCheckRunsQueryHandler:
    def __init__(self, check_run_repository: ICheckRunRepository) -> None:
        self._check_runs = check_run_repository

    async def handle(self, query: ListCheckRunsQuery) -> PagedResponseDTO[CheckRunListItemDTO]:
        check_runs, total = await self._check_runs.list_paginated(
            query.page_no, query.page_size, cron_job_id=query.cron_job_id
        )
        return PagedResponseDTO(
            data=[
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
                for cr in check_runs
            ],
            total_count=total,
            page_no=query.page_no,
            page_size=query.page_size,
        )
