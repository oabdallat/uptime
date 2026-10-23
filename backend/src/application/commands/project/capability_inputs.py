from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from src.application.common.failure import Failure
from src.application.dto.auth.requests import (
    AuthFields,
    LoginRequestAuthFields,
    NoAuthFields,
    auth_config_of,
)
from src.domain.common.auth_config import MissingAuthSecretError
from src.i18n.keys import Keys

if TYPE_CHECKING:
    from src.domain.entities.project_environment import ProjectEnvironment


@dataclass(frozen=True)
class EnvironmentInput:
    name: str
    base_url: str
    is_default: bool = False
    sort_order: int = 0
    auth: AuthFields = field(default_factory=NoAuthFields)


@dataclass(frozen=True)
class MonitoringInput:
    environments: tuple[EnvironmentInput, ...] = field(default_factory=tuple)


def apply_auth(environment: "ProjectEnvironment", auth: AuthFields) -> Failure | None:
    try:
        if isinstance(auth, LoginRequestAuthFields):
            environment.set_auth(auth.type, {})
            _apply_login_request(environment, auth)
        else:
            environment.set_auth(auth.type, auth_config_of(auth))
            environment.clear_token_request()
            environment.clear_refresh_request()
    except MissingAuthSecretError:
        return Failure(Keys.project.auth_secret_required)
    return None


def _apply_login_request(environment: "ProjectEnvironment", auth: LoginRequestAuthFields) -> None:
    login = auth.token_request
    environment.set_token_request(
        method=login.method, path=login.path or "",
        headers=login.headers, query_params=login.query_params, body=login.body,
        access_field=login.access_field, refresh_field=login.refresh_field,
    )
    refresh = login.refresh_request
    if refresh is not None and refresh.path:
        environment.set_refresh_request(
            method=refresh.method, path=refresh.path,
            headers=refresh.headers, query_params=refresh.query_params, body=refresh.body,
        )
    else:
        environment.clear_refresh_request()
