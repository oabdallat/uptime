from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field, model_validator

from src.application.common.response_matching import check_json_schema
from src.application.common.validators import HttpMethod
from src.application.dto.auth.requests import ENDPOINT_AUTH_TYPES, AuthFields
from src.application.dto.camel_config import CAMEL_CONFIG
from src.domain.enums.endpoint_auth_mode_enum import EndpointAuthModeEnum
from src.domain.enums.response_match_mode_enum import ResponseMatchModeEnum


class EndpointFields(BaseModel):
    model_config = CAMEL_CONFIG

    name: str = Field(..., min_length=1, max_length=128)
    method: HttpMethod = "GET"
    path: str = Field(..., min_length=1, max_length=2048)
    headers: dict[str, str] = Field(default_factory=dict)
    query_params: dict[str, str] = Field(default_factory=dict)
    disabled_headers: dict[str, str] = Field(default_factory=dict)
    disabled_query_params: dict[str, str] = Field(default_factory=dict)
    body: Any | None = None
    encrypt_request_data: bool = False
    auth_mode: EndpointAuthModeEnum = EndpointAuthModeEnum.INHERIT
    auth: AuthFields | None = None
    timeout_seconds: float = Field(default=30.0, gt=0, le=300)
    verify_ssl: bool = True
    expected_status: int = Field(default=200, ge=100, le=599)
    match_mode: ResponseMatchModeEnum = ResponseMatchModeEnum.STATUS_ONLY
    expected_response: Any | None = None

    @model_validator(mode="after")
    def _check_expected_response(self) -> "EndpointFields":
        if self.match_mode != ResponseMatchModeEnum.STATUS_ONLY and self.expected_response is None:
            raise ValueError("expected_response is required unless match_mode is status_only")
        if self.match_mode == ResponseMatchModeEnum.JSON_SCHEMA:
            check_json_schema(self.expected_response)
        return self

    @model_validator(mode="after")
    def _check_auth(self) -> "EndpointFields":
        if self.auth_mode is not EndpointAuthModeEnum.CUSTOM:
            self.auth = None
        elif self.auth is None or self.auth.type not in ENDPOINT_AUTH_TYPES:
            raise ValueError("auth with an endpoint-level method is required when auth_mode is custom")
        return self


class CreateEndpointRequest(EndpointFields):
    project_id: UUID
    environment_id: UUID


class UpdateEndpointRequest(EndpointFields):
    is_active: bool = True
