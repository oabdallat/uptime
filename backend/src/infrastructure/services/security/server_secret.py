import base64
import hashlib
import hmac
import os
import secrets
from functools import lru_cache

from src.application.common.constants.path import DATA_DIR

SECRET_ENV = "UPTIME_SECRET_KEY"
_SECRET_FILE = DATA_DIR / "server.secret"
_MIN_ENV_SECRET_CHARS = 32


def _hkdf_sha256(secret: bytes, purpose: bytes) -> bytes:
    prk = hmac.new(b"uptime-server-secret", secret, hashlib.sha256).digest()
    return hmac.new(prk, purpose + b"\x01", hashlib.sha256).digest()


@lru_cache(maxsize=1)
def _load_secret() -> bytes:
    from_env = os.getenv(SECRET_ENV)
    if from_env:
        if len(from_env) < _MIN_ENV_SECRET_CHARS:
            raise RuntimeError(f"{SECRET_ENV} must be at least {_MIN_ENV_SECRET_CHARS} characters")
        return from_env.encode("utf-8")
    if _SECRET_FILE.exists():
        return _SECRET_FILE.read_bytes()
    generated = secrets.token_urlsafe(48).encode("ascii")
    # Created 0600 from the start, so there is no window where another local user can read it.
    fd = os.open(_SECRET_FILE, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as f:
        f.write(generated)
    return generated


def vault_wrapping_key() -> bytes:
    """Fernet key that wraps the vault's data key while no master password is set."""
    return base64.urlsafe_b64encode(_hkdf_sha256(_load_secret(), b"vault-wrap"))


def session_signing_key() -> bytes:
    return _hkdf_sha256(_load_secret(), b"session-sign")


def config_wrapping_key() -> bytes:
    """Fernet key that encrypts the server's bootstrap config (it holds the database password)."""
    return base64.urlsafe_b64encode(_hkdf_sha256(_load_secret(), b"config-wrap"))
