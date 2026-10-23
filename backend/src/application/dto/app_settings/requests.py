from pydantic import BaseModel, Field, model_validator
from pydantic.alias_generators import to_snake

from src.application.common.app_configurations.email_provider_settings import (
    DEFAULT_SMTP_PORT,
    DEFAULT_SMTP_SECURITY,
    SmtpSecurity,
)
from src.application.common.app_configurations.notification_settings import DEFAULT_RENOTIFY_AFTER_HOURS
from src.application.common.app_configurations.channel_settings import check_channel_fields
from src.application.common.validators import EmailAddress
from src.application.dto.camel_config import CAMEL_CONFIG
from src.domain.enums.notification_channel_enum import NotificationChannelEnum


class UpdateNotificationSettingsRequest(BaseModel):
    model_config = CAMEL_CONFIG

    os_enabled: bool
    email_enabled: bool
    email_recipients: list[EmailAddress] = Field(default_factory=list, max_length=100)
    renotify_after_hours: int = Field(default=DEFAULT_RENOTIFY_AFTER_HOURS, ge=1, le=720)


class UpdateMonitoringSettingsRequest(BaseModel):
    model_config = CAMEL_CONFIG

    check_run_retention_days: int = Field(default=30, ge=1, le=3650)
    default_endpoint_timeout_seconds: float = Field(default=30.0, gt=0, le=300)


class SetEmailSettingsRequest(BaseModel):
    model_config = CAMEL_CONFIG

    smtp_host: str | None = Field(default=None, max_length=255)
    smtp_port: int = Field(default=DEFAULT_SMTP_PORT, ge=1, le=65535)
    smtp_security: SmtpSecurity = DEFAULT_SMTP_SECURITY
    smtp_username: str | None = Field(default=None, max_length=255)
    smtp_password: str | None = Field(default=None, max_length=512)  # None keeps, "" clears
    sender_email: EmailAddress | None = None


class SendTestEmailRequest(BaseModel):
    model_config = CAMEL_CONFIG

    smtp_host: str = Field(..., min_length=1, max_length=255)
    smtp_port: int = Field(default=DEFAULT_SMTP_PORT, ge=1, le=65535)
    smtp_security: SmtpSecurity = DEFAULT_SMTP_SECURITY
    smtp_username: str | None = Field(default=None, max_length=255)
    smtp_password: str | None = Field(default=None, max_length=512)  # None uses the stored one
    sender_email: EmailAddress
    recipient: EmailAddress


class SetChannelRequest(BaseModel):
    model_config = CAMEL_CONFIG

    kind: NotificationChannelEnum
    enabled: bool
    fields: dict[str, str | None] = Field(default_factory=dict)

    @model_validator(mode="after")
    def _check_fields(self) -> "SetChannelRequest":
        self.fields = check_channel_fields(self.kind, {to_snake(k): v for k, v in self.fields.items()})
        return self


class SendTestChannelRequest(BaseModel):
    model_config = CAMEL_CONFIG

    kind: NotificationChannelEnum
    fields: dict[str, str | None] = Field(default_factory=dict)

    @model_validator(mode="after")
    def _check_fields(self) -> "SendTestChannelRequest":
        self.fields = check_channel_fields(self.kind, {to_snake(k): v for k, v in self.fields.items()})
        return self
