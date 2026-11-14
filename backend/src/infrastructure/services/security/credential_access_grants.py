import hashlib
import secrets
import threading
from datetime import datetime, timedelta, timezone

from src.application.interfaces.i_credential_access_grants import (
    CredentialAccessGrant,
    ICredentialAccessGrants,
)
from src.infrastructure.services.security.key_holder import key_holder

GRANT_TTL = timedelta(minutes=5)
MAX_LIVE_GRANTS = 16


class InMemoryCredentialAccessGrants(ICredentialAccessGrants):
    """Grants live in memory only and die with the process, the TTL, or a vault lock.

    Only a digest of each token is kept.
    """

    def __init__(self, ttl: timedelta = GRANT_TTL) -> None:
        self._ttl = ttl
        self._lock = threading.Lock()
        self._expiry_by_digest: dict[str, datetime] = {}

    def issue(self) -> CredentialAccessGrant:
        token = secrets.token_urlsafe(32)
        expires_at = datetime.now(timezone.utc) + self._ttl
        with self._lock:
            self._drop_expired()
            while len(self._expiry_by_digest) >= MAX_LIVE_GRANTS:  # oldest first
                del self._expiry_by_digest[next(iter(self._expiry_by_digest))]
            self._expiry_by_digest[_digest(token)] = expires_at
        return CredentialAccessGrant(token=token, expires_at=expires_at)

    def is_valid(self, token: str | None) -> bool:
        return self.expires_at(token) is not None

    def expires_at(self, token: str | None) -> datetime | None:
        if not token:
            return None
        with self._lock:
            self._drop_expired()
            return self._expiry_by_digest.get(_digest(token))

    def revoke(self, token: str | None) -> None:
        if token:
            with self._lock:
                self._expiry_by_digest.pop(_digest(token), None)

    def revoke_all(self) -> None:
        with self._lock:
            self._expiry_by_digest.clear()

    def _drop_expired(self) -> None:
        now = datetime.now(timezone.utc)
        for digest in [d for d, expiry in self._expiry_by_digest.items() if expiry <= now]:
            del self._expiry_by_digest[digest]


def _digest(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


credential_access_grants = InMemoryCredentialAccessGrants()

# Locking the vault ends every grant, so a locked app never keeps a "recently verified" state.
key_holder.add_listener(
    lambda is_unlocked: None if is_unlocked else credential_access_grants.revoke_all()
)
