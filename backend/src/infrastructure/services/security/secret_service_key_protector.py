import threading
import sys

assert sys.platform != "win32"  # Linux only; also tells the type checker on Windows

from cryptography.fernet import Fernet, InvalidToken
from keyring.backend import KeyringBackend
from keyring.backends.SecretService import Keyring as SecretServiceKeyring

from src.application.interfaces.i_machine_key_protector import IMachineKeyProtector

_SERVICE = "Uptime"
_ENTRY = "vault-wrapping-key"
_create_lock = threading.Lock()


class SecretServiceKeyProtector(IMachineKeyProtector):
    """Linux: the wrapping key lives in the user's keyring (KWallet, GNOME Keyring), never in a file.

    Any program in the same login session can ask the keyring for it, much as any program running as the
    same Windows account can use DPAPI.
    """

    def __init__(self, keyring: KeyringBackend | None = None) -> None:
        self._keyring = keyring

    def protect(self, data: bytes) -> str:
        with _create_lock:
            key = self._read()
            if key is None:
                key = Fernet.generate_key().decode()
                self._write(key)
        return Fernet(key).encrypt(data).decode()

    def unprotect(self, protected: str) -> bytes | None:
        key = self._read()
        if key is None:
            return None
        try:
            return Fernet(key).decrypt(protected.encode())
        except (InvalidToken, ValueError):
            return None

    # region Keyring — an unreachable keyring raises: it must not look like "sealed somewhere else"

    def _backend(self) -> KeyringBackend:
        # Named explicitly, so keyring can never fall back to a plaintext backend.
        return self._keyring or SecretServiceKeyring()

    def _read(self) -> str | None:
        try:
            return self._backend().get_password(_SERVICE, _ENTRY)
        except Exception as error:  # noqa: BLE001 — secretstorage and D-Bus errors are not all KeyringError
            raise OSError(f"The system keyring is not available: {error}") from error

    def _write(self, key: str) -> None:
        try:
            self._backend().set_password(_SERVICE, _ENTRY, key)
        except Exception as error:  # noqa: BLE001
            raise OSError(f"The system keyring is not available: {error}") from error

    # endregion Keyring
