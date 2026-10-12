from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from src.application.commands.cron_job.create.create_cron_job_command import to_details_dto
from src.application.common.failure import Failure
from src.application.dto.cron_job.responses import CronJobDetailsDTO
from src.application.interfaces.i_scheduler_service import ISchedulerService
from src.domain.interfaces.i_cron_job_repository import ICronJobRepository
from src.i18n.keys import Keys


@dataclass(frozen=True)
class GetCronJobQuery:
    cron_job_id: UUID


class GetCronJobQueryHandler:
    def __init__(
        self, cron_job_repository: ICronJobRepository, scheduler: ISchedulerService
    ) -> None:
        self._cron_jobs = cron_job_repository
        self._scheduler = scheduler

    async def handle(self, query: GetCronJobQuery) -> CronJobDetailsDTO | Failure:
        cron_job = await self._cron_jobs.get_by_id(query.cron_job_id)
        if cron_job is None:
            return Failure.not_found(Keys.cron_job.not_found)

        return to_details_dto(cron_job, self._scheduler.get_next_run_time(cron_job.id))
