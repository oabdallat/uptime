from fastapi import APIRouter, Depends, FastAPI

from src.api.routers import (
    autostart,
    backup,
    check_run,
    cron_job,
    dashboard,
    data_transfer,
    endpoint,
    http_test,
    project,
    project_monitoring,
    settings,
    setup,
    vault,
)
from src.api.security import require_launch_token, require_unlocked

# create main API router
api_router = APIRouter(prefix="/api/v1")

_launch_token_required = [Depends(require_launch_token)]
_unlocked_required = [Depends(require_unlocked)]

api_router.include_router(vault.router, dependencies=_launch_token_required)
api_router.include_router(setup.router, dependencies=_launch_token_required)
api_router.include_router(project.router, dependencies=_unlocked_required)
api_router.include_router(project_monitoring.router, dependencies=_unlocked_required)
api_router.include_router(endpoint.router, dependencies=_unlocked_required)
api_router.include_router(cron_job.router, dependencies=_unlocked_required)
api_router.include_router(check_run.router, dependencies=_unlocked_required)
api_router.include_router(settings.router, dependencies=_unlocked_required)
api_router.include_router(dashboard.router, dependencies=_unlocked_required)
api_router.include_router(http_test.router, dependencies=_unlocked_required)
api_router.include_router(data_transfer.router, dependencies=_unlocked_required)
api_router.include_router(backup.router, dependencies=_unlocked_required)
api_router.include_router(autostart.router, dependencies=_unlocked_required)


def register(app: FastAPI) -> None:
    app.include_router(api_router)
