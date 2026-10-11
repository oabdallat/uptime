from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException

from src.api.dependencies import (
    get_create_backup_command,
    get_inspect_backup_query,
    get_restore_backup_command,
)
from src.application.commands.backup import (
    CreateBackupCommand,
    CreateBackupCommandHandler,
    RestoreBackupCommand,
    RestoreBackupCommandHandler,
)
from src.application.common.failure import Failure
from src.application.dto.backup.requests import (
    CreateBackupRequest,
    InspectBackupRequest,
    RestoreBackupRequest,
)
from src.application.dto.backup.responses import BackupFileDTO, BackupPreviewDTO, RestoreResultDTO
from src.application.queries.backup import InspectBackupQuery, InspectBackupQueryHandler

router = APIRouter(prefix="/backups", tags=["backups"])


@router.post("", response_model=BackupFileDTO, status_code=201)
async def create_backup(
    body: CreateBackupRequest,
    handler: Annotated[CreateBackupCommandHandler, Depends(get_create_backup_command)],
) -> BackupFileDTO:
    result = await handler.handle(CreateBackupCommand(directory=body.directory, password=body.password))
    if isinstance(result, Failure):
        raise HTTPException(status_code=result.http_status, detail=result.code)
    return result


@router.post("/inspect", response_model=BackupPreviewDTO)
async def inspect_backup(
    body: InspectBackupRequest,
    handler: Annotated[InspectBackupQueryHandler, Depends(get_inspect_backup_query)],
) -> BackupPreviewDTO:
    result = await handler.handle(InspectBackupQuery(path=body.path, password=body.password))
    if isinstance(result, Failure):
        raise HTTPException(status_code=result.http_status, detail=result.code)
    return result


@router.post("/restore", response_model=RestoreResultDTO)
async def restore_backup(
    body: RestoreBackupRequest,
    handler: Annotated[RestoreBackupCommandHandler, Depends(get_restore_backup_command)],
) -> RestoreResultDTO:
    result = await handler.handle(RestoreBackupCommand(path=body.path, password=body.password))
    if isinstance(result, Failure):
        raise HTTPException(status_code=result.http_status, detail=result.code)
    return result
