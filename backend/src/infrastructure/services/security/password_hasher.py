from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

from src.application.interfaces.i_password_hasher import IPasswordHasher

_hasher = PasswordHasher()
_DUMMY_HASH = _hasher.hash("not-a-real-password")


class Argon2PasswordHasher(IPasswordHasher):
    def hash(self, password: str) -> str:
        return _hasher.hash(password)

    def verify(self, password_hash: str | None, password: str) -> bool:
        try:
            return _hasher.verify(password_hash or _DUMMY_HASH, password) and password_hash is not None
        except (VerificationError, InvalidHashError):
            return False
