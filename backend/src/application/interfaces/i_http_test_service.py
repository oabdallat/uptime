from abc import ABC, abstractmethod
from dataclasses import dataclass, field


@dataclass(frozen=True)
class HttpTestRequest:
    method: str
    url: str
    headers: dict[str, str] = field(default_factory=dict)
    query_params: dict[str, str] = field(default_factory=dict)
    body: str | None = None
    verify_ssl: bool = True


@dataclass(frozen=True)
class HttpTestResult:
    status_code: int | None
    headers: dict[str, str]
    body: str | None
    duration_ms: int
    error: str | None
    certificate_error: bool = False


class IHttpTestService(ABC):
    @abstractmethod
    async def try_request(self, request: HttpTestRequest) -> HttpTestResult: ...
