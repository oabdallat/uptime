from __future__ import annotations

from dataclasses import dataclass

from src.application.dto.cron_job.responses import CronJobListItemDTO
from src.application.dto.paged_response_dto import PagedResponseDTO
from src.application.interfaces.i_scheduler_service import ISchedulerService
from src.domain.interfaces.i_cron_job_repository import ICronJobRepository


@dataclass(frozen=True)
class ListCronJobsQuery:
    page_no: int = 1
    page_size: int = 20


class ListCronJobsQueryHandler:
    def __init__(
        self, cron_job_repository: ICronJobRepository, scheduler: ISchedulerService
    ) -> None:
        self._cron_jobs = cron_job_repository
        self._scheduler = scheduler

    async def handle(self, query: ListCronJobsQuery) -> PagedResponseDTO[CronJobListItemDTO]:
        cron_jobs, total = await self._cron_jobs.list_paginated(query.page_no, query.page_size)
        return PagedResponseDTO(
            data=[
                CronJobListItemDTO(
                    id=cron_job.id,
                    name=cron_job.name,
                    trigger_type=cron_job.trigger_type,
                    timezone=cron_job.timezone,
                    scope_type=cron_job.scope_type,
                    project_id=cron_job.project_id,
                    endpoint_count=len(cron_job.endpoints),
                    is_enabled=cron_job.is_enabled,
                    last_run_at=cron_job.last_run_at,
                    next_run_at=self._scheduler.get_next_run_time(cron_job.id),
                    created_at=cron_job.created_at,
                )
                for cron_job in cron_jobs
            ],
            total_count=total,
            page_no=query.page_no,
            page_size=query.page_size,
        )
