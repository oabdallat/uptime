from __future__ import annotations

from src.application.common.auth_mapping import to_auth_dto
from src.application.dto.endpoint.responses import EndpointDetailsDTO
from src.domain.entities.aggregates.endpoint.endpoint import Endpoint
from src.domain.enums.endpoint_auth_mode_enum import EndpointAuthModeEnum


def to_endpoint_details_dto(endpoint: Endpoint) -> EndpointDetailsDTO:
    return EndpointDetailsDTO(
        id=endpoint.id,
        project_id=endpoint.project_id,
        environment_id=endpoint.environment_id,
        name=endpoint.name,
        method=endpoint.method,
        path=endpoint.path,
        base_url_override=endpoint.base_url_override,
        headers=endpoint.headers,
        query_params=endpoint.query_params,
        disabled_headers=endpoint.disabled_headers,
        disabled_query_params=endpoint.disabled_query_params,
        body=endpoint.body,
        encrypt_request_data=endpoint.encrypt_request_data,
        auth_mode=endpoint.auth_mode,
        auth=to_auth_dto(endpoint) if endpoint.auth_mode is EndpointAuthModeEnum.CUSTOM else None,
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
