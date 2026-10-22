from __future__ import annotations

from collections.abc import Awaitable
from dataclasses import dataclass, field
from uuid import UUID

from src.application.dto.http_test.responses import TryHttpRequestResultDTO
from src.application.interfaces.i_environment_auth_service import IEnvironmentAuthService
from src.application.interfaces.i_http_test_service import HttpTestRequest, HttpTestResult, IHttpTestService
from src.domain.entities.aggregates.project.project import Project
from src.domain.entities.project_environment import ProjectEnvironment
from src.domain.interfaces.i_project_repository import IProjectRepository

_UNAUTHORIZED_STATUS = 401


@dataclass(frozen=True)
class TryHttpRequestCommand:
    method: str
    url: str
    headers: dict[str, str] = field(default_factory=dict)
    query_params: dict[str, str] = field(default_factory=dict)
    body: str | None = None
    verify_ssl: bool = True
    requires_auth: bool = False
    project_id: UUID | None = None
    environment_id: UUID | None = None


class TryHttpRequestCommandHandler:
    def __init__(
        self,
        http_test_service: IHttpTestService,
        project_repository: IProjectRepository | None = None,
        auth_service: IEnvironmentAuthService | None = None,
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
        def send(auth_headers: dict[str, str]) -> Awaitable[HttpTestResult]:
            return self._http_test.try_request(
                HttpTestRequest(
                    method=command.method,
                    url=command.url,
                    headers={**command.headers, **auth_headers},
                    query_params=command.query_params,
                    body=command.body,
                    verify_ssl=command.verify_ssl,
                )
            )

        target = await self._find_environment(command)
        if target is None or self._auth is None or self._projects is None:
            return await send({})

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
        if not command.requires_auth or command.project_id is None or command.environment_id is None:
            return None
        if self._projects is None:
            return None
        project = await self._projects.get_with_monitoring(command.project_id)
        if project is None or project.monitoring is None:
            return None
        environment = next(
            (e for e in project.monitoring.environments if e.id == command.environment_id), None
        )
        return (project, environment) if environment is not None else None
