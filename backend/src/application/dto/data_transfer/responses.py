from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel

from src.application.dto.data_transfer.payload import DataCategory

_CAMEL = ConfigDict(alias_generator=to_camel, populate_by_name=True)


class DataSummaryDTO(BaseModel):
    """What is available to export right now."""

    model_config = _CAMEL

    projects: int
    environments: int
    endpoints: int
    cron_jobs: int
    has_email_credentials: bool


class ExportFileDTO(BaseModel):
    model_config = _CAMEL

    filename: str
    content: str
    encrypted: bool


class ImportItemSummaryDTO(BaseModel):
    model_config = _CAMEL

    category: DataCategory
    count: int
    detail_count: int  # projects: their endpoints; other categories: 0
    existing_count: int  # how many of `count` already exist here


class ImportPreviewDTO(BaseModel):
    model_config = _CAMEL

    encrypted: bool
    requires_password: bool
    exported_at: str | None
    app_version: str | None
    items: list[ImportItemSummaryDTO]


class ImportCountsDTO(BaseModel):
    model_config = _CAMEL

    kind: str  # projects | environments | endpoints | cron_jobs | settings | email_credentials
    created: int
    updated: int
    skipped: int


class ImportWarningDTO(BaseModel):
    model_config = _CAMEL

    code: str
    item: str


class ImportResultDTO(BaseModel):
    model_config = _CAMEL

    counts: list[ImportCountsDTO]
    warnings: list[ImportWarningDTO]
