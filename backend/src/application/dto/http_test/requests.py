from uuid import UUID

from pydantic import BaseModel, Field, model_validator

from src.application.common.validators import HttpMethod
from src.application.dto.auth.requests import ENDPOINT_AUTH_TYPES, AuthFields
from src.application.dto.camel_config import CAMEL_CONFIG
from src.domain.enums.endpoint_auth_mode_enum import EndpointAuthModeEnum


class TryHttpRequestRequest(BaseModel):
    model_config = CAMEL_CONFIG

    method: HttpMethod = "GET"
    url: str = Field(..., min_length=1, max_length=2048)
    headers: dict[str, str] = Field(default_factory=dict)
    query_params: dict[str, str] = Field(default_factory=dict)
    body: str | None = Field(default=None, max_length=8192)
    verify_ssl: bool = True
    auth_mode: EndpointAuthModeEnum = EndpointAuthModeEnum.NONE
    auth: AuthFields | None = None
    project_id: UUID | None = None
    environment_id: UUID | None = None

    @model_validator(mode="after")
    def _check_auth(self) -> "TryHttpRequestRequest":
        if self.auth_mode is not EndpointAuthModeEnum.CUSTOM:
            self.auth = None
        elif self.auth is None or self.auth.type not in ENDPOINT_AUTH_TYPES:
            raise ValueError("auth with an endpoint-level method is required when auth_mode is custom")
        return self
