import ssl
from email.message import EmailMessage
from email.utils import formatdate, make_msgid
from pathlib import Path

import aiosmtplib
from jinja2 import Environment, FileSystemLoader, select_autoescape

from src.application.common.app_configurations.email_provider_settings import EmailProviderSettings
from src.application.common.notification_text import credential_expiry_message
from src.application.dto.notification.responses import CredentialExpiryNotificationDTO, ProjectDownDTO
from src.application.interfaces.i_email_service import IEmailService
from src.application.interfaces.i_email_test_service import EmailTestErrorCode
from src.shared.logger import logger

_TEMPLATES_DIR = Path(__file__).resolve().parents[2] / "templates"  # src/infrastructure/templates
_env = Environment(
    loader=FileSystemLoader(_TEMPLATES_DIR),
    autoescape=select_autoescape(["html", "j2"]),
)

SMTP_TIMEOUT_SECONDS = 30.0


class SmtpEmailService(IEmailService):
    def __init__(self, settings: EmailProviderSettings) -> None:
        self._settings = settings

    async def send_project_down(self, notification: ProjectDownDTO, recipients: list[str]) -> bool:
        count = len(notification.failed_endpoints)
        try:
            message = new_message(
                self._settings.sender_email,
                recipients,
                f"Uptime — {notification.project_name} is down ({count} endpoint(s))",
            )
            message.set_content(_plain_text(notification))
            message.add_alternative(
                _env.get_template("project_down.html.j2").render(notification=notification),
                subtype="html",
            )
            await deliver_message(message, recipients, self._settings)
            return True
        except (aiosmtplib.SMTPException, OSError) as exc:
            logger.warning("Failed to send the project-down email: {error}", error=exc)
            return False
        except ValueError as exc:  # a header value the email package refuses (e.g. a newline)
            logger.warning("The project-down email could not be built: {error}", error=exc)
            return False


    async def send_credentials_expiring(
        self, notification: CredentialExpiryNotificationDTO, recipients: list[str]
    ) -> bool:
        title, body = credential_expiry_message(notification)
        try:
            message = new_message(self._settings.sender_email, recipients, f"Uptime — {title}")
            message.set_content(body)
            message.add_alternative(
                _env.get_template("credentials_expiring.html.j2").render(notification=notification),
                subtype="html",
            )
            await deliver_message(message, recipients, self._settings)
            return True
        except (aiosmtplib.SMTPException, OSError) as exc:
            logger.warning("Failed to send the credential-expiry email: {error}", error=exc)
            return False
        except ValueError as exc:
            logger.warning("The credential-expiry email could not be built: {error}", error=exc)
            return False


# region Shared SMTP helpers

def new_message(sender_email: str | None, recipients: list[str], subject: str) -> EmailMessage:
    message = EmailMessage()
    message["From"] = sender_email
    message["To"] = ", ".join(recipients)
    message["Subject"] = subject
    message["Date"] = formatdate(localtime=False)
    message["Message-ID"] = make_msgid(domain=_sender_domain(sender_email))
    return message


async def deliver_message(
    message: EmailMessage,
    recipients: list[str],
    settings: EmailProviderSettings,
    timeout: float = SMTP_TIMEOUT_SECONDS,
) -> str:
    _, response = await aiosmtplib.send(
        message,
        recipients=recipients,
        hostname=settings.smtp_host,
        port=settings.smtp_port,
        username=settings.smtp_username or None,
        password=settings.smtp_password or None,
        use_tls=settings.smtp_security == "ssl",
        start_tls=settings.smtp_security == "starttls",
        timeout=timeout,
    )
    return response


def classify_smtp_error(exc: Exception) -> EmailTestErrorCode:
    # order matters
    if isinstance(exc, aiosmtplib.SMTPAuthenticationError):
        return "auth_failed"
    if isinstance(exc, aiosmtplib.SMTPSenderRefused):
        return "sender_refused"
    if isinstance(exc, (aiosmtplib.SMTPRecipientRefused, aiosmtplib.SMTPRecipientsRefused)):
        return "recipient_refused"
    if isinstance(exc, aiosmtplib.SMTPNotSupported):
        return "unsupported"
    if isinstance(exc, ssl.SSLError):
        return "tls_failed"
    if isinstance(exc, TimeoutError):
        return "timeout"
    if isinstance(exc, (aiosmtplib.SMTPConnectError, aiosmtplib.SMTPServerDisconnected, OSError)):
        return "connection_failed"
    return "unknown"

# endregion Shared SMTP helpers


def _sender_domain(sender_email: str | None) -> str | None:
    if sender_email and "@" in sender_email:
        return sender_email.rsplit("@", 1)[1].strip(" >") or None
    return None


def _plain_text(notification: ProjectDownDTO) -> str:
    lines = [
        f"{notification.project_name} has {len(notification.failed_endpoints)} failing endpoint(s).",
        "",
    ]
    for item in notification.failed_endpoints:
        lines.append(f"- {item.endpoint_name} ({item.environment_name})")
        lines.append(f"  {item.url} [{item.status.value}]")
        if item.error:
            lines.append(f"  {item.error}")
    return "\n".join(lines)
