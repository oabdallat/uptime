from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any
from uuid import UUID

from src.application.commands.cron_job.create.create_cron_job_command import to_details_dto
from src.application.common.failure import Failure
from src.application.dto.cron_job.responses import CronJobDetailsDTO
from src.application.interfaces.i_scheduler_service import ISchedulerService
from src.domain.entities.aggregates.cron_job.cron_job_errors import (
    InvalidCronJobScopeError,
    InvalidCronTriggerConfigError,
)
from src.domain.enums.cron_job_scope_enum import CronJobScopeEnum
from src.domain.enums.trigger_type_enum import TriggerTypeEnum
from src.domain.interfaces.i_cron_job_repository import ICronJobRepository
from src.domain.interfaces.i_endpoint_repository import IEndpointRepository
from src.domain.interfaces.i_project_repository import IProjectRepository
from src.i18n.keys import Keys


@dataclass(frozen=True)
class UpdateCronJobCommand:
    cron_job_id: UUID
    name: str
    trigger_type: TriggerTypeEnum
    trigger_config: dict[str, Any]
    timezone: str
    scope_type: CronJobScopeEnum
    project_id: UUID | None
    endpoint_ids: tuple[UUID, ...] = field(default_factory=tuple)


class UpdateCronJobCommandHandler:
    def __init__(
        self,
        cron_job_repository: ICronJobRepository,
        project_repository: IProjectRepository,
        endpoint_repository: IEndpointRepository,
        scheduler: ISchedulerService,
    ) -> None:
        self._cron_jobs = cron_job_repository
        self._projects = project_repository
        self._endpoints = endpoint_repository
        self._scheduler = scheduler

    async def handle(self, command: UpdateCronJobCommand) -> CronJobDetailsDTO | Failure:
        cron_job = await self._cron_jobs.get_by_id(command.cron_job_id)
        if cron_job is None:
            return Failure.not_found(Keys.cron_job.not_found)

        try:
            self._scheduler.validate_trigger(command.trigger_type, command.trigger_config, command.timezone)
        except ValueError:
            return Failure(Keys.cron_job.invalid_trigger_config)

        if command.scope_type == CronJobScopeEnum.PROJECT:
            if command.project_id is None or await self._projects.get_by_id(command.project_id) is None:
                return Failure.not_found(Keys.project.not_found)

        endpoints = (
            await self._endpoints.list_by_ids(list(command.endpoint_ids))
            if command.scope_type == CronJobScopeEnum.ENDPOINTS
            else None
        )

        try:
            cron_job.update_schedule(
                name=command.name,
                trigger_type=command.trigger_type,
                trigger_config=command.trigger_config,
                timezone=command.timezone,
            )
            cron_job.update_scope(
                scope_type=command.scope_type,
                project_id=command.project_id,
                endpoints=endpoints,
            )
        except InvalidCronTriggerConfigError:
            return Failure(Keys.cron_job.invalid_trigger_config)
        except InvalidCronJobScopeError:
            return Failure(Keys.cron_job.invalid_scope)

        await self._cron_jobs.save(cron_job)
        if cron_job.is_enabled:
            self._scheduler.upsert_job(
                cron_job.id, cron_job.trigger_type, cron_job.trigger_config, cron_job.timezone
            )
        return to_details_dto(cron_job, self._scheduler.get_next_run_time(cron_job.id))
