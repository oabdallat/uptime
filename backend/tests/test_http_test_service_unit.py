import ssl

import httpx
import pytest

from src.application.commands.http_test.execute.try_http_request_command import (
    TryHttpRequestCommand,
    TryHttpRequestCommandHandler,
)
from src.application.interfaces.i_http_test_service import HttpTestRequest
from src.infrastructure.services.monitoring.http_test_service import HttpTestService


@pytest.mark.anyio
async def test_try_request_sends_headers_and_body_as_is():
    captured: dict[str, str] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["url"] = str(request.url)
        captured["authorization"] = request.headers.get("authorization", "")
        captured["body"] = request.content.decode()
        return httpx.Response(200, json={"accessToken": "tok-1"})

    service = HttpTestService(transport=httpx.MockTransport(handler))
    command_handler = TryHttpRequestCommandHandler(http_test_service=service)

    result = await command_handler.handle(
        TryHttpRequestCommand(
            method="POST",
            url="https://api.example.com/auth/token",
            headers={"Authorization": "Basic abc123"},
            body="grant_type=client_credentials&client_id=abc&client_secret=s3cret",
        )
    )

    assert captured["url"] == "https://api.example.com/auth/token"
    assert captured["authorization"] == "Basic abc123"
    assert captured["body"] == "grant_type=client_credentials&client_id=abc&client_secret=s3cret"
    assert result.status_code == 200
    assert result.body is not None and "accessToken" in result.body
    assert result.error is None


@pytest.mark.anyio
async def test_try_request_does_not_raise_for_error_status():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(401, json={"error": "invalid_client"})

    service = HttpTestService(transport=httpx.MockTransport(handler))
    command_handler = TryHttpRequestCommandHandler(http_test_service=service)

    result = await command_handler.handle(
        TryHttpRequestCommand(method="POST", url="https://api.example.com/token")
    )

    assert result.status_code == 401
    assert result.body is not None and "invalid_client" in result.body
    assert result.error is None


@pytest.mark.anyio
async def test_try_request_connection_error_is_reported():
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("connection refused", request=request)

    service = HttpTestService(transport=httpx.MockTransport(handler))
    command_handler = TryHttpRequestCommandHandler(http_test_service=service)

    result = await command_handler.handle(
        TryHttpRequestCommand(method="GET", url="https://unreachable.example.com")
    )

    assert result.status_code is None
    assert result.error is not None


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.mark.anyio
async def test_try_request_flags_certificate_errors():
    def handler(request: httpx.Request) -> httpx.Response:
        error = httpx.ConnectError("[SSL: CERTIFICATE_VERIFY_FAILED] unable to get local issuer certificate")
        error.__cause__ = ssl.SSLCertVerificationError("unable to get local issuer certificate")
        raise error

    service = HttpTestService(transport=httpx.MockTransport(handler))
    result = await service.try_request(HttpTestRequest(method="GET", url="https://self-signed.example.com"))

    assert result.certificate_error is True
    assert result.status_code is None


@pytest.mark.anyio
async def test_try_request_non_certificate_failure_is_not_flagged():
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("connection refused")

    service = HttpTestService(transport=httpx.MockTransport(handler))
    result = await service.try_request(HttpTestRequest(method="GET", url="https://down.example.com"))

    assert result.certificate_error is False
    assert result.error is not None
