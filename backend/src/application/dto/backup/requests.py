from pydantic import BaseModel, Field, field_validator

from src.application.common.backup.backup_codec import FILE_EXTENSION, MIN_BACKUP_PASSWORD_LENGTH
from src.application.dto.camel_config import CAMEL_CONFIG


class DownloadBackupRequest(BaseModel):
    """Server: the backup is handed back to the browser, so only the optional password is needed."""

    model_config = CAMEL_CONFIG

    password: str | None = Field(default=None, max_length=256)

    @field_validator("password")
    @classmethod
    def _check_password(cls, v: str | None) -> str | None:
        if v is not None and len(v) < MIN_BACKUP_PASSWORD_LENGTH:
            raise ValueError(f"Password must be at least {MIN_BACKUP_PASSWORD_LENGTH} characters")
        return v


class CreateBackupRequest(DownloadBackupRequest):
    """Desktop: the backup is written to a folder on this computer."""

    directory: str = Field(..., min_length=1, max_length=1024)


class InspectBackupRequest(BaseModel):
    model_config = CAMEL_CONFIG

    path: str = Field(..., min_length=1, max_length=1024)
    password: str | None = Field(default=None, min_length=1, max_length=256)

    @field_validator("path")
    @classmethod
    def _check_extension(cls, v: str) -> str:
        if not v.lower().endswith(FILE_EXTENSION):
            raise ValueError(f"path must be a {FILE_EXTENSION} file")
        return v


class RestoreBackupRequest(InspectBackupRequest):
    pass
