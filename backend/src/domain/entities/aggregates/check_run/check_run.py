from __future__ import annotations

from datetime import datetime
from typing import Self
from uuid import UUID, uuid4

from sqlalchemy import ForeignKey, Integer, Uuid
from sqlalchemy.orm import Mapped, declared_attr, mapped_column, relationship

from src.domain.enums.check_result_status_enum import CheckResultStatusEnum
from src.domain.entities.endpoint_check_result import EndpointCheckResult
from src.domain.common.base import Base
from src.domain.common.utc_datetime import UTCDateTime
from src.domain.common.base_aggregate import TimestampMixin


class CheckRun(Base, TimestampMixin):
    @declared_attr.directive
    def __tablename__(cls) -> str:
        return "check_runs"

    # region Columns

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    cron_job_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("cron_jobs.id"), nullable=True, index=True
    )

    started_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, index=True)
    finished_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)

    total_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    healthy_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    corrupted_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    unreachable_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    skipped_locked_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    results: Mapped[list[EndpointCheckResult]] = relationship(
        "EndpointCheckResult",
        cascade="all, delete-orphan",
        lazy="selectin",
        back_populates="check_run",
    )

    # endregion Columns

    # region Factory

    @classmethod
    def start(cls, *, cron_job_id: UUID | None, started_at: datetime) -> Self:
        return cls(id=uuid4(), cron_job_id=cron_job_id, started_at=started_at, results=[])

    # endregion Factory

    # region Behaviour

    def add_result(self, result: EndpointCheckResult) -> None:
        self.results.append(result)

    def finish(self, finished_at: datetime) -> None:
        self.finished_at = finished_at
        self.total_count = len(self.results)
        self.healthy_count = self._count(CheckResultStatusEnum.HEALTHY)
        self.corrupted_count = self._count(CheckResultStatusEnum.CORRUPTED)
        self.unreachable_count = self._count(CheckResultStatusEnum.UNREACHABLE)
        self.skipped_locked_count = self._count(CheckResultStatusEnum.SKIPPED_LOCKED)

    def _count(self, status: CheckResultStatusEnum) -> int:
        return sum(1 for r in self.results if r.status == status)

    # endregion Behaviour

    def __repr__(self) -> str:
        return f"<CheckRun(id={self.id}, total={self.total_count}, corrupted={self.corrupted_count})>"
