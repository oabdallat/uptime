from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel

from src.application.dto.auth.responses import AuthDTO

_CAMEL = ConfigDict(alias_generator=to_camel, populate_by_name=True)


class ProjectEnvironmentDTO(BaseModel):
    model_config = _CAMEL

    id: UUID
    name: str
    base_url: str
    is_default: bool
    sort_order: int
    auth: AuthDTO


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
