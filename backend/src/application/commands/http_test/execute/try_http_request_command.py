from __future__ import annotations

from collections.abc import Awaitable
from dataclasses import dataclass, field
from uuid import UUID

from src.application.common.request_template import REFRESH_TOKEN_PLACEHOLDER, substitute_refresh_token
from src.application.dto.auth.requests import AuthFields, auth_parts
from src.application.dto.http_test.responses import TryHttpRequestResultDTO
from src.application.interfaces.i_auth_service import NO_AUTH, IAuthService, RequestAuth
from src.application.interfaces.i_http_test_service import HttpTestRequest, HttpTestResult, IHttpTestService
from src.domain.entities.aggregates.project.project import Project
from src.domain.entities.project_environment import ProjectEnvironment
from src.domain.enums.auth_type_enum import AuthTypeEnum
from src.domain.enums.endpoint_auth_mode_enum import EndpointAuthModeEnum
from src.domain.interfaces.i_project_repository import IProjectRepository

_UNAUTHORIZED_STATUS = 401
_NO_REFRESH_TOKEN_ERROR = (
    "No refresh token is stored for this environment yet. It is saved the first time a check logs in."
)


@dataclass(frozen=True)
class TryHttpRequestCommand:
    method: str
    url: str
    headers: dict[str, str] = field(default_factory=dict)
    query_params: dict[str, str] = field(default_factory=dict)
    body: str | None = None
    verify_ssl: bool = True
    auth_mode: EndpointAuthModeEnum = EndpointAuthModeEnum.NONE
    auth: AuthFields | None = None
    project_id: UUID | None = None
    environment_id: UUID | None = None


class TryHttpRequestCommandHandler:
    def __init__(
        self,
        http_test_service: IHttpTestService,
        project_repository: IProjectRepository | None = None,
        auth_service: IAuthService | None = None,
    ) -> None:
        self._http_test = http_test_service
        self._projects = project_repository
        self._auth = auth_service

    async def handle(self, command: TryHttpRequestCommand) -> TryHttpRequestResultDTO:
        result = await self._send(command)
        return TryHttpRequestResultDTO(
            status_code=result.status_code,
            headers=result.headers,
            body=result.body,
            duration_ms=result.duration_ms,
            error=result.error,
            certificate_error=result.certificate_error,
        )

    async def _send(self, command: TryHttpRequestCommand) -> HttpTestResult:
        target = await self._find_environment(command)

        if _uses_refresh_token(command):
            refresh_token = (
                self._auth.stored_refresh_token(target[1]) if target and self._auth else None
            )
            if refresh_token is None:
                return HttpTestResult(
                    status_code=None, headers={}, body=None, duration_ms=0, error=_NO_REFRESH_TOKEN_ERROR
                )
            command = _with_refresh_token(command, refresh_token)

        def send(auth: RequestAuth) -> Awaitable[HttpTestResult]:
            return self._http_test.try_request(
                HttpTestRequest(
                    method=command.method,
                    url=command.url,
                    headers={**command.headers, **auth.headers},
                    query_params={**command.query_params, **auth.query_params},
                    body=command.body,
                    verify_ssl=command.verify_ssl,
                )
            )

        if self._auth is None or command.auth_mode is EndpointAuthModeEnum.NONE:
            return await send(NO_AUTH)

        if command.auth_mode is EndpointAuthModeEnum.CUSTOM:
            auth_type, config = auth_parts(command.auth)
            return await send(await self._auth.authenticate_once(auth_type, config, command.verify_ssl))

        if target is None or self._projects is None or target[1].auth_type is AuthTypeEnum.NONE:
            return await send(NO_AUTH)

        project, environment = target
        stale = environment.cached_access_token_encrypted
        result = await self._auth.with_auth_retry(
            environment,
            command.verify_ssl,
            send,
            lambda r: r.status_code == _UNAUTHORIZED_STATUS,
        )
        if environment.cached_access_token_encrypted != stale:
            await self._projects.save(project)
        return result

    async def _find_environment(
        self, command: TryHttpRequestCommand
    ) -> tuple[Project, ProjectEnvironment] | None:
        if command.project_id is None or command.environment_id is None or self._projects is None:
            return None
        project = await self._projects.get_with_monitoring(command.project_id)
        if project is None or project.monitoring is None:
            return None
        environment = next(
            (e for e in project.monitoring.environments if e.id == command.environment_id), None
        )
        return (project, environment) if environment is not None else None


def _uses_refresh_token(command: TryHttpRequestCommand) -> bool:
    values = [*command.headers.values(), *command.query_params.values(), command.body or ""]
    return any(REFRESH_TOKEN_PLACEHOLDER in value for value in values)


def _with_refresh_token(command: TryHttpRequestCommand, refresh_token: str) -> TryHttpRequestCommand:
    return TryHttpRequestCommand(
        method=command.method,
        url=command.url,
        headers={k: substitute_refresh_token(v, refresh_token) for k, v in command.headers.items()},
        query_params={
            k: substitute_refresh_token(v, refresh_token) for k, v in command.query_params.items()
        },
        body=substitute_refresh_token(command.body, refresh_token) if command.body else None,
        verify_ssl=command.verify_ssl,
        auth_mode=command.auth_mode,
        auth=command.auth,
        project_id=command.project_id,
        environment_id=command.environment_id,
    )
