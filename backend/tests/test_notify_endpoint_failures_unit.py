from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from src.application.commands.notification import (
    NotifyEndpointFailuresCommand,
    NotifyEndpointFailuresCommandHandler,
)
from src.application.common.app_configurations import (
    ChannelSettings,
    EmailProviderSettings,
    NotificationSettings,
    NtfySettings,
    SlackSettings,
)
from src.application.dto.notification.responses import ProjectDownDTO
from src.application.interfaces.i_channel_sender import ChannelSendResult, IChannelSender
from src.application.interfaces.i_email_service import IEmailService
from src.application.interfaces.i_os_notifier import IOsNotifier
from src.domain.entities.aggregates.endpoint.endpoint import Endpoint
from src.domain.entities.aggregates.project.project import Project
from src.domain.entities.project_environment import ProjectEnvironment
from src.domain.entities.project_monitoring_profile import ProjectMonitoringProfile
from src.domain.enums.endpoint_status_enum import EndpointStatusEnum
from src.infrastructure.repositories.app_configuration_repository import SQLAppConfigurationRepository
from src.infrastructure.repositories.endpoint_repository import SQLEndpointRepository
from src.infrastructure.repositories.project_repository import SQLProjectRepository
from src.infrastructure.services.app_configuration_service import AppConfigurationService
from src.infrastructure.services.security.cryptography_service import CryptographyService
from src.infrastructure.services.security.key_holder import key_holder


class _FakeOsNotifier(IOsNotifier):
    def __init__(self, shown: bool = True) -> None:
        self.shown = shown
        self.calls: list[tuple[str, str]] = []

    async def notify(self, title: str, message: str) -> bool:
        self.calls.append((title, message))
        return self.shown


class _FakeEmailService(IEmailService):
    def __init__(self) -> None:
        self.sent: list[tuple[ProjectDownDTO, list[str]]] = []

    async def send_project_down(self, notification: ProjectDownDTO, recipients: list[str]) -> bool:
        self.sent.append((notification, recipients))
        return True

    async def send_credentials_expiring(self, notification, recipients: list[str]) -> bool:
        return True


class _FakeChannelSender(IChannelSender):
    def __init__(self, ok: bool = True) -> None:
        self.ok = ok
        self.sent: list[tuple[ChannelSettings, str, str]] = []

    async def send(self, settings: ChannelSettings, title: str, body: str) -> ChannelSendResult:
        self.sent.append((settings, title, body))
        return ChannelSendResult() if self.ok else ChannelSendResult(error_code="rejected")


class _Setup:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.os = _FakeOsNotifier()
        self.email = _FakeEmailService()
        self.channels = _FakeChannelSender()
        self.configurations = AppConfigurationService(
            repository=SQLAppConfigurationRepository(db), cryptography=CryptographyService()
        )
        self.projects = SQLProjectRepository(db)
        self.endpoints = SQLEndpointRepository(db)

    async def configure(
        self,
        *,
        os_enabled: bool = True,
        email_enabled: bool = True,
        email_recipients: list[str] | None = None,
        renotify_after_hours: int = 24,
    ) -> None:
        await self.configurations.save_settings(
            NotificationSettings(
                os_enabled=os_enabled,
                email_enabled=email_enabled,
                email_recipients=["ops@example.com"] if email_recipients is None else email_recipients,
                renotify_after_hours=renotify_after_hours,
            )
        )
        await self.configurations.save_settings(
            EmailProviderSettings(smtp_host="smtp.example.com", sender_email="alerts@example.com")
        )

    async def failing_endpoint(self, project_name: str = "Shop", name: str = "Health") -> Endpoint:
        project = Project.create(name=project_name)
        monitoring = ProjectMonitoringProfile.create()
        monitoring.add_environment(
            ProjectEnvironment.create(name="Prod", base_url="https://api.example.com", is_default=True)
        )
        project.enable_monitoring(monitoring)
        await self.projects.save(project)
        return await self.failing_endpoint_in(project, name)

    async def failing_endpoint_in(self, project: Project, name: str) -> Endpoint:
        assert project.monitoring is not None
        environment = project.monitoring.environments[0]
        endpoint = Endpoint.create(
            project_id=project.id, environment_id=environment.id, name=name, method="GET",
            path=f"/{name.lower()}",
        )
        endpoint.mark_checked(
            status=EndpointStatusEnum.CORRUPTED,
            checked_at=datetime.now(timezone.utc),
            error="Expected status 200, got 500",
        )
        await self.endpoints.save(endpoint)
        return endpoint

    async def notify(self, *endpoints: Endpoint) -> None:
        await NotifyEndpointFailuresCommandHandler(
            endpoint_repository=self.endpoints,
            project_repository=self.projects,
            app_configuration_service=self.configurations,
            os_notifier=self.os,
            email_service_factory=lambda _settings: self.email,
            channel_sender=self.channels,
        ).handle(NotifyEndpointFailuresCommand(endpoint_ids=tuple(e.id for e in endpoints)))

    async def project_of(self, endpoint: Endpoint) -> Project:
        project = await self.projects.get_by_id(endpoint.project_id)
        assert project is not None
        return project


@pytest.fixture
def setup(db_session: AsyncSession) -> _Setup:
    return _Setup(db_session)


@pytest.mark.anyio
async def test_notifies_every_enabled_channel_and_marks_the_project(setup: _Setup):
    await setup.configure()
    endpoint = await setup.failing_endpoint()

    await setup.notify(endpoint)

    assert setup.os.calls == [("Shop is down", "Health (Prod)")]
    assert len(setup.email.sent) == 1
    notification, recipients = setup.email.sent[0]
    assert recipients == ["ops@example.com"]
    assert notification.project_name == "Shop"
    assert notification.failed_endpoints[0].url == "https://api.example.com/health"
    assert (await setup.project_of(endpoint)).last_notified_at is not None


@pytest.mark.anyio
async def test_stays_quiet_during_the_cooldown_then_notifies_again(setup: _Setup):
    await setup.configure(renotify_after_hours=24)
    endpoint = await setup.failing_endpoint()

    await setup.notify(endpoint)
    await setup.notify(endpoint)
    assert len(setup.os.calls) == 1

    project = await setup.project_of(endpoint)
    project.mark_notified(datetime.now(timezone.utc) - timedelta(hours=25))
    await setup.projects.save(project)

    await setup.notify(endpoint)
    assert len(setup.os.calls) == 2


@pytest.mark.anyio
async def test_cooldown_follows_the_configured_hours(setup: _Setup):
    await setup.configure(renotify_after_hours=2)
    endpoint = await setup.failing_endpoint()
    project = await setup.project_of(endpoint)
    project.mark_notified(datetime.now(timezone.utc) - timedelta(hours=3))
    await setup.projects.save(project)

    await setup.notify(endpoint)

    assert len(setup.os.calls) == 1


@pytest.mark.anyio
async def test_one_notification_per_project_listing_all_its_failures(setup: _Setup):
    await setup.configure()
    first = await setup.failing_endpoint("Shop", "Health")
    project = await setup.project_of(first)
    second = await setup.failing_endpoint_in(project, "Orders")
    other = await setup.failing_endpoint("Blog", "Home")

    await setup.notify(first, second, other)

    assert sorted(title for title, _ in setup.os.calls) == ["Blog is down", "Shop is down"]
    shop = next(n for n, _ in setup.email.sent if n.project_name == "Shop")
    assert sorted(e.endpoint_name for e in shop.failed_endpoints) == ["Health", "Orders"]


@pytest.mark.anyio
async def test_does_nothing_when_every_channel_is_off(setup: _Setup):
    await setup.configure(os_enabled=False, email_enabled=False)
    endpoint = await setup.failing_endpoint()

    await setup.notify(endpoint)

    assert setup.os.calls == [] and setup.email.sent == []
    assert (await setup.project_of(endpoint)).last_notified_at is None


@pytest.mark.anyio
async def test_email_is_skipped_while_the_vault_is_locked_but_the_os_notice_still_goes(setup: _Setup):
    await setup.configure()
    await setup.configurations.save_settings(
        EmailProviderSettings(
            smtp_host="smtp.example.com", sender_email="alerts@example.com", smtp_password="secret"
        )
    )
    endpoint = await setup.failing_endpoint()
    key_holder.clear()

    await setup.notify(endpoint)

    assert len(setup.os.calls) == 1
    assert setup.email.sent == []
    assert (await setup.project_of(endpoint)).last_notified_at is not None


@pytest.mark.anyio
async def test_a_project_is_not_marked_when_nothing_was_delivered(setup: _Setup):
    await setup.configure(email_enabled=False)
    setup.os.shown = False
    endpoint = await setup.failing_endpoint()

    await setup.notify(endpoint)
    assert (await setup.project_of(endpoint)).last_notified_at is None

    setup.os.shown = True
    await setup.notify(endpoint)  # the next failing run tries again
    assert (await setup.project_of(endpoint)).last_notified_at is not None


@pytest.mark.anyio
async def test_email_needs_recipients_and_a_configured_server(setup: _Setup):
    await setup.configure(os_enabled=False, email_recipients=[])
    endpoint = await setup.failing_endpoint()

    await setup.notify(endpoint)

    assert setup.email.sent == []
    assert (await setup.project_of(endpoint)).last_notified_at is None


@pytest.mark.anyio
async def test_inactive_projects_are_not_announced(setup: _Setup):
    await setup.configure()
    endpoint = await setup.failing_endpoint()
    project = await setup.project_of(endpoint)
    project.deactivate()
    await setup.projects.save(project)

    await setup.notify(endpoint)

    assert setup.os.calls == []


@pytest.mark.anyio
async def test_chat_channels_are_notified_even_when_os_and_email_are_off(setup: _Setup):
    await setup.configure(os_enabled=False, email_enabled=False)
    await setup.configurations.save_settings(
        SlackSettings(enabled=True, webhook_url="https://hooks.slack.test/T/B/x")
    )
    await setup.configurations.save_settings(NtfySettings(enabled=True, topic="alerts"))
    endpoint = await setup.failing_endpoint()

    await setup.notify(endpoint)

    assert {type(s) for s, _, _ in setup.channels.sent} == {SlackSettings, NtfySettings}
    _, title, body = setup.channels.sent[0]
    assert title == "Shop is down" and "Health (Prod)" in body and "https://api.example.com/health" in body
    assert (await setup.project_of(endpoint)).last_notified_at is not None


@pytest.mark.anyio
async def test_disabled_or_incomplete_channels_are_left_out(setup: _Setup):
    await setup.configure(os_enabled=False, email_enabled=False)
    await setup.configurations.save_settings(SlackSettings(enabled=False, webhook_url="https://h.test/x"))
    await setup.configurations.save_settings(NtfySettings(enabled=True, topic=None))
    endpoint = await setup.failing_endpoint()

    await setup.notify(endpoint)

    assert setup.channels.sent == []
    assert (await setup.project_of(endpoint)).last_notified_at is None


@pytest.mark.anyio
async def test_the_project_is_only_marked_when_some_channel_delivered(setup: _Setup):
    await setup.configure(os_enabled=False, email_enabled=False)
    await setup.configurations.save_settings(SlackSettings(enabled=True, webhook_url="https://h.test/x"))
    setup.channels.ok = False
    endpoint = await setup.failing_endpoint()

    await setup.notify(endpoint)

    assert len(setup.channels.sent) == 1
    assert (await setup.project_of(endpoint)).last_notified_at is None
