from datetime import datetime, timedelta, timezone

from src.application.common.app_configurations.monitoring_settings import MonitoringSettings
from src.infrastructure.database import core as db_core
from src.infrastructure.repositories.app_configuration_repository import SQLAppConfigurationRepository
from src.infrastructure.repositories.check_run_repository import SQLCheckRunRepository
from src.infrastructure.services.app_configuration_service import AppConfigurationService
from src.infrastructure.services.security.cryptography_service import CryptographyService
from src.shared.logger import logger

_RECLAIM_AFTER_DELETED_RUNS = 1000


def run_retention_prune() -> None:
    try:
        db_core.run_in_isolated_loop(prune_expired_check_runs)
    except Exception:
        logger.exception("Retention prune job failed unexpectedly")


async def prune_expired_check_runs() -> int:
    async with db_core.open_session() as db:
        app_configurations = AppConfigurationService(
            repository=SQLAppConfigurationRepository(db), cryptography=CryptographyService()
        )
        settings = await app_configurations.get_settings(MonitoringSettings)
        retention_days = settings.check_run_retention_days
        cutoff = datetime.now(timezone.utc) - timedelta(days=retention_days)
        deleted = await SQLCheckRunRepository(db).delete_older_than(cutoff)
    logger.info(
        "Retention prune: deleted {n} check run(s) older than {days} days",
        n=deleted,
        days=retention_days,
    )
    if deleted >= _RECLAIM_AFTER_DELETED_RUNS:
        await _reclaim_disk_space()
    return deleted


async def _reclaim_disk_space() -> None:
    try:
        async with db_core.current_engine().connect() as conn:
            conn = await conn.execution_options(isolation_level="AUTOCOMMIT")
            await conn.exec_driver_sql("PRAGMA wal_checkpoint(TRUNCATE)")
            await conn.exec_driver_sql("VACUUM")
    except Exception as e:
        logger.warning("Could not vacuum the database after pruning: {error}", error=e)
