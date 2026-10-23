import json
import time

import httpx

from src.application.common.response_matching import matches_json_shape, validate_json_schema
from src.application.interfaces.i_cryptography_service import ICryptographyService
from src.application.interfaces.i_auth_service import NO_AUTH, IAuthService, RequestAuth
from src.application.interfaces.i_http_checker_service import (
    EndpointCheckOutcome,
    IHttpCheckerService,
)
from src.domain.entities.aggregates.endpoint.endpoint import Endpoint
from src.domain.enums.endpoint_status_enum import EndpointStatusEnum
from src.domain.enums.response_match_mode_enum import ResponseMatchModeEnum
from src.domain.entities.project_environment import ProjectEnvironment
from src.infrastructure.services.monitoring.auth_service import AuthService
from src.infrastructure.services.monitoring.http_client import create_http_client

_SNAPSHOT_MAX_CHARS = 4096
_MAX_BODY_BYTES = 1024 * 1024
_UNAUTHORIZED_STATUS = 401


class HttpCheckerService(IHttpCheckerService):
    def __init__(
        self,
        crypto: ICryptographyService,
        transport: httpx.AsyncBaseTransport | None = None,
        auth: IAuthService | None = None,
    ) -> None:
        self._transport = transport
        self._auth = auth or AuthService(crypto, transport)

    async def check_endpoint(
        self,
        environment: ProjectEnvironment,
        endpoint: Endpoint,
    ) -> EndpointCheckOutcome:
        source = endpoint.auth_source(environment)
        if source is None:
            return await self._attempt(environment, endpoint, NO_AUTH)

        return await self._auth.with_auth_retry(
            source,
            endpoint.verify_ssl,
            lambda auth: self._attempt(environment, endpoint, auth),
            lambda outcome: outcome.http_status == _UNAUTHORIZED_STATUS,
        )

    # region Request

    async def _attempt(
        self, environment: ProjectEnvironment, endpoint: Endpoint, auth: RequestAuth
    ) -> EndpointCheckOutcome:
        start = time.monotonic()
        url = _join_url(environment.base_url, endpoint.path)
        headers = {**(endpoint.headers or {}), **auth.headers}
        params = {**(endpoint.query_params or {}), **auth.query_params}

        try:
            async with create_http_client(
                timeout=endpoint.timeout_seconds, transport=self._transport, verify=endpoint.verify_ssl
            ) as client:
                async with client.stream(
                    endpoint.method,
                    url,
                    headers=headers,
                    params=params or None,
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
