from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException

from src.api.dependencies import (
    get_data_summary_query,
    get_export_data_query,
    get_import_data_command,
    get_inspect_import_query,
)
from src.application.dto.data_transfer.requests import ExportDataRequest, ImportDataRequest, InspectImportRequest
from src.application.commands.data_transfer import ImportDataCommand, ImportDataCommandHandler
from src.application.common.failure import Failure
from src.application.dto.data_transfer import (
    DataSummaryDTO,
    ExportFileDTO,
    ImportPreviewDTO,
    ImportResultDTO,
)
from src.application.queries.data_transfer import (
    ExportDataQuery,
    ExportDataQueryHandler,
    GetDataSummaryQuery,
    GetDataSummaryQueryHandler,
    InspectImportQuery,
    InspectImportQueryHandler,
)

router = APIRouter(prefix="/data-transfer", tags=["data-transfer"])


@router.get("/summary", response_model=DataSummaryDTO)
async def get_summary(
    handler: Annotated[GetDataSummaryQueryHandler, Depends(get_data_summary_query)],
) -> DataSummaryDTO:
    return await handler.handle(GetDataSummaryQuery())


@router.post("/export", response_model=ExportFileDTO)
async def export_data(
    body: ExportDataRequest,
    handler: Annotated[ExportDataQueryHandler, Depends(get_export_data_query)],
) -> ExportFileDTO:
    result = await handler.handle(
        ExportDataQuery(categories=frozenset(body.categories), password=body.password)
    )
    if isinstance(result, Failure):
        raise HTTPException(status_code=result.http_status, detail=result.code)
    return result


@router.post("/import/inspect", response_model=ImportPreviewDTO)
async def inspect_import(
    body: InspectImportRequest,
    handler: Annotated[InspectImportQueryHandler, Depends(get_inspect_import_query)],
) -> ImportPreviewDTO:
    result = await handler.handle(InspectImportQuery(content=body.content, password=body.password))
    if isinstance(result, Failure):
        raise HTTPException(status_code=result.http_status, detail=result.code)
    return result


@router.post("/import", response_model=ImportResultDTO)
async def import_data(
    body: ImportDataRequest,
    handler: Annotated[ImportDataCommandHandler, Depends(get_import_data_command)],
) -> ImportResultDTO:
    result = await handler.handle(
        ImportDataCommand(
            content=body.content,
            password=body.password,
            categories=frozenset(body.categories),
            conflict_strategy=body.conflict_strategy,
        )
    )
    if isinstance(result, Failure):
        raise HTTPException(status_code=result.http_status, detail=result.code)
    return result
