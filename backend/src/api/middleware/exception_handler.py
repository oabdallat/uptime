from fastapi import Request, status
from fastapi.exceptions import HTTPException, RequestValidationError
from fastapi.responses import JSONResponse

from src.api.utils.result import ErrorResponse, ValidationErrorResponse, INTERNAL_ERROR_RESPONSE
from src.i18n import get_translator
from src.shared.logger import logger


async def http_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, HTTPException)

    t = get_translator(request)

    logger.warning(
        "HTTP {status_code}: {detail} - Path: {path}",
        status_code=exc.status_code,
        detail=exc.detail,
        path=request.url.path,
    )

    return JSONResponse(
        status_code=exc.status_code,
        content=ErrorResponse(
            message=t(exc.detail),
            message_code=exc.detail,
        ).model_dump(),
    )


async def validation_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, RequestValidationError)

    validations: dict[str, str] = {}
    for error in exc.errors():
        field = ".".join(str(x) for x in error["loc"][1:])
        validations[field] = error["msg"]

    logger.warning(
        "Validation error - Path: {path} - Fields: {fields}",
        path=request.url.path,
        fields=list(validations.keys()),
    )

    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        content=ValidationErrorResponse(validations=validations).model_dump(),
    )


async def general_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    logger.exception(
        "Unhandled exception - Path: {path} - Error: {error}",
        path=request.url.path,
        error=str(exc),
    )

    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content=INTERNAL_ERROR_RESPONSE,
    )
