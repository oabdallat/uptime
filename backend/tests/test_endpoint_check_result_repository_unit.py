from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest

from src.domain.entities.aggregates.check_run.check_run import CheckRun
from src.domain.entities.endpoint_check_result import EndpointCheckResult
from src.domain.enums.check_result_status_enum import CheckResultStatusEnum
from src.infrastructure.repositories.check_run_repository import SQLCheckRunRepository
from src.infrastructure.repositories.endpoint_check_result_repository import (
    SQLEndpointCheckResultRepository,
)


@pytest.mark.anyio
async def test_recent_durations_keeps_newest_n_oldest_first_per_endpoint(db_session):
    first, second = uuid4(), uuid4()
    start = datetime.now(timezone.utc) - timedelta(hours=1)
    run = CheckRun.start(cron_job_id=None, started_at=start)

    def result(endpoint_id, minute, status=CheckResultStatusEnum.HEALTHY, duration=None):
        r = EndpointCheckResult.create(endpoint_id=endpoint_id, status=status, duration_ms=duration)
        r.created_at = start + timedelta(minutes=minute)
        run.add_result(r)

    for minute in range(25):  # duration == minute, so the expected rows are easy to read
        result(first, minute, duration=minute)
    result(first, 30, CheckResultStatusEnum.SKIPPED_LOCKED)  # newest, but no duration: ignored
    result(second, 5, duration=777)
    run.finish(start + timedelta(minutes=40))
    await SQLCheckRunRepository(db_session).save(run)

    durations = await SQLEndpointCheckResultRepository(db_session).recent_durations(20)

    assert durations[first] == list(range(5, 25))
    assert durations[second] == [777]
