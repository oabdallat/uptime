from typing import Any

from pydantic import BaseModel

from src.application.dto.camel_config import CAMEL_CONFIG
from src.domain.enums.auth_type_enum import AuthTypeEnum


class RefreshRequestDTO(BaseModel):
    model_config = CAMEL_CONFIG

    method: str
    path: str
    headers: dict[str, str]
    query_params: dict[str, str]
    body: str | None


class LoginRequestDTO(BaseModel):
    model_config = CAMEL_CONFIG

    method: str
    path: str
    headers: dict[str, str]
    query_params: dict[str, str]
    body: str | None
    access_field: str | None
    refresh_field: str | None
    refresh_request: RefreshRequestDTO | None


class AuthDTO(BaseModel):
    model_config = CAMEL_CONFIG

    type: AuthTypeEnum
    config: dict[str, Any]
    secrets_set: list[str]
    has_cached_token: bool
    login_request: LoginRequestDTO | None = None
