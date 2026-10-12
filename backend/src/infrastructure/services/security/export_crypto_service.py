import os
import unicodedata

from argon2.low_level import Type, hash_secret_raw
from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from src.application.common.data_transfer.envelope import NONCE_LEN
from src.application.interfaces.i_export_crypto_service import (
    IExportCryptoService,
    KdfSpec,
    SealedData,
)

_KEY_LEN = 32  # AES-256


class ExportCryptoService(IExportCryptoService):
    """Argon2id (password -> key) + AES-256-GCM (authenticated encryption).

    The Argon2 salt is fresh per file, so each file gets its own key and the
    random nonce can never repeat under the same key.
    """

    def encrypt(self, plaintext: bytes, password: str, kdf: KdfSpec, aad: bytes) -> SealedData:
        nonce = os.urandom(NONCE_LEN)
        ciphertext = AESGCM(self._derive_key(password, kdf)).encrypt(nonce, plaintext, aad)
        return SealedData(nonce=nonce, ciphertext=ciphertext)

    def decrypt(
        self, sealed: SealedData, password: str, kdf: KdfSpec, aad: bytes
    ) -> bytes | None:
        try:
            return AESGCM(self._derive_key(password, kdf)).decrypt(
                sealed.nonce, sealed.ciphertext, aad
            )
        except InvalidTag:
            return None

    @staticmethod
    def _derive_key(password: str, kdf: KdfSpec) -> bytes:
        # NFKC so the same password typed on a different keyboard/OS/IME
        # composes to the same bytes.
        secret = unicodedata.normalize("NFKC", password).encode("utf-8")
        return hash_secret_raw(
            secret=secret,
            salt=kdf.salt,
            time_cost=kdf.time_cost,
            memory_cost=kdf.memory_cost_kib,
            parallelism=kdf.parallelism,
            hash_len=_KEY_LEN,
            type=Type.ID,
        )
