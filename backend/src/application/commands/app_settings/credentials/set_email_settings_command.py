from __future__ import annotations

from dataclasses import dataclass

from src.application.common.app_configurations.email_provider_settings import (
    EmailProviderSettings,
    SmtpSecurity,
)
from src.application.common.app_configurations import MonitoringSettings, NotificationSettings
from src.application.common.app_settings_mapping import to_app_settings_dto
from src.application.dto.app_settings.responses import AppSettingsDTO
from src.application.interfaces.i_app_configuration_service import IAppConfigurationService


@dataclass(frozen=True)
class SetEmailSettingsCommand:
    smtp_host: str | None
    smtp_port: int
    smtp_security: SmtpSecurity
    smtp_username: str | None
    smtp_password: str | None  # None keeps the stored password, "" clears it
    sender_email: str | None


class SetEmailSettingsCommandHandler:
    def __init__(self, app_configuration_service: IAppConfigurationService) -> None:
        self._app_configurations = app_configuration_service

    async def handle(self, command: SetEmailSettingsCommand) -> AppSettingsDTO:
        existing = await self._app_configurations.get_settings(EmailProviderSettings)

        if command.smtp_password is None:
            smtp_password = existing.smtp_password
        elif command.smtp_password == "":
            smtp_password = None
        else:
            smtp_password = command.smtp_password

        email = EmailProviderSettings(
            smtp_host=command.smtp_host,
            smtp_port=command.smtp_port,
            smtp_security=command.smtp_security,
            smtp_username=command.smtp_username,
            smtp_password=smtp_password,
            sender_email=command.sender_email,
        )
        await self._app_configurations.save_settings(email)

        monitoring = await self._app_configurations.get_settings(MonitoringSettings)
        notifications = await self._app_configurations.get_settings(NotificationSettings)
        return to_app_settings_dto(monitoring, notifications, email)
