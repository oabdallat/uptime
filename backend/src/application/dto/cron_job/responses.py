from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel

from src.domain.enums.cron_job_scope_enum import CronJobScopeEnum
from src.domain.enums.trigger_type_enum import TriggerTypeEnum


class CronJobListItemDTO(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)

    id: UUID
    name: str
    trigger_type: TriggerTypeEnum
    timezone: str
    scope_type: CronJobScopeEnum
    project_id: UUID | None
    endpoint_count: int
    is_enabled: bool
    last_run_at: datetime | None
    next_run_at: datetime | None
    created_at: datetime


class CronJobDetailsDTO(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)

    id: UUID
    name: str
    trigger_type: TriggerTypeEnum
    trigger_config: dict[str, Any]
    timezone: str
    scope_type: CronJobScopeEnum
    project_id: UUID | None
    endpoint_ids: list[UUID]
    is_enabled: bool
    last_run_at: datetime | None
    next_run_at: datetime | None
    created_at: datetime
    updated_at: datetime
