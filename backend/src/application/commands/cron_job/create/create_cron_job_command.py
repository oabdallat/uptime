from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any
from uuid import UUID

from src.application.common.failure import Failure
from src.application.dto.cron_job.responses import CronJobDetailsDTO
from src.application.interfaces.i_scheduler_service import ISchedulerService
from src.domain.entities.aggregates.cron_job.cron_job import CronJob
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
class CreateCronJobCommand:
    name: str
    trigger_type: TriggerTypeEnum
    trigger_config: dict[str, Any]
    timezone: str
    scope_type: CronJobScopeEnum
    project_id: UUID | None
    endpoint_ids: tuple[UUID, ...] = field(default_factory=tuple)


class CreateCronJobCommandHandler:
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

    async def handle(self, command: CreateCronJobCommand) -> CronJobDetailsDTO | Failure:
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
            cron_job = CronJob.create(
                name=command.name,
                trigger_type=command.trigger_type,
                trigger_config=command.trigger_config,
                timezone=command.timezone,
                scope_type=command.scope_type,
                project_id=command.project_id,
                endpoints=endpoints,
            )
        except InvalidCronTriggerConfigError:
            return Failure(Keys.cron_job.invalid_trigger_config)
        except InvalidCronJobScopeError:
            return Failure(Keys.cron_job.invalid_scope)

        await self._cron_jobs.save(cron_job)
        self._scheduler.upsert_job(
            cron_job.id, cron_job.trigger_type, cron_job.trigger_config, cron_job.timezone
        )
        return to_details_dto(cron_job, self._scheduler.get_next_run_time(cron_job.id))


def to_details_dto(cron_job: CronJob, next_run_at: datetime | None) -> CronJobDetailsDTO:
    return CronJobDetailsDTO(
        id=cron_job.id,
        name=cron_job.name,
        trigger_type=cron_job.trigger_type,
        trigger_config=cron_job.trigger_config,
        timezone=cron_job.timezone,
        scope_type=cron_job.scope_type,
        project_id=cron_job.project_id,
        endpoint_ids=[e.id for e in cron_job.endpoints],
        is_enabled=cron_job.is_enabled,
        last_run_at=cron_job.last_run_at,
        next_run_at=next_run_at,
        created_at=cron_job.created_at,
        updated_at=cron_job.updated_at,
    )
