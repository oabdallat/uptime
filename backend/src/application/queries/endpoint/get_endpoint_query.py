from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from src.application.common.failure import Failure
from src.application.dto.endpoint.responses import EndpointDetailsDTO
from src.domain.interfaces.i_endpoint_repository import IEndpointRepository
from src.i18n.keys import Keys


@dataclass(frozen=True)
class GetEndpointQuery:
    endpoint_id: UUID


class GetEndpointQueryHandler:
    def __init__(self, endpoint_repository: IEndpointRepository) -> None:
        self._endpoints = endpoint_repository

    async def handle(self, query: GetEndpointQuery) -> EndpointDetailsDTO | Failure:
        endpoint = await self._endpoints.get_by_id(query.endpoint_id)
        if endpoint is None:
            return Failure.not_found(Keys.endpoint.not_found)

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
