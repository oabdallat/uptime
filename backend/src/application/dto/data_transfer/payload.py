from __future__ import annotations

from enum import Enum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from pydantic.alias_generators import to_camel

from src.application.common.response_matching import check_json_schema
from src.application.dto.auth.requests import ENDPOINT_AUTH_TYPES, AuthFields, NoAuthFields
from src.application.common.validators import (
    EmailAddress,
    HttpMethod,
    check_http_base_url,
    check_min_interval,
)
from src.application.common.app_configurations.email_provider_settings import (
    DEFAULT_SMTP_PORT,
    DEFAULT_SMTP_SECURITY,
    SmtpSecurity,
)
from src.application.common.app_configurations.notification_settings import DEFAULT_RENOTIFY_AFTER_HOURS
from src.domain.enums.cron_job_scope_enum import CronJobScopeEnum
from src.domain.enums.endpoint_auth_mode_enum import EndpointAuthModeEnum
from src.domain.enums.response_match_mode_enum import ResponseMatchModeEnum
from src.domain.enums.trigger_type_enum import TriggerTypeEnum

_STRICT = ConfigDict(alias_generator=to_camel, populate_by_name=True, extra="forbid")

MAX_PROJECTS = 1_000
MAX_ENVIRONMENTS_PER_PROJECT = 50
MAX_ENDPOINTS_PER_PROJECT = 5_000
MAX_CRON_JOBS = 5_000
MAX_MAP_ENTRIES = 100


class DataCategory(str, Enum):
    PROJECTS = "projects"  # projects + their environments + their endpoints
    CRON_JOBS = "cron_jobs"
    SETTINGS = "settings"
    EMAIL_CREDENTIALS = "email_credentials"


# region Projects

class ExportedEnvironment(BaseModel):
    model_config = _STRICT

    name: str = Field(..., min_length=1, max_length=64)
    base_url: str = Field(..., min_length=1, max_length=2048)
    is_default: bool = False
    sort_order: int = Field(default=0, ge=0, le=10_000)
    auth: AuthFields = Field(default_factory=NoAuthFields)

    @model_validator(mode="before")
    @classmethod
    def _upgrade_legacy_token_request(cls, data: Any) -> Any:
        # Files written before auth methods existed carried a bare login request.
        if isinstance(data, dict) and "auth" not in data:
            legacy = data.get("tokenRequest", data.get("token_request"))
            data = {k: v for k, v in data.items() if k not in ("tokenRequest", "token_request")}
            if legacy is not None:
                data["auth"] = {"type": "login_request", "tokenRequest": legacy}
        return data

    @field_validator("base_url")
    @classmethod
    def _check_base_url(cls, v: str) -> str:
        return check_http_base_url(v)


class ExportedEndpoint(BaseModel):
    model_config = _STRICT

    ref: str = Field(..., min_length=1, max_length=64)
    environment: str = Field(..., min_length=1, max_length=64)  # environment *name*
    name: str = Field(..., min_length=1, max_length=128)
    method: HttpMethod = "GET"
    path: str = Field(..., min_length=1, max_length=2048)
    base_url_override: str | None = Field(default=None, max_length=2048)
    headers: dict[str, str] = Field(default_factory=dict, max_length=MAX_MAP_ENTRIES)
    query_params: dict[str, str] = Field(default_factory=dict, max_length=MAX_MAP_ENTRIES)
    disabled_headers: dict[str, str] = Field(default_factory=dict, max_length=MAX_MAP_ENTRIES)
    disabled_query_params: dict[str, str] = Field(default_factory=dict, max_length=MAX_MAP_ENTRIES)
    body: Any | None = None
    encrypt_request_data: bool = False
    auth_mode: EndpointAuthModeEnum = EndpointAuthModeEnum.INHERIT
    auth: AuthFields | None = None
    timeout_seconds: float = Field(default=30.0, gt=0, le=300)
    verify_ssl: bool = True
    expected_status: int = Field(default=200, ge=100, le=599)
    match_mode: ResponseMatchModeEnum = ResponseMatchModeEnum.STATUS_ONLY
    expected_response: Any | None = None
    is_active: bool = True

    @model_validator(mode="before")
    @classmethod
    def _upgrade_legacy_requires_auth(cls, data: Any) -> Any:
        if isinstance(data, dict) and "authMode" not in data and "auth_mode" not in data:
            legacy = data.get("requiresAuth", data.get("requires_auth"))
            data = {k: v for k, v in data.items() if k not in ("requiresAuth", "requires_auth")}
            if legacy is not None:
                has_override = bool(data.get("baseUrlOverride") or data.get("base_url_override"))
                data["authMode"] = "inherit" if legacy and not has_override else "none"
        return data

    @field_validator("base_url_override")
    @classmethod
    def _check_base_url_override(cls, v: str | None) -> str | None:
        v = (v or "").strip()
        if not v:
            return None
        return check_http_base_url(v, "base_url_override")

    @model_validator(mode="after")
    def _check_expected_response(self) -> ExportedEndpoint:
        if self.base_url_override and self.auth_mode is EndpointAuthModeEnum.INHERIT:
            if "auth_mode" in self.model_fields_set:
                raise ValueError("auth_mode cannot be inherit when base_url_override is set")
            self.auth_mode = EndpointAuthModeEnum.NONE
        if self.auth_mode is not EndpointAuthModeEnum.CUSTOM:
            self.auth = None
        elif self.auth is None or self.auth.type not in ENDPOINT_AUTH_TYPES:
            raise ValueError("auth with an endpoint-level method is required when auth_mode is custom")
        if self.match_mode != ResponseMatchModeEnum.STATUS_ONLY and self.expected_response is None:
            raise ValueError("expected_response is required unless match_mode is status_only")
        if self.match_mode == ResponseMatchModeEnum.JSON_SCHEMA:
            check_json_schema(self.expected_response)
        return self


class ExportedMonitoring(BaseModel):
    model_config = _STRICT

    environments: list[ExportedEnvironment] = Field(
        default_factory=list, max_length=MAX_ENVIRONMENTS_PER_PROJECT
    )


class ExportedProject(BaseModel):
    model_config = _STRICT

    ref: str = Field(..., min_length=1, max_length=64)
    name: str = Field(..., min_length=1, max_length=128)
    description: str | None = Field(default=None, max_length=512)
    icon: str | None = Field(default=None, max_length=64)
    color: str | None = Field(default=None, max_length=16)
    is_active: bool = True
    monitoring: ExportedMonitoring | None = None
    endpoints: list[ExportedEndpoint] = Field(
        default_factory=list, max_length=MAX_ENDPOINTS_PER_PROJECT
    )

    @model_validator(mode="after")
    def _check_unique_environments(self) -> ExportedProject:
        names = [e.name for e in self.monitoring.environments] if self.monitoring else []
        if len(names) != len(set(names)):
            raise ValueError("environment names must be unique within a project")
        return self

# endregion Projects


# region Cron jobs

class ExportedCronJob(BaseModel):
    model_config = _STRICT

    name: str = Field(..., min_length=1, max_length=128)
    trigger_type: TriggerTypeEnum
    trigger_config: dict[str, Any] = Field(..., max_length=MAX_MAP_ENTRIES)
    timezone: str = Field(default="UTC", max_length=64)
    scope_type: CronJobScopeEnum
    project_ref: str | None = Field(default=None, max_length=64)
    endpoint_refs: list[str] = Field(default_factory=list, max_length=MAX_ENDPOINTS_PER_PROJECT)
    is_enabled: bool = True

    @model_validator(mode="after")
    def _check_min_interval(self) -> ExportedCronJob:
        check_min_interval(self.trigger_type, self.trigger_config)
        return self

# endregion Cron jobs


# region Settings

class ExportedSettings(BaseModel):
    model_config = _STRICT

    os_enabled: bool = True
    email_enabled: bool = False
    email_recipients: list[EmailAddress] = Field(default_factory=list, max_length=100)
    renotify_after_hours: int = Field(default=DEFAULT_RENOTIFY_AFTER_HOURS, ge=1, le=720)
    check_run_retention_days: int = Field(default=30, ge=1, le=3650)
    default_endpoint_timeout_seconds: float = Field(default=30.0, gt=0, le=300)


class ExportedEmailCredentials(BaseModel):
    model_config = _STRICT

    smtp_host: str | None = Field(default=None, max_length=255)
    smtp_port: int = Field(default=DEFAULT_SMTP_PORT, ge=1, le=65535)
    smtp_security: SmtpSecurity = DEFAULT_SMTP_SECURITY
    smtp_username: str | None = Field(default=None, max_length=255)
    smtp_password: str | None = Field(default=None, max_length=512)
    sender_email: EmailAddress | None = None

# endregion Settings


class ExportPayload(BaseModel):
    model_config = _STRICT

    projects: list[ExportedProject] | None = Field(default=None, max_length=MAX_PROJECTS)
    cron_jobs: list[ExportedCronJob] | None = Field(default=None, max_length=MAX_CRON_JOBS)
    settings: ExportedSettings | None = None
    email_credentials: ExportedEmailCredentials | None = None

    @model_validator(mode="after")
    def _check_unique_refs(self) -> ExportPayload:
        projects = self.projects or []
        project_refs = [p.ref for p in projects]
        endpoint_refs = [e.ref for p in projects for e in p.endpoints]
        project_names = [p.name for p in projects]
        if len(project_refs) != len(set(project_refs)) or len(endpoint_refs) != len(set(endpoint_refs)):
            raise ValueError("refs must be unique")
        if len(project_names) != len(set(project_names)):
            raise ValueError("project names must be unique")
        return self

    def has(self, category: DataCategory) -> bool:
        return {
            DataCategory.PROJECTS: self.projects,
            DataCategory.CRON_JOBS: self.cron_jobs,
            DataCategory.SETTINGS: self.settings,
            DataCategory.EMAIL_CREDENTIALS: self.email_credentials,
        }[category] is not None
