from src.application.interfaces.i_scheduler_service import ISchedulerService
from src.infrastructure.database import core as db_core
from src.infrastructure.repositories.cron_job_repository import SQLCronJobRepository
from src.infrastructure.tasks.credential_expiry_executor import run_credential_expiry_sweep
from src.infrastructure.tasks.retention_prune_executor import run_retention_prune
from src.shared.logger import logger

_REMOVED_DAILY_REPORT_JOB_ID = "daily-report"


async def register_schedules(scheduler: ISchedulerService) -> None:
    scheduler.remove_system_job(_REMOVED_DAILY_REPORT_JOB_ID)

    try:
        async with db_core.SessionLocal() as db:
            enabled = await SQLCronJobRepository(db).list_enabled()
            scheduler.reconcile_cron_jobs(
                [(cj.id, cj.trigger_type, cj.trigger_config, cj.timezone) for cj in enabled]
            )
    except Exception as e:
        logger.warning("Error while reconciling scheduled cron jobs: {error}", error=e)

    try:
        scheduler.schedule_daily_system_job("retention-prune", run_retention_prune, 3, 0, "UTC")
        scheduler.schedule_hourly_system_job("credential-expiry", run_credential_expiry_sweep, 5, "UTC")
    except Exception as e:
        logger.warning("Error while registering system jobs: {error}", error=e)
