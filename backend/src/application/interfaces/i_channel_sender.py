from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Literal

from src.application.common.app_configurations.channel_settings import ChannelSettings

ChannelErrorCode = Literal[
    "incomplete",
    "timeout",
    "connection_failed",
    "tls_failed",
    "auth_failed",
    "not_found",
    "rate_limited",
    "rejected",
    "unknown",
]


@dataclass(frozen=True)
class ChannelSendResult:
    error_code: ChannelErrorCode | None = None
    detail: str | None = None

    @property
    def success(self) -> bool:
        return self.error_code is None


class IChannelSender(ABC):
    @abstractmethod
    async def send(self, settings: ChannelSettings, title: str, body: str) -> ChannelSendResult:
        ...
