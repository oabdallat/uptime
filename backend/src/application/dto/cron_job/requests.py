from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field, model_validator

from src.application.common.validators import check_min_interval
from src.application.dto.camel_config import CAMEL_CONFIG
from src.domain.enums.cron_job_scope_enum import CronJobScopeEnum
from src.domain.enums.trigger_type_enum import TriggerTypeEnum


class CronJobScheduleFields(BaseModel):
    model_config = CAMEL_CONFIG

    name: str = Field(..., min_length=1, max_length=128)
    trigger_type: TriggerTypeEnum
    trigger_config: dict[str, Any]
    timezone: str = Field(default="UTC", max_length=64)
    scope_type: CronJobScopeEnum
    project_id: UUID | None = None
    endpoint_ids: list[UUID] = Field(default_factory=list)

    @model_validator(mode="after")
    def _check_scope_fields(self) -> "CronJobScheduleFields":
        check_min_interval(self.trigger_type, self.trigger_config)
        if self.scope_type == CronJobScopeEnum.PROJECT and self.project_id is None:
            raise ValueError("project_id is required when scope_type is project")
        if self.scope_type == CronJobScopeEnum.ENDPOINTS and not self.endpoint_ids:
            raise ValueError("endpoint_ids is required when scope_type is endpoints")
        return self


class CreateCronJobRequest(CronJobScheduleFields):
    pass


class UpdateCronJobRequest(CronJobScheduleFields):
    pass
