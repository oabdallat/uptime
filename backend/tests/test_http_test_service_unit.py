import ssl

import httpx
import pytest
from cryptography.fernet import Fernet
from sqlalchemy.ext.asyncio import AsyncSession

from src.application.commands.http_test.execute.try_http_request_command import (
    TryHttpRequestCommand,
    TryHttpRequestCommandHandler,
)
from src.application.interfaces.i_http_test_service import HttpTestRequest
from src.domain.entities.aggregates.project.project import Project
from src.domain.entities.project_environment import ProjectEnvironment
from src.domain.entities.project_monitoring_profile import ProjectMonitoringProfile
from src.infrastructure.repositories.project_repository import SQLProjectRepository
from src.infrastructure.services.monitoring.auth_service import AuthService
from src.application.dto.auth.requests import BasicAuthFields
from src.domain.enums.auth_type_enum import AuthTypeEnum
from src.domain.enums.endpoint_auth_mode_enum import EndpointAuthModeEnum
from src.infrastructure.services.monitoring.http_test_service import HttpTestService
from src.infrastructure.services.security.cryptography_service import CryptographyService
from src.infrastructure.services.security.key_holder import key_holder
from tests.test_run_checks_command_unit import preserve_key_holder  # noqa: F401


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


@pytest.mark.anyio
async def test_try_request_with_auth_fetches_token_and_retries_on_401(
    db_session: AsyncSession, preserve_key_holder
):
    key_holder.set_key(Fernet.generate_key())
    project = Project.create(name="P")
    monitoring = ProjectMonitoringProfile.create()
    environment = ProjectEnvironment.create(name="Default", base_url="https://api.example.com", is_default=True)
    environment.set_auth(AuthTypeEnum.LOGIN_REQUEST, {})
    environment.set_token_request(
        method="POST", path="/oauth/token", headers={}, query_params={}, body=None,
        access_field=None, refresh_field=None,
    )
    monitoring.add_environment(environment)
    project.enable_monitoring(monitoring)
    projects = SQLProjectRepository(db_session)
    await projects.save(project)

    seen: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/oauth/token":
            return httpx.Response(200, json={"access_token": "fresh"})
        seen.append(request.headers.get("authorization", ""))
        if request.headers.get("authorization") == "Bearer fresh":
            return httpx.Response(200, json={"ok": True})
        return httpx.Response(401)

    transport = httpx.MockTransport(handler)
    command_handler = TryHttpRequestCommandHandler(
        http_test_service=HttpTestService(transport=transport),
        project_repository=projects,
        auth_service=AuthService(CryptographyService(), transport=transport),
    )

    result = await command_handler.handle(
        TryHttpRequestCommand(
            method="GET",
            url="https://api.example.com/orders",
            auth_mode=EndpointAuthModeEnum.INHERIT,
            project_id=project.id,
            environment_id=environment.id,
        )
    )

    assert result.status_code == 200
    assert seen == ["Bearer fresh"]


async def _saved_environment(db_session: AsyncSession, *, refresh_token: str | None):
    project = Project.create(name="P")
    monitoring = ProjectMonitoringProfile.create()
    environment = ProjectEnvironment.create(name="Default", base_url="https://api.example.com", is_default=True)
    if refresh_token is not None:
        crypto = CryptographyService()
        environment.cache_credentials(
            access_token_encrypted=crypto.encrypt_string("access"),
            refresh_token_encrypted=crypto.encrypt_string(refresh_token),
        )
    monitoring.add_environment(environment)
    project.enable_monitoring(monitoring)
    projects = SQLProjectRepository(db_session)
    await projects.save(project)
    return projects, project, environment


@pytest.mark.anyio
async def test_try_request_substitutes_the_stored_refresh_token(
    db_session: AsyncSession, preserve_key_holder
):
    key_holder.set_key(Fernet.generate_key())
    projects, project, environment = await _saved_environment(db_session, refresh_token="rt-old")
    captured: dict[str, str] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["body"] = request.content.decode()
        captured["header"] = request.headers.get("x-refresh", "")
        return httpx.Response(200, json={"ok": True})

    transport = httpx.MockTransport(handler)
    command_handler = TryHttpRequestCommandHandler(
        http_test_service=HttpTestService(transport=transport),
        project_repository=projects,
        auth_service=AuthService(CryptographyService(), transport=transport),
    )

    result = await command_handler.handle(
        TryHttpRequestCommand(
            method="POST",
            url="https://api.example.com/refresh",
            headers={"X-Refresh": "{{refreshToken}}"},
            body='{"RefreshToken": "{{refreshToken}}"}',
            project_id=project.id,
            environment_id=environment.id,
        )
    )

    assert result.status_code == 200
    assert captured == {"body": '{"RefreshToken": "rt-old"}', "header": "rt-old"}


@pytest.mark.anyio
async def test_try_request_reports_when_no_refresh_token_is_stored(
    db_session: AsyncSession, preserve_key_holder
):
    key_holder.set_key(Fernet.generate_key())
    projects, project, environment = await _saved_environment(db_session, refresh_token=None)
    sent: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        sent.append(request)
        return httpx.Response(200)

    transport = httpx.MockTransport(handler)
    command_handler = TryHttpRequestCommandHandler(
        http_test_service=HttpTestService(transport=transport),
        project_repository=projects,
        auth_service=AuthService(CryptographyService(), transport=transport),
    )

    result = await command_handler.handle(
        TryHttpRequestCommand(
            method="POST",
            url="https://api.example.com/refresh",
            body='{"RefreshToken": "{{refreshToken}}"}',
            project_id=project.id,
            environment_id=environment.id,
        )
    )

    assert sent == []
    assert result.status_code is None
    assert result.error is not None and "refresh token" in result.error


# region Auth methods

def _auth_command_handler(projects, transport: httpx.MockTransport) -> TryHttpRequestCommandHandler:
    return TryHttpRequestCommandHandler(
        http_test_service=HttpTestService(transport=transport),
        project_repository=projects,
        auth_service=AuthService(CryptographyService(), transport=transport),
    )


@pytest.mark.anyio
async def test_try_request_inherit_sends_the_environments_static_credentials(
    db_session: AsyncSession, preserve_key_holder
):
    key_holder.set_key(Fernet.generate_key())
    projects, project, environment = await _saved_environment(db_session, refresh_token=None)
    environment.set_auth(AuthTypeEnum.API_KEY, {"name": "key", "value": "k1", "location": "query"})
    await projects.save(project)
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200)

    result = await _auth_command_handler(projects, httpx.MockTransport(handler)).handle(
        TryHttpRequestCommand(
            method="GET", url="https://api.example.com/orders", query_params={"page": "1"},
            auth_mode=EndpointAuthModeEnum.INHERIT,
            project_id=project.id, environment_id=environment.id,
        )
    )

    assert result.status_code == 200
    assert dict(seen[0].url.params) == {"page": "1", "key": "k1"}


@pytest.mark.anyio
async def test_try_request_custom_uses_the_unsaved_settings_and_ignores_the_environment(
    db_session: AsyncSession, preserve_key_holder
):
    key_holder.set_key(Fernet.generate_key())
    projects, project, environment = await _saved_environment(db_session, refresh_token=None)
    environment.set_auth(AuthTypeEnum.BEARER, {"token": "environment-token"})
    await projects.save(project)
    seen: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request.headers.get("authorization", ""))
        return httpx.Response(200)

    result = await _auth_command_handler(projects, httpx.MockTransport(handler)).handle(
        TryHttpRequestCommand(
            method="GET", url="https://api.example.com/orders",
            auth_mode=EndpointAuthModeEnum.CUSTOM,
            auth=BasicAuthFields(username="ada", password="pw"),
            project_id=project.id, environment_id=environment.id,
        )
    )

    assert result.status_code == 200
    assert seen == ["Basic YWRhOnB3"]


@pytest.mark.anyio
async def test_try_request_none_sends_no_credentials(db_session: AsyncSession, preserve_key_holder):
    key_holder.set_key(Fernet.generate_key())
    projects, project, environment = await _saved_environment(db_session, refresh_token=None)
    environment.set_auth(AuthTypeEnum.BEARER, {"token": "environment-token"})
    await projects.save(project)
    seen: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request.headers.get("authorization", ""))
        return httpx.Response(200)

    await _auth_command_handler(projects, httpx.MockTransport(handler)).handle(
        TryHttpRequestCommand(
            method="GET", url="https://api.example.com/orders",
            auth_mode=EndpointAuthModeEnum.NONE,
            project_id=project.id, environment_id=environment.id,
        )
    )

    assert seen == [""]

# endregion Auth methods
