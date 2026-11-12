"""Windows Hello unlock. Desktop only: a server has no Windows session to verify, so it never registers this."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException

from src.api.dependencies import (
    get_disable_windows_lock_command,
    get_enable_windows_lock_command,
    get_unlock_vault_with_windows_command,
    get_windows_lock_query,
)
from src.application.commands.vault import (
    DisableWindowsLockCommand,
    DisableWindowsLockCommandHandler,
    EnableWindowsLockCommand,
    EnableWindowsLockCommandHandler,
    UnlockVaultWithWindowsCommand,
    UnlockVaultWithWindowsCommandHandler,
)
from src.application.common.failure import Failure
from src.application.dto.vault.responses import VaultStatusDTO, WindowsLockDTO
from src.application.queries.vault import GetWindowsLockQuery, GetWindowsLockQueryHandler

router = APIRouter(prefix="/vault", tags=["vault"])


@router.post("/unlock/windows", response_model=VaultStatusDTO)
async def unlock_with_windows(
    handler: Annotated[
        UnlockVaultWithWindowsCommandHandler, Depends(get_unlock_vault_with_windows_command)
    ],
) -> VaultStatusDTO:
    result = await handler.handle(UnlockVaultWithWindowsCommand())
    if isinstance(result, Failure):
        raise HTTPException(status_code=result.http_status, detail=result.code)
    return result


@router.get("/windows-lock", response_model=WindowsLockDTO)
async def get_windows_lock(
    handler: Annotated[GetWindowsLockQueryHandler, Depends(get_windows_lock_query)],
) -> WindowsLockDTO:
    return await handler.handle(GetWindowsLockQuery())


@router.post("/windows-lock", response_model=VaultStatusDTO, status_code=201)
async def enable_windows_lock(
    handler: Annotated[EnableWindowsLockCommandHandler, Depends(get_enable_windows_lock_command)],
) -> VaultStatusDTO:
    result = await handler.handle(EnableWindowsLockCommand())
    if isinstance(result, Failure):
        raise HTTPException(status_code=result.http_status, detail=result.code)
    return result


@router.delete("/windows-lock", response_model=VaultStatusDTO)
async def disable_windows_lock(
    handler: Annotated[DisableWindowsLockCommandHandler, Depends(get_disable_windows_lock_command)],
) -> VaultStatusDTO:
    result = await handler.handle(DisableWindowsLockCommand())
    if isinstance(result, Failure):
        raise HTTPException(status_code=result.http_status, detail=result.code)
    return result
