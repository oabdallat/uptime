from __future__ import annotations

from dataclasses import dataclass

from src.application.common.app_configurations.email_provider_settings import (
    EmailProviderSettings,
    SmtpSecurity,
)
from src.application.dto.app_settings.responses import EmailTestResultDTO
from src.application.interfaces.i_app_configuration_service import IAppConfigurationService
from src.application.interfaces.i_email_test_service import IEmailTestService


@dataclass(frozen=True)
class SendTestEmailCommand:
    smtp_host: str
    smtp_port: int
    smtp_security: SmtpSecurity
    smtp_username: str | None
    smtp_password: str | None  # None falls back to the stored password
    sender_email: str
    recipient: str


class SendTestEmailCommandHandler:
    def __init__(
        self,
        app_configuration_service: IAppConfigurationService,
        email_test_service: IEmailTestService,
    ) -> None:
        self._app_configurations = app_configuration_service
        self._email_test = email_test_service

    async def handle(self, command: SendTestEmailCommand) -> EmailTestResultDTO:
        password = command.smtp_password
        if password is None:
            password = (await self._app_configurations.get_settings(EmailProviderSettings)).smtp_password

        result = await self._email_test.send_test(
            EmailProviderSettings(
                smtp_host=command.smtp_host,
                smtp_port=command.smtp_port,
                smtp_security=command.smtp_security,
                smtp_username=command.smtp_username,
                smtp_password=password,
                sender_email=command.sender_email,
            ),
            command.recipient,
        )
        return EmailTestResultDTO(
            success=result.success, error_code=result.error_code, detail=result.detail
        )
