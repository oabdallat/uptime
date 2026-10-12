from pydantic import BaseModel, Field, field_validator

from src.application.common.data_transfer.envelope import MIN_EXPORT_PASSWORD_LENGTH
from src.application.common.data_transfer.importer import ImportConflictStrategy
from src.application.dto.camel_config import CAMEL_CONFIG
from src.application.dto.data_transfer.payload import DataCategory


_MAX_IMPORT_CONTENT_CHARS = 64 * 1024 * 1024


class ExportDataRequest(BaseModel):
    model_config = CAMEL_CONFIG

    categories: list[DataCategory] = Field(..., min_length=1, max_length=len(DataCategory))
    password: str | None = Field(default=None, max_length=256)

    @field_validator("password")
    @classmethod
    def _check_password(cls, v: str | None) -> str | None:
        if v is not None and len(v) < MIN_EXPORT_PASSWORD_LENGTH:
            raise ValueError(f"Password must be at least {MIN_EXPORT_PASSWORD_LENGTH} characters")
        return v


class InspectImportRequest(BaseModel):
    model_config = CAMEL_CONFIG

    content: str = Field(..., min_length=1, max_length=_MAX_IMPORT_CONTENT_CHARS)
    password: str | None = Field(default=None, max_length=256)


class ImportDataRequest(InspectImportRequest):
    categories: list[DataCategory] = Field(..., min_length=1, max_length=len(DataCategory))
    conflict_strategy: ImportConflictStrategy = ImportConflictStrategy.SKIP
