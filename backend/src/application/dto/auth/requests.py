import re
from typing import Annotated, Any, Literal
from urllib.parse import urlparse

from pydantic import AfterValidator, BaseModel, Field, field_validator, model_validator

from src.application.common.validators import HttpMethod
from src.application.dto.camel_config import CAMEL_CONFIG
from src.domain.enums.auth_type_enum import AuthTypeEnum

_HEADER_NAME = re.compile(r"^[!#$%&'*+.^_`|~0-9A-Za-z-]+$")
_SCHEME = re.compile(r"^[A-Za-z0-9_-]+$")
_NON_CONFIG_FIELDS = {"type", "token_request"}
ENDPOINT_AUTH_TYPES = frozenset(AuthTypeEnum) - {AuthTypeEnum.NONE, AuthTypeEnum.LOGIN_REQUEST}


def _plain_text(value: str) -> str:
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in value):
        raise ValueError("must not contain control characters")
    return value


PlainText = Annotated[str, AfterValidator(_plain_text)]


# region Login request (a user-defined token endpoint)

class RefreshRequestFields(BaseModel):
    model_config = CAMEL_CONFIG

    method: HttpMethod = "POST"
    path: str | None = Field(default=None, max_length=2048)
    headers: dict[str, str] = Field(default_factory=dict)
    query_params: dict[str, str] = Field(default_factory=dict)
    body: str | None = Field(default=None, max_length=8192)


class TokenRequestFields(BaseModel):
    model_config = CAMEL_CONFIG

    method: HttpMethod = "POST"
    path: str | None = Field(default=None, max_length=2048)
    headers: dict[str, str] = Field(default_factory=dict)
    query_params: dict[str, str] = Field(default_factory=dict)
    body: str | None = Field(default=None, max_length=8192)
    access_field: str | None = Field(default=None, max_length=128)
    refresh_field: str | None = Field(default=None, max_length=128)
    refresh_request: RefreshRequestFields | None = None

# endregion Login request


# region Auth methods
class NoAuthFields(BaseModel):
    model_config = CAMEL_CONFIG

    type: Literal[AuthTypeEnum.NONE] = AuthTypeEnum.NONE


class BasicAuthFields(BaseModel):
    model_config = CAMEL_CONFIG

    type: Literal[AuthTypeEnum.BASIC] = AuthTypeEnum.BASIC
    username: PlainText = Field(..., min_length=1, max_length=256)
    password: PlainText | None = Field(default=None, max_length=1024)

    @field_validator("username")
    @classmethod
    def _no_colon(cls, v: str) -> str:
        if ":" in v:
            raise ValueError("must not contain ':'")
        return v


class BearerAuthFields(BaseModel):
    model_config = CAMEL_CONFIG

    type: Literal[AuthTypeEnum.BEARER] = AuthTypeEnum.BEARER
    token: PlainText | None = Field(default=None, max_length=4096)
    prefix: str = Field(default="Bearer", min_length=1, max_length=32, pattern=_SCHEME.pattern)


class ApiKeyAuthFields(BaseModel):
    model_config = CAMEL_CONFIG

    type: Literal[AuthTypeEnum.API_KEY] = AuthTypeEnum.API_KEY
    name: PlainText = Field(..., min_length=1, max_length=128)
    value: PlainText | None = Field(default=None, max_length=4096)
    location: Literal["header", "query"] = "header"

    @model_validator(mode="after")
    def _check_header_name(self) -> "ApiKeyAuthFields":
        if self.location == "header" and _HEADER_NAME.match(self.name) is None:
            raise ValueError("name is not a valid header name")
        return self


class OAuth2AuthFields(BaseModel):
    model_config = CAMEL_CONFIG

    type: Literal[AuthTypeEnum.OAUTH2] = AuthTypeEnum.OAUTH2
    grant_type: Literal["client_credentials", "password"] = "client_credentials"
    token_url: str = Field(..., min_length=1, max_length=2048)
    client_id: PlainText | None = Field(default=None, max_length=512)
    client_secret: PlainText | None = Field(default=None, max_length=1024)
    client_authentication: Literal["body", "basic_header"] = "body"
    scope: PlainText | None = Field(default=None, max_length=512)
    username: PlainText | None = Field(default=None, max_length=256)
    password: PlainText | None = Field(default=None, max_length=1024)

    @field_validator("token_url")
    @classmethod
    def _check_token_url(cls, v: str) -> str:
        parsed = urlparse(v)
        if parsed.scheme not in ("http", "https") or not parsed.netloc:
            raise ValueError("token_url must be an absolute http:// or https:// URL")
        return v

    @model_validator(mode="after")
    def _check_grant(self) -> "OAuth2AuthFields":
        if self.grant_type == "client_credentials" and not self.client_id:
            raise ValueError("client_id is required for the client_credentials grant")
        if self.grant_type == "password" and not self.username:
            raise ValueError("username is required for the password grant")
        if self.client_authentication == "basic_header" and not self.client_id:
            raise ValueError("client_id is required to authenticate the client with a header")
        return self


class LoginRequestAuthFields(BaseModel):
    model_config = CAMEL_CONFIG

    type: Literal[AuthTypeEnum.LOGIN_REQUEST] = AuthTypeEnum.LOGIN_REQUEST
    token_request: TokenRequestFields

    @field_validator("token_request")
    @classmethod
    def _check_path(cls, v: TokenRequestFields) -> TokenRequestFields:
        if not v.path:
            raise ValueError("a login request needs a path")
        return v


AuthFields = Annotated[
    NoAuthFields
    | BasicAuthFields
    | BearerAuthFields
    | ApiKeyAuthFields
    | OAuth2AuthFields
    | LoginRequestAuthFields,
    Field(discriminator="type"),
]

# endregion Auth methods


def auth_config_of(fields: BaseModel) -> dict[str, Any]:
    return fields.model_dump(exclude=_NON_CONFIG_FIELDS, exclude_none=True)


def auth_parts(auth: AuthFields | None) -> tuple[AuthTypeEnum, dict[str, Any]]:
    if auth is None:
        return AuthTypeEnum.NONE, {}
    return auth.type, auth_config_of(auth)
