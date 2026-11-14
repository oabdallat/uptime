from __future__ import annotations

import math
import re
from datetime import datetime
from typing import TYPE_CHECKING, Self
from uuid import UUID, uuid4

from sqlalchemy import JSON, Enum as SAEnum, ForeignKey, Integer, String, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, declared_attr, mapped_column, relationship

from src.domain.common.base import Base
from src.domain.common.base_aggregate import TimestampMixin
from src.domain.common.encrypted_types import seal, unseal
from src.domain.common.utc_datetime import UTCDateTime
from src.domain.enums.credential_kind_enum import CredentialKindEnum
from src.domain.enums.credential_status_enum import CredentialStatusEnum

if TYPE_CHECKING:
    from src.domain.entities.project_environment import ProjectEnvironment

# Days before expiry at which an early reminder is sent (optional; empty = none). Whatever is
# chosen, a certificate always notifies once on the day it expires.
DEFAULT_NOTIFY_DAYS_BEFORE: tuple[int, ...] = (7,)
MAX_NOTIFY_DAYS_BEFORE = 365

# A secret is an environment variable once exported, so its name must be a valid one.
ENV_VAR_NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")  # use fullmatch

_SECONDS_PER_DAY = 86_400


class ProjectCredential(Base, TimestampMixin):
    """A secret or certificate that belongs to one environment. Only certificates expire.

    The value is sealed with the vault key. Everything the expiry sweep needs (dates, status,
    reminder state) is plaintext so it can run while the vault is locked.
    """

    @declared_attr.directive
    def __tablename__(cls) -> str:
        return "project_environment_credentials"

    __table_args__ = (
        UniqueConstraint("environment_id", "name", name="uq_project_environment_credential_name"),
    )

    # region Columns

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    environment_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("project_environments.id", ondelete="CASCADE"),
        nullable=False, index=True,
    )

    kind: Mapped[CredentialKindEnum] = mapped_column(
        SAEnum(CredentialKindEnum, native_enum=False), nullable=False
    )
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    notes: Mapped[str | None] = mapped_column(String(1024), nullable=True)

    _value: Mapped[str | None] = mapped_column("value_encrypted", String, nullable=True)

    expires_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    rotated_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)

    # Public certificate details, read from the certificate itself (never from the private key).
    subject: Mapped[str | None] = mapped_column(String(512), nullable=True)
    issuer: Mapped[str | None] = mapped_column(String(512), nullable=True)
    fingerprint_sha256: Mapped[str | None] = mapped_column(String(95), nullable=True)

    notify_days_before: Mapped[list[int]] = mapped_column(JSON, nullable=False, default=list)
    # The reminder threshold (in days) that was last sent; 0 means "expired". None = nothing sent yet.
    last_notified_days: Mapped[int | None] = mapped_column(Integer, nullable=True)

    environment: Mapped["ProjectEnvironment"] = relationship(
        "ProjectEnvironment", back_populates="credentials"
    )

    # endregion Columns

    # region Factory

    @classmethod
    def create(
        cls,
        *,
        kind: CredentialKindEnum,
        name: str,
        value: str | None,
        expires_at: datetime | None,
        notify_days_before: list[int] | None = None,
        notes: str | None = None,
        subject: str | None = None,
        issuer: str | None = None,
        fingerprint_sha256: str | None = None,
    ) -> Self:
        # Only certificates expire; a secret has no expiry and no reminders.
        is_certificate = kind is CredentialKindEnum.CERTIFICATE
        credential = cls(
            id=uuid4(), kind=kind, name=name, notes=notes,
            expires_at=expires_at if is_certificate else None,
            notify_days_before=normalize_notify_days(
                (DEFAULT_NOTIFY_DAYS_BEFORE if notify_days_before is None else notify_days_before)
                if is_certificate else []
            ),
            subject=subject, issuer=issuer, fingerprint_sha256=fingerprint_sha256,
            last_notified_days=None, rotated_at=None,
        )
        credential._value = seal(value, encrypt=True) if value else None
        return credential

    # endregion Factory

    # region Behaviour

    @property
    def has_value(self) -> bool:
        return self._value is not None

    @property
    def value(self) -> str | None:
        return unseal(self._value)

    def update_details(
        self,
        *,
        name: str,
        notes: str | None,
        expires_at: datetime | None,
        notify_days_before: list[int],
        subject: str | None,
        issuer: str | None,
        fingerprint_sha256: str | None,
    ) -> None:
        if self.kind is CredentialKindEnum.SECRET:
            expires_at, notify_days_before = None, []
        if expires_at != self.expires_at:
            self.last_notified_days = None
        self.name = name
        self.notes = notes
        self.expires_at = expires_at
        self.notify_days_before = normalize_notify_days(notify_days_before)
        self.subject = subject
        self.issuer = issuer
        self.fingerprint_sha256 = fingerprint_sha256

    def rotate(self, *, value: str, rotated_at: datetime) -> None:
        """Replaces the value. A new value starts a new life: reminders begin again."""
        self._value = seal(value, encrypt=True)
        self.rotated_at = rotated_at
        self.last_notified_days = None

    def days_left(self, now: datetime) -> int | None:
        """Whole days until expiry, rounded up; 0 once expired. None when it never expires."""
        if self.expires_at is None:
            return None
        seconds = (self.expires_at - now).total_seconds()
        return 0 if seconds <= 0 else math.ceil(seconds / _SECONDS_PER_DAY)

    def status(self, now: datetime) -> CredentialStatusEnum:
        days = self.days_left(now)
        if days is None:
            return CredentialStatusEnum.NO_EXPIRY
        if days == 0:
            return CredentialStatusEnum.EXPIRED
        horizon = max(self.notify_days_before, default=0)
        return CredentialStatusEnum.EXPIRING if days <= horizon else CredentialStatusEnum.OK

    def due_notification_threshold(self, now: datetime) -> int | None:
        """The reminder to send now (a day count, 0 = expired), or None if nothing is due.

        A threshold fires once: after it is recorded, only a smaller one (or expiry) fires next.
        """
        days = self.days_left(now)
        if days is None:
            return None
        if days == 0:
            threshold = 0
        else:
            reached = [t for t in self.notify_days_before if days <= t]
            if not reached:
                return None
            threshold = min(reached)
        if self.last_notified_days is not None and threshold >= self.last_notified_days:
            return None
        return threshold

    def mark_notified(self, threshold: int) -> None:
        self.last_notified_days = threshold

    # endregion Behaviour

    def __repr__(self) -> str:
        return f"<ProjectCredential(name='{self.name}', kind={self.kind.value})>"


def normalize_notify_days(days: list[int] | tuple[int, ...]) -> list[int]:
    return sorted({d for d in days if 1 <= d <= MAX_NOTIFY_DAYS_BEFORE}, reverse=True)
