from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from src.domain.entities.project_environment import ProjectEnvironment


@dataclass(frozen=True)
class EnvironmentInput:
    name: str
    base_url: str
    is_default: bool = False
    sort_order: int = 0
    token_request: TokenRequestInput | None = None


@dataclass(frozen=True)
class TokenRequestInput:
    method: str = "POST"
    path: str | None = None
    headers: dict[str, str] = field(default_factory=dict)
    query_params: dict[str, str] = field(default_factory=dict)
    body: str | None = None
    access_field: str | None = None
    refresh_field: str | None = None
    refresh_request: "RefreshRequestInput | None" = None


@dataclass(frozen=True)
class RefreshRequestInput:
    method: str = "POST"
    path: str | None = None
    headers: dict[str, str] = field(default_factory=dict)
    query_params: dict[str, str] = field(default_factory=dict)
    body: str | None = None


@dataclass(frozen=True)
class MonitoringInput:
    environments: tuple[EnvironmentInput, ...] = field(default_factory=tuple)


def apply_token_request(environment: "ProjectEnvironment", token_request: TokenRequestInput | None) -> None:
    if token_request is not None and token_request.path:
        environment.set_token_request(
            method=token_request.method, path=token_request.path,
            headers=token_request.headers, query_params=token_request.query_params,
            body=token_request.body, access_field=token_request.access_field,
            refresh_field=token_request.refresh_field,
        )
    else:
        environment.clear_token_request()

    refresh_request = token_request.refresh_request if token_request is not None else None
    if refresh_request is not None and refresh_request.path:
        environment.set_refresh_request(
            method=refresh_request.method, path=refresh_request.path,
            headers=refresh_request.headers, query_params=refresh_request.query_params,
            body=refresh_request.body,
        )
    else:
        environment.clear_refresh_request()
