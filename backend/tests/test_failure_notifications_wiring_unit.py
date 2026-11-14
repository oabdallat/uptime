import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from src.application.common.app_configurations import NotificationSettings
from src.application.interfaces.i_http_checker_service import EndpointCheckOutcome, IHttpCheckerService
from src.domain.entities.aggregates.cron_job.cron_job import CronJob
from src.domain.entities.aggregates.endpoint.endpoint import Endpoint
from src.domain.entities.aggregates.project.project import Project
from src.domain.entities.project_environment import ProjectEnvironment
from src.domain.entities.project_monitoring_profile import ProjectMonitoringProfile
from src.domain.enums.cron_job_scope_enum import CronJobScopeEnum
from src.domain.enums.endpoint_status_enum import EndpointStatusEnum
from src.domain.enums.trigger_type_enum import TriggerTypeEnum
from src.infrastructure.repositories.app_configuration_repository import SQLAppConfigurationRepository
from src.infrastructure.repositories.cron_job_repository import SQLCronJobRepository
from src.infrastructure.repositories.endpoint_repository import SQLEndpointRepository
from src.infrastructure.repositories.project_repository import SQLProjectRepository
from src.infrastructure.services.app_configuration_service import AppConfigurationService
from src.infrastructure.services.scheduler.apscheduler_service import APSchedulerService
from src.infrastructure.services.security.cryptography_service import CryptographyService
from src.infrastructure.services.system.os_notifier import OsNotifier, register_os_notification_sink
from src.infrastructure.tasks import cron_job_executor
from src.infrastructure.tasks.schedule_registration import register_schedules


class _DownChecker(IHttpCheckerService):
    async def check_endpoint(
        self, environment: ProjectEnvironment, endpoint: Endpoint
    ) -> EndpointCheckOutcome:
        return EndpointCheckOutcome(
            status=EndpointStatusEnum.UNREACHABLE,
            http_status=None,
            duration_ms=1,
            error="connection refused",
            response_snapshot=None,
        )


@pytest.fixture
def shown_notifications():
    shown: list[tuple[str, str]] = []
    register_os_notification_sink(lambda title, message: shown.append((title, message)))
    yield shown
    register_os_notification_sink(None)


@pytest.mark.anyio
async def test_a_scheduled_run_that_finds_a_failure_notifies_once_per_cooldown(
    db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch, shown_notifications
):
    monkeypatch.setattr(cron_job_executor, "HttpCheckerService", lambda crypto: _DownChecker())
    project = Project.create(name="Shop")
    monitoring = ProjectMonitoringProfile.create()
    monitoring.add_environment(
        ProjectEnvironment.create(name="Prod", base_url="https://api.example.com", is_default=True)
    )
    project.enable_monitoring(monitoring)
    await SQLProjectRepository(db_session).save(project)
    await SQLEndpointRepository(db_session).save(
        Endpoint.create(
            project_id=project.id,
            environment_id=monitoring.environments[0].id,
            name="Health",
            method="GET",
            path="/health",
        )
    )
    cron_job = CronJob.create(
        name="All",
        trigger_type=TriggerTypeEnum.DAILY,
        trigger_config={"hour": 8, "minute": 0},
        timezone="UTC",
        scope_type=CronJobScopeEnum.ALL,
    )
    await SQLCronJobRepository(db_session).save(cron_job)
    await AppConfigurationService(
        repository=SQLAppConfigurationRepository(db_session), cryptography=CryptographyService()
    ).save_settings(NotificationSettings(os_enabled=True, email_enabled=False))

    await cron_job_executor._execute_cron_job_async(str(cron_job.id))
    await cron_job_executor._execute_cron_job_async(str(cron_job.id))

    assert shown_notifications == [("Shop is down", "Health (Prod)")]
    refreshed = await SQLProjectRepository(db_session).get_by_id(project.id)
    assert refreshed is not None and refreshed.last_notified_at is not None


@pytest.mark.anyio
async def test_os_notifier_reports_whether_a_desktop_shell_showed_it(shown_notifications):
    assert await OsNotifier().notify("T" * 100, "m" * 400) is True
    title, message = shown_notifications[0]
    assert len(title) == 63 and len(message) == 255

    register_os_notification_sink(None)
    assert await OsNotifier().notify("Uptime", "hello") is False

    def broken(_title: str, _message: str) -> None:
        raise OSError("no tray")

    register_os_notification_sink(broken)
    assert await OsNotifier().notify("Uptime", "hello") is False


@pytest.mark.anyio
async def test_startup_drops_the_job_the_daily_report_left_behind(db_session: AsyncSession, tmp_path):
    scheduler = APSchedulerService(data_dir=str(tmp_path))
    scheduler.start()
    try:
        scheduler.schedule_daily_system_job("daily-report", print, 8, 0, "UTC")
        scheduler.schedule_daily_system_job("retention-prune", print, 3, 0, "UTC")

        await register_schedules(scheduler)

        job_ids = {job.id for job in scheduler._scheduler.get_jobs()}
        assert job_ids == {"retention-prune", "credential-expiry"}
    finally:
        scheduler.shutdown()
