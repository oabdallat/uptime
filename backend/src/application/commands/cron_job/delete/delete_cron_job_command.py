from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from src.application.common.failure import Failure
from src.application.interfaces.i_scheduler_service import ISchedulerService
from src.domain.interfaces.i_cron_job_repository import ICronJobRepository
from src.i18n.keys import Keys


@dataclass(frozen=True)
class DeleteCronJobCommand:
    cron_job_id: UUID


class DeleteCronJobCommandHandler:
    def __init__(
        self, cron_job_repository: ICronJobRepository, scheduler: ISchedulerService
    ) -> None:
        self._cron_jobs = cron_job_repository
        self._scheduler = scheduler

    async def handle(self, command: DeleteCronJobCommand) -> None | Failure:
        cron_job = await self._cron_jobs.get_by_id(command.cron_job_id)
        if cron_job is None:
            return Failure.not_found(Keys.cron_job.not_found)

        cron_job.soft_delete()
        await self._cron_jobs.save(cron_job)
        self._scheduler.remove_job(cron_job.id)
        return None
