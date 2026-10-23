import ssl
from functools import lru_cache

import httpx
import truststore

from src.shared.configuration import get_config


@lru_cache(maxsize=1)
def _ssl_context() -> ssl.SSLContext:
    return truststore.SSLContext(ssl.PROTOCOL_TLS_CLIENT)


def create_http_client(
    *, timeout: float, transport: httpx.AsyncBaseTransport | None = None, verify: bool = True
) -> httpx.AsyncClient:
    return httpx.AsyncClient(
        timeout=timeout,
        transport=transport,
        verify=_ssl_context() if verify else False,
        headers={"User-Agent": f"Uptime/{get_config().general.version}"},
    )


def is_certificate_error(exc: BaseException | None) -> bool:
    seen: set[int] = set()
    while exc is not None and id(exc) not in seen:
        if isinstance(exc, ssl.SSLCertVerificationError):
            return True
        seen.add(id(exc))
        exc = exc.__cause__ or exc.__context__
    return False
