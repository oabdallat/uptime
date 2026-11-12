from abc import ABC, abstractmethod


class IVaultCryptoService(ABC):
    @abstractmethod
    def generate_dek(self) -> bytes:
        ...

    @abstractmethod
    def generate_salt(self) -> bytes:
        ...

    @abstractmethod
    def derive_kek_from_password(
        self,
        password: str,
        salt: bytes,
        time_cost: int,
        memory_cost_kib: int,
        parallelism: int,
    ) -> bytes:
        ...

    @abstractmethod
    def protect_with_machine_key(self, data: bytes) -> str:
        ...

    @abstractmethod
    def make_machine_key_check(self) -> str:
        ...

    @abstractmethod
    def unprotect_with_machine_key(self, protected: str) -> bytes | None:
        ...

    @abstractmethod
    def migrate_legacy_keyfile_dek(self, wrapped_dek: str) -> bytes | None:
        ...

    @abstractmethod
    def wrap_dek(self, dek: bytes, kek: bytes) -> str:
        ...

    @abstractmethod
    def unwrap_dek(self, wrapped_dek: str, kek: bytes) -> bytes | None:
        ...

    @abstractmethod
    def make_key_check(self, kek: bytes) -> str:
        ...

    @abstractmethod
    def verify_key_check(self, key_check: str, kek: bytes) -> bool:
        ...
