from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel

from src.domain.enums.check_result_status_enum import CheckResultStatusEnum


class EndpointCheckResultDTO(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)

    id: UUID
    check_run_id: UUID
    endpoint_id: UUID
    status: CheckResultStatusEnum
    http_status: int | None
    duration_ms: int | None
    error: str | None
    created_at: datetime


class CheckRunListItemDTO(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)

    id: UUID
    cron_job_id: UUID | None
    started_at: datetime
    finished_at: datetime | None
    total_count: int
    healthy_count: int
    corrupted_count: int
    unreachable_count: int
    skipped_locked_count: int


class CheckRunDetailsDTO(CheckRunListItemDTO):
    results: list[EndpointCheckResultDTO]
