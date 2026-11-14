from datetime import datetime
from datetime import timezone as dt_timezone
from typing import Any, Callable
from uuid import UUID

from apscheduler.executors.pool import ThreadPoolExecutor
from apscheduler.job import Job
from apscheduler.jobstores.base import JobLookupError
from apscheduler.jobstores.sqlalchemy import SQLAlchemyJobStore
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger

from src.application.common.constants.path import DATA_DIR
from src.application.common.validators import MIN_INTERVAL_SECONDS
from src.application.interfaces.i_scheduler_service import ISchedulerService
from src.domain.enums.trigger_type_enum import TriggerTypeEnum
from src.infrastructure.services.scheduler.apscheduler_trigger_builder import build_trigger, resolve_timezone
from src.shared.logger import logger

SYSTEM_JOB_IDS = frozenset({"retention-prune", "credential-expiry"})
_FREQUENCY_SAMPLE_SIZE = 10


class APSchedulerService(ISchedulerService):
    def __init__(
        self,
        *,
        misfire_grace_time_seconds: int | None = None,
        data_dir: str | None = None,
        jobstore_url: str | None = None,
    ) -> None:
        jobstore_path = (data_dir or str(DATA_DIR)).rstrip("/\\")
        jobstore_url = jobstore_url or f"sqlite:///{jobstore_path}/scheduler.sqlite"
        self._misfire_grace_time = misfire_grace_time_seconds
        self._scheduler = BackgroundScheduler(
            jobstores={"default": SQLAlchemyJobStore(url=jobstore_url)},
            executors={"default": ThreadPoolExecutor(max_workers=4)},
            job_defaults={"coalesce": True, "misfire_grace_time": misfire_grace_time_seconds},
            timezone="UTC",
        )

    def start(self) -> None:
        self._scheduler.start()
        logger.info("Scheduler started")

    def shutdown(self) -> None:
        self._scheduler.shutdown(wait=False)
        logger.info("Scheduler shut down")

    def upsert_job(
        self,
        cron_job_id: UUID,
        trigger_type: TriggerTypeEnum,
        trigger_config: dict[str, Any],
        timezone: str,
    ) -> None:
        from src.infrastructure.tasks.cron_job_executor import execute_cron_job

        trigger = build_trigger(trigger_type, trigger_config, timezone)
        self._scheduler.add_job(
            execute_cron_job,
            trigger=trigger,
            id=str(cron_job_id),
            args=[str(cron_job_id)],
            replace_existing=True,
            misfire_grace_time=self._misfire_grace_time,
            coalesce=True,
        )

    def validate_trigger(
        self, trigger_type: TriggerTypeEnum, trigger_config: dict[str, Any], timezone: str
    ) -> None:
        try:
            trigger = build_trigger(trigger_type, trigger_config, timezone)
        except Exception as exc:  # APScheduler raises assorted types for a malformed trigger
            raise ValueError(f"invalid trigger: {exc}") from exc
        if trigger_type == TriggerTypeEnum.ONCE:
            return
        now = datetime.now(dt_timezone.utc)
        previous: datetime | None = None
        fire_time: datetime | None = trigger.get_next_fire_time(None, now)
        for _ in range(_FREQUENCY_SAMPLE_SIZE):
            if fire_time is None:
                return
            if previous is not None and (fire_time - previous).total_seconds() < MIN_INTERVAL_SECONDS:
                raise ValueError(f"trigger fires more often than every {MIN_INTERVAL_SECONDS} seconds")
            previous, fire_time = fire_time, trigger.get_next_fire_time(fire_time, fire_time)

    def remove_job(self, cron_job_id: UUID) -> None:
        self._safe(lambda: self._scheduler.remove_job(str(cron_job_id)))

    def pause_job(self, cron_job_id: UUID) -> None:
        self._safe(lambda: self._scheduler.pause_job(str(cron_job_id)))

    def resume_job(self, cron_job_id: UUID) -> None:
        self._safe(lambda: self._scheduler.resume_job(str(cron_job_id)))

    def get_next_run_time(self, cron_job_id: UUID) -> datetime | None:
        job = self._scheduler.get_job(str(cron_job_id))
        return job.next_run_time if job else None

    def reconcile_cron_jobs(
        self, enabled_cron_jobs: list[tuple[UUID, TriggerTypeEnum, dict[str, Any], str]]
    ) -> None:
        enabled_ids = {str(cron_job_id) for cron_job_id, _, _, _ in enabled_cron_jobs}

        existing: list[Job] = self._scheduler.get_jobs()
        for job in existing:
            if job.id in SYSTEM_JOB_IDS:
                continue
            if job.id not in enabled_ids:
                self.remove_job(UUID(job.id))

        for cron_job_id, trigger_type, trigger_config, timezone in enabled_cron_jobs:
            try:
                self.upsert_job(cron_job_id, trigger_type, trigger_config, timezone)
            except Exception as exc:  # best-effort reconciliation — one bad job must not skip the rest
                logger.warning(
                    "Skipping cron job {id} during reconciliation — invalid trigger config: {err}",
                    id=cron_job_id,
                    err=exc,
                )

        logger.info("Scheduler reconciled — {n} cron job(s) active", n=len(enabled_cron_jobs))

    def schedule_daily_system_job(
        self, job_id: str, func: Callable[[], None], hour: int, minute: int, timezone: str
    ) -> None:
        self._scheduler.add_job(
            func,
            trigger=CronTrigger(hour=hour, minute=minute, timezone=resolve_timezone(timezone)),
            id=job_id,
            replace_existing=True,
            misfire_grace_time=self._misfire_grace_time,
            coalesce=True,
        )

    def schedule_hourly_system_job(
        self, job_id: str, func: Callable[[], None], minute: int, timezone: str
    ) -> None:
        self._scheduler.add_job(
            func,
            trigger=CronTrigger(minute=minute, timezone=resolve_timezone(timezone)),
            id=job_id,
            replace_existing=True,
            misfire_grace_time=self._misfire_grace_time,
            coalesce=True,
        )

    def remove_system_job(self, job_id: str) -> None:
        self._safe(lambda: self._scheduler.remove_job(job_id))

    @staticmethod
    def _safe(action: Any) -> None:
        try:
            action()
        except JobLookupError:
            pass
