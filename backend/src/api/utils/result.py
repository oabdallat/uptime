from pydantic import BaseModel


class ErrorResponse(BaseModel):
    message: str
    message_code: str


class ValidationErrorResponse(BaseModel):
    validations: dict[str, str]


INTERNAL_ERROR_RESPONSE: dict[str, str] = {
    "message": "An unexpected error occurred. Please try again later.",
    "message_code": "internal_server_error",
}
