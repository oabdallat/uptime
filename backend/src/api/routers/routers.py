import sys

from fastapi import APIRouter, Depends, FastAPI

from src.api.routers import (
    autostart,
    backup,
    backup_upload,
    capabilities,
    check_run,
    credential_access,
    cron_job,
    dashboard,
    data_transfer,
    endpoint,
    http_test,
    project,
    project_credentials,
    project_monitoring,
    server_setup,
    session,
    settings,
    setup,
    vault,
    windows_lock,
)
from src.api.security import require_access, require_unlocked
from src.shared.app_mode import AppMode, get_app_mode

_access_required = [Depends(require_access)]
_unlocked_required = [Depends(require_unlocked)]


def build_api_router(mode: AppMode) -> APIRouter:
    api_router = APIRouter(prefix="/api/v1")

    # Open to anyone: the frontend asks it what this deployment is before it can sign in or unlock.
    api_router.include_router(capabilities.router)

    api_router.include_router(vault.router, dependencies=_access_required)
    api_router.include_router(setup.router, dependencies=_access_required)
    api_router.include_router(project.router, dependencies=_unlocked_required)
    api_router.include_router(project_monitoring.router, dependencies=_unlocked_required)
    api_router.include_router(project_credentials.router, dependencies=_unlocked_required)
    api_router.include_router(credential_access.router, dependencies=_unlocked_required)
    api_router.include_router(endpoint.router, dependencies=_unlocked_required)
    api_router.include_router(cron_job.router, dependencies=_unlocked_required)
    api_router.include_router(check_run.router, dependencies=_unlocked_required)
    api_router.include_router(settings.router, dependencies=_unlocked_required)
    api_router.include_router(dashboard.router, dependencies=_unlocked_required)
    api_router.include_router(http_test.router, dependencies=_unlocked_required)
    api_router.include_router(data_transfer.router, dependencies=_unlocked_required)

    if mode is AppMode.SERVER:
        api_router.include_router(server_setup.router)  # first-run setup, before anyone can sign in
        api_router.include_router(session.router)  # signs in, so it cannot require a session itself
        api_router.include_router(backup_upload.router, dependencies=_unlocked_required)
    else:
        api_router.include_router(backup.router, dependencies=_unlocked_required)
        api_router.include_router(autostart.router, dependencies=_unlocked_required)
        if sys.platform == "win32":
            api_router.include_router(windows_lock.router, dependencies=_access_required)

    return api_router


def register(app: FastAPI) -> None:
    app.include_router(build_api_router(get_app_mode()))
