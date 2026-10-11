from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel

from src.application.common.app_configurations.email_provider_settings import SmtpSecurity
from src.application.interfaces.i_email_test_service import EmailTestErrorCode


class AppSettingsDTO(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)

    is_email_configured: bool
    smtp_host: str | None
    smtp_port: int
    smtp_security: SmtpSecurity
    smtp_username: str | None
    has_smtp_password: bool
    sender_email: str | None
    os_enabled: bool
    email_enabled: bool
    email_recipients: list[str]
    renotify_after_hours: int
    check_run_retention_days: int
    default_endpoint_timeout_seconds: float


class EmailTestResultDTO(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)

    success: bool
    error_code: EmailTestErrorCode | None
    detail: str | None


class OsTestResultDTO(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)

    success: bool
