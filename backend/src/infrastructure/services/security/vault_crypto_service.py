import base64
import secrets
import sys

from argon2.low_level import Type, hash_secret_raw
from cryptography.fernet import Fernet, InvalidToken

from src.application.interfaces.i_machine_key_protector import IMachineKeyProtector
from src.application.interfaces.i_vault_crypto_service import IVaultCryptoService
from src.shared.app_mode import is_server

_KEY_CHECK_PLAINTEXT = b"uptime-vault-check-v1"
_KDF_HASH_LEN = 32
_KDF_SALT_LEN = 16

DEFAULT_KDF_TIME_COST = 3
DEFAULT_KDF_MEMORY_COST_KIB = 131072  # 128 MiB
DEFAULT_KDF_PARALLELISM = 4


def create_machine_key_protector() -> IMachineKeyProtector:
    # Imported here so no platform loads another's module, and a desktop never needs a server secret.
    if is_server():
        from src.infrastructure.services.security.server_key_protector import ServerKeyProtector

        return ServerKeyProtector()
    if sys.platform != "win32":
        from src.infrastructure.services.security.secret_service_key_protector import SecretServiceKeyProtector

        return SecretServiceKeyProtector()
    from src.infrastructure.services.security.dpapi_key_protector import DpapiKeyProtector

    return DpapiKeyProtector()


class VaultCryptoService(IVaultCryptoService):
    def __init__(self, protector: IMachineKeyProtector | None = None) -> None:
        self._protector = protector or create_machine_key_protector()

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

    # region Machine key — an unprotected vault's DEK, sealed to this user account or this server

    def protect_with_machine_key(self, data: bytes) -> str:
        return self._protector.protect(data)

    def make_machine_key_check(self) -> str:
        return self._protector.protect(_KEY_CHECK_PLAINTEXT)

    def unprotect_with_machine_key(self, protected: str) -> bytes | None:
        return self._protector.unprotect(protected)

    def migrate_legacy_keyfile_dek(self, wrapped_dek: str) -> bytes | None:
        paths = self._protector.legacy_keyfile_paths
        for path in paths:
            if not path.exists():
                continue
            dek = self.unwrap_dek(wrapped_dek, path.read_bytes())
            if dek is not None:
                for p in paths:
                    p.unlink(missing_ok=True)
                return dek
        return None

    # endregion Machine key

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
