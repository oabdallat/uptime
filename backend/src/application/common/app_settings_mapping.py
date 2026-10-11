from __future__ import annotations

from src.application.common.app_configurations import (
    EmailProviderSettings,
    MonitoringSettings,
    NotificationSettings,
)
from src.application.dto.app_settings.responses import AppSettingsDTO


def to_app_settings_dto(
    monitoring: MonitoringSettings,
    notifications: NotificationSettings,
    email: EmailProviderSettings,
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
    )
