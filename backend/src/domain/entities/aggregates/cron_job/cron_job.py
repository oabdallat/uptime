from __future__ import annotations

from datetime import datetime
from typing import Any, Self
from uuid import UUID

from sqlalchemy import (
    JSON,
    Boolean,
    Column,
    ForeignKey,
    String,
    Table,
    Uuid,
    Enum as SAEnum,
)
from sqlalchemy.orm import Mapped, declared_attr, mapped_column, relationship

from src.domain.entities.aggregates.cron_job.cron_job_errors import (
    InvalidCronJobScopeError,
    InvalidCronTriggerConfigError,
)
from src.domain.enums.cron_job_scope_enum import CronJobScopeEnum
from src.domain.enums.trigger_type_enum import TriggerTypeEnum
from src.domain.entities.aggregates.endpoint.endpoint import Endpoint
from src.domain.common.base import Base
from src.domain.common.base_aggregate import BaseAggregate
from src.domain.common.base_pk import UUIDPK
from src.domain.common.utc_datetime import UTCDateTime

cron_job_endpoint = Table(
    "cron_job_endpoint",
    Base.metadata,
    Column("cron_job_id", Uuid(as_uuid=True), ForeignKey("cron_jobs.id"), primary_key=True),
    Column("endpoint_id", Uuid(as_uuid=True), ForeignKey("endpoints.id"), primary_key=True),
)


class CronJob(UUIDPK, BaseAggregate):
    @declared_attr.directive
    def __tablename__(cls) -> str:
        return "cron_jobs"

    # region Columns

    name: Mapped[str] = mapped_column(String(128), nullable=False)

    trigger_type: Mapped[TriggerTypeEnum] = mapped_column(
        SAEnum(TriggerTypeEnum, native_enum=False), nullable=False
    )
    trigger_config: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    timezone: Mapped[str] = mapped_column(String(64), nullable=False, default="UTC")

    scope_type: Mapped[CronJobScopeEnum] = mapped_column(
        SAEnum(CronJobScopeEnum, native_enum=False), nullable=False
    )
    project_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("projects.id"), nullable=True
    )
    endpoints: Mapped[list[Endpoint]] = relationship(
        "Endpoint", secondary=cron_job_endpoint, lazy="selectin"
    )

    is_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    last_run_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)

    # endregion Columns

    # region Factory

    @classmethod
    def create(
        cls,
        *,
        name: str,
        trigger_type: TriggerTypeEnum,
        trigger_config: dict[str, Any],
        timezone: str,
        scope_type: CronJobScopeEnum,
        project_id: UUID | None = None,
        endpoints: list[Endpoint] | None = None,
    ) -> Self:
        _validate_trigger_config(trigger_type, trigger_config)
        _validate_scope(scope_type, project_id=project_id, endpoints=endpoints)
        return cls(
            name=name,
            trigger_type=trigger_type,
            trigger_config=trigger_config,
            timezone=timezone,
            scope_type=scope_type,
            project_id=project_id if scope_type == CronJobScopeEnum.PROJECT else None,
            endpoints=endpoints if scope_type == CronJobScopeEnum.ENDPOINTS else [],
            is_enabled=True,
        )

    # endregion Factory

    # region Behaviour

    def update_schedule(
        self, *, name: str, trigger_type: TriggerTypeEnum, trigger_config: dict[str, Any], timezone: str
    ) -> None:
        _validate_trigger_config(trigger_type, trigger_config)
        self.name = name
        self.trigger_type = trigger_type
        self.trigger_config = trigger_config
        self.timezone = timezone

    def update_scope(
        self,
        *,
        scope_type: CronJobScopeEnum,
        project_id: UUID | None,
        endpoints: list[Endpoint] | None,
    ) -> None:
        _validate_scope(scope_type, project_id=project_id, endpoints=endpoints)
        new_endpoints: list[Endpoint] = (
            endpoints if scope_type == CronJobScopeEnum.ENDPOINTS and endpoints else []
        )
        self.scope_type = scope_type
        self.project_id = project_id if scope_type == CronJobScopeEnum.PROJECT else None
        self.endpoints = new_endpoints

    def remove_endpoint(self, endpoint_id: UUID) -> None:
        self.endpoints = [e for e in self.endpoints if e.id != endpoint_id]

    def enable(self) -> None:
        self.is_enabled = True

    def disable(self) -> None:
        self.is_enabled = False

    def record_run(self, at: datetime) -> None:
        self.last_run_at = at

    # endregion Behaviour

    def __repr__(self) -> str:
        return f"<CronJob(id={self.id}, name='{self.name}', trigger='{self.trigger_type.value}')>"


# region Validation helpers

def _validate_trigger_config(trigger_type: TriggerTypeEnum, config: dict[str, Any]) -> None:
    if trigger_type == TriggerTypeEnum.ONCE:
        run_at = config.get("run_at")
        if not isinstance(run_at, str):
            raise InvalidCronTriggerConfigError(trigger_type.value, "'run_at' (ISO datetime) is required")
        try:
            datetime.fromisoformat(run_at)
        except ValueError as exc:
            raise InvalidCronTriggerConfigError(trigger_type.value, "'run_at' is not a valid ISO datetime") from exc

    elif trigger_type == TriggerTypeEnum.INTERVAL:
        seconds = config.get("interval_seconds")
        if not isinstance(seconds, int) or isinstance(seconds, bool) or seconds <= 0:
            raise InvalidCronTriggerConfigError(
                trigger_type.value, "'interval_seconds' must be a positive integer"
            )

    elif trigger_type == TriggerTypeEnum.DAILY:
        _validate_time_of_day(trigger_type, config)

    elif trigger_type == TriggerTypeEnum.WEEKLY:
        _validate_time_of_day(trigger_type, config)
        days = config.get("days_of_week")
        if (
            not isinstance(days, list)
            or not days
            or not all(isinstance(d, int) and not isinstance(d, bool) and 0 <= d <= 6 for d in days)
        ):
            raise InvalidCronTriggerConfigError(
                trigger_type.value, "'days_of_week' must be a non-empty list of integers 0-6 (Mon-Sun)"
            )

    elif trigger_type == TriggerTypeEnum.CRON:
        expression = config.get("expression")
        if not isinstance(expression, str) or not expression.strip():
            raise InvalidCronTriggerConfigError(trigger_type.value, "'expression' is required")


def _validate_time_of_day(trigger_type: TriggerTypeEnum, config: dict[str, Any]) -> None:
    hour, minute = config.get("hour"), config.get("minute")
    if not isinstance(hour, int) or isinstance(hour, bool) or not (0 <= hour <= 23):
        raise InvalidCronTriggerConfigError(trigger_type.value, "'hour' must be an integer 0-23")
    if not isinstance(minute, int) or isinstance(minute, bool) or not (0 <= minute <= 59):
        raise InvalidCronTriggerConfigError(trigger_type.value, "'minute' must be an integer 0-59")


def _validate_scope(
    scope_type: CronJobScopeEnum, *, project_id: UUID | None, endpoints: list[Endpoint] | None
) -> None:
    if scope_type == CronJobScopeEnum.PROJECT and project_id is None:
        raise InvalidCronJobScopeError(scope_type.value, "project_id is required")
    if scope_type == CronJobScopeEnum.ENDPOINTS and not endpoints:
        raise InvalidCronJobScopeError(scope_type.value, "at least one endpoint is required")

# endregion Validation helpers
