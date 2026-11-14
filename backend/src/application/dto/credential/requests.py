from datetime import datetime, timezone

from pydantic import BaseModel, Field, field_validator, model_validator

from src.application.dto.camel_config import CAMEL_CONFIG
from src.domain.entities.project_credential import ENV_VAR_NAME, MAX_NOTIFY_DAYS_BEFORE
from src.domain.enums.credential_kind_enum import CredentialKindEnum

_MAX_VALUE_CHARS = 65_536
_MAX_NOTIFY_THRESHOLDS = 12


class CredentialAccessRequest(BaseModel):
    """Proof that the person at the keyboard is the owner. What it holds depends on the deployment."""

    model_config = CAMEL_CONFIG

    password: str | None = Field(default=None, max_length=256)


class CredentialFields(BaseModel):
    model_config = CAMEL_CONFIG

    name: str = Field(..., min_length=1, max_length=128)
    notes: str | None = Field(default=None, max_length=1024)
    expires_at: datetime | None = None
    notify_days_before: list[int] | None = Field(default=None, max_length=_MAX_NOTIFY_THRESHOLDS)

    @field_validator("name")
    @classmethod
    def _strip_name(cls, v: str) -> str:
        v = v.strip()
        if not v or any(ord(ch) < 32 or ord(ch) == 127 for ch in v):
            raise ValueError("must be plain, non-empty text")
        return v

    @field_validator("expires_at")
    @classmethod
    def _as_utc(cls, v: datetime | None) -> datetime | None:
        if v is None:
            return None
        return v.replace(tzinfo=timezone.utc) if v.tzinfo is None else v.astimezone(timezone.utc)

    @field_validator("notify_days_before")
    @classmethod
    def _check_thresholds(cls, v: list[int] | None) -> list[int] | None:
        if v is not None and any(not 1 <= d <= MAX_NOTIFY_DAYS_BEFORE for d in v):
            raise ValueError(f"each reminder must be between 1 and {MAX_NOTIFY_DAYS_BEFORE} days")
        return v


class CreateCredentialRequest(CredentialFields):
    kind: CredentialKindEnum
    value: str | None = Field(default=None, max_length=_MAX_VALUE_CHARS)

    @model_validator(mode="after")
    def _check_kind_rules(self) -> "CreateCredentialRequest":
        if self.kind is CredentialKindEnum.SECRET:
            if not ENV_VAR_NAME.fullmatch(self.name):
                raise ValueError("a secret's name must be a valid variable name (A-Z, 0-9, _)")
            if not self.value:
                raise ValueError("a secret needs a value")
        elif not self.value and self.expires_at is None:
            raise ValueError("a certificate needs the certificate itself or an expiry date")
        return self


class UpdateCredentialRequest(CredentialFields):
    """`value` is the replacement; leave it out to keep the stored one."""

    value: str | None = Field(default=None, max_length=_MAX_VALUE_CHARS)
