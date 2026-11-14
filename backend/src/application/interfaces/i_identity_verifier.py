from abc import ABC, abstractmethod
from typing import Literal

from src.application.common.failure import Failure

VerificationMethod = Literal["password", "windows", "unavailable"]


class IIdentityVerifier(ABC):
    """Re-checks that the person using the app is its owner. The deployment decides how."""

    @abstractmethod
    async def method(self) -> VerificationMethod: ...

    @abstractmethod
    async def verify(self, password: str | None) -> Failure | None:
        """None when verified, otherwise why not."""
