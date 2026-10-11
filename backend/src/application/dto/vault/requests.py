from pydantic import BaseModel, Field, field_validator

from src.application.common.app_configurations.security_settings import (
    DEFAULT_AUTO_LOCK_MINUTES,
    AutoLockMode,
)
from src.application.dto.camel_config import CAMEL_CONFIG


def _validate_password_strength(v: str) -> str:
    if len(v) < 8:
        raise ValueError("Password must be at least 8 characters")
    return v


class SetVaultPasswordRequest(BaseModel):
    model_config = CAMEL_CONFIG

    new_password: str = Field(..., max_length=256)

    @field_validator("new_password")
    @classmethod
    def _check_new_password(cls, v: str) -> str:
        return _validate_password_strength(v)


class ChangeVaultPasswordRequest(BaseModel):
    model_config = CAMEL_CONFIG

    current_password: str = Field(..., max_length=256)
    new_password: str = Field(..., max_length=256)

    @field_validator("new_password")
    @classmethod
    def _check_new_password(cls, v: str) -> str:
        return _validate_password_strength(v)


class RemoveVaultPasswordRequest(BaseModel):
    model_config = CAMEL_CONFIG

    current_password: str = Field(..., max_length=256)


class UnlockVaultRequest(BaseModel):
    model_config = CAMEL_CONFIG

    password: str = Field(..., max_length=256)


class SetVaultAutoLockRequest(BaseModel):
    model_config = CAMEL_CONFIG

    mode: AutoLockMode
    minutes: int = Field(default=DEFAULT_AUTO_LOCK_MINUTES, ge=1, le=1440)
