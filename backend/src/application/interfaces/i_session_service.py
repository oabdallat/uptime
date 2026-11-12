from abc import ABC, abstractmethod


class ISessionService(ABC):
    @abstractmethod
    def issue_token(self) -> str: ...

    @abstractmethod
    def is_valid(self, token: str | None) -> bool: ...

    @abstractmethod
    def revoke_all(self) -> None: ...
