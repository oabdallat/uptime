import threading
import time
from collections.abc import Callable

from cryptography.fernet import Fernet

from src.shared.logger import logger

LockStateListener = Callable[[bool], None]  # called with the new is_unlocked value


class VaultLockedError(Exception):
    def __init__(self) -> None:
        super().__init__("The vault is locked. Unlock it before accessing encrypted data.")


class KeyHolder:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._dek: bytes | None = None
        self._unlocked_at: float | None = None
        self._listeners: list[LockStateListener] = []

    def set_key(self, dek: bytes) -> None:
        with self._lock:
            changed = self._dek is None
            self._dek = dek
            self._unlocked_at = time.monotonic()
        if changed:
            self._notify(True)

    def clear(self) -> None:
        with self._lock:
            changed = self._dek is not None
            self._dek = None
            self._unlocked_at = None
        if changed:
            self._notify(False)

    def is_unlocked(self) -> bool:
        with self._lock:
            return self._dek is not None

    def unlocked_at(self) -> float | None:
        with self._lock:
            return self._unlocked_at

    def add_listener(self, listener: LockStateListener) -> None:
        with self._lock:
            self._listeners.append(listener)

    def require_dek(self) -> bytes:
        with self._lock:
            if self._dek is None:
                raise VaultLockedError()
            return self._dek

    def require_fernet(self) -> Fernet:
        return Fernet(self.require_dek())

    def _notify(self, is_unlocked: bool) -> None:
        with self._lock:
            listeners = list(self._listeners)
        for listener in listeners:
            try:
                listener(is_unlocked)
            except Exception:
                logger.exception("Vault lock-state listener failed")


key_holder = KeyHolder()
