from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel

_CAMEL = ConfigDict(alias_generator=to_camel, populate_by_name=True)


class ProjectEnvironmentDTO(BaseModel):
    model_config = _CAMEL

    id: UUID
    name: str
    base_url: str
    is_default: bool
    sort_order: int
    has_token_request: bool
    token_request_method: str | None
    token_request_path: str | None
    token_request_headers: dict[str, str]
    token_request_query_params: dict[str, str]
    token_request_body: str | None
    token_access_field: str | None
    token_refresh_field: str | None
    has_refresh_request: bool
    refresh_request_method: str | None
    refresh_request_path: str | None
    refresh_request_headers: dict[str, str]
    refresh_request_query_params: dict[str, str]
    refresh_request_body: str | None
    has_cached_token: bool


class ProjectMonitoringProfileDTO(BaseModel):
    model_config = _CAMEL

    environments: list[ProjectEnvironmentDTO]


class ProjectListItemDTO(BaseModel):
    model_config = _CAMEL

    id: UUID
    name: str
    description: str | None
    icon: str | None
    color: str | None
    is_active: bool
    has_monitoring: bool
    endpoint_count: int
    created_at: datetime


class ProjectDetailsDTO(BaseModel):
    model_config = _CAMEL

    id: UUID
    name: str
    description: str | None
    icon: str | None
    color: str | None
    is_active: bool
    monitoring: ProjectMonitoringProfileDTO | None
    created_at: datetime
    updated_at: datetime
