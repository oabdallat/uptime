from abc import ABC, abstractmethod
from datetime import datetime
from typing import Any, Callable
from uuid import UUID

from src.domain.enums.trigger_type_enum import TriggerTypeEnum


class ISchedulerService(ABC):
    @abstractmethod
    def start(self) -> None: ...

    @abstractmethod
    def shutdown(self) -> None: ...

    @abstractmethod
    def upsert_job(
        self,
        cron_job_id: UUID,
        trigger_type: TriggerTypeEnum,
        trigger_config: dict[str, Any],
        timezone: str,
    ) -> None: ...

    @abstractmethod
    def validate_trigger(
        self, trigger_type: TriggerTypeEnum, trigger_config: dict[str, Any], timezone: str
    ) -> None: ...

    @abstractmethod
    def remove_job(self, cron_job_id: UUID) -> None: ...

    @abstractmethod
    def pause_job(self, cron_job_id: UUID) -> None: ...

    @abstractmethod
    def resume_job(self, cron_job_id: UUID) -> None: ...

    @abstractmethod
    def get_next_run_time(self, cron_job_id: UUID) -> datetime | None: ...

    @abstractmethod
    def reconcile_cron_jobs(
        self, enabled_cron_jobs: list[tuple[UUID, TriggerTypeEnum, dict[str, Any], str]]
    ) -> None:
        ...

    @abstractmethod
    def schedule_daily_system_job(
        self, job_id: str, func: Callable[[], None], hour: int, minute: int, timezone: str
    ) -> None:
        ...

    @abstractmethod
    def schedule_hourly_system_job(
        self, job_id: str, func: Callable[[], None], minute: int, timezone: str
    ) -> None: ...

    @abstractmethod
    def remove_system_job(self, job_id: str) -> None: ...
