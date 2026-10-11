from datetime import datetime
from typing import Protocol
from uuid import UUID

from src.domain.entities.aggregates.check_run.check_run import CheckRun

class ICheckRunRepository(Protocol):
    async def save(self, check_run: CheckRun) -> CheckRun: ...

    async def get_by_id(self, check_run_id: UUID) -> CheckRun | None: ...

    async def list_paginated(
        self, page_no: int, page_size: int, cron_job_id: UUID | None = None
    ) -> tuple[list[CheckRun], int]: ...

    async def delete_older_than(self, cutoff: datetime) -> int:
        ...
