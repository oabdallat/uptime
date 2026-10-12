from typing import TypeVar

from fastapi import HTTPException

from src.application.common.failure import Failure

_T = TypeVar("_T")


def unwrap_result(result: _T | Failure) -> _T:
    if isinstance(result, Failure):
        raise HTTPException(status_code=result.http_status, detail=result.code)
    return result
