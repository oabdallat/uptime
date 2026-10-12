from datetime import datetime, timezone
from uuid import UUID
from typing import Any

from sqlalchemy import Uuid, event
from sqlalchemy.orm import Mapped, mapped_column, declarative_mixin
from sqlalchemy.sql import func

from src.domain.common.base import Base
from src.domain.common.utc_datetime import UTCDateTime
from src.domain.common.base_domain_event import (
    BaseDomainEvent,
    EntityCreatedEvent,
    EntityUpdatedEvent,
    EntityDeletedEvent,
    EntityRestoredEvent,
)


@declarative_mixin
class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(
        UTCDateTime, server_default=func.now(), nullable=False, index=True, sort_order=100
    )

    updated_at: Mapped[datetime] = mapped_column(
        UTCDateTime,
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
        sort_order=102,
    )


@declarative_mixin
class SoftDeleteMixin:
    deleted_at: Mapped[datetime | None] = mapped_column(
        UTCDateTime, nullable=True, default=None, index=True, sort_order=104
    )

    deleted_by: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), nullable=True, default=None, sort_order=105
    )

    @property
    def is_deleted(self) -> bool:
        return self.deleted_at is not None


@declarative_mixin
class AuditMixin:
    created_by: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), nullable=True, sort_order=101
    )
    updated_by: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), nullable=True, sort_order=103
    )


class BaseAggregate(Base, TimestampMixin, SoftDeleteMixin, AuditMixin):
    __abstract__ = True
    id: Mapped[Any]

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._domain_events: list[BaseDomainEvent] = []
        self._is_new = True

    # ==================== Domain Events ====================

    def add_domain_event(self, event: BaseDomainEvent) -> None:
        if not hasattr(self, "_domain_events"):
            self._domain_events = []
        self._domain_events.append(event)

    def clear_domain_events(self) -> list[BaseDomainEvent]:
        if not hasattr(self, "_domain_events"):
            self._domain_events = []
        events = self._domain_events.copy()
        self._domain_events.clear()
        return events

    @property
    def domain_events(self) -> list[BaseDomainEvent]:
        if not hasattr(self, "_domain_events"):
            self._domain_events = []
        return self._domain_events

    # ==================== Lifecycle Events ====================

    def _raise_created_event(self, created_by: UUID | None = None) -> None:
        event = EntityCreatedEvent(
            aggregate_id=self.id,
            aggregate_type=self.__class__.__name__,
            created_by=created_by,
            entity_data=self._get_entity_snapshot(),
        )
        self.add_domain_event(event)

    def _raise_updated_event(
        self, changes: dict[str, Any], updated_by: UUID | None = None
    ) -> None:
        event = EntityUpdatedEvent(
            aggregate_id=self.id,
            aggregate_type=self.__class__.__name__,
            changes=changes,
            updated_by=updated_by,
        )
        self.add_domain_event(event)

    def _raise_deleted_event(self, deleted_by: UUID | None = None) -> None:
        event = EntityDeletedEvent(
            aggregate_id=self.id,
            aggregate_type=self.__class__.__name__,
            deleted_by=deleted_by,
            soft_delete=True,
        )
        self.add_domain_event(event)

    def _raise_restored_event(self, restored_by: UUID | None = None) -> None:
        event = EntityRestoredEvent(
            aggregate_id=self.id,
            aggregate_type=self.__class__.__name__,
            restored_by=restored_by,
        )
        self.add_domain_event(event)

    # ==================== Business Logic ====================

    def soft_delete(self, deleted_by_user_id: UUID | None = None) -> None:
        if self.is_deleted:
            raise ValueError(f"{self.__class__.__name__} is already deleted")

        self.deleted_at = datetime.now(timezone.utc)
        self.deleted_by = deleted_by_user_id
        self._raise_deleted_event(deleted_by_user_id)

    def restore(self, restored_by: UUID | None = None) -> None:
        if not self.is_deleted:
            raise ValueError(f"{self.__class__.__name__} is not deleted")

        self.deleted_at = None
        self.deleted_by = None
        self._raise_restored_event(restored_by)

    # ==================== Audit Helpers ====================

    def set_audit_fields(self, user_id: UUID, is_creation: bool = False) -> None:
        if is_creation:
            self.created_by = user_id
            self._raise_created_event(user_id)
        else:
            self.updated_by = user_id

    # ==================== Query Helpers ====================

    @classmethod
    def active_filter(cls):
        return cls.deleted_at.is_(None)

    @classmethod
    def deleted_filter(cls):
        return cls.deleted_at.isnot(None)

    # ==================== Utility Methods ====================

    def _get_entity_snapshot(self) -> dict[str, Any]:
        snapshot = {}
        for column in self.__table__.columns:
            value = getattr(self, column.name)
            if isinstance(value, (datetime, UUID)):
                value = str(value)
            snapshot[column.name] = value
        return snapshot

    def to_dict(self, exclude: set[str] | None = None) -> dict[str, Any]:
        exclude = exclude or set()
        result = {}

        for column in self.__table__.columns:
            if column.name not in exclude:
                value = getattr(self, column.name)
                if isinstance(value, (datetime, UUID)):
                    value = str(value)
                result[column.name] = value

        return result

    def __repr__(self) -> str:
        deleted_status = " [DELETED]" if self.is_deleted else ""
        return f"<{self.__class__.__name__}(id={self.id}){deleted_status}>"

    def __str__(self) -> str:
        return self.__repr__()

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, BaseAggregate):
            return False
        return self.id == other.id

    def __hash__(self) -> int:
        return hash(self.id)


@event.listens_for(BaseAggregate, "before_insert", propagate=True)
def receive_before_insert(mapper, connection, target):
    now = datetime.now(timezone.utc)
    target.created_at = now
    target.updated_at = now


@event.listens_for(BaseAggregate, "before_update", propagate=True)
def receive_before_update(mapper, connection, target):
    target.updated_at = datetime.now(timezone.utc)


@event.listens_for(BaseAggregate, "load", propagate=True)
def receive_load(target, context):
    target._is_new = False
