from __future__ import annotations

from dataclasses import dataclass
from typing import Any
from uuid import UUID

from src.application.common.failure import Failure
from src.application.dto.endpoint.responses import EndpointDetailsDTO
from src.domain.entities.aggregates.endpoint.endpoint import Endpoint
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
    headers: dict[str, Any] | None
    query_params: dict[str, str] | None
    disabled_headers: dict[str, Any] | None
    disabled_query_params: dict[str, str] | None
    body: Any | None
    encrypt_request_data: bool
    requires_auth: bool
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

        endpoint = Endpoint.create(
            project_id=command.project_id,
            environment_id=command.environment_id,
            name=command.name,
            method=command.method,
            path=command.path,
            headers=command.headers,
            query_params=command.query_params,
            disabled_headers=command.disabled_headers,
            disabled_query_params=command.disabled_query_params,
            body=command.body,
            encrypt_request_data=command.encrypt_request_data,
            requires_auth=command.requires_auth,
            timeout_seconds=command.timeout_seconds,
            verify_ssl=command.verify_ssl,
            expected_status=command.expected_status,
            match_mode=command.match_mode,
            expected_response=command.expected_response,
        )
        await self._endpoints.save(endpoint)
        return _to_details_dto(endpoint)


def _to_details_dto(endpoint: Endpoint) -> EndpointDetailsDTO:
    return EndpointDetailsDTO(
        id=endpoint.id,
        project_id=endpoint.project_id,
        environment_id=endpoint.environment_id,
        name=endpoint.name,
        method=endpoint.method,
        path=endpoint.path,
        headers=endpoint.headers,
        query_params=endpoint.query_params,
        disabled_headers=endpoint.disabled_headers,
        disabled_query_params=endpoint.disabled_query_params,
        body=endpoint.body,
        encrypt_request_data=endpoint.encrypt_request_data,
        requires_auth=endpoint.requires_auth,
        timeout_seconds=endpoint.timeout_seconds,
        verify_ssl=endpoint.verify_ssl,
        expected_status=endpoint.expected_status,
        match_mode=endpoint.match_mode,
        expected_response=endpoint.expected_response,
        is_active=endpoint.is_active,
        status=endpoint.status,
        last_checked_at=endpoint.last_checked_at,
        last_check_attempted_at=endpoint.last_check_attempted_at,
        last_error=endpoint.last_error,
        created_at=endpoint.created_at,
        updated_at=endpoint.updated_at,
    )
