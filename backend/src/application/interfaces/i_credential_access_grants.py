from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class CredentialAccessGrant:
    token: str
    expires_at: datetime


class ICredentialAccessGrants(ABC):
    """Short-lived proof that the owner just re-authenticated, needed to read or change secret values."""

    @abstractmethod
    def issue(self) -> CredentialAccessGrant: ...

    @abstractmethod
    def is_valid(self, token: str | None) -> bool: ...

    @abstractmethod
    def expires_at(self, token: str | None) -> datetime | None: ...

    @abstractmethod
    def revoke(self, token: str | None) -> None: ...

    @abstractmethod
    def revoke_all(self) -> None: ...
