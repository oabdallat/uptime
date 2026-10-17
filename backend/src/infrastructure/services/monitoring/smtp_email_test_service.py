import aiosmtplib

from src.application.common.app_configurations.email_provider_settings import EmailProviderSettings
from src.application.interfaces.i_email_test_service import EmailTestResult, IEmailTestService
from src.shared.logger import logger
from src.infrastructure.services.monitoring.smtp_email_service import (
    classify_smtp_error,
    deliver_message,
    new_message,
)

_TEST_TIMEOUT_SECONDS = 15.0
_DETAIL_MAX_CHARS = 300


class SmtpEmailTestService(IEmailTestService):
    async def send_test(self, settings: EmailProviderSettings, recipient: str) -> EmailTestResult:
        message = new_message(settings.sender_email, [recipient], "Uptime — test email")
        message.set_content(
            "This is a test email from Uptime. Your email settings work and alerts "
            "will be delivered to this address."
        )
        try:
            response = await deliver_message(
                message, [recipient], settings, timeout=_TEST_TIMEOUT_SECONDS
            )
        except (aiosmtplib.SMTPException, OSError) as exc:
            code = classify_smtp_error(exc)
            logger.warning(
                "Test email to {recipient} failed ({code}): {error}",
                recipient=recipient, code=code, error=exc,
            )
            return EmailTestResult(error_code=code, detail=str(exc)[:_DETAIL_MAX_CHARS] or None)

        logger.info(
            "Test email to {recipient} accepted by {host}: {response}",
            recipient=recipient, host=settings.smtp_host, response=response,
        )
        return EmailTestResult(detail=response[:_DETAIL_MAX_CHARS].strip() or None)
