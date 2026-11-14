from __future__ import annotations

from typing import TYPE_CHECKING, Self
from uuid import UUID, uuid4

from sqlalchemy import Boolean, ForeignKey, Integer, String, UniqueConstraint, Uuid, and_
from sqlalchemy.orm import Mapped, declared_attr, mapped_column, relationship

from src.domain.common.auth_holder import AuthHolderMixin
from src.domain.common.base import Base
from src.domain.common.base_aggregate import TimestampMixin
from src.domain.entities.aggregates.endpoint.endpoint import Endpoint
from src.domain.entities.project_credential_errors import (
    DuplicateCredentialNameError,
)
from src.domain.entities.project_credential import ProjectCredential
from src.domain.enums.endpoint_type_enum import EndpointTypeEnum

if TYPE_CHECKING:
    from src.domain.entities.project_monitoring_profile import ProjectMonitoringProfile


class ProjectEnvironment(Base, TimestampMixin, AuthHolderMixin):
    @declared_attr.directive
    def __tablename__(cls) -> str:
        return "project_environments"

    __table_args__ = (
        UniqueConstraint("monitoring_profile_id", "name", name="uq_project_environment_name"),
    )

    # region Columns

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    monitoring_profile_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("project_monitoring_profiles.id", ondelete="CASCADE"),
        nullable=False, index=True,
    )

    name: Mapped[str] = mapped_column(String(64), nullable=False)
    base_url: Mapped[str] = mapped_column(String(2048), nullable=False)
    is_default: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    token_access_field: Mapped[str | None] = mapped_column(String(128), nullable=True)
    token_refresh_field: Mapped[str | None] = mapped_column(String(128), nullable=True)

    token_request: Mapped[Endpoint | None] = relationship(
        Endpoint,
        primaryjoin=lambda: and_(
            Endpoint.environment_id == ProjectEnvironment.id,
            Endpoint.type == EndpointTypeEnum.TOKEN,
        ),
        foreign_keys=lambda: [Endpoint.environment_id],
        uselist=False, cascade="all, delete-orphan", lazy="selectin",
        overlaps="refresh_request",
    )
    refresh_request: Mapped[Endpoint | None] = relationship(
        Endpoint,
        primaryjoin=lambda: and_(
            Endpoint.environment_id == ProjectEnvironment.id,
            Endpoint.type == EndpointTypeEnum.REFRESH,
        ),
        foreign_keys=lambda: [Endpoint.environment_id],
        uselist=False, cascade="all, delete-orphan", lazy="selectin",
        overlaps="token_request",
    )

    credentials: Mapped[list[ProjectCredential]] = relationship(
        ProjectCredential, back_populates="environment",
        cascade="all, delete-orphan", order_by="ProjectCredential.name", lazy="selectin",
    )

    monitoring_profile: Mapped["ProjectMonitoringProfile"] = relationship(
        "ProjectMonitoringProfile",
        back_populates="environments",
        foreign_keys=[monitoring_profile_id],
    )

    # endregion Columns

    # region Factory

    @classmethod
    def create(
        cls, *, name: str, base_url: str, is_default: bool = False, sort_order: int = 0
    ) -> Self:
        return cls(
            id=uuid4(), name=name, base_url=base_url, is_default=is_default, sort_order=sort_order,
            token_request=None, refresh_request=None,
        )

    # endregion Factory

    # region Behaviour

    def update_details(
        self, *, name: str, base_url: str, is_default: bool, sort_order: int
    ) -> None:
        self.name = name
        self.base_url = base_url
        self.is_default = is_default
        self.sort_order = sort_order

    def set_token_request(
        self,
        *,
        method: str,
        path: str,
        headers: dict[str, str],
        query_params: dict[str, str],
        body: str | None,
        access_field: str | None,
        refresh_field: str | None,
    ) -> None:
        self.token_request = self._upsert_request(
            self.token_request, EndpointTypeEnum.TOKEN,
            method=method, path=path, headers=headers, query_params=query_params, body=body,
        )
        self.token_access_field = access_field
        self.token_refresh_field = refresh_field
        # A changed request invalidates whatever's cached under the old one.
        self.clear_cached_credentials()

    def clear_token_request(self) -> None:
        self.token_request = None
        self.token_access_field = None
        self.token_refresh_field = None
        self.clear_cached_credentials()

    def set_refresh_request(
        self,
        *,
        method: str,
        path: str,
        headers: dict[str, str],
        query_params: dict[str, str],
        body: str | None,
    ) -> None:
        self.refresh_request = self._upsert_request(
            self.refresh_request, EndpointTypeEnum.REFRESH,
            method=method, path=path, headers=headers, query_params=query_params, body=body,
        )
        self.clear_cached_credentials()

    def clear_refresh_request(self) -> None:
        self.refresh_request = None
        self.clear_cached_credentials()

    def _upsert_request(
        self,
        existing: Endpoint | None,
        type: EndpointTypeEnum,
        *,
        method: str,
        path: str,
        headers: dict[str, str],
        query_params: dict[str, str],
        body: str | None,
    ) -> Endpoint:
        if existing is None:
            return Endpoint.create_request(
                environment_id=self.id, type=type, method=method, path=path,
                headers=headers, query_params=query_params, body=body,
            )
        existing.method = method.upper()
        existing.path = path
        existing.set_request_data(
            headers=headers, query_params=query_params, body=body, encrypt=True
        )
        return existing

    @property
    def has_token_request(self) -> bool:
        return self.token_request is not None and bool(self.token_request.path)

    @property
    def has_refresh_request(self) -> bool:
        return self.refresh_request is not None and bool(self.refresh_request.path)

    # endregion Behaviour

    # region Behaviour — credentials

    def add_credential(self, credential: ProjectCredential) -> None:
        if any(c.name == credential.name for c in self.credentials):
            raise DuplicateCredentialNameError(credential.name)
        self.credentials.append(credential)

    def ensure_credential_name_free(self, name: str, *, excluding: UUID | None = None) -> None:
        if any(c.name == name and c.id != excluding for c in self.credentials):
            raise DuplicateCredentialNameError(name)

    def remove_credential(self, credential: ProjectCredential) -> None:
        self.credentials.remove(credential)

    # endregion Behaviour — credentials

    def __repr__(self) -> str:
        return f"<ProjectEnvironment(name='{self.name}', base_url='{self.base_url}')>"
