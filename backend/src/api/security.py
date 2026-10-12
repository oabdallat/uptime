import secrets
from typing import Annotated

from fastapi import Depends, HTTPException, Request, status

from src.i18n.keys import Keys
from src.infrastructure.services.security.key_holder import key_holder
from src.infrastructure.services.security.launch_token import get_launch_token
from src.infrastructure.services.security.vault_activity import vault_activity


async def require_launch_token(request: Request) -> None:
    token = request.headers.get("X-Launch-Token")
    if not token or not secrets.compare_digest(token, get_launch_token()):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=Keys.vault.invalid_launch_token,
        )


async def require_unlocked(_: Annotated[None, Depends(require_launch_token)]) -> None:
    if not key_holder.is_unlocked():
        raise HTTPException(status_code=status.HTTP_423_LOCKED, detail=Keys.vault.locked)
    vault_activity.touch()
