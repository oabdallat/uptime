import asyncio

import httpx

from src.infrastructure.services.monitoring.http_client import create_http_client
from src.shared.configuration import get_config


def _user_agent(headers: dict[str, str] | None = None) -> str:
    seen: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request.headers["user-agent"])
        return httpx.Response(200)

    async def send() -> None:
        async with create_http_client(timeout=5, transport=httpx.MockTransport(handler)) as client:
            await client.get("https://example.test", headers=headers)

    asyncio.run(send())
    return seen[0]


def test_user_agent_defaults_to_uptime_version() -> None:
    assert _user_agent() == f"Uptime/{get_config().general.version}"


def test_user_agent_header_overrides_default() -> None:
    assert _user_agent({"user-agent": "custom/1"}) == "custom/1"
    assert _user_agent({"User-Agent": "custom/2"}) == "custom/2"
