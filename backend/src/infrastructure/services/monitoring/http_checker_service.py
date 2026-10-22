import asyncio
import json
import time
from collections.abc import Awaitable, Callable
from typing import Any
from uuid import UUID

import httpx

from src.application.common.request_template import resolve_json_path, substitute_refresh_token
from src.application.common.response_matching import matches_json_shape, validate_json_schema
from src.application.interfaces.i_cryptography_service import ICryptographyService
from src.application.interfaces.i_environment_auth_service import IEnvironmentAuthService
from src.application.interfaces.i_http_checker_service import (
    EndpointCheckOutcome,
    IHttpCheckerService,
)
from src.domain.entities.aggregates.endpoint.endpoint import Endpoint
from src.domain.enums.endpoint_status_enum import EndpointStatusEnum
from src.domain.enums.response_match_mode_enum import ResponseMatchModeEnum
from src.domain.entities.project_environment import ProjectEnvironment
from src.infrastructure.services.monitoring.http_client import create_http_client
from src.shared.logger import logger

_SNAPSHOT_MAX_CHARS = 4096
_MAX_BODY_BYTES = 1024 * 1024
_AUTH_REQUEST_TIMEOUT_SECONDS = 15.0
_UNAUTHORIZED_STATUS = 401
_DEFAULT_ACCESS_FIELD = "access_token"
_DEFAULT_REFRESH_FIELD = "refresh_token"


class HttpCheckerService(IHttpCheckerService, IEnvironmentAuthService):
    def __init__(
        self,
        crypto: ICryptographyService,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._crypto = crypto
        self._transport = transport
        self._credential_locks: dict[UUID, asyncio.Lock] = {}

    async def check_endpoint(
        self,
        environment: ProjectEnvironment,
        endpoint: Endpoint,
    ) -> EndpointCheckOutcome:
        if not endpoint.requires_auth:
            return await self._attempt(environment, endpoint, {})

        return await self.with_auth_retry(
            environment,
            endpoint.verify_ssl,
            lambda auth_headers: self._attempt(environment, endpoint, auth_headers),
            lambda outcome: outcome.http_status == _UNAUTHORIZED_STATUS,
        )

    async def with_auth_retry[T](
        self,
        environment: ProjectEnvironment,
        verify: bool,
        send: Callable[[dict[str, str]], Awaitable[T]],
        is_unauthorized: Callable[[T], bool],
    ) -> T:
        result = await send(self._bearer_headers(environment))
        if not is_unauthorized(result):
            return result

        if await self._renew_credentials(environment, verify, self._try_refresh):
            result = await send(self._bearer_headers(environment))

        if is_unauthorized(result) and await self._renew_credentials(
            environment, verify, self._fetch_and_cache_token
        ):
            result = await send(self._bearer_headers(environment))

        return result

    def _bearer_headers(self, environment: ProjectEnvironment) -> dict[str, str]:
        if not environment.cached_access_token_encrypted:
            return {}
        token = self._crypto.decrypt_string(environment.cached_access_token_encrypted)
        return {"Authorization": f"Bearer {token}"}

    # region Request

    async def _attempt(
        self, environment: ProjectEnvironment, endpoint: Endpoint, auth_headers: dict[str, str]
    ) -> EndpointCheckOutcome:
        start = time.monotonic()
        url = _join_url(environment.base_url, endpoint.path)
        headers = {**(endpoint.headers or {}), **auth_headers}

        try:
            async with create_http_client(
                timeout=endpoint.timeout_seconds, transport=self._transport, verify=endpoint.verify_ssl
            ) as client:
                async with client.stream(
                    endpoint.method,
                    url,
                    headers=headers,
                    params=endpoint.query_params or None,
                    json=endpoint.body,
                ) as response:
                    body = await _read_capped(response)
        except httpx.RequestError as exc:
            return EndpointCheckOutcome(
                status=EndpointStatusEnum.UNREACHABLE,
                http_status=None,
                duration_ms=_elapsed_ms(start),
                error=str(exc)[:1024],
                response_snapshot=None,
            )

        return self._evaluate(endpoint, response, body, _elapsed_ms(start))

    # endregion Request

    # region Auth

    async def _renew_credentials(
        self,
        environment: ProjectEnvironment,
        verify: bool,
        renew: Callable[[ProjectEnvironment, bool], Awaitable[bool]],
    ) -> bool:
        stale = environment.cached_access_token_encrypted
        lock = self._credential_locks.setdefault(environment.id, asyncio.Lock())
        async with lock:
            if environment.cached_access_token_encrypted != stale:
                return True
            return await renew(environment, verify)

    async def _try_refresh(self, environment: ProjectEnvironment, verify: bool) -> bool:
        request = environment.refresh_request
        if not environment.cached_refresh_token_encrypted or request is None or not request.path:
            return False
        refresh_token = self._crypto.decrypt_string(environment.cached_refresh_token_encrypted)
        url = _join_url(environment.base_url, request.path)

        method = (request.method or "POST").upper()
        headers = {
            k: substitute_refresh_token(v, refresh_token) for k, v in (request.headers or {}).items()
        }
        params = {
            k: substitute_refresh_token(v, refresh_token)
            for k, v in (request.query_params or {}).items()
        }
        body = request.body
        content = substitute_refresh_token(body, refresh_token).encode() if body else None

        try:
            async with create_http_client(
                timeout=_AUTH_REQUEST_TIMEOUT_SECONDS, transport=self._transport, verify=verify
            ) as client:
                response = await client.request(
                    method, url, headers=headers, params=params or None, content=content,
                )
            response.raise_for_status()
            payload = response.json()
        except (httpx.HTTPError, ValueError) as exc:
            logger.warning(
                "Refresh token request failed for environment {eid}: {err}",
                eid=environment.id,
                err=str(exc),
            )
            return False

        return self._cache_credentials_from_payload(environment, payload)

    async def _fetch_and_cache_token(self, environment: ProjectEnvironment, verify: bool) -> bool:
        request = environment.token_request
        if request is None or not request.path:
            return False
        url = _join_url(environment.base_url, request.path)

        method = (request.method or "POST").upper()
        headers = request.headers or {}
        params = request.query_params or {}
        body = request.body

        try:
            async with create_http_client(
                timeout=_AUTH_REQUEST_TIMEOUT_SECONDS, transport=self._transport, verify=verify
            ) as client:
                response = await client.request(
                    method, url, headers=headers, params=params or None,
                    content=body.encode() if body else None,
                )
            response.raise_for_status()
            payload = response.json()
        except (httpx.HTTPError, ValueError) as exc:
            logger.warning(
                "Token fetch failed for environment {eid}: {err}",
                eid=environment.id,
                err=str(exc),
            )
            return False

        return self._cache_credentials_from_payload(environment, payload)

    def _cache_credentials_from_payload(self, environment: ProjectEnvironment, payload: Any) -> bool:
        access_field = environment.token_access_field or _DEFAULT_ACCESS_FIELD
        access_token = resolve_json_path(payload, access_field)
        if not access_token:
            return False

        refresh_field = environment.token_refresh_field or _DEFAULT_REFRESH_FIELD
        refresh_token = resolve_json_path(payload, refresh_field)

        environment.cache_credentials(
            access_token_encrypted=self._crypto.encrypt_string(access_token),
            refresh_token_encrypted=self._crypto.encrypt_string(refresh_token) if refresh_token else None,
        )
        return True

    # endregion Auth

    # region Evaluation

    def _evaluate(
        self, endpoint: Endpoint, response: httpx.Response, body: bytes, duration_ms: int
    ) -> EndpointCheckOutcome:
        text = body.decode(response.encoding or "utf-8", errors="replace")
        snapshot = text[:_SNAPSHOT_MAX_CHARS] if text else None

        if response.status_code != endpoint.expected_status:
            return EndpointCheckOutcome(
                status=EndpointStatusEnum.CORRUPTED,
                http_status=response.status_code,
                duration_ms=duration_ms,
                error=f"Expected status {endpoint.expected_status}, got {response.status_code}",
                response_snapshot=snapshot,
            )

        if endpoint.match_mode == ResponseMatchModeEnum.STATUS_ONLY:
            return _healthy(response.status_code, duration_ms)

        try:
            actual_body = json.loads(body)
        except ValueError:
            return EndpointCheckOutcome(
                status=EndpointStatusEnum.CORRUPTED,
                http_status=response.status_code,
                duration_ms=duration_ms,
                error="Response body is not valid JSON",
                response_snapshot=snapshot,
            )

        if endpoint.match_mode == ResponseMatchModeEnum.JSON_SHAPE:
            if matches_json_shape(endpoint.expected_response, actual_body):
                return _healthy(response.status_code, duration_ms)
            return EndpointCheckOutcome(
                status=EndpointStatusEnum.CORRUPTED,
                http_status=response.status_code,
                duration_ms=duration_ms,
                error="Response shape did not match the expected sample",
                response_snapshot=snapshot,
            )

        errors = validate_json_schema(endpoint.expected_response or {}, actual_body)
        if not errors:
            return _healthy(response.status_code, duration_ms)
        return EndpointCheckOutcome(
            status=EndpointStatusEnum.CORRUPTED,
            http_status=response.status_code,
            duration_ms=duration_ms,
            error="; ".join(errors[:3])[:1024],
            response_snapshot=snapshot,
        )

    # endregion Evaluation


async def _read_capped(response: httpx.Response) -> bytes:
    chunks: list[bytes] = []
    size = 0
    async for chunk in response.aiter_bytes():
        chunks.append(chunk)
        size += len(chunk)
        if size >= _MAX_BODY_BYTES:
            break
    return b"".join(chunks)[:_MAX_BODY_BYTES]


def _healthy(http_status: int, duration_ms: int) -> EndpointCheckOutcome:
    return EndpointCheckOutcome(
        status=EndpointStatusEnum.HEALTHY,
        http_status=http_status,
        duration_ms=duration_ms,
        error=None,
        response_snapshot=None,
    )


def _elapsed_ms(start: float) -> int:
    return int((time.monotonic() - start) * 1000)


def _join_url(base_url: str, path: str) -> str:
    return f"{base_url.rstrip('/')}/{path.lstrip('/')}"
