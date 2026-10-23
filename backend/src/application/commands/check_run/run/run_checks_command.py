from __future__ import annotations

import asyncio
from dataclasses import dataclass
from datetime import datetime, timezone
from uuid import UUID

from src.application.common.failure import Failure
from src.application.dto.check_run.responses import CheckRunDetailsDTO, EndpointCheckResultDTO
from src.application.interfaces.i_http_checker_service import EndpointCheckOutcome, IHttpCheckerService
from src.domain.enums.check_result_status_enum import CheckResultStatusEnum
from src.domain.enums.endpoint_status_enum import EndpointStatusEnum
from src.domain.common.encrypted_types import EncryptionUnavailableError
from src.domain.entities.aggregates.check_run.check_run import CheckRun
from src.domain.entities.endpoint_check_result import EndpointCheckResult
from src.domain.entities.aggregates.cron_job.cron_job import CronJob
from src.domain.enums.cron_job_scope_enum import CronJobScopeEnum
from src.domain.entities.aggregates.endpoint.endpoint import Endpoint
from src.domain.entities.aggregates.project.project import Project
from src.domain.entities.project_environment import ProjectEnvironment
from src.domain.interfaces.i_check_run_repository import ICheckRunRepository
from src.domain.interfaces.i_cron_job_repository import ICronJobRepository
from src.domain.interfaces.i_endpoint_repository import IEndpointRepository
from src.domain.interfaces.i_project_repository import IProjectRepository
from src.i18n.keys import Keys
from src.infrastructure.services.security.key_holder import VaultLockedError, key_holder
from src.shared.logger import logger


_MAX_CONCURRENT_CHECKS = 20


@dataclass(frozen=True)
class RunChecksCommand:
    cron_job_id: UUID | None
    endpoint_ids: tuple[UUID, ...] | None = None


class RunChecksCommandHandler:
    def __init__(
        self,
        cron_job_repository: ICronJobRepository,
        project_repository: IProjectRepository,
        endpoint_repository: IEndpointRepository,
        check_run_repository: ICheckRunRepository,
        checker: IHttpCheckerService,
    ) -> None:
        self._cron_jobs = cron_job_repository
        self._projects = project_repository
        self._endpoints = endpoint_repository
        self._check_runs = check_run_repository
        self._checker = checker

    async def handle(self, command: RunChecksCommand) -> CheckRunDetailsDTO | Failure:
        cron_job: CronJob | None = None
        if command.cron_job_id is not None:
            cron_job = await self._cron_jobs.get_by_id(command.cron_job_id)
            if cron_job is None:
                return Failure.not_found(Keys.cron_job.not_found)

        endpoints = await self._resolve_endpoints(cron_job, command.endpoint_ids)
        project_cache: dict[UUID, Project | None] = {}

        started_at = datetime.now(timezone.utc)
        check_run = CheckRun.start(cron_job_id=command.cron_job_id, started_at=started_at)

        checkable: list[tuple[Endpoint, Project, ProjectEnvironment]] = []
        for endpoint in endpoints:
            prepared = await self._prepare(endpoint, project_cache, check_run)
            if prepared is not None:
                checkable.append(prepared)

        limiter = asyncio.Semaphore(_MAX_CONCURRENT_CHECKS)

        async def check(endpoint: Endpoint, environment: ProjectEnvironment) -> EndpointCheckOutcome:
            async with limiter:
                return await self._checker.check_endpoint(environment, endpoint)

        raw_outcomes = await asyncio.gather(
            *(check(endpoint, environment) for endpoint, _, environment in checkable),
            return_exceptions=True,
        )

        for (endpoint, project, _), outcome in zip(checkable, raw_outcomes):
            if isinstance(outcome, _VAULT_LOCKED_ERRORS):
                check_run.add_result(
                    EndpointCheckResult.create(
                        endpoint_id=endpoint.id, status=CheckResultStatusEnum.SKIPPED_LOCKED
                    )
                )
                continue
            if isinstance(outcome, BaseException):
                outcome = _to_failed_outcome(outcome)
            self._finish_one(endpoint, outcome, check_run)

        await self._clear_recovered_notifications(project_cache)

        check_run.finish(datetime.now(timezone.utc))
        await self._check_runs.save(check_run)

        if cron_job is not None:
            cron_job.record_run(started_at)
            await self._cron_jobs.save(cron_job)

        return _to_details_dto(check_run)

    async def _prepare(
        self,
        endpoint: Endpoint,
        project_cache: dict[UUID, Project | None],
        check_run: CheckRun,
    ) -> tuple[Endpoint, Project, ProjectEnvironment] | None:
        endpoint.mark_check_attempted(datetime.now(timezone.utc))

        if endpoint.project_id not in project_cache:
            project_cache[endpoint.project_id] = await self._projects.get_with_monitoring(
                endpoint.project_id
            )
        project = project_cache[endpoint.project_id]

        if project is None or not project.is_active or project.monitoring is None:
            return None

        environment = _find_environment(project.monitoring.environments, endpoint.environment_id)
        if environment is None:
            return None

        needs_vault = endpoint.auth_source(environment) is not None or endpoint.encrypt_request_data
        if needs_vault and not key_holder.is_unlocked():
            check_run.add_result(
                EndpointCheckResult.create(
                    endpoint_id=endpoint.id, status=CheckResultStatusEnum.SKIPPED_LOCKED
                )
            )
            return None

        return endpoint, project, environment

    def _finish_one(
        self,
        endpoint: Endpoint,
        outcome: EndpointCheckOutcome,
        check_run: CheckRun,
    ) -> None:
        endpoint.mark_checked(
            status=outcome.status, checked_at=datetime.now(timezone.utc), error=outcome.error
        )

        check_run.add_result(
            EndpointCheckResult.create(
                endpoint_id=endpoint.id,
                status=CheckResultStatusEnum(outcome.status.value),
                http_status=outcome.http_status,
                duration_ms=outcome.duration_ms,
                error=outcome.error,
                response_snapshot=outcome.response_snapshot,
            )
        )

    async def _clear_recovered_notifications(
        self, project_cache: dict[UUID, Project | None]
    ) -> None:
        for project_id, project in project_cache.items():
            if project is None or project.last_notified_at is None:
                continue
            endpoints = await self._endpoints.list_by_project_id(project_id)
            if all(e.status == EndpointStatusEnum.HEALTHY for e in endpoints if e.is_active):
                project.clear_notified()

    async def _resolve_endpoints(
        self, cron_job: CronJob | None, explicit_ids: tuple[UUID, ...] | None
    ) -> list[Endpoint]:
        if explicit_ids is not None:
            return [e for e in await self._endpoints.list_by_ids(list(explicit_ids)) if e.is_active]
        if cron_job is None:
            return []
        if cron_job.scope_type == CronJobScopeEnum.ALL:
            return await self._endpoints.list_active()
        if cron_job.scope_type == CronJobScopeEnum.PROJECT:
            assert cron_job.project_id is not None
            endpoints = await self._endpoints.list_by_project_id(cron_job.project_id)
            return [e for e in endpoints if e.is_active]
        endpoints = await self._endpoints.list_by_ids([e.id for e in cron_job.endpoints])
        return [e for e in endpoints if e.is_active]


_VAULT_LOCKED_ERRORS = (VaultLockedError, EncryptionUnavailableError)


def _find_environment(
    environments: list[ProjectEnvironment], environment_id: UUID
) -> ProjectEnvironment | None:
    return next((e for e in environments if e.id == environment_id), None)


def _to_failed_outcome(exc: BaseException) -> EndpointCheckOutcome:
    logger.exception("Unexpected error while checking an endpoint", exc_info=exc)
    return EndpointCheckOutcome(
        status=EndpointStatusEnum.UNREACHABLE,
        http_status=None,
        duration_ms=0,
        error=str(exc)[:1024],
        response_snapshot=None,
    )


def _to_details_dto(check_run: CheckRun) -> CheckRunDetailsDTO:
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
