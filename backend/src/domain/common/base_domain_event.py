from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, TypeVar, Protocol
from uuid import UUID, uuid4


@dataclass(frozen=True)
class BaseDomainEvent(ABC):
    event_id: UUID = field(default_factory=uuid4)
    occurred_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    aggregate_id: UUID | int | None = field(default=None)
    aggregate_type: str = field(default="")
    event_version: int = field(default=1)

    @abstractmethod
    def event_type(self) -> str:
        pass

    def to_dict(self) -> dict[str, Any]:
        if self.aggregate_id is None:
            agg_id = None
        elif isinstance(self.aggregate_id, UUID):
            agg_id = str(self.aggregate_id)
        else:
            agg_id = self.aggregate_id

        return {
            "event_id": str(self.event_id),
            "event_type": self.event_type(),
            "occurred_at": self.occurred_at.isoformat(),
            "aggregate_id": agg_id,
            "aggregate_type": self.aggregate_type,
            "event_version": self.event_version,
        }


@dataclass(frozen=True)
class IntegrationEvent(ABC):
    event_id: UUID = field(default_factory=uuid4)
    occurred_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    correlation_id: UUID | None = field(default=None)
    causation_id: UUID | None = field(default=None)

    @abstractmethod
    def event_type(self) -> str:
        pass

    def to_dict(self) -> dict[str, Any]:
        return {
            "event_id": str(self.event_id),
            "event_type": self.event_type(),
            "occurred_at": self.occurred_at.isoformat(),
            "correlation_id": str(self.correlation_id) if self.correlation_id else None,
            "causation_id": str(self.causation_id) if self.causation_id else None,
        }


class IDomainEventHandler(Protocol):
    async def handle(self, event: BaseDomainEvent) -> None:
        ...


TEvent = TypeVar("TEvent", bound=BaseDomainEvent)


class DomainEventDispatcher:
    def __init__(self):
        self._handlers: dict[type[BaseDomainEvent], list[IDomainEventHandler]] = {}

    def register(self, event_type: type[TEvent], handler: IDomainEventHandler) -> None:
        if event_type not in self._handlers:
            self._handlers[event_type] = []
        self._handlers[event_type].append(handler)

    def unregister(
        self, event_type: type[TEvent], handler: IDomainEventHandler
    ) -> None:
        if event_type in self._handlers:
            self._handlers[event_type].remove(handler)

    async def dispatch(self, event: BaseDomainEvent) -> None:
        event_type = type(event)
        handlers = self._handlers.get(event_type, [])

        for handler in handlers:
            await handler.handle(event)

    async def dispatch_all(self, events: list[BaseDomainEvent]) -> None:
        for event in events:
            await self.dispatch(event)

    def clear(self) -> None:
        self._handlers.clear()


class DomainEventPublisher:
    def __init__(self, dispatcher: DomainEventDispatcher):
        self._dispatcher = dispatcher
        self._events: list[BaseDomainEvent] = []

    def collect(self, event: BaseDomainEvent) -> None:
        self._events.append(event)

    def collect_all(self, events: list[BaseDomainEvent]) -> None:
        self._events.extend(events)

    async def publish_collected(self) -> None:
        if not self._events:
            return

        events = self._events.copy()
        self._events.clear()

        await self._dispatcher.dispatch_all(events)

    def clear_collected(self) -> None:
        self._events.clear()

    @property
    def has_events(self) -> bool:
        return len(self._events) > 0


# Example concrete domain events


@dataclass(frozen=True)
class EntityCreatedEvent(BaseDomainEvent):
    entity_data: dict[str, Any] = field(default_factory=dict)
    created_by: UUID | None = None

    def event_type(self) -> str:
        return f"{self.aggregate_type}Created"

    def to_dict(self) -> dict[str, Any]:
        data = super().to_dict()
        data.update(
            {
                "entity_data": self.entity_data,
                "created_by": str(self.created_by) if self.created_by else None,
            }
        )
        return data


@dataclass(frozen=True)
class EntityUpdatedEvent(BaseDomainEvent):
    changes: dict[str, Any] = field(default_factory=dict)
    updated_by: UUID | None = None

    def event_type(self) -> str:
        return f"{self.aggregate_type}Updated"

    def to_dict(self) -> dict[str, Any]:
        data = super().to_dict()
        data.update(
            {
                "changes": self.changes,
                "updated_by": str(self.updated_by) if self.updated_by else None,
            }
        )
        return data


@dataclass(frozen=True)
class EntityDeletedEvent(BaseDomainEvent):
    deleted_by: UUID | None = None
    soft_delete: bool = True

    def event_type(self) -> str:
        return f"{self.aggregate_type}Deleted"

    def to_dict(self) -> dict[str, Any]:
        data = super().to_dict()
        data.update(
            {
                "deleted_by": str(self.deleted_by) if self.deleted_by else None,
                "soft_delete": self.soft_delete,
            }
        )
        return data


@dataclass(frozen=True)
class EntityRestoredEvent(BaseDomainEvent):
    restored_by: UUID | None = None

    def event_type(self) -> str:
        return f"{self.aggregate_type}Restored"

    def to_dict(self) -> dict[str, Any]:
        data = super().to_dict()
        data.update(
            {
                "restored_by": str(self.restored_by) if self.restored_by else None,
            }
        )
        return data
