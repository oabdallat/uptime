import base64
import hashlib
import hmac
import secrets
import time

from src.application.interfaces.i_session_service import ISessionService
from src.infrastructure.services.security.server_secret import session_signing_key
from src.shared.configuration import get_config

class SessionService(ISessionService):
    """Stateless signed tokens. The epoch is random per process, so a restart or a logout
    invalidates every token issued before it."""

    _epoch: str = secrets.token_hex(8)

    def issue_token(self) -> str:
        expires_at = int(time.time()) + get_config().network.session_hours * 3600
        payload = f"{expires_at}.{self._epoch}"
        return f"{payload}.{self._sign(payload)}"

    def is_valid(self, token: str | None) -> bool:
        if not token:
            return False
        payload, _, signature = token.rpartition(".")
        if not hmac.compare_digest(signature.encode(), self._sign(payload).encode()):
            return False
        expires_at, _, epoch = payload.partition(".")
        return epoch == self._epoch and expires_at.isdigit() and int(expires_at) > time.time()

    def revoke_all(self) -> None:
        SessionService._epoch = secrets.token_hex(8)

    @staticmethod
    def _sign(payload: str) -> str:
        digest = hmac.new(session_signing_key(), payload.encode("ascii", "replace"), hashlib.sha256).digest()
        return base64.urlsafe_b64encode(digest).decode("ascii").rstrip("=")
