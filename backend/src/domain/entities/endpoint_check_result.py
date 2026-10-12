from __future__ import annotations

from typing import TYPE_CHECKING, Self
from uuid import UUID, uuid4

from sqlalchemy import ForeignKey, Integer, String, Uuid, Enum as SAEnum
from sqlalchemy.orm import Mapped, declared_attr, mapped_column, relationship

from src.domain.enums.check_result_status_enum import CheckResultStatusEnum
from src.domain.common.base import Base
from src.domain.common.base_aggregate import TimestampMixin

if TYPE_CHECKING:
    from src.domain.entities.aggregates.check_run.check_run import CheckRun


class EndpointCheckResult(Base, TimestampMixin):
    @declared_attr.directive
    def __tablename__(cls) -> str:
        return "endpoint_check_results"

    # region Columns

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    check_run_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("check_runs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    endpoint_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("endpoints.id"), nullable=False, index=True
    )

    status: Mapped[CheckResultStatusEnum] = mapped_column(
        SAEnum(CheckResultStatusEnum, native_enum=False), nullable=False
    )
    http_status: Mapped[int | None] = mapped_column(Integer, nullable=True)
    duration_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    error: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    response_snapshot: Mapped[str | None] = mapped_column(String(4096), nullable=True)

    check_run: Mapped["CheckRun"] = relationship("CheckRun", back_populates="results")

    # endregion Columns

    # region Factory

    @classmethod
    def create(
        cls,
        *,
        endpoint_id: UUID,
        status: CheckResultStatusEnum,
        http_status: int | None = None,
        duration_ms: int | None = None,
        error: str | None = None,
        response_snapshot: str | None = None,
    ) -> Self:
        return cls(
            id=uuid4(),
            endpoint_id=endpoint_id,
            status=status,
            http_status=http_status,
            duration_ms=duration_ms,
            error=error[:1024] if error else None,
            response_snapshot=response_snapshot[:4096] if response_snapshot else None,
        )

    # endregion Factory

    def __repr__(self) -> str:
        return f"<EndpointCheckResult(endpoint_id={self.endpoint_id}, status='{self.status.value}')>"
