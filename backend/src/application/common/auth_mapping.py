from __future__ import annotations

from pydantic import TypeAdapter
from pydantic.alias_generators import to_camel

from src.application.dto.auth.requests import (
    AuthFields,
    LoginRequestAuthFields,
    NoAuthFields,
    RefreshRequestFields,
    TokenRequestFields,
)
from src.application.dto.auth.responses import AuthDTO, LoginRequestDTO, RefreshRequestDTO
from src.domain.common.auth_config import SECRET_FIELDS, public_view
from src.domain.common.auth_holder import AuthHolderMixin
from src.domain.entities.project_environment import ProjectEnvironment
from src.domain.enums.auth_type_enum import AuthTypeEnum

_AUTH_FIELDS = TypeAdapter(AuthFields)


def to_auth_dto(holder: AuthHolderMixin) -> AuthDTO:
    config, secrets_set = public_view(holder.auth_type, holder.auth_config)
    return AuthDTO(
        type=holder.auth_type,
        config={to_camel(key): value for key, value in config.items()},
        secrets_set=[to_camel(key) for key in secrets_set],
        has_cached_token=holder.cached_access_token_encrypted is not None,
        login_request=_to_login_request_dto(holder) if isinstance(holder, ProjectEnvironment) else None,
    )


def _to_login_request_dto(environment: ProjectEnvironment) -> LoginRequestDTO | None:
    login, refresh = environment.token_request, environment.refresh_request
    if login is None or not environment.has_token_request:
        return None
    return LoginRequestDTO(
        method=login.method,
        path=login.path,
        headers=login.headers,
        query_params=login.query_params,
        body=login.body,
        access_field=environment.token_access_field,
        refresh_field=environment.token_refresh_field,
        refresh_request=(
            RefreshRequestDTO(
                method=refresh.method,
                path=refresh.path,
                headers=refresh.headers,
                query_params=refresh.query_params,
                body=refresh.body,
            )
            if refresh is not None and environment.has_refresh_request
            else None
        ),
    )


def to_auth_fields(holder: AuthHolderMixin, *, include_secrets: bool) -> AuthFields:
    if holder.auth_type is AuthTypeEnum.LOGIN_REQUEST:
        return _to_login_request_fields(holder)
    if holder.auth_type is AuthTypeEnum.NONE:
        return NoAuthFields()
    secrets = frozenset() if include_secrets else SECRET_FIELDS.get(holder.auth_type, frozenset())
    config = {k: v for k, v in holder.auth_config.items() if k not in secrets}
    return _AUTH_FIELDS.validate_python({"type": holder.auth_type, **config})


def _to_login_request_fields(holder: AuthHolderMixin) -> AuthFields:
    if not isinstance(holder, ProjectEnvironment) or not holder.has_token_request:
        return NoAuthFields()
    login, refresh = holder.token_request, holder.refresh_request
    assert login is not None
    return LoginRequestAuthFields(
        token_request=TokenRequestFields(
            method=login.method,
            path=login.path,
            headers=_str_map(login.headers),
            query_params=_str_map(login.query_params),
            body=login.body,
            access_field=holder.token_access_field,
            refresh_field=holder.token_refresh_field,
            refresh_request=(
                RefreshRequestFields(
                    method=refresh.method,
                    path=refresh.path,
                    headers=_str_map(refresh.headers),
                    query_params=_str_map(refresh.query_params),
                    body=refresh.body,
                )
                if refresh is not None and holder.has_refresh_request
                else None
            ),
        )
    )


def _str_map(values: dict) -> dict[str, str]:
    return {str(k): str(v) for k, v in (values or {}).items()}
