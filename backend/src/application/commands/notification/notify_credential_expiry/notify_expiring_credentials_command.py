from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import datetime, timezone

from src.application.common.app_configurations import (
    CHANNELS,
    ChannelSettings,
    EmailProviderSettings,
    NotificationSettings,
)
from src.application.common.credential_support import to_expiring_dto
from src.application.common.notification_text import credential_expiry_message
from src.application.dto.credential.responses import ExpiringCredentialDTO
from src.application.dto.notification.responses import CredentialExpiryNotificationDTO
from src.application.interfaces.i_app_configuration_service import IAppConfigurationService
from src.application.interfaces.i_channel_sender import IChannelSender
from src.application.interfaces.i_email_service import IEmailService
from src.application.interfaces.i_os_notifier import IOsNotifier
from src.domain.entities.project_credential import ProjectCredential
from src.domain.interfaces.i_project_repository import IProjectRepository
from src.infrastructure.services.security.key_holder import VaultLockedError
from src.shared.logger import logger


@dataclass(frozen=True)
class NotifyExpiringCredentialsCommand:
    pass


@dataclass(frozen=True)
class _Due:
    credential: ProjectCredential
    threshold: int


MAX_ATTEMPTS = 3  # runs spent on a batch that some channel keeps refusing, then it counts as sent


@dataclass
class _Retry:
    """Which channels already got this batch, so a later run only re-sends to the ones that failed.

    Held in memory: a restart forgets it and at worst repeats a message on a channel that worked.
    """

    batch: frozenset[tuple[object, int]]
    delivered: set[str]
    attempts: int = 0


_retry: _Retry | None = None


class NotifyExpiringCredentialsCommandHandler:
    """Sends one digest of every credential that has just reached a reminder threshold (or expired).

    Runs often and is idempotent. A batch is recorded as sent once every enabled channel accepted it,
    or, if some channel keeps refusing, after `MAX_ATTEMPTS` runs with at least one delivery. Each
    retry goes only to the channels that have not delivered yet. If none delivers it is retried
    on every run.
    """

    def __init__(
        self,
        project_repository: IProjectRepository,
        app_configuration_service: IAppConfigurationService,
        os_notifier: IOsNotifier,
        email_service_factory: Callable[[EmailProviderSettings], IEmailService],
        channel_sender: IChannelSender,
    ) -> None:
        self._projects = project_repository
        self._app_configurations = app_configuration_service
        self._os = os_notifier
        self._email_service_factory = email_service_factory
        self._channel_sender = channel_sender

    async def handle(self, _: NotifyExpiringCredentialsCommand) -> int:
        """Returns how many credentials were reported."""
        now = datetime.now(timezone.utc)
        items: list[ExpiringCredentialDTO] = []
        due: list[_Due] = []
        projects_to_save = {}

        for project in await self._projects.list_with_monitoring():
            if project.monitoring is None:
                continue
            for environment in project.monitoring.environments:
                for credential in environment.credentials:
                    threshold = credential.due_notification_threshold(now)
                    if threshold is None:
                        continue
                    item = to_expiring_dto(project, environment, credential, now)
                    if item is None:
                        continue
                    due.append(_Due(credential, threshold))
                    projects_to_save[project.id] = project
                    items.append(item)
        if not due:
            return 0

        settings = await self._app_configurations.get_settings(NotificationSettings)
        channels = await self._enabled_channels()
        batch = frozenset((e.credential.id, e.threshold) for e in due)
        notification = CredentialExpiryNotificationDTO(
            detected_at=now, credentials=sorted(items, key=lambda i: i.expires_at)
        )
        if not await self._deliver(batch, notification, settings, channels):
            logger.info("{n} credential(s) are due a reminder but not every channel has delivered it", n=len(due))
            return 0

        for entry in due:
            entry.credential.mark_notified(entry.threshold)
        for project in projects_to_save.values():
            await self._projects.save(project)
        logger.info("Credential expiry reminder sent for {n} credential(s)", n=len(due))
        return len(due)

    async def _deliver(
        self,
        batch: frozenset[tuple[object, int]],
        notification: CredentialExpiryNotificationDTO,
        settings: NotificationSettings,
        channels: dict[str, ChannelSettings],
    ) -> bool:
        """True once the batch is finished: every channel delivered, or the retries ran out."""
        global _retry
        retry = _retry if _retry is not None and _retry.batch == batch else _Retry(batch, set())
        _retry = retry
        title, body = credential_expiry_message(notification)

        wanted: dict[str, Callable[[], Awaitable[bool]]] = {}
        if settings.os_enabled:
            wanted["os"] = lambda: self._os.notify(title, body)
        if settings.email_enabled:
            wanted["email"] = lambda: self._send_email(notification, settings.email_recipients)
        for name, channel in channels.items():
            wanted[name] = lambda c=channel: self._send_chat(c, title, body)

        pending = [name for name in wanted if name not in retry.delivered]
        results = await asyncio.gather(*(wanted[name]() for name in pending))
        retry.delivered.update(name for name, ok in zip(pending, results) if ok)
        retry.attempts += 1

        finished = bool(retry.delivered) and (
            retry.delivered >= wanted.keys() or retry.attempts >= MAX_ATTEMPTS
        )
        if finished:
            _retry = None
        return finished

    async def _send_chat(self, channel: ChannelSettings, title: str, body: str) -> bool:
        return (await self._channel_sender.send(channel, title, body)).success

    async def _enabled_channels(self) -> dict[str, ChannelSettings]:
        try:
            found = {
                channel.value: await self._app_configurations.get_settings(spec.settings_type)
                for channel, spec in CHANNELS.items()
            }
        except VaultLockedError:
            logger.warning("Chat notifications skipped — the vault is locked")
            return {}
        return {name: c for name, c in found.items() if c.enabled and c.is_configured}

    async def _send_email(
        self, notification: CredentialExpiryNotificationDTO, recipients: list[str]
    ) -> bool:
        try:
            email_settings = await self._app_configurations.get_settings(EmailProviderSettings)
        except VaultLockedError:
            logger.warning("Credential expiry email skipped — the vault is locked")
            return False
        if not email_settings.is_configured or not recipients:
            return False
        return await self._email_service_factory(email_settings).send_credentials_expiring(
            notification, recipients
        )
