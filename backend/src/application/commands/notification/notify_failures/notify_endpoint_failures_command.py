from __future__ import annotations

import asyncio
from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from uuid import UUID

from src.application.common.app_configurations import (
    CHANNELS,
    ChannelSettings,
    EmailProviderSettings,
    NotificationSettings,
)
from src.application.common.notification_text import channel_message
from src.application.dto.notification.responses import FailedEndpointDTO, ProjectDownDTO
from src.application.interfaces.i_app_configuration_service import IAppConfigurationService
from src.application.interfaces.i_channel_sender import IChannelSender
from src.application.interfaces.i_email_service import IEmailService
from src.application.interfaces.i_os_notifier import IOsNotifier
from src.domain.entities.aggregates.endpoint.endpoint import Endpoint
from src.domain.entities.aggregates.project.project import Project
from src.domain.interfaces.i_endpoint_repository import IEndpointRepository
from src.domain.interfaces.i_project_repository import IProjectRepository
from src.infrastructure.services.security.key_holder import VaultLockedError
from src.shared.logger import logger

_OS_MAX_LISTED_ENDPOINTS = 3


@dataclass(frozen=True)
class NotifyEndpointFailuresCommand:
    endpoint_ids: tuple[UUID, ...]


class NotifyEndpointFailuresCommandHandler:
    def __init__(
        self,
        endpoint_repository: IEndpointRepository,
        project_repository: IProjectRepository,
        app_configuration_service: IAppConfigurationService,
        os_notifier: IOsNotifier,
        email_service_factory: Callable[[EmailProviderSettings], IEmailService],
        channel_sender: IChannelSender,
    ) -> None:
        self._endpoints = endpoint_repository
        self._projects = project_repository
        self._app_configurations = app_configuration_service
        self._os = os_notifier
        self._email_service_factory = email_service_factory
        self._channel_sender = channel_sender

    async def handle(self, command: NotifyEndpointFailuresCommand) -> None:
        if not command.endpoint_ids:
            return
        settings = await self._app_configurations.get_settings(NotificationSettings)
        channels = await self._enabled_channels()
        if not (settings.os_enabled or settings.email_enabled or channels):
            return

        now = datetime.now(timezone.utc)
        cooldown = timedelta(hours=settings.renotify_after_hours)

        failed_by_project: dict[UUID, list[Endpoint]] = defaultdict(list)
        for endpoint in await self._endpoints.list_by_ids(list(command.endpoint_ids)):
            failed_by_project[endpoint.project_id].append(endpoint)

        for project_id, failed in failed_by_project.items():
            project = await self._projects.get_with_monitoring(project_id)
            if project is None or not project.is_active or not project.is_notification_due(now, cooldown):
                continue
            notification = _to_notification(project, failed, now)
            if await self._deliver(notification, settings, channels):
                project.mark_notified(now)
                await self._projects.save(project)

    async def _deliver(
        self, notification: ProjectDownDTO, settings: NotificationSettings, channels: list[ChannelSettings]
    ) -> bool:
        delivered = False
        if settings.os_enabled:
            title, message = _os_text(notification)
            delivered = await self._os.notify(title, message)
        if settings.email_enabled and await self._send_email(notification, settings.email_recipients):
            delivered = True
        if channels:
            title, body = channel_message(notification)
            results = await asyncio.gather(*(self._channel_sender.send(c, title, body) for c in channels))
            delivered = delivered or any(r.success for r in results)
        return delivered

    async def _enabled_channels(self) -> list[ChannelSettings]:
        try:
            found = [await self._app_configurations.get_settings(spec.settings_type) for spec in CHANNELS.values()]
        except VaultLockedError:
            logger.warning("Chat notifications skipped — the vault is locked")
            return []
        return [c for c in found if c.enabled and c.is_configured]

    async def _send_email(self, notification: ProjectDownDTO, recipients: list[str]) -> bool:
        try:
            email_settings = await self._app_configurations.get_settings(EmailProviderSettings)
        except VaultLockedError:
            logger.warning("Down notification email skipped — the vault is locked")
            return False
        if not email_settings.is_configured or not recipients:
            logger.info("Down notification email skipped — email is not set up")
            return False
        return await self._email_service_factory(email_settings).send_project_down(
            notification, recipients
        )


def _to_notification(
    project: Project, failed: list[Endpoint], detected_at: datetime
) -> ProjectDownDTO:
    environments = {e.id: e for e in project.monitoring.environments} if project.monitoring else {}
    items: list[FailedEndpointDTO] = []
    for endpoint in failed:
        environment = environments.get(endpoint.environment_id)
        items.append(
            FailedEndpointDTO(
                endpoint_name=endpoint.name,
                environment_name=environment.name if environment else "Unknown environment",
                url=(
                    endpoint.resolve_url(environment.base_url)
                    if environment
                    else (
                        endpoint.resolve_url(endpoint.base_url_override)
                        if endpoint.base_url_override
                        else endpoint.path
                    )
                ),
                status=endpoint.status,
                error=endpoint.last_error,
            )
        )
    return ProjectDownDTO(project_name=project.name, detected_at=detected_at, failed_endpoints=items)


def _os_text(notification: ProjectDownDTO) -> tuple[str, str]:
    endpoints = notification.failed_endpoints
    lines = [f"{e.endpoint_name} ({e.environment_name})" for e in endpoints[:_OS_MAX_LISTED_ENDPOINTS]]
    if len(endpoints) > _OS_MAX_LISTED_ENDPOINTS:
        lines.append(f"+{len(endpoints) - _OS_MAX_LISTED_ENDPOINTS} more")
    return f"{notification.project_name} is down", "\n".join(lines)
