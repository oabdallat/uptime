from datetime import datetime

from pydantic import BaseModel

from src.application.dto.camel_config import CAMEL_CONFIG
from src.application.dto.credential.responses import ExpiringCredentialDTO
from src.domain.enums.endpoint_status_enum import EndpointStatusEnum


class FailedEndpointDTO(BaseModel):
    model_config = CAMEL_CONFIG

    endpoint_name: str
    environment_name: str
    url: str
    status: EndpointStatusEnum
    error: str | None


class ProjectDownDTO(BaseModel):
    model_config = CAMEL_CONFIG

    project_name: str
    detected_at: datetime
    failed_endpoints: list[FailedEndpointDTO]


class CredentialExpiryNotificationDTO(BaseModel):
    model_config = CAMEL_CONFIG

    detected_at: datetime
    credentials: list[ExpiringCredentialDTO]
