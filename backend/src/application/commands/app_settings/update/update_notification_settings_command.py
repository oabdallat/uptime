from __future__ import annotations

from dataclasses import dataclass

from src.application.common.app_configurations import (
    EmailProviderSettings,
    MonitoringSettings,
    NotificationSettings,
)
from src.application.common.app_settings_mapping import to_app_settings_dto
from src.application.dto.app_settings.responses import AppSettingsDTO
from src.application.interfaces.i_app_configuration_service import IAppConfigurationService


@dataclass(frozen=True)
class UpdateNotificationSettingsCommand:
    os_enabled: bool
    email_enabled: bool
    email_recipients: list[str]
    renotify_after_hours: int


class UpdateNotificationSettingsCommandHandler:
    def __init__(self, app_configuration_service: IAppConfigurationService) -> None:
        self._app_configurations = app_configuration_service

    async def handle(self, command: UpdateNotificationSettingsCommand) -> AppSettingsDTO:
        notifications = NotificationSettings(
            os_enabled=command.os_enabled,
            email_enabled=command.email_enabled,
            email_recipients=command.email_recipients,
            renotify_after_hours=command.renotify_after_hours,
        )
        await self._app_configurations.save_settings(notifications)

        monitoring = await self._app_configurations.get_settings(MonitoringSettings)
        email = await self._app_configurations.get_settings(EmailProviderSettings)
        return to_app_settings_dto(monitoring, notifications, email)
