from __future__ import annotations

from datetime import datetime
from typing import Any, Self
from uuid import UUID

from sqlalchemy import (
    JSON, Boolean, Float, ForeignKey, Index, Integer, String, Uuid, false, select, text, true,
    Enum as SAEnum, event,
)
from sqlalchemy.orm import Mapped, declared_attr, mapped_column

from src.domain.enums.endpoint_status_enum import EndpointStatusEnum
from src.domain.enums.endpoint_type_enum import EndpointTypeEnum
from src.domain.enums.response_match_mode_enum import ResponseMatchModeEnum
from src.domain.common.base import Base
from src.domain.common.base_aggregate import BaseAggregate
from src.domain.common.base_pk import UUIDPK
from src.domain.common.encrypted_types import seal, unseal
from src.domain.common.utc_datetime import UTCDateTime


class Endpoint(UUIDPK, BaseAggregate):
    @declared_attr.directive
    def __tablename__(cls) -> str:
        return "endpoints"

    @declared_attr.directive
    def __table_args__(cls):
        return (
            Index(
                "uq_endpoints_environment_request_type", "environment_id", "type",
                unique=True, sqlite_where=text("type <> 'MONITOR'"),
            ),
        )

    # region Columns

    project_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("projects.id"), nullable=False, index=True
    )
    environment_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("project_environments.id"), nullable=False, index=True
    )
    type: Mapped[EndpointTypeEnum] = mapped_column(
        SAEnum(EndpointTypeEnum, native_enum=False),
        nullable=False,
        default=EndpointTypeEnum.MONITOR,
        server_default=EndpointTypeEnum.MONITOR.name,
    )
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    method: Mapped[str] = mapped_column(String(8), nullable=False, default="GET")
    path: Mapped[str] = mapped_column(String(2048), nullable=False)
    _headers: Mapped[Any] = mapped_column("headers", JSON, nullable=False, default=dict)
    _query_params: Mapped[Any] = mapped_column("query_params", JSON, nullable=False, default=dict)
    _disabled_headers: Mapped[Any] = mapped_column(
        "disabled_headers", JSON, nullable=False, default=dict, server_default=text("'{}'")
    )
    _disabled_query_params: Mapped[Any] = mapped_column(
        "disabled_query_params", JSON, nullable=False, default=dict, server_default=text("'{}'")
    )
    _body: Mapped[Any | None] = mapped_column("body", JSON, nullable=True)
    encrypt_request_data: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=false()
    )
    requires_auth: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    timeout_seconds: Mapped[float] = mapped_column(Float, nullable=False, default=30.0)
    verify_ssl: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=true()
    )

    expected_status: Mapped[int] = mapped_column(Integer, nullable=False, default=200)
    match_mode: Mapped[ResponseMatchModeEnum] = mapped_column(
        SAEnum(ResponseMatchModeEnum, native_enum=False),
        nullable=False,
        default=ResponseMatchModeEnum.STATUS_ONLY,
    )
    expected_response: Mapped[Any | None] = mapped_column(JSON, nullable=True)

    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    status: Mapped[EndpointStatusEnum] = mapped_column(
        SAEnum(EndpointStatusEnum, native_enum=False),
        nullable=False,
        default=EndpointStatusEnum.UNKNOWN,
    )
    last_error: Mapped[str | None] = mapped_column(String(4096), nullable=True)
    last_checked_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    last_check_attempted_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)

    # endregion Columns

    # region Factory

    @classmethod
    def create(
        cls,
        *,
        project_id: UUID,
        environment_id: UUID,
        name: str,
        method: str,
        path: str,
        headers: dict[str, Any] | None = None,
        query_params: dict[str, str] | None = None,
        disabled_headers: dict[str, Any] | None = None,
        disabled_query_params: dict[str, str] | None = None,
        body: Any | None = None,
        encrypt_request_data: bool = False,
        requires_auth: bool = False,
        timeout_seconds: float = 30.0,
        verify_ssl: bool = True,
        expected_status: int = 200,
        match_mode: ResponseMatchModeEnum = ResponseMatchModeEnum.STATUS_ONLY,
        expected_response: Any | None = None,
    ) -> Self:
        endpoint = cls(
            project_id=project_id,
            environment_id=environment_id,
            name=name,
            method=method.upper(),
            path=path,
            requires_auth=requires_auth,
            timeout_seconds=timeout_seconds,
            verify_ssl=verify_ssl,
            expected_status=expected_status,
            match_mode=match_mode,
            expected_response=expected_response,
            is_active=True,
            status=EndpointStatusEnum.UNKNOWN,
        )
        endpoint.set_request_data(
            headers=headers,
            query_params=query_params,
            body=body,
            encrypt=encrypt_request_data,
            disabled_headers=disabled_headers,
            disabled_query_params=disabled_query_params,
        )
        return endpoint

    @classmethod
    def create_request(
        cls,
        *,
        environment_id: UUID,
        type: EndpointTypeEnum,
        method: str,
        path: str,
        headers: dict[str, Any] | None = None,
        query_params: dict[str, str] | None = None,
        body: Any | None = None,
    ) -> Self:
        if type == EndpointTypeEnum.MONITOR:
            raise ValueError("Use Endpoint.create for monitored endpoints")
        endpoint = cls(
            environment_id=environment_id,
            type=type,
            name=f"{type.value.capitalize()} request",
            method=method.upper(),
            path=path,
            requires_auth=False,
            is_active=False,
            status=EndpointStatusEnum.UNKNOWN,
        )
        endpoint.set_request_data(
            headers=headers, query_params=query_params, body=body, encrypt=True
        )
        return endpoint

    # endregion Factory

    # region Request data

    @property
    def headers(self) -> dict[str, Any]:
        return unseal(self._headers)

    @property
    def query_params(self) -> dict[str, str]:
        return unseal(self._query_params)

    @property
    def disabled_headers(self) -> dict[str, Any]:
        return unseal(self._disabled_headers)

    @property
    def disabled_query_params(self) -> dict[str, str]:
        return unseal(self._disabled_query_params)

    @property
    def body(self) -> Any | None:
        return unseal(self._body)

    def set_request_data(
        self,
        *,
        headers: dict[str, Any] | None,
        query_params: dict[str, str] | None,
        body: Any | None,
        encrypt: bool,
        disabled_headers: dict[str, Any] | None = None,
        disabled_query_params: dict[str, str] | None = None,
    ) -> None:
        self.encrypt_request_data = encrypt
        self._headers = seal(headers or {}, encrypt=encrypt)
        self._query_params = seal(query_params or {}, encrypt=encrypt)
        self._disabled_headers = seal(disabled_headers or {}, encrypt=encrypt)
        self._disabled_query_params = seal(disabled_query_params or {}, encrypt=encrypt)
        self._body = seal(body, encrypt=encrypt)

    # endregion Request data

    # region Behaviour

    def update_details(
        self,
        *,
        name: str,
        method: str,
        path: str,
        headers: dict[str, Any] | None,
        query_params: dict[str, str] | None,
        body: Any | None,
        encrypt_request_data: bool,
        requires_auth: bool,
        timeout_seconds: float,
        verify_ssl: bool,
        expected_status: int,
        match_mode: ResponseMatchModeEnum,
        expected_response: Any | None,
        disabled_headers: dict[str, Any] | None = None,
        disabled_query_params: dict[str, str] | None = None,
    ) -> None:
        self.name = name
        self.method = method.upper()
        self.path = path
        self.set_request_data(
            headers=headers,
            query_params=query_params,
            body=body,
            encrypt=encrypt_request_data,
            disabled_headers=disabled_headers,
            disabled_query_params=disabled_query_params,
        )
        self.requires_auth = requires_auth
        self.timeout_seconds = timeout_seconds
        self.verify_ssl = verify_ssl
        self.expected_status = expected_status
        self.match_mode = match_mode
        self.expected_response = expected_response

    def activate(self) -> None:
        self.is_active = True

    def deactivate(self) -> None:
        self.is_active = False

    def mark_check_attempted(self, attempted_at: datetime) -> None:
        self.last_check_attempted_at = attempted_at

    def mark_checked(
        self, *, status: EndpointStatusEnum, checked_at: datetime, error: str | None
    ) -> None:
        self.status = status
        self.last_checked_at = checked_at
        self.last_check_attempted_at = checked_at
        self.last_error = error[:4096] if error else None

    # endregion Behaviour

    # region Query helpers

    @classmethod
    def monitored_filter(cls):
        return cls.type == EndpointTypeEnum.MONITOR

    # endregion Query helpers

    def __repr__(self) -> str:
        return f"<Endpoint(id={self.id}, name='{self.name}', status='{self.status.value}')>"


@event.listens_for(Endpoint, "before_insert")
def _fill_request_project_id(mapper, connection, target: Endpoint) -> None:
    if target.project_id is not None:
        return
    tables = Base.metadata.tables
    environments, profiles = tables["project_environments"], tables["project_monitoring_profiles"]
    target.project_id = connection.scalar(
        select(profiles.c.project_id)
        .select_from(environments.join(profiles, environments.c.monitoring_profile_id == profiles.c.id))
        .where(environments.c.id == target.environment_id)
    )
