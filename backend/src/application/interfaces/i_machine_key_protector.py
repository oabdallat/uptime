from abc import ABC, abstractmethod
from pathlib import Path


class IMachineKeyProtector(ABC):
    """Seals the vault's data key to the place the app runs, so an unprotected vault needs no password.

    A desktop seals it to the Windows account (DPAPI) or the Linux keyring; a server seals it with its own secret key.
    """

    @property
    def legacy_keyfile_paths(self) -> tuple[Path, ...]:
        """Where older versions kept the vault key as a loose file. Empty when there is nothing to migrate."""
        return ()

    @abstractmethod
    def protect(self, data: bytes) -> str:
        ...

    @abstractmethod
    def unprotect(self, protected: str) -> bytes | None:
        """None when the data was sealed somewhere else (another Windows account, another server key)."""
