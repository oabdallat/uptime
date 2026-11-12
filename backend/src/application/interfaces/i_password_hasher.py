from abc import ABC, abstractmethod


class IPasswordHasher(ABC):
    @abstractmethod
    def hash(self, password: str) -> str: ...

    @abstractmethod
    def verify(self, password_hash: str | None, password: str) -> bool:
        """Takes the same time whether or not the user exists (pass None), so a sign-in does not leak that."""
