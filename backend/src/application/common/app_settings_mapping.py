from __future__ import annotations

from pydantic.alias_generators import to_camel

from src.application.common.app_configurations import (
    CHANNELS,
    ChannelSettings,
    EmailProviderSettings,
    MonitoringSettings,
    NotificationSettings,
)
from src.application.common.app_configurations.channel_settings import public_values, secrets_set
from src.application.dto.app_settings.responses import AppSettingsDTO, ChannelSettingsDTO
from src.application.interfaces.i_app_configuration_service import IAppConfigurationService
from src.domain.enums.notification_channel_enum import NotificationChannelEnum


async def load_app_settings_dto(app_configurations: IAppConfigurationService) -> AppSettingsDTO:
    channels = {
        kind: await app_configurations.get_settings(spec.settings_type) for kind, spec in CHANNELS.items()
    }
    return to_app_settings_dto(
        await app_configurations.get_settings(MonitoringSettings),
        await app_configurations.get_settings(NotificationSettings),
        await app_configurations.get_settings(EmailProviderSettings),
        channels,
    )


def to_app_settings_dto(
    monitoring: MonitoringSettings,
    notifications: NotificationSettings,
    email: EmailProviderSettings,
    channels: dict[NotificationChannelEnum, ChannelSettings],
) -> AppSettingsDTO:
    return AppSettingsDTO(
        is_email_configured=email.is_configured,
        smtp_host=email.smtp_host,
        smtp_port=email.smtp_port,
        smtp_security=email.smtp_security,
        smtp_username=email.smtp_username,
        has_smtp_password=email.smtp_password is not None,
        sender_email=email.sender_email,
        os_enabled=notifications.os_enabled,
        email_enabled=notifications.email_enabled,
        email_recipients=notifications.email_recipients,
        renotify_after_hours=notifications.renotify_after_hours,
        check_run_retention_days=monitoring.check_run_retention_days,
        default_endpoint_timeout_seconds=monitoring.default_endpoint_timeout_seconds,
        channels=[
            ChannelSettingsDTO(
                kind=kind,
                enabled=settings.enabled,
                is_configured=settings.is_configured,
                fields={to_camel(k): v for k, v in public_values(kind, settings).items()},  # camelCase on the wire
                secrets_set=[to_camel(name) for name in secrets_set(kind, settings)],
            )
            for kind, settings in channels.items()
        ],
    )
