import base64
import ctypes
import secrets
from ctypes import wintypes

from argon2.low_level import Type, hash_secret_raw
from cryptography.fernet import Fernet, InvalidToken

from src.application.common.constants.path import DATA_DIR, LOCAL_STATE_DIR
from src.application.interfaces.i_vault_crypto_service import IVaultCryptoService

_KEY_CHECK_PLAINTEXT = b"uptime-vault-check-v1"
_KDF_HASH_LEN = 32
_KDF_SALT_LEN = 16
_LEGACY_KEYFILE_PATHS = (LOCAL_STATE_DIR / "vault.key", DATA_DIR / "vault.key")

DEFAULT_KDF_TIME_COST = 3
DEFAULT_KDF_MEMORY_COST_KIB = 131072  # 128 MiB
DEFAULT_KDF_PARALLELISM = 4

_CRYPTPROTECT_UI_FORBIDDEN = 0x1


class _DataBlob(ctypes.Structure):
    _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_byte))]


def _to_blob(data: bytes) -> _DataBlob:
    buf = ctypes.create_string_buffer(data, len(data))
    return _DataBlob(len(data), ctypes.cast(buf, ctypes.POINTER(ctypes.c_byte)))


def _from_blob(blob: _DataBlob) -> bytes:
    try:
        return ctypes.string_at(blob.pbData, blob.cbData)
    finally:
        ctypes.windll.kernel32.LocalFree(blob.pbData)


class VaultCryptoService(IVaultCryptoService):
    def generate_dek(self) -> bytes:
        return Fernet.generate_key()

    def generate_salt(self) -> bytes:
        return secrets.token_bytes(_KDF_SALT_LEN)

    def derive_kek_from_password(
        self,
        password: str,
        salt: bytes,
        time_cost: int,
        memory_cost_kib: int,
        parallelism: int,
    ) -> bytes:
        raw = hash_secret_raw(
            secret=password.encode("utf-8"),
            salt=salt,
            time_cost=time_cost,
            memory_cost=memory_cost_kib,
            parallelism=parallelism,
            hash_len=_KDF_HASH_LEN,
            type=Type.ID,
        )
        return base64.urlsafe_b64encode(raw)

    # region DPAPI — unprotected vault's DEK, no separate keyfile

    def protect_with_dpapi(self, data: bytes) -> str:
        blob_in = _to_blob(data)
        blob_out = _DataBlob()
        ok = ctypes.windll.crypt32.CryptProtectData(
            ctypes.byref(blob_in), None, None, None, None,
            _CRYPTPROTECT_UI_FORBIDDEN, ctypes.byref(blob_out),
        )
        if not ok:
            raise OSError("CryptProtectData failed")
        return base64.urlsafe_b64encode(_from_blob(blob_out)).decode()

    def make_dpapi_key_check(self) -> str:
        return self.protect_with_dpapi(_KEY_CHECK_PLAINTEXT)

    def unprotect_with_dpapi(self, protected: str) -> bytes | None:
        try:
            raw = base64.urlsafe_b64decode(protected.encode())
        except (ValueError, UnicodeEncodeError):
            return None
        blob_in = _to_blob(raw)
        blob_out = _DataBlob()
        ok = ctypes.windll.crypt32.CryptUnprotectData(
            ctypes.byref(blob_in), None, None, None, None,
            _CRYPTPROTECT_UI_FORBIDDEN, ctypes.byref(blob_out),
        )
        if not ok:
            return None
        return _from_blob(blob_out)

    def migrate_legacy_keyfile_dek(self, wrapped_dek: str) -> bytes | None:
        for path in _LEGACY_KEYFILE_PATHS:
            if not path.exists():
                continue
            dek = self.unwrap_dek(wrapped_dek, path.read_bytes())
            if dek is not None:
                for p in _LEGACY_KEYFILE_PATHS:
                    p.unlink(missing_ok=True)
                return dek
        return None

    # endregion DPAPI

    def wrap_dek(self, dek: bytes, kek: bytes) -> str:
        return Fernet(kek).encrypt(dek).decode()

    def unwrap_dek(self, wrapped_dek: str, kek: bytes) -> bytes | None:
        try:
            return Fernet(kek).decrypt(wrapped_dek.encode())
        except InvalidToken:
            return None

    def make_key_check(self, kek: bytes) -> str:
        return Fernet(kek).encrypt(_KEY_CHECK_PLAINTEXT).decode()

    def verify_key_check(self, key_check: str, kek: bytes) -> bool:
        try:
            return Fernet(kek).decrypt(key_check.encode()) == _KEY_CHECK_PLAINTEXT
        except InvalidToken:
            return False
