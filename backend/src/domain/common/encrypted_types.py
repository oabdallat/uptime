from __future__ import annotations

import json
from typing import Any

from src.domain.interfaces.i_field_cipher import IFieldCipher

ENCRYPTED_PREFIX = "enc:v1:"

_cipher: IFieldCipher | None = None


class EncryptionUnavailableError(Exception):
    def __init__(self) -> None:
        super().__init__("Encrypted request data is unavailable while the vault is locked.")


def configure_field_cipher(cipher: IFieldCipher | None) -> None:
    global _cipher
    _cipher = cipher


def is_encrypted(value: object) -> bool:
    return isinstance(value, str) and value.startswith(ENCRYPTED_PREFIX)


def _require_cipher() -> IFieldCipher:
    if _cipher is None or not _cipher.is_available:
        raise EncryptionUnavailableError()
    return _cipher


def seal(value: Any, *, encrypt: bool) -> Any:
    if not encrypt or value is None:
        return value
    return ENCRYPTED_PREFIX + _require_cipher().encrypt(json.dumps(value, separators=(",", ":")))


def unseal(stored: Any) -> Any:
    if not is_encrypted(stored):
        return stored
    return json.loads(_require_cipher().decrypt(stored[len(ENCRYPTED_PREFIX):]))
