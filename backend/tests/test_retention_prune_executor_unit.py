from datetime import datetime, timedelta, timezone

import pytest

from src.application.common.app_configurations import MonitoringSettings
from src.domain.entities.aggregates.check_run.check_run import CheckRun
from src.infrastructure.repositories.app_configuration_repository import SQLAppConfigurationRepository
from src.infrastructure.repositories.check_run_repository import SQLCheckRunRepository
from src.infrastructure.services.app_configuration_service import AppConfigurationService
from src.infrastructure.services.security.cryptography_service import CryptographyService
from src.infrastructure.tasks import retention_prune_executor


@pytest.fixture
def wired_db(db_session, session_factory):
    return session_factory


@pytest.mark.anyio
async def test_prunes_check_runs_older_than_retention_window(wired_db):
    session_factory = wired_db

    async with session_factory() as db:
        app_configurations = AppConfigurationService(
            repository=SQLAppConfigurationRepository(db), cryptography=CryptographyService()
        )
        await app_configurations.save_settings(
            MonitoringSettings(
                check_run_retention_days=7,
                default_endpoint_timeout_seconds=30.0,
            )
        )

        old_run = CheckRun.start(
            cron_job_id=None, started_at=datetime.now(timezone.utc) - timedelta(days=10)
        )
        old_run.finish(datetime.now(timezone.utc) - timedelta(days=10))
        await SQLCheckRunRepository(db).save(old_run)
        old_run_id = old_run.id

        recent_run = CheckRun.start(
            cron_job_id=None, started_at=datetime.now(timezone.utc) - timedelta(days=1)
        )
        recent_run.finish(datetime.now(timezone.utc) - timedelta(days=1))
        await SQLCheckRunRepository(db).save(recent_run)
        recent_run_id = recent_run.id

    await retention_prune_executor.prune_expired_check_runs()

    async with session_factory() as db:
        repo = SQLCheckRunRepository(db)
        assert await repo.get_by_id(old_run_id) is None
        assert await repo.get_by_id(recent_run_id) is not None


@pytest.mark.anyio
async def test_defaults_to_30_days_when_settings_missing(wired_db):
    session_factory = wired_db

    async with session_factory() as db:
        old_run = CheckRun.start(
            cron_job_id=None, started_at=datetime.now(timezone.utc) - timedelta(days=40)
        )
        old_run.finish(datetime.now(timezone.utc) - timedelta(days=40))
        await SQLCheckRunRepository(db).save(old_run)
        old_run_id = old_run.id

    await retention_prune_executor.prune_expired_check_runs()

    async with session_factory() as db:
        assert await SQLCheckRunRepository(db).get_by_id(old_run_id) is None


@pytest.mark.anyio
async def test_reclaims_disk_space_only_after_a_large_prune(wired_db, monkeypatch):
    session_factory = wired_db
    reclaimed = 0

    async def _fake_reclaim() -> None:
        nonlocal reclaimed
        reclaimed += 1

    monkeypatch.setattr(retention_prune_executor, "_reclaim_disk_space", _fake_reclaim)
    monkeypatch.setattr(retention_prune_executor, "_RECLAIM_AFTER_DELETED_RUNS", 2)

    async def _add_old_run() -> None:
        async with session_factory() as db:
            run = CheckRun.start(
                cron_job_id=None, started_at=datetime.now(timezone.utc) - timedelta(days=40)
            )
            run.finish(datetime.now(timezone.utc) - timedelta(days=40))
            await SQLCheckRunRepository(db).save(run)

    await _add_old_run()
    assert await retention_prune_executor.prune_expired_check_runs() == 1
    assert reclaimed == 0  # below the threshold

    await _add_old_run()
    await _add_old_run()
    assert await retention_prune_executor.prune_expired_check_runs() == 2
    assert reclaimed == 1
