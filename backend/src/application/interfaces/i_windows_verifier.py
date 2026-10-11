from abc import ABC, abstractmethod
from typing import Literal

WindowsVerification = Literal["verified", "denied", "unavailable"]


class IWindowsVerifier(ABC):
    @abstractmethod
    async def is_available(self) -> bool: ...

    @abstractmethod
    async def verify(self, reason: str) -> WindowsVerification:
        """Shows the Windows prompt and waits for the answer."""
