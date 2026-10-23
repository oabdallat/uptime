from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException

from src.api.dependencies import (
    get_app_settings_query,
    get_send_test_channel_command,
    get_send_test_email_command,
    get_set_channel_settings_command,
    get_set_email_settings_command,
    get_update_monitoring_settings_command,
    get_update_notification_settings_command,
)
from src.application.commands.app_settings import (
    SendTestChannelCommand,
    SendTestChannelCommandHandler,
    SendTestEmailCommand,
    SendTestEmailCommandHandler,
    SetChannelSettingsCommand,
    SetChannelSettingsCommandHandler,
    SetEmailSettingsCommand,
    SetEmailSettingsCommandHandler,
    UpdateMonitoringSettingsCommand,
    UpdateMonitoringSettingsCommandHandler,
    UpdateNotificationSettingsCommand,
    UpdateNotificationSettingsCommandHandler,
)
from src.application.dto.app_settings.requests import (
    SendTestChannelRequest,
    SendTestEmailRequest,
    SetChannelRequest,
    SetEmailSettingsRequest,
    UpdateMonitoringSettingsRequest,
    UpdateNotificationSettingsRequest,
)
from src.application.dto.app_settings.responses import (
    AppSettingsDTO,
    ChannelTestResultDTO,
    EmailTestResultDTO,
)
from src.application.common.failure import Failure
from src.application.queries.app_settings import GetAppSettingsQuery, GetAppSettingsQueryHandler

router = APIRouter(prefix="/settings", tags=["settings"])


@router.get("", response_model=AppSettingsDTO)
async def get_settings(
    handler: Annotated[GetAppSettingsQueryHandler, Depends(get_app_settings_query)],
) -> AppSettingsDTO:
    return await handler.handle(GetAppSettingsQuery())


@router.put("/monitoring", response_model=AppSettingsDTO)
async def update_monitoring_settings(
    body: UpdateMonitoringSettingsRequest,
    handler: Annotated[
        UpdateMonitoringSettingsCommandHandler, Depends(get_update_monitoring_settings_command)
    ],
) -> AppSettingsDTO:
    return await handler.handle(
        UpdateMonitoringSettingsCommand(
            check_run_retention_days=body.check_run_retention_days,
            default_endpoint_timeout_seconds=body.default_endpoint_timeout_seconds,
        )
    )


@router.put("/notifications", response_model=AppSettingsDTO)
async def update_notification_settings(
    body: UpdateNotificationSettingsRequest,
    handler: Annotated[
        UpdateNotificationSettingsCommandHandler, Depends(get_update_notification_settings_command)
    ],
) -> AppSettingsDTO:
    return await handler.handle(
        UpdateNotificationSettingsCommand(
            os_enabled=body.os_enabled,
            email_enabled=body.email_enabled,
            email_recipients=body.email_recipients,
            renotify_after_hours=body.renotify_after_hours,
        )
    )


@router.put("/email", response_model=AppSettingsDTO)
async def set_email_settings(
    body: SetEmailSettingsRequest,
    handler: Annotated[SetEmailSettingsCommandHandler, Depends(get_set_email_settings_command)],
) -> AppSettingsDTO:
    return await handler.handle(
        SetEmailSettingsCommand(
            smtp_host=body.smtp_host,
            smtp_port=body.smtp_port,
            smtp_security=body.smtp_security,
            smtp_username=body.smtp_username,
            smtp_password=body.smtp_password,
            sender_email=body.sender_email,
        )
    )


@router.post("/email/test", response_model=EmailTestResultDTO)
async def send_test_email(
    body: SendTestEmailRequest,
    handler: Annotated[SendTestEmailCommandHandler, Depends(get_send_test_email_command)],
) -> EmailTestResultDTO:
    return await handler.handle(
        SendTestEmailCommand(
            smtp_host=body.smtp_host,
            smtp_port=body.smtp_port,
            smtp_security=body.smtp_security,
            smtp_username=body.smtp_username,
            smtp_password=body.smtp_password,
            sender_email=body.sender_email,
            recipient=body.recipient,
        )
    )


@router.put("/channels", response_model=AppSettingsDTO)
async def set_channel_settings(
    body: SetChannelRequest,
    handler: Annotated[SetChannelSettingsCommandHandler, Depends(get_set_channel_settings_command)],
) -> AppSettingsDTO:
    result = await handler.handle(
        SetChannelSettingsCommand(kind=body.kind, enabled=body.enabled, fields=body.fields)
    )
    if isinstance(result, Failure):
        raise HTTPException(status_code=result.http_status, detail=result.code)
    return result


@router.post("/channels/test", response_model=ChannelTestResultDTO)
async def send_test_channel(
    body: SendTestChannelRequest,
    handler: Annotated[SendTestChannelCommandHandler, Depends(get_send_test_channel_command)],
) -> ChannelTestResultDTO:
    return await handler.handle(SendTestChannelCommand(kind=body.kind, fields=body.fields))
