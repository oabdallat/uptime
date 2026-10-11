from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Literal

from src.application.common.app_configurations.email_provider_settings import EmailProviderSettings

EmailTestErrorCode = Literal[
    "connection_failed",  # host unreachable / refused / dropped
    "timeout",
    "tls_failed",  # TLS handshake failed — usually a wrong security mode for the port
    "unsupported",  # server doesn't offer the requested STARTTLS / authentication
    "auth_failed",  # username or password rejected
    "sender_refused",
    "recipient_refused",
    "unknown",
]


@dataclass(frozen=True)
class EmailTestResult:
    error_code: EmailTestErrorCode | None = None
    detail: str | None = None  # the server's own reply (also on success), for the user to read

    @property
    def success(self) -> bool:
        return self.error_code is None


class IEmailTestService(ABC):
    @abstractmethod
    async def send_test(self, settings: EmailProviderSettings, recipient: str) -> EmailTestResult:
        """Send one real test message with `settings` (which need not be saved)."""
        ...
