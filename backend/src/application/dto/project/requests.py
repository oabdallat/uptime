from urllib.parse import urlparse

from pydantic import BaseModel, Field, field_validator

from src.application.dto.auth.requests import AuthFields, NoAuthFields
from src.application.dto.camel_config import CAMEL_CONFIG


class ProjectEnvironmentFields(BaseModel):
    model_config = CAMEL_CONFIG

    name: str = Field(..., min_length=1, max_length=64)
    base_url: str = Field(..., min_length=1, max_length=2048)
    is_default: bool = False
    sort_order: int = 0
    auth: AuthFields = Field(default_factory=NoAuthFields)

    @field_validator("base_url")
    @classmethod
    def _check_base_url(cls, v: str) -> str:
        parsed = urlparse(v)
        if parsed.scheme not in ("http", "https") or not parsed.netloc:
            raise ValueError("base_url must be an absolute http:// or https:// URL")
        return v


class AddProjectEnvironmentRequest(ProjectEnvironmentFields):
    pass


class UpdateProjectEnvironmentRequest(ProjectEnvironmentFields):
    pass


class EnableMonitoringRequest(BaseModel):
    model_config = CAMEL_CONFIG

    environments: list[ProjectEnvironmentFields] = Field(default_factory=list)


class CreateProjectRequest(BaseModel):
    model_config = CAMEL_CONFIG

    name: str = Field(..., min_length=1, max_length=128)
    description: str | None = Field(default=None, max_length=512)
    icon: str | None = Field(default=None, max_length=64)
    color: str | None = Field(default=None, max_length=16)
    monitoring: EnableMonitoringRequest | None = None


class UpdateProjectRequest(BaseModel):
    model_config = CAMEL_CONFIG

    name: str = Field(..., min_length=1, max_length=128)
    description: str | None = Field(default=None, max_length=512)
    icon: str | None = Field(default=None, max_length=64)
    color: str | None = Field(default=None, max_length=16)
    is_active: bool = True
