import asyncio
import base64
from collections.abc import Awaitable, Callable
from typing import Any
from urllib.parse import quote_plus
from uuid import UUID

import httpx

from src.application.common.request_template import resolve_json_path, substitute_refresh_token
from src.application.interfaces.i_auth_service import NO_AUTH, AuthSource, IAuthService, RequestAuth
from src.application.interfaces.i_cryptography_service import ICryptographyService
from src.domain.common.auth_config import OAUTH2_PASSWORD_GRANT
from src.domain.entities.project_environment import ProjectEnvironment
from src.domain.enums.auth_type_enum import AuthTypeEnum
from src.infrastructure.services.monitoring.http_client import create_http_client
from src.shared.logger import logger

_AUTH_REQUEST_TIMEOUT_SECONDS = 15.0
_DEFAULT_ACCESS_FIELD = "access_token"
_DEFAULT_REFRESH_FIELD = "refresh_token"
_TOKEN_BASED = frozenset({AuthTypeEnum.OAUTH2, AuthTypeEnum.LOGIN_REQUEST})

_Renew = Callable[[AuthSource, bool], Awaitable[bool]]


class AuthService(IAuthService):
    def __init__(
        self, crypto: ICryptographyService, transport: httpx.AsyncBaseTransport | None = None
    ) -> None:
        self._crypto = crypto
        self._transport = transport
        self._credential_locks: dict[UUID, asyncio.Lock] = {}

    # region Public

    def stored_refresh_token(self, environment: ProjectEnvironment) -> str | None:
        if not environment.cached_refresh_token_encrypted:
            return None
        return self._crypto.decrypt_string(environment.cached_refresh_token_encrypted)

    async def with_auth_retry[T](
        self,
        source: AuthSource,
        verify: bool,
        send: Callable[[RequestAuth], Awaitable[T]],
        is_unauthorized: Callable[[T], bool],
    ) -> T:
        if source.auth_type not in _TOKEN_BASED:
            return await send(_static_auth(source.auth_type, source.auth_config))

        if not source.cached_access_token_encrypted:
            await self._renew(source, verify, self._fetch)
        result = await send(self._bearer_auth(source))
        if not is_unauthorized(result):
            return result

        if await self._renew(source, verify, self._refresh):
            result = await send(self._bearer_auth(source))
        if is_unauthorized(result) and await self._renew(source, verify, self._fetch):
            result = await send(self._bearer_auth(source))
        return result

    async def authenticate_once(
        self, auth_type: AuthTypeEnum, config: dict[str, Any], verify: bool
    ) -> RequestAuth:
        if auth_type is AuthTypeEnum.OAUTH2:
            payload = await self._oauth2_request(config, verify, refresh_token=None)
            token = resolve_json_path(payload, _DEFAULT_ACCESS_FIELD) if payload is not None else None
            return RequestAuth(headers={"Authorization": f"Bearer {token}"}) if token else NO_AUTH
        if auth_type in _TOKEN_BASED:
            return NO_AUTH
        return _static_auth(auth_type, config)

    # endregion Public

    # region Token lifecycle

    def _bearer_auth(self, source: AuthSource) -> RequestAuth:
        if not source.cached_access_token_encrypted:
            return NO_AUTH
        token = self._crypto.decrypt_string(source.cached_access_token_encrypted)
        return RequestAuth(headers={"Authorization": f"Bearer {token}"})

    async def _renew(self, source: AuthSource, verify: bool, renew: _Renew) -> bool:
        stale = source.cached_access_token_encrypted
        lock = self._credential_locks.setdefault(source.id, asyncio.Lock())
        async with lock:
            if source.cached_access_token_encrypted != stale:
                return True
            return await renew(source, verify)

    async def _refresh(self, source: AuthSource, verify: bool) -> bool:
        if not source.cached_refresh_token_encrypted:
            return False
        refresh_token = self._crypto.decrypt_string(source.cached_refresh_token_encrypted)

        if source.auth_type is AuthTypeEnum.OAUTH2:
            payload = await self._oauth2_request(source.auth_config, verify, refresh_token)
            return payload is not None and self._cache_credentials(source, payload, keep_refresh_token=True)

        if not isinstance(source, ProjectEnvironment):
            return False
        request = source.refresh_request
        if request is None or not request.path:
            return False
        payload = await self._send_for_payload(
            source,
            "Refresh token request",
            verify,
            (request.method or "POST").upper(),
            _join_url(source.base_url, request.path),
            headers={k: substitute_refresh_token(v, refresh_token) for k, v in (request.headers or {}).items()},
            params={
                k: substitute_refresh_token(v, refresh_token) for k, v in (request.query_params or {}).items()
            },
            content=substitute_refresh_token(request.body, refresh_token) if request.body else None,
        )
        return payload is not None and self._cache_credentials(source, payload)

    async def _fetch(self, source: AuthSource, verify: bool) -> bool:
        if source.auth_type is AuthTypeEnum.OAUTH2:
            payload = await self._oauth2_request(source.auth_config, verify, refresh_token=None)
            return payload is not None and self._cache_credentials(source, payload)

        if not isinstance(source, ProjectEnvironment):
            return False
        request = source.token_request
        if request is None or not request.path:
            return False
        payload = await self._send_for_payload(
            source,
            "Token fetch",
            verify,
            (request.method or "POST").upper(),
            _join_url(source.base_url, request.path),
            headers=request.headers or {},
            params=request.query_params or {},
            content=request.body or None,
        )
        return payload is not None and self._cache_credentials(source, payload)

    def _cache_credentials(
        self, source: AuthSource, payload: Any, *, keep_refresh_token: bool = False
    ) -> bool:
        access_field, refresh_field = _DEFAULT_ACCESS_FIELD, _DEFAULT_REFRESH_FIELD
        if isinstance(source, ProjectEnvironment):
            access_field = source.token_access_field or access_field
            refresh_field = source.token_refresh_field or refresh_field

        access_token = resolve_json_path(payload, access_field)
        if not access_token:
            return False
        refresh_token = resolve_json_path(payload, refresh_field)

        if refresh_token:
            refresh_encrypted = self._crypto.encrypt_string(str(refresh_token))
        else:
            refresh_encrypted = source.cached_refresh_token_encrypted if keep_refresh_token else None
        source.cache_credentials(
            access_token_encrypted=self._crypto.encrypt_string(str(access_token)),
            refresh_token_encrypted=refresh_encrypted,
        )
        return True

    # endregion Token lifecycle

    # region OAuth 2

    async def _oauth2_request(
        self, config: dict[str, Any], verify: bool, refresh_token: str | None
    ) -> Any | None:
        client_id, client_secret = config.get("client_id"), config.get("client_secret")
        headers = {"Accept": "application/json"}
        form: dict[str, str] = {}

        if refresh_token is not None:
            form.update(grant_type="refresh_token", refresh_token=refresh_token)
        else:
            grant_type = config.get("grant_type") or "client_credentials"
            form["grant_type"] = grant_type
            if grant_type == OAUTH2_PASSWORD_GRANT:
                form.update(username=config.get("username") or "", password=config.get("password") or "")
            if config.get("scope"):
                form["scope"] = config["scope"]

        if config.get("client_authentication") == "basic_header" and client_id:
            credentials = f"{quote_plus(client_id)}:{quote_plus(client_secret or '')}"
            headers["Authorization"] = "Basic " + base64.b64encode(credentials.encode()).decode()
        else:
            if client_id:
                form["client_id"] = client_id
            if client_secret:
                form["client_secret"] = client_secret

        return await self._send_for_payload(
            None, "OAuth 2 token request", verify, "POST", config.get("token_url", ""),
            headers=headers, data=form,
        )

    # endregion OAuth 2

    async def _send_for_payload(
        self,
        source: AuthSource | None,
        label: str,
        verify: bool,
        method: str,
        url: str,
        *,
        headers: dict[str, str],
        params: dict[str, str] | None = None,
        content: str | None = None,
        data: dict[str, str] | None = None,
    ) -> Any | None:
        try:
            async with create_http_client(
                timeout=_AUTH_REQUEST_TIMEOUT_SECONDS, transport=self._transport, verify=verify
            ) as client:
                response = await client.request(
                    method, url, headers=headers, params=params or None,
                    content=content.encode() if content else None, data=data,
                )
            response.raise_for_status()
            return response.json()
        except (httpx.HTTPError, ValueError) as exc:
            logger.warning(
                "{label} failed for {owner}: {reason}",
                label=label,
                owner=source.id if source is not None else "an auth configuration",
                reason=_failure_reason(exc),
            )
            return None


def _static_auth(auth_type: AuthTypeEnum, config: dict[str, Any]) -> RequestAuth:
    if auth_type is AuthTypeEnum.BASIC:
        raw = f"{config.get('username', '')}:{config.get('password', '')}".encode()
        return RequestAuth(headers={"Authorization": "Basic " + base64.b64encode(raw).decode()})
    if auth_type is AuthTypeEnum.BEARER:
        prefix = config.get("prefix") or "Bearer"
        return RequestAuth(headers={"Authorization": f"{prefix} {config.get('token', '')}"})
    if auth_type is AuthTypeEnum.API_KEY:
        pair = {config.get("name", ""): config.get("value", "")}
        if config.get("location") == "query":
            return RequestAuth(query_params=pair)
        return RequestAuth(headers=pair)
    return NO_AUTH


def _failure_reason(exc: Exception) -> str:
    if isinstance(exc, httpx.HTTPStatusError):
        return f"HTTP {exc.response.status_code}"
    return type(exc).__name__


def _join_url(base_url: str, path: str) -> str:
    return f"{base_url.rstrip('/')}/{path.lstrip('/')}"
