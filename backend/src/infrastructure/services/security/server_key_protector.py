from cryptography.fernet import Fernet, InvalidToken

from src.application.interfaces.i_machine_key_protector import IMachineKeyProtector
from src.infrastructure.services.security.server_secret import vault_wrapping_key


class ServerKeyProtector(IMachineKeyProtector):
    """The data can be read back by whoever holds the server's secret (UPTIME_SECRET_KEY or data/server.secret)."""

    def protect(self, data: bytes) -> str:
        return Fernet(vault_wrapping_key()).encrypt(data).decode()

    def unprotect(self, protected: str) -> bytes | None:
        try:
            return Fernet(vault_wrapping_key()).decrypt(protected.encode())
        except InvalidToken:
            return None
