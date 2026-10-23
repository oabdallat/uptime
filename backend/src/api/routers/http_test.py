from typing import Annotated

from fastapi import APIRouter, Depends

from src.api.dependencies import get_try_http_request_command
from src.application.dto.http_test.requests import TryHttpRequestRequest
from src.application.commands.http_test import TryHttpRequestCommand, TryHttpRequestCommandHandler
from src.application.dto.http_test.responses import TryHttpRequestResultDTO

router = APIRouter(prefix="/http-test", tags=["http-test"])


@router.post("", response_model=TryHttpRequestResultDTO)
async def try_http_request(
    body: TryHttpRequestRequest,
    handler: Annotated[TryHttpRequestCommandHandler, Depends(get_try_http_request_command)],
) -> TryHttpRequestResultDTO:
    return await handler.handle(
        TryHttpRequestCommand(
            method=body.method,
            url=body.url,
            headers=body.headers,
            query_params=body.query_params,
            body=body.body,
            verify_ssl=body.verify_ssl,
            auth_mode=body.auth_mode,
            auth=body.auth,
            project_id=body.project_id,
            environment_id=body.environment_id,
        )
    )
