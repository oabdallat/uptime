import secrets
from typing import Annotated
from urllib.parse import urlparse

from fastapi import Depends, HTTPException, Request, Response, status

from src.i18n.keys import Keys
from src.infrastructure.services.security.credential_access_grants import credential_access_grants
from src.infrastructure.services.security.key_holder import key_holder
from src.infrastructure.services.security.launch_token import get_launch_token
from src.infrastructure.services.security.session_service import SessionService
from src.infrastructure.services.security.vault_activity import vault_activity
from src.shared.app_mode import is_server
from src.shared.configuration import get_config

# region Desktop — the request must come from this app's own window

LAUNCH_TOKEN_HEADER = "X-Launch-Token"


async def require_launch_token(request: Request) -> None:
    token = request.headers.get(LAUNCH_TOKEN_HEADER)
    if not token or not secrets.compare_digest(token, get_launch_token()):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=Keys.vault.invalid_launch_token,
        )


# endregion Desktop

# region Server — the request must carry a signed-in session

SESSION_COOKIE = "uptime_session"
CSRF_HEADER = "X-Requested-With"
CSRF_VALUE = "Uptime"
_SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})


def set_session_cookie(response: Response, token: str) -> None:
    network = get_config().network
    response.set_cookie(
        SESSION_COOKIE,
        token,
        max_age=network.session_hours * 3600,
        httponly=True,
        secure=network.cookie_secure,
        samesite="strict",
        path="/",
    )


def _origin_matches_host(request: Request) -> bool:
    origin = request.headers.get("Origin")
    if origin is None:
        return True
    return urlparse(origin).netloc == request.headers.get("Host", "")


async def require_session(request: Request) -> None:
    if not SessionService().is_valid(request.cookies.get(SESSION_COOKIE)):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=Keys.session.required)
    if request.method not in _SAFE_METHODS:
        sent = request.headers.get(CSRF_HEADER, "")
        if not secrets.compare_digest(sent.encode(), CSRF_VALUE.encode()) or not _origin_matches_host(request):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=Keys.session.bad_origin)


# endregion Server

# region Guards used by the routers


async def require_access(request: Request) -> None:
    """Proves the caller may use the API: the app window on desktop, a signed-in session on a server."""
    if is_server():
        await require_session(request)
    else:
        await require_launch_token(request)


async def require_unlocked(_: Annotated[None, Depends(require_access)]) -> None:
    if not key_holder.is_unlocked():
        raise HTTPException(status_code=status.HTTP_423_LOCKED, detail=Keys.vault.locked)
    vault_activity.touch()


CREDENTIAL_GRANT_HEADER = "X-Credential-Grant"


async def require_credential_access(request: Request) -> None:
    """Step-up check for secret values: the caller must have re-authenticated moments ago.

    A 403, not a 401, so the frontend asks for the password again instead of signing the user out.
    """
    if not credential_access_grants.is_valid(request.headers.get(CREDENTIAL_GRANT_HEADER)):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=Keys.credential.access_required)


# endregion Guards used by the routers
