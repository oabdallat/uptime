from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from src.application.dto.endpoint.responses import EndpointListItemDTO
from src.application.dto.paged_response_dto import PagedResponseDTO
from src.domain.enums.endpoint_auth_mode_enum import EndpointAuthModeEnum
from src.domain.interfaces.i_endpoint_repository import IEndpointRepository
from src.domain.interfaces.i_project_repository import IProjectRepository


@dataclass(frozen=True)
class ListEndpointsQuery:
    page_no: int = 1
    page_size: int = 20
    project_id: UUID | None = None


class ListEndpointsQueryHandler:
    def __init__(
        self, endpoint_repository: IEndpointRepository, project_repository: IProjectRepository
    ) -> None:
        self._endpoints = endpoint_repository
        self._projects = project_repository

    async def handle(self, query: ListEndpointsQuery) -> PagedResponseDTO[EndpointListItemDTO]:
        endpoints, total = await self._endpoints.list_paginated(
            query.page_no, query.page_size, project_id=query.project_id
        )
        environment_names = await self._projects.environment_names(
            list({endpoint.environment_id for endpoint in endpoints})
        )
        return PagedResponseDTO(
            data=[
                EndpointListItemDTO(
                    id=endpoint.id,
                    project_id=endpoint.project_id,
                    environment_id=endpoint.environment_id,
                    environment_name=environment_names.get(endpoint.environment_id),
                    name=endpoint.name,
                    method=endpoint.method,
                    path=endpoint.path,
                    expected_status=endpoint.expected_status,
                    match_mode=endpoint.match_mode,
                    auth_mode=endpoint.auth_mode,
                    auth_type=(
                        endpoint.auth_type
                        if endpoint.auth_mode is EndpointAuthModeEnum.CUSTOM
                        else None
                    ),
                    encrypt_request_data=endpoint.encrypt_request_data,
                    is_active=endpoint.is_active,
                    status=endpoint.status,
                    last_checked_at=endpoint.last_checked_at,
                    last_error=endpoint.last_error,
                    created_at=endpoint.created_at,
                )
                for endpoint in endpoints
            ],
            total_count=total,
            page_no=query.page_no,
            page_size=query.page_size,
        )
