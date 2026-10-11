from abc import ABC, abstractmethod
from typing import Any, Dict


class ICryptographyService(ABC):
    @abstractmethod
    def encrypt_data(self, data: Dict[str, Any]) -> str:
        ...

    @abstractmethod
    def decrypt_data(self, encrypted_data: str) -> Dict[str, Any]:
        ...

    @abstractmethod
    def encrypt_string(self, auth_data: str) -> str:
        ...

    @abstractmethod
    def decrypt_string(self, encrypted_auth: str) -> str:
        ...
