"""Backups over the browser: the file is downloaded and uploaded. Server only; the desktop app reads and writes paths."""

import shutil
import tempfile
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse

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
from src.application.common.backup.backup_codec import FILE_EXTENSION, MAX_BACKUP_FILE_BYTES
from src.application.common.constants.path import DATA_DIR
from src.application.common.failure import Failure
from src.application.dto.backup.requests import DownloadBackupRequest
from src.application.dto.backup.responses import BackupPreviewDTO, RestoreResultDTO
from src.application.queries.backup import InspectBackupQuery, InspectBackupQueryHandler
from src.i18n.keys import Keys
from src.infrastructure.database import core as db_core

def _sqlite_only() -> None:
    if not db_core.settings.is_sqlite:
        raise HTTPException(status_code=409, detail=Keys.backup.unsupported_database)


router = APIRouter(prefix="/backups", tags=["backups"], dependencies=[Depends(_sqlite_only)])

_STAGING_DIR = DATA_DIR / "backups" / "staging"
_UPLOAD_CHUNK_BYTES = 1024 * 1024


async def _stage_upload(file: UploadFile) -> Path:
    """Streams the upload to a private temp directory; the caller removes the directory."""
    if not (file.filename or "").lower().endswith(FILE_EXTENSION):
        raise HTTPException(status_code=400, detail=Keys.backup.invalid_path)
    _STAGING_DIR.mkdir(parents=True, exist_ok=True)
    staged = Path(tempfile.mkdtemp(dir=_STAGING_DIR)) / f"upload{FILE_EXTENSION}"
    written = 0
    try:
        with staged.open("wb") as out:
            while chunk := await file.read(_UPLOAD_CHUNK_BYTES):
                written += len(chunk)
                if written > MAX_BACKUP_FILE_BYTES:
                    raise HTTPException(status_code=413, detail=Keys.backup.file_too_large)
                out.write(chunk)
    except BaseException:
        shutil.rmtree(staged.parent, ignore_errors=True)
        raise
    return staged


async def _staged_upload(file: Annotated[UploadFile, File()]) -> AsyncIterator[Path]:
    staged = await _stage_upload(file)
    try:
        yield staged
    finally:
        shutil.rmtree(staged.parent, ignore_errors=True)


StagedBackup = Annotated[Path, Depends(_staged_upload)]
BackupPassword = Annotated[str | None, Form(min_length=1, max_length=256)]


@router.post("", response_class=FileResponse)
async def create_backup(
    body: DownloadBackupRequest,
    background: BackgroundTasks,
    handler: Annotated[CreateBackupCommandHandler, Depends(get_create_backup_command)],
) -> FileResponse:
    _STAGING_DIR.mkdir(parents=True, exist_ok=True)
    out_dir = Path(tempfile.mkdtemp(dir=_STAGING_DIR))
    background.add_task(shutil.rmtree, out_dir, True)
    result = await handler.handle(CreateBackupCommand(directory=str(out_dir), password=body.password))
    if isinstance(result, Failure):
        shutil.rmtree(out_dir, ignore_errors=True)
        raise HTTPException(status_code=result.http_status, detail=result.code)
    return FileResponse(
        result.path,
        filename=result.filename,
        media_type="application/octet-stream",
    )


@router.post("/inspect", response_model=BackupPreviewDTO)
async def inspect_backup(
    staged: StagedBackup,
    handler: Annotated[InspectBackupQueryHandler, Depends(get_inspect_backup_query)],
    password: BackupPassword = None,
) -> BackupPreviewDTO:
    result = await handler.handle(InspectBackupQuery(path=str(staged), password=password))
    if isinstance(result, Failure):
        raise HTTPException(status_code=result.http_status, detail=result.code)
    return result


@router.post("/restore", response_model=RestoreResultDTO)
async def restore_backup(
    staged: StagedBackup,
    handler: Annotated[RestoreBackupCommandHandler, Depends(get_restore_backup_command)],
    password: BackupPassword = None,
) -> RestoreResultDTO:
    result = await handler.handle(RestoreBackupCommand(path=str(staged), password=password))
    if isinstance(result, Failure):
        raise HTTPException(status_code=result.http_status, detail=result.code)
    return result
