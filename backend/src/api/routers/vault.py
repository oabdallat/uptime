from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException

from src.api.dependencies import (
    get_change_vault_password_command,
    get_disable_windows_lock_command,
    get_enable_windows_lock_command,
    get_lock_vault_command,
    get_remove_vault_password_command,
    get_set_vault_auto_lock_command,
    get_set_vault_password_command,
    get_unlock_vault_command,
    get_unlock_vault_with_windows_command,
    get_vault_auto_lock_query,
    get_vault_status_query,
    get_windows_lock_query,
)
from src.application.dto.vault.requests import (
    ChangeVaultPasswordRequest,
    RemoveVaultPasswordRequest,
    SetVaultAutoLockRequest,
    SetVaultPasswordRequest,
    UnlockVaultRequest,
)
from src.application.commands.vault import (
    ChangeVaultPasswordCommand,
    ChangeVaultPasswordCommandHandler,
    DisableWindowsLockCommand,
    DisableWindowsLockCommandHandler,
    EnableWindowsLockCommand,
    EnableWindowsLockCommandHandler,
    LockVaultCommand,
    LockVaultCommandHandler,
    RemoveVaultPasswordCommand,
    RemoveVaultPasswordCommandHandler,
    SetVaultAutoLockCommand,
    SetVaultAutoLockCommandHandler,
    SetVaultPasswordCommand,
    SetVaultPasswordCommandHandler,
    UnlockVaultCommand,
    UnlockVaultCommandHandler,
    UnlockVaultWithWindowsCommand,
    UnlockVaultWithWindowsCommandHandler,
)
from src.application.common.failure import Failure
from src.application.dto.vault.responses import VaultAutoLockDTO, VaultStatusDTO, WindowsLockDTO
from src.application.queries.vault import (
    GetVaultAutoLockQuery,
    GetVaultAutoLockQueryHandler,
    GetVaultStatusQuery,
    GetVaultStatusQueryHandler,
    GetWindowsLockQuery,
    GetWindowsLockQueryHandler,
)

router = APIRouter(prefix="/vault", tags=["vault"])


@router.get("/status", response_model=VaultStatusDTO)
async def get_status(
    handler: Annotated[GetVaultStatusQueryHandler, Depends(get_vault_status_query)],
) -> VaultStatusDTO:
    return await handler.handle(GetVaultStatusQuery())


@router.post("/password", response_model=VaultStatusDTO, status_code=201)
async def set_password(
    body: SetVaultPasswordRequest,
    handler: Annotated[SetVaultPasswordCommandHandler, Depends(get_set_vault_password_command)],
) -> VaultStatusDTO:
    result = await handler.handle(SetVaultPasswordCommand(new_password=body.new_password))
    if isinstance(result, Failure):
        raise HTTPException(status_code=result.http_status, detail=result.code)
    return result


@router.put("/password", response_model=VaultStatusDTO)
async def change_password(
    body: ChangeVaultPasswordRequest,
    handler: Annotated[
        ChangeVaultPasswordCommandHandler, Depends(get_change_vault_password_command)
    ],
) -> VaultStatusDTO:
    result = await handler.handle(
        ChangeVaultPasswordCommand(
            current_password=body.current_password,
            new_password=body.new_password,
        )
    )
    if isinstance(result, Failure):
        raise HTTPException(status_code=result.http_status, detail=result.code)
    return result


@router.delete("/password", response_model=VaultStatusDTO)
async def remove_password(
    body: RemoveVaultPasswordRequest,
    handler: Annotated[
        RemoveVaultPasswordCommandHandler, Depends(get_remove_vault_password_command)
    ],
) -> VaultStatusDTO:
    result = await handler.handle(
        RemoveVaultPasswordCommand(current_password=body.current_password)
    )
    if isinstance(result, Failure):
        raise HTTPException(status_code=result.http_status, detail=result.code)
    return result


@router.post("/unlock", response_model=VaultStatusDTO)
async def unlock(
    body: UnlockVaultRequest,
    handler: Annotated[UnlockVaultCommandHandler, Depends(get_unlock_vault_command)],
) -> VaultStatusDTO:
    result = await handler.handle(UnlockVaultCommand(password=body.password))
    if isinstance(result, Failure):
        raise HTTPException(status_code=result.http_status, detail=result.code)
    return result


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


@router.post("/lock", response_model=VaultStatusDTO)
async def lock(
    handler: Annotated[LockVaultCommandHandler, Depends(get_lock_vault_command)],
) -> VaultStatusDTO:
    result = await handler.handle(LockVaultCommand())
    if isinstance(result, Failure):
        raise HTTPException(status_code=result.http_status, detail=result.code)
    return result


@router.get("/auto-lock", response_model=VaultAutoLockDTO)
async def get_auto_lock(
    handler: Annotated[GetVaultAutoLockQueryHandler, Depends(get_vault_auto_lock_query)],
) -> VaultAutoLockDTO:
    return await handler.handle(GetVaultAutoLockQuery())


@router.put("/auto-lock", response_model=VaultAutoLockDTO)
async def set_auto_lock(
    body: SetVaultAutoLockRequest,
    handler: Annotated[SetVaultAutoLockCommandHandler, Depends(get_set_vault_auto_lock_command)],
) -> VaultAutoLockDTO:
    result = await handler.handle(SetVaultAutoLockCommand(mode=body.mode, minutes=body.minutes))
    if isinstance(result, Failure):
        raise HTTPException(status_code=result.http_status, detail=result.code)
    return result
