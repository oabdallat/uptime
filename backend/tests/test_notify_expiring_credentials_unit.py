from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from src.application.commands.notification.notify_credential_expiry import (
    notify_expiring_credentials_command as notify_module,
)
from src.application.commands.notification import (
    NotifyExpiringCredentialsCommand,
    NotifyExpiringCredentialsCommandHandler,
)
from src.application.common.app_configurations import (
    ChannelSettings,
    EmailProviderSettings,
    NotificationSettings,
)
from src.application.dto.notification.responses import CredentialExpiryNotificationDTO, ProjectDownDTO
from src.application.interfaces.i_channel_sender import ChannelSendResult, IChannelSender
from src.application.interfaces.i_email_service import IEmailService
from src.application.interfaces.i_os_notifier import IOsNotifier
from src.domain.entities.aggregates.project.project import Project
from src.domain.entities.project_credential import ProjectCredential
from src.domain.entities.project_environment import ProjectEnvironment
from src.domain.entities.project_monitoring_profile import ProjectMonitoringProfile
from src.domain.enums.credential_kind_enum import CredentialKindEnum
from src.infrastructure.repositories.app_configuration_repository import SQLAppConfigurationRepository
from src.infrastructure.repositories.project_repository import SQLProjectRepository
from src.infrastructure.services.app_configuration_service import AppConfigurationService
from src.infrastructure.services.security.cryptography_service import CryptographyService


class _FakeOsNotifier(IOsNotifier):
    def __init__(self, shown: bool = True) -> None:
        self.shown = shown
        self.calls: list[tuple[str, str]] = []

    async def notify(self, title: str, message: str) -> bool:
        self.calls.append((title, message))
        return self.shown


class _FakeEmailService(IEmailService):
    def __init__(self) -> None:
        self.ok = True
        self.sent: list[tuple[CredentialExpiryNotificationDTO, list[str]]] = []

    async def send_project_down(self, notification: ProjectDownDTO, recipients: list[str]) -> bool:
        return True

    async def send_credentials_expiring(
        self, notification: CredentialExpiryNotificationDTO, recipients: list[str]
    ) -> bool:
        self.sent.append((notification, recipients))
        return self.ok


class _FakeChannelSender(IChannelSender):
    async def send(self, settings: ChannelSettings, title: str, body: str) -> ChannelSendResult:
        return ChannelSendResult()


class _Setup:
    def __init__(self, db: AsyncSession) -> None:
        self.os = _FakeOsNotifier()
        self.email = _FakeEmailService()
        self.configurations = AppConfigurationService(
            repository=SQLAppConfigurationRepository(db), cryptography=CryptographyService()
        )
        self.projects = SQLProjectRepository(db)

    async def configure(self, *, os_enabled: bool = True, email_enabled: bool = False) -> None:
        await self.configurations.save_settings(
            NotificationSettings(
                os_enabled=os_enabled, email_enabled=email_enabled, email_recipients=["ops@example.com"]
            )
        )
        await self.configurations.save_settings(
            EmailProviderSettings(smtp_host="smtp.example.com", sender_email="alerts@example.com")
        )

    async def project_with(self, *credentials: ProjectCredential) -> Project:
        project = Project.create(name="Shop")
        monitoring = ProjectMonitoringProfile.create()
        environment = ProjectEnvironment.create(name="Prod", base_url="https://x.example.com", is_default=True)
        for credential in credentials:
            environment.add_credential(credential)
        monitoring.add_environment(environment)
        project.enable_monitoring(monitoring)
        return await self.projects.save(project)

    async def sweep(self) -> int:
        return await NotifyExpiringCredentialsCommandHandler(
            project_repository=self.projects,
            app_configuration_service=self.configurations,
            os_notifier=self.os,
            email_service_factory=lambda _settings: self.email,
            channel_sender=_FakeChannelSender(),
        ).handle(NotifyExpiringCredentialsCommand())

    async def reload(self, project: Project) -> ProjectCredential:
        fresh = await self.projects.get_with_monitoring(project.id)
        assert fresh is not None and fresh.monitoring is not None
        return fresh.monitoring.environments[0].credentials[0]


def _secret(
    name: str, expires_in: timedelta | None, notify_days_before: list[int] | None = None
) -> ProjectCredential:
    return ProjectCredential.create(
        kind=CredentialKindEnum.CERTIFICATE, name=name, value="v",
        expires_at=None if expires_in is None else datetime.now(timezone.utc) + expires_in,
        notify_days_before=[14, 7, 3, 1] if notify_days_before is None else notify_days_before,
    )


@pytest.fixture(autouse=True)
def _forget_retries() -> None:
    notify_module._retry = None


@pytest.fixture
def setup(db_session: AsyncSession) -> _Setup:
    return _Setup(db_session)


@pytest.mark.anyio
async def test_reminds_once_per_threshold_and_never_leaks_the_value(setup: _Setup):
    await setup.configure(email_enabled=True)
    project = await setup.project_with(_secret("STRIPE_KEY", timedelta(days=2, hours=1)))

    assert await setup.sweep() == 1
    assert await setup.sweep() == 0  # same threshold: not repeated

    title, body = setup.os.calls[0]
    assert "needs attention" in title
    assert "STRIPE_KEY" in body and "expires in 3 day(s)" in body
    assert "Shop / Prod" in body
    assert len(setup.os.calls) == 1
    assert setup.email.sent[0][1] == ["ops@example.com"]
    assert (await setup.reload(project)).last_notified_days == 3


@pytest.mark.anyio
async def test_a_later_threshold_fires_after_an_earlier_one(setup: _Setup):
    await setup.configure()
    project = await setup.project_with(_secret("KEY", timedelta(days=2, hours=1)))
    await setup.sweep()

    credential = await setup.reload(project)
    credential.expires_at = datetime.now(timezone.utc) + timedelta(hours=5)  # now inside the 1-day threshold
    await setup.projects.save(project)

    assert await setup.sweep() == 1
    assert (await setup.reload(project)).last_notified_days == 1


@pytest.mark.anyio
async def test_an_expired_credential_is_reported_once(setup: _Setup):
    await setup.configure()
    project = await setup.project_with(_secret("OLD", timedelta(days=-1)))

    assert await setup.sweep() == 1
    assert "has expired" in setup.os.calls[0][1]
    assert await setup.sweep() == 0
    assert (await setup.reload(project)).last_notified_days == 0


@pytest.mark.anyio
async def test_one_digest_covers_several_credentials(setup: _Setup):
    await setup.configure()
    await setup.project_with(_secret("A", timedelta(days=1)), _secret("B", timedelta(days=6)))

    assert await setup.sweep() == 2
    assert len(setup.os.calls) == 1
    assert setup.os.calls[0][0].startswith("2 credentials need")


@pytest.mark.anyio
async def test_nothing_is_marked_when_no_channel_delivers(setup: _Setup):
    await setup.configure(os_enabled=True)
    setup.os.shown = False
    project = await setup.project_with(_secret("KEY", timedelta(days=1)))

    assert await setup.sweep() == 0
    assert (await setup.reload(project)).last_notified_days is None

    setup.os.shown = True
    assert await setup.sweep() == 1  # retried on the next run


@pytest.mark.anyio
async def test_credentials_that_do_not_expire_or_are_far_away_are_ignored(setup: _Setup):
    await setup.configure()
    await setup.project_with(_secret("FOREVER", None), _secret("FAR", timedelta(days=100)))

    assert await setup.sweep() == 0
    assert setup.os.calls == []


@pytest.mark.anyio
async def test_empty_reminder_list_only_notifies_once_expired(setup: _Setup):
    await setup.configure()
    await setup.project_with(
        _secret("QUIET", timedelta(days=1), notify_days_before=[]),
        _secret("GONE", timedelta(days=-1), notify_days_before=[]),
    )

    assert await setup.sweep() == 1


@pytest.mark.anyio
async def test_a_failed_channel_is_retried_alone_while_the_working_one_is_not_repeated(setup: _Setup):
    await setup.configure(email_enabled=True)
    setup.email.ok = False
    project = await setup.project_with(_secret("KEY", timedelta(days=1)))

    assert await setup.sweep() == 0  # the OS popup worked, the email did not
    assert (await setup.reload(project)).last_notified_days is None

    setup.email.ok = True
    assert await setup.sweep() == 1
    assert len(setup.os.calls) == 1  # not shown a second time
    assert len(setup.email.sent) == 2
    assert (await setup.reload(project)).last_notified_days == 1


@pytest.mark.anyio
async def test_a_channel_that_never_works_stops_blocking_after_a_few_runs(setup: _Setup):
    await setup.configure(email_enabled=True)
    setup.email.ok = False
    project = await setup.project_with(_secret("KEY", timedelta(days=1)))

    results = [await setup.sweep() for _ in range(notify_module.MAX_ATTEMPTS)]

    assert results == [0] * (notify_module.MAX_ATTEMPTS - 1) + [1]
    assert (await setup.reload(project)).last_notified_days == 1
