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
class SetCronJobEnabledCommand:
    cron_job_id: UUID
    is_enabled: bool


class SetCronJobEnabledCommandHandler:
    def __init__(
        self, cron_job_repository: ICronJobRepository, scheduler: ISchedulerService
    ) -> None:
        self._cron_jobs = cron_job_repository
        self._scheduler = scheduler

    async def handle(self, command: SetCronJobEnabledCommand) -> CronJobDetailsDTO | Failure:
        cron_job = await self._cron_jobs.get_by_id(command.cron_job_id)
        if cron_job is None:
            return Failure.not_found(Keys.cron_job.not_found)

        if command.is_enabled:
            try:
                self._scheduler.validate_trigger(
                    cron_job.trigger_type, cron_job.trigger_config, cron_job.timezone
                )
            except ValueError:
                return Failure(Keys.cron_job.invalid_trigger_config)
            cron_job.enable()
        else:
            cron_job.disable()

        await self._cron_jobs.save(cron_job)

        next_run_at = None
        if command.is_enabled:
            self._scheduler.upsert_job(
                cron_job.id, cron_job.trigger_type, cron_job.trigger_config, cron_job.timezone
            )
            next_run_at = self._scheduler.get_next_run_time(cron_job.id)
        else:
            self._scheduler.remove_job(cron_job.id)

        return to_details_dto(cron_job, next_run_at)
