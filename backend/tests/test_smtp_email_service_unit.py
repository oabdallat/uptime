from dataclasses import replace
from datetime import datetime, timezone
from email.message import EmailMessage
from typing import Any

import socket
import ssl

import aiosmtplib
import pytest

from src.application.common.app_configurations.email_provider_settings import EmailProviderSettings
from src.application.dto.notification.responses import FailedEndpointDTO, ProjectDownDTO
from src.domain.enums.endpoint_status_enum import EndpointStatusEnum
from src.infrastructure.services.monitoring import smtp_email_service
from src.infrastructure.services.monitoring.smtp_email_service import SmtpEmailService
from src.infrastructure.services.monitoring.smtp_email_test_service import SmtpEmailTestService


def _report() -> ProjectDownDTO:
    return ProjectDownDTO(
        project_name="Shop",
        detected_at=datetime.now(timezone.utc),
        failed_endpoints=[
            FailedEndpointDTO(
                endpoint_name="Health",
                environment_name="Prod",
                url="https://api.example.com/health",
                status=EndpointStatusEnum.CORRUPTED,
                error="Expected status 200, got 500",
            )
        ],
    )


def _settings(**overrides: Any) -> EmailProviderSettings:
    base = EmailProviderSettings(
        smtp_host="smtp.example.com",
        smtp_port=587,
        smtp_security="starttls",
        smtp_username="mailer",
        smtp_password="secret",
        sender_email="alerts@example.com",
    )
    return replace(base, **overrides)


class _SendSpy:
    def __init__(self, error: Exception | None = None) -> None:
        self.error = error
        self.message: EmailMessage | None = None
        self.kwargs: dict = {}

    async def __call__(self, message: EmailMessage, **kwargs) -> tuple[dict, str]:
        self.message = message
        self.kwargs = kwargs
        if self.error:
            raise self.error
        return {}, "2.0.0 OK queued as abc123"


@pytest.mark.anyio
async def test_sends_multipart_message_with_report_details(monkeypatch: pytest.MonkeyPatch):
    spy = _SendSpy()
    monkeypatch.setattr(smtp_email_service.aiosmtplib, "send", spy)

    sent = await SmtpEmailService(_settings()).send_project_down(
        _report(), ["ops@example.com", "dev@example.com"]
    )

    assert sent is True
    assert spy.message is not None
    assert spy.message["From"] == "alerts@example.com"
    assert spy.message["To"] == "ops@example.com, dev@example.com"
    assert "Shop is down (1 endpoint(s))" in spy.message["Subject"]
    assert spy.message.is_multipart()
    text = spy.message.get_body(preferencelist=("plain",))
    html = spy.message.get_body(preferencelist=("html",))
    assert text is not None and "https://api.example.com/health" in text.get_content()
    assert html is not None and "Health" in html.get_content()
    assert spy.kwargs["recipients"] == ["ops@example.com", "dev@example.com"]
    assert spy.kwargs["hostname"] == "smtp.example.com"
    assert spy.kwargs["username"] == "mailer"
    assert spy.kwargs["password"] == "secret"


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("security", "use_tls", "start_tls"),
    [("starttls", False, True), ("ssl", True, False), ("none", False, False)],
)
async def test_maps_security_mode_to_tls_flags(
    monkeypatch: pytest.MonkeyPatch, security: str, use_tls: bool, start_tls: bool
):
    spy = _SendSpy()
    monkeypatch.setattr(smtp_email_service.aiosmtplib, "send", spy)

    await SmtpEmailService(_settings(smtp_security=security)).send_project_down(
        _report(), ["ops@example.com"]
    )

    assert spy.kwargs["use_tls"] is use_tls
    assert spy.kwargs["start_tls"] is start_tls


@pytest.mark.anyio
async def test_skips_authentication_when_no_credentials_are_set(monkeypatch: pytest.MonkeyPatch):
    spy = _SendSpy()
    monkeypatch.setattr(smtp_email_service.aiosmtplib, "send", spy)

    await SmtpEmailService(
        _settings(smtp_username=None, smtp_password=None, smtp_security="none")
    ).send_project_down(_report(), ["ops@example.com"])

    assert spy.kwargs["username"] is None
    assert spy.kwargs["password"] is None


@pytest.mark.anyio
@pytest.mark.parametrize(
    "error",
    [aiosmtplib.SMTPAuthenticationError(535, "bad credentials"), ConnectionRefusedError("refused")],
)
async def test_returns_false_when_delivery_fails(monkeypatch: pytest.MonkeyPatch, error: Exception):
    monkeypatch.setattr(smtp_email_service.aiosmtplib, "send", _SendSpy(error=error))

    sent = await SmtpEmailService(_settings()).send_project_down(_report(), ["ops@example.com"])

    assert sent is False


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


# region Test email service

@pytest.mark.anyio
async def test_test_service_sends_one_message_to_the_recipient(monkeypatch: pytest.MonkeyPatch):
    spy = _SendSpy()
    monkeypatch.setattr(smtp_email_service.aiosmtplib, "send", spy)

    result = await SmtpEmailTestService().send_test(_settings(), "me@example.com")

    assert result.success is True
    assert result.detail == "2.0.0 OK queued as abc123"  # the server's reply is surfaced
    assert spy.message is not None
    assert spy.message["To"] == "me@example.com"
    assert spy.kwargs["recipients"] == ["me@example.com"]
    assert spy.kwargs["timeout"] == 15.0


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("error", "code"),
    [
        (aiosmtplib.SMTPAuthenticationError(535, "bad credentials"), "auth_failed"),
        (aiosmtplib.SMTPSenderRefused(550, "no", "alerts@example.com"), "sender_refused"),
        (aiosmtplib.SMTPRecipientsRefused([]), "recipient_refused"),
        (aiosmtplib.SMTPNotSupported("no STARTTLS"), "unsupported"),
        (ssl.SSLError("wrong version number"), "tls_failed"),
        (aiosmtplib.SMTPConnectTimeoutError("timed out"), "timeout"),
        (ConnectionRefusedError("refused"), "connection_failed"),
        (socket.gaierror("name not known"), "connection_failed"),
        (aiosmtplib.SMTPServerDisconnected("closed"), "connection_failed"),
        (aiosmtplib.SMTPDataError(554, "spam"), "unknown"),
    ],
)
async def test_test_service_classifies_failures(
    monkeypatch: pytest.MonkeyPatch, error: Exception, code: str
):
    monkeypatch.setattr(smtp_email_service.aiosmtplib, "send", _SendSpy(error=error))

    result = await SmtpEmailTestService().send_test(_settings(), "me@example.com")

    assert result.success is False
    assert result.error_code == code
    assert result.detail

# endregion Test email service
