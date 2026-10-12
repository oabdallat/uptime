from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass(frozen=True)
class KdfSpec:
    time_cost: int
    memory_cost_kib: int
    parallelism: int
    salt: bytes


@dataclass(frozen=True)
class SealedData:
    nonce: bytes
    ciphertext: bytes


class IExportCryptoService(ABC):
    @abstractmethod
    def encrypt(self, plaintext: bytes, password: str, kdf: KdfSpec, aad: bytes) -> SealedData:
        ...

    @abstractmethod
    def decrypt(
        self, sealed: SealedData, password: str, kdf: KdfSpec, aad: bytes
    ) -> bytes | None:
        ...
