import time

import httpx

from src.application.interfaces.i_http_test_service import HttpTestRequest, HttpTestResult, IHttpTestService
from src.infrastructure.services.monitoring.http_client import create_http_client, is_certificate_error

_BODY_MAX_CHARS = 16384
_REQUEST_TIMEOUT_SECONDS = 30.0


class HttpTestService(IHttpTestService):
    def __init__(self, transport: httpx.AsyncBaseTransport | None = None) -> None:
        self._transport = transport

    async def try_request(self, request: HttpTestRequest) -> HttpTestResult:
        start = time.monotonic()
        try:
            async with create_http_client(
                timeout=_REQUEST_TIMEOUT_SECONDS, transport=self._transport, verify=request.verify_ssl
            ) as client:
                response = await client.request(
                    request.method.upper(), request.url, headers=request.headers,
                    params=request.query_params or None,
                    content=request.body.encode() if request.body else None,
                )
        except httpx.HTTPError as exc:
            return HttpTestResult(
                status_code=None,
                headers={},
                body=None,
                duration_ms=_elapsed_ms(start),
                error=str(exc)[:1024],
                certificate_error=is_certificate_error(exc),
            )

        return HttpTestResult(
            status_code=response.status_code,
            headers=dict(response.headers),
            body=response.text[:_BODY_MAX_CHARS] if response.text else None,
            duration_ms=_elapsed_ms(start),
            error=None,
        )


def _elapsed_ms(start: float) -> int:
    return int((time.monotonic() - start) * 1000)
