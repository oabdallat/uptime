from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel

from src.application.dto.auth.responses import AuthDTO
from src.domain.enums.auth_type_enum import AuthTypeEnum
from src.domain.enums.endpoint_auth_mode_enum import EndpointAuthModeEnum
from src.domain.enums.endpoint_status_enum import EndpointStatusEnum
from src.domain.enums.response_match_mode_enum import ResponseMatchModeEnum


class EndpointListItemDTO(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)

    id: UUID
    project_id: UUID
    environment_id: UUID
    environment_name: str | None
    name: str
    method: str
    path: str
    expected_status: int
    match_mode: ResponseMatchModeEnum
    auth_mode: EndpointAuthModeEnum
    auth_type: AuthTypeEnum | None
    encrypt_request_data: bool
    is_active: bool
    status: EndpointStatusEnum
    last_checked_at: datetime | None
    last_error: str | None
    created_at: datetime


class EndpointDetailsDTO(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)

    id: UUID
    project_id: UUID
    environment_id: UUID
    name: str
    method: str
    path: str
    base_url_override: str | None
    headers: dict[str, Any]
    query_params: dict[str, str]
    disabled_headers: dict[str, Any]
    disabled_query_params: dict[str, str]
    body: Any | None
    encrypt_request_data: bool
    auth_mode: EndpointAuthModeEnum
    auth: AuthDTO | None
    timeout_seconds: float
    verify_ssl: bool
    expected_status: int
    match_mode: ResponseMatchModeEnum
    expected_response: Any | None
    is_active: bool
    status: EndpointStatusEnum
    last_checked_at: datetime | None
    last_check_attempted_at: datetime | None
    last_error: str | None
    created_at: datetime
    updated_at: datetime
