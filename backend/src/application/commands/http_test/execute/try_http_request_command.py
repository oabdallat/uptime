from __future__ import annotations

from dataclasses import dataclass, field

from src.application.dto.http_test.responses import TryHttpRequestResultDTO
from src.application.interfaces.i_http_test_service import HttpTestRequest, IHttpTestService


@dataclass(frozen=True)
class TryHttpRequestCommand:
    method: str
    url: str
    headers: dict[str, str] = field(default_factory=dict)
    query_params: dict[str, str] = field(default_factory=dict)
    body: str | None = None
    verify_ssl: bool = True


class TryHttpRequestCommandHandler:
    def __init__(self, http_test_service: IHttpTestService) -> None:
        self._http_test = http_test_service

    async def handle(self, command: TryHttpRequestCommand) -> TryHttpRequestResultDTO:
        result = await self._http_test.try_request(
            HttpTestRequest(
                method=command.method,
                url=command.url,
                headers=command.headers,
                query_params=command.query_params,
                body=command.body,
                verify_ssl=command.verify_ssl,
            )
        )
        return TryHttpRequestResultDTO(
            status_code=result.status_code,
            headers=result.headers,
            body=result.body,
            duration_ms=result.duration_ms,
            error=result.error,
            certificate_error=result.certificate_error,
        )
