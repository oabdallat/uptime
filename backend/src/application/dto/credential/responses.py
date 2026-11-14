from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel

from src.application.dto.camel_config import CAMEL_CONFIG
from src.domain.enums.credential_kind_enum import CredentialKindEnum
from src.domain.enums.credential_status_enum import CredentialStatusEnum


class CredentialDTO(BaseModel):
    """Everything about a credential except its value, which only `reveal` / `.env export` return."""

    model_config = CAMEL_CONFIG

    id: UUID
    environment_id: UUID
    kind: CredentialKindEnum
    name: str
    notes: str | None
    has_value: bool
    expires_at: datetime | None
    days_left: int | None
    status: CredentialStatusEnum
    rotated_at: datetime | None
    subject: str | None
    issuer: str | None
    fingerprint_sha256: str | None
    notify_days_before: list[int]
    created_at: datetime


class CredentialValueDTO(BaseModel):
    model_config = CAMEL_CONFIG

    value: str


class EnvFileDTO(BaseModel):
    model_config = CAMEL_CONFIG

    file_name: str
    content: str
    count: int


class ExpiringCredentialDTO(BaseModel):
    model_config = CAMEL_CONFIG

    project_id: UUID
    project_name: str
    environment_id: UUID
    environment_name: str
    credential_id: UUID
    name: str
    kind: CredentialKindEnum
    expires_at: datetime
    days_left: int
    status: CredentialStatusEnum


CredentialAccessMethod = Literal["password", "windows", "unavailable"]


class CredentialAccessStatusDTO(BaseModel):
    model_config = CAMEL_CONFIG

    method: CredentialAccessMethod
    is_granted: bool
    expires_at: datetime | None


class CredentialAccessGrantDTO(BaseModel):
    model_config = CAMEL_CONFIG

    token: str
    expires_at: datetime
