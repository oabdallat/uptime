from typing import Protocol


class IFieldCipher(Protocol):
    @property
    def is_available(self) -> bool: ...

    def encrypt(self, plaintext: str) -> str: ...

    def decrypt(self, token: str) -> str: ...
