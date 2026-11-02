from __future__ import annotations

from dataclasses import dataclass
from typing import Any
from uuid import UUID

from src.application.common.endpoint_mapping import to_endpoint_details_dto
from src.application.common.failure import Failure
from src.application.dto.auth.requests import AuthFields, auth_parts
from src.application.dto.endpoint.responses import EndpointDetailsDTO
from src.domain.common.auth_config import InvalidEndpointAuthError, MissingAuthSecretError
from src.domain.entities.aggregates.endpoint.endpoint import Endpoint
from src.domain.enums.endpoint_auth_mode_enum import EndpointAuthModeEnum
from src.domain.enums.response_match_mode_enum import ResponseMatchModeEnum
from src.domain.interfaces.i_endpoint_repository import IEndpointRepository
from src.domain.interfaces.i_project_repository import IProjectRepository
from src.i18n.keys import Keys


@dataclass(frozen=True)
class CreateEndpointCommand:
    project_id: UUID
    environment_id: UUID
    name: str
    method: str
    path: str
    base_url_override: str | None
    headers: dict[str, Any] | None
    query_params: dict[str, str] | None
    disabled_headers: dict[str, Any] | None
    disabled_query_params: dict[str, str] | None
    body: Any | None
    encrypt_request_data: bool
    auth_mode: EndpointAuthModeEnum
    auth: AuthFields | None
    timeout_seconds: float
    verify_ssl: bool
    expected_status: int
    match_mode: ResponseMatchModeEnum
    expected_response: Any | None


class CreateEndpointCommandHandler:
    def __init__(
        self,
        endpoint_repository: IEndpointRepository,
        project_repository: IProjectRepository,
    ) -> None:
        self._endpoints = endpoint_repository
        self._projects = project_repository

    async def handle(self, command: CreateEndpointCommand) -> EndpointDetailsDTO | Failure:
        project = await self._projects.get_with_monitoring(command.project_id)
        if project is None:
            return Failure.not_found(Keys.project.not_found)
        if project.monitoring is None:
            return Failure.not_found(Keys.project.monitoring_not_enabled)
        if not any(e.id == command.environment_id for e in project.monitoring.environments):
            return Failure.not_found(Keys.project.environment_not_found)

        auth_type, auth_config = auth_parts(command.auth)
        try:
            endpoint = Endpoint.create(
                project_id=command.project_id,
                environment_id=command.environment_id,
                name=command.name,
                method=command.method,
                path=command.path,
                base_url_override=command.base_url_override,
                headers=command.headers,
                query_params=command.query_params,
                disabled_headers=command.disabled_headers,
                disabled_query_params=command.disabled_query_params,
                body=command.body,
                encrypt_request_data=command.encrypt_request_data,
                auth_mode=command.auth_mode,
                auth_type=auth_type,
                auth_config=auth_config,
                timeout_seconds=command.timeout_seconds,
                verify_ssl=command.verify_ssl,
                expected_status=command.expected_status,
                match_mode=command.match_mode,
                expected_response=command.expected_response,
            )
        except MissingAuthSecretError:
            return Failure(Keys.endpoint.auth_secret_required)
        except InvalidEndpointAuthError:
            return Failure(Keys.endpoint.invalid_auth)

        await self._endpoints.save(endpoint)
        return to_endpoint_details_dto(endpoint)
