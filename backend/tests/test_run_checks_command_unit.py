from datetime import datetime, timezone

import pytest
from cryptography.fernet import Fernet
from sqlalchemy.ext.asyncio import AsyncSession

from src.application.commands.check_run.run.run_checks_command import (
    RunChecksCommand,
    RunChecksCommandHandler,
)
from src.application.common.failure import Failure
from src.application.interfaces.i_http_checker_service import (
    EndpointCheckOutcome,
    IHttpCheckerService,
)
from src.domain.enums.auth_type_enum import AuthTypeEnum
from src.domain.enums.endpoint_auth_mode_enum import EndpointAuthModeEnum
from src.domain.enums.check_result_status_enum import CheckResultStatusEnum
from src.domain.entities.aggregates.cron_job.cron_job import CronJob
from src.domain.enums.cron_job_scope_enum import CronJobScopeEnum
from src.domain.enums.trigger_type_enum import TriggerTypeEnum
from src.domain.entities.aggregates.endpoint.endpoint import Endpoint
from src.domain.enums.endpoint_status_enum import EndpointStatusEnum
from src.domain.entities.aggregates.project.project import Project
from src.domain.entities.project_environment import ProjectEnvironment
from src.domain.entities.project_monitoring_profile import ProjectMonitoringProfile
from src.infrastructure.repositories.check_run_repository import SQLCheckRunRepository
from src.infrastructure.repositories.cron_job_repository import SQLCronJobRepository
from src.infrastructure.repositories.endpoint_repository import SQLEndpointRepository
from src.infrastructure.repositories.project_repository import SQLProjectRepository
from src.infrastructure.services.security.key_holder import VaultLockedError, key_holder


class _FakeHttpCheckerService(IHttpCheckerService):
    async def check_endpoint(
        self,
        environment: ProjectEnvironment,
        endpoint: Endpoint,
    ) -> EndpointCheckOutcome:
        return EndpointCheckOutcome(
            status=EndpointStatusEnum.HEALTHY,
            http_status=200,
            duration_ms=5,
            error=None,
            response_snapshot=None,
        )


def _monitored_project(
    name: str = "P",
    base_url: str = "https://api.example.com",
) -> tuple[Project, ProjectEnvironment]:
    project = Project.create(name=name)
    monitoring = ProjectMonitoringProfile.create()
    environment = ProjectEnvironment.create(name="Default", base_url=base_url, is_default=True)
    monitoring.add_environment(environment)
    project.enable_monitoring(monitoring)
    return project, environment


@pytest.fixture
def preserve_key_holder():
    was_unlocked = key_holder.is_unlocked()
    dek = key_holder.require_dek() if was_unlocked else None
    yield
    if dek is not None:
        key_holder.set_key(dek)
    elif not was_unlocked:
        key_holder.clear()


def _handler(db: AsyncSession) -> RunChecksCommandHandler:
    return RunChecksCommandHandler(
        cron_job_repository=SQLCronJobRepository(db),
        project_repository=SQLProjectRepository(db),
        endpoint_repository=SQLEndpointRepository(db),
        check_run_repository=SQLCheckRunRepository(db),
        checker=_FakeHttpCheckerService(),
    )


@pytest.mark.anyio
async def test_healthy_check_updates_endpoint_and_check_run(db_session: AsyncSession, preserve_key_holder):
    key_holder.set_key(Fernet.generate_key())

    project, environment = _monitored_project()
    await SQLProjectRepository(db_session).save(project)
    endpoint = Endpoint.create(
        project_id=project.id, environment_id=environment.id, name="Health", method="GET",
        path="/health",
    )
    await SQLEndpointRepository(db_session).save(endpoint)

    handler = _handler(db_session)
    result = await handler.handle(RunChecksCommand(cron_job_id=None, endpoint_ids=(endpoint.id,)))

    assert not isinstance(result, Failure)
    assert result.total_count == 1
    assert result.healthy_count == 1
    assert result.results[0].status == CheckResultStatusEnum.HEALTHY

    refreshed = await SQLEndpointRepository(db_session).get_by_id(endpoint.id)
    assert refreshed is not None
    assert refreshed.status == EndpointStatusEnum.HEALTHY
    assert refreshed.last_checked_at is not None


@pytest.mark.anyio
async def test_locked_vault_skips_endpoints_needing_credentials(db_session: AsyncSession, preserve_key_holder):
    project, environment = _monitored_project()
    environment.set_auth(AuthTypeEnum.BEARER, {"token": "t"})
    await SQLProjectRepository(db_session).save(project)
    endpoint = Endpoint.create(
        project_id=project.id, environment_id=environment.id, name="Health", method="GET",
        path="/health", auth_mode=EndpointAuthModeEnum.INHERIT,
    )
    await SQLEndpointRepository(db_session).save(endpoint)
    key_holder.clear()  # lock only after the encrypted columns were written

    handler = _handler(db_session)
    result = await handler.handle(RunChecksCommand(cron_job_id=None, endpoint_ids=(endpoint.id,)))

    assert not isinstance(result, Failure)
    assert result.skipped_locked_count == 1
    assert result.results[0].status == CheckResultStatusEnum.SKIPPED_LOCKED

    refreshed = await SQLEndpointRepository(db_session).get_by_id(endpoint.id)
    assert refreshed is not None
    # Cached status must NOT be touched by a locked-vault skip.
    assert refreshed.status == EndpointStatusEnum.UNKNOWN
    assert refreshed.last_checked_at is None
    assert refreshed.last_check_attempted_at is not None


@pytest.mark.anyio
async def test_locked_vault_does_not_skip_plain_endpoints(db_session: AsyncSession, preserve_key_holder):
    # Request data is unencrypted by default, so nothing needs the vault.
    project, environment = _monitored_project()  # requires_auth=False, encrypt_request_data=False
    await SQLProjectRepository(db_session).save(project)
    endpoint = Endpoint.create(
        project_id=project.id, environment_id=environment.id, name="Health", method="GET",
        path="/health", headers={"Accept": "application/json"},
    )
    await SQLEndpointRepository(db_session).save(endpoint)
    key_holder.clear()

    handler = _handler(db_session)
    result = await handler.handle(RunChecksCommand(cron_job_id=None, endpoint_ids=(endpoint.id,)))

    assert not isinstance(result, Failure)
    assert result.healthy_count == 1
    assert result.skipped_locked_count == 0


@pytest.mark.anyio
async def test_locked_vault_skips_endpoints_with_encrypted_request_data(db_session: AsyncSession, preserve_key_holder):
    project, environment = _monitored_project()
    await SQLProjectRepository(db_session).save(project)
    endpoint = Endpoint.create(
        project_id=project.id, environment_id=environment.id, name="Health", method="GET",
        path="/health", headers={"X-Api-Key": "secret"}, encrypt_request_data=True,
    )
    await SQLEndpointRepository(db_session).save(endpoint)
    key_holder.clear()

    handler = _handler(db_session)
    result = await handler.handle(RunChecksCommand(cron_job_id=None, endpoint_ids=(endpoint.id,)))

    assert not isinstance(result, Failure)
    assert result.healthy_count == 0
    assert result.skipped_locked_count == 1


@pytest.mark.anyio
async def test_cron_job_all_scope_checks_every_active_endpoint(db_session: AsyncSession, preserve_key_holder):
    key_holder.set_key(Fernet.generate_key())

    project1, environment1 = _monitored_project("P1", "https://a.example.com")
    project2, environment2 = _monitored_project("P2", "https://b.example.com")
    await SQLProjectRepository(db_session).save(project1)
    await SQLProjectRepository(db_session).save(project2)
    e1 = Endpoint.create(
        project_id=project1.id, environment_id=environment1.id, name="E1", method="GET", path="/a"
    )
    e2 = Endpoint.create(
        project_id=project2.id, environment_id=environment2.id, name="E2", method="GET", path="/b"
    )
    await SQLEndpointRepository(db_session).save(e1)
    await SQLEndpointRepository(db_session).save(e2)

    cron_job = CronJob.create(
        name="All check",
        trigger_type=TriggerTypeEnum.DAILY,
        trigger_config={"hour": 8, "minute": 0},
        timezone="UTC",
        scope_type=CronJobScopeEnum.ALL,
    )
    await SQLCronJobRepository(db_session).save(cron_job)

    handler = _handler(db_session)
    result = await handler.handle(RunChecksCommand(cron_job_id=cron_job.id))

    assert not isinstance(result, Failure)
    assert result.total_count == 2
    assert result.healthy_count == 2

    refreshed_job = await SQLCronJobRepository(db_session).get_by_id(cron_job.id)
    assert refreshed_job is not None
    assert refreshed_job.last_run_at is not None


class _VaultLockingChecker(IHttpCheckerService):
    async def check_endpoint(
        self, environment: ProjectEnvironment, endpoint: Endpoint
    ) -> EndpointCheckOutcome:
        raise VaultLockedError()


@pytest.mark.anyio
async def test_vault_locking_mid_run_is_a_skip_not_a_failure(db_session: AsyncSession, preserve_key_holder):
    key_holder.set_key(Fernet.generate_key())
    project, environment = _monitored_project()
    environment.set_auth(AuthTypeEnum.BEARER, {"token": "t"})
    await SQLProjectRepository(db_session).save(project)
    endpoint = Endpoint.create(
        project_id=project.id, environment_id=environment.id, name="Health", method="GET",
        path="/health", auth_mode=EndpointAuthModeEnum.INHERIT,
    )
    await SQLEndpointRepository(db_session).save(endpoint)

    handler = _handler(db_session)
    handler._checker = _VaultLockingChecker()
    result = await handler.handle(RunChecksCommand(cron_job_id=None, endpoint_ids=(endpoint.id,)))

    assert not isinstance(result, Failure)
    assert result.skipped_locked_count == 1
    assert result.unreachable_count == 0
    refreshed = await SQLEndpointRepository(db_session).get_by_id(endpoint.id)
    assert refreshed is not None
    assert refreshed.status == EndpointStatusEnum.UNKNOWN


@pytest.mark.anyio
async def test_recovery_resets_the_notification_cooldown(db_session: AsyncSession, preserve_key_holder):
    key_holder.set_key(Fernet.generate_key())
    project, environment = _monitored_project()
    project.mark_notified(datetime.now(timezone.utc))
    await SQLProjectRepository(db_session).save(project)
    endpoint = Endpoint.create(
        project_id=project.id, environment_id=environment.id, name="Health", method="GET",
        path="/health",
    )
    await SQLEndpointRepository(db_session).save(endpoint)

    await _handler(db_session).handle(
        RunChecksCommand(cron_job_id=None, endpoint_ids=(endpoint.id,))
    )

    refreshed = await SQLProjectRepository(db_session).get_by_id(project.id)
    assert refreshed is not None
    assert refreshed.last_notified_at is None


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"
