import asyncio
import contextlib
import os
from contextlib import asynccontextmanager

from src.api.routers.routers import register
from src.api.static_files import RevalidatedStaticFiles
from src.shared.app_mode import AppMode, get_app_mode
from src.shared.configuration import get_config
from src.shared.logger import logger, install_intercept_handler
from src.api.middleware.exception_handler import (
    http_exception_handler,
    validation_exception_handler,
    general_exception_handler,
)
from src.api.dependencies import get_scheduler_service
from src.application.commands.app_settings import (
    BootstrapAppSettingsCommand,
    BootstrapAppSettingsCommandHandler,
)
from src.application.commands.vault import BootstrapVaultCommand, BootstrapVaultCommandHandler
from src.infrastructure.database import core as db_core
from src.infrastructure.database.migrations import migrate_database
from src.infrastructure.repositories.app_configuration_repository import SQLAppConfigurationRepository
from src.infrastructure.repositories.app_vault_repository import SQLAppVaultRepository
from src.infrastructure.services.server_setup import server_setup_service
from src.infrastructure.services.security.vault_crypto_service import VaultCryptoService
from src.infrastructure.tasks.retention_prune_executor import prune_expired_check_runs
from src.infrastructure.tasks.schedule_registration import register_schedules
from src.infrastructure.tasks.vault_auto_lock_executor import run_auto_lock_loop

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.trustedhost import TrustedHostMiddleware
from starlette.types import ASGIApp, Receive, Scope, Send
from typing import Any, cast

from src.application.common.constants.path import FRONTEND_DIST_DIR, IS_PACKAGED


async def _activate(app: FastAPI) -> None:
    """Starts everything that needs the database. A server does this after its first-run setup."""
    async with db_core.SessionLocal() as db:
        handler = BootstrapVaultCommandHandler(
            vault_repository=SQLAppVaultRepository(db),
            crypto=VaultCryptoService(),
        )
        await handler.handle(BootstrapVaultCommand())

    async with db_core.SessionLocal() as db:
        settings_handler = BootstrapAppSettingsCommandHandler(
            app_configuration_repository=SQLAppConfigurationRepository(db)
        )
        await settings_handler.handle(BootstrapAppSettingsCommand())

    scheduler = get_scheduler_service()
    scheduler.start()
    await register_schedules(scheduler)

    await _prune_at_startup()
    app.state.auto_lock_task = asyncio.create_task(run_auto_lock_loop(), name="vault-auto-lock")
    app.state.scheduler = scheduler


async def _deactivate(app: FastAPI) -> None:
    task = getattr(app.state, "auto_lock_task", None)
    if task is not None:
        task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await task
    scheduler = getattr(app.state, "scheduler", None)
    if scheduler is not None:
        try:
            scheduler.shutdown()
        except Exception as e:
            logger.warning("Error while shutting down scheduler: {error}", error=e)


@asynccontextmanager
async def lifespan(app: FastAPI):
    install_intercept_handler()

    logger.info("Application startup complete - PID: {cpid}", cpid=os.getpid())

    async def activate() -> None:
        await _activate(app)

    if get_app_mode() is AppMode.SERVER:
        ready = await server_setup_service.prepare(activate)  # otherwise the first-run setup finishes the job
    else:
        try:
            await migrate_database()
        except Exception as e:
            logger.error("Could not bring the database up to date at startup: {error}", error=e)
        ready = True
    if ready:
        await activate()

    yield
    # Shutdown
    logger.info("Application shutdown")
    await _deactivate(app)
    try:
        await db_core.engine.dispose()
        logger.info("Database engine disposed gracefully")
    except Exception as e:
        logger.warning("Error while disposing DB engine: {error}", error=e)


async def _prune_at_startup() -> None:
    try:
        await prune_expired_check_runs()
    except Exception as e:
        logger.warning("Error while pruning old check runs at startup: {error}", error=e)


_SECURITY_HEADERS = {
    b"x-content-type-options": b"nosniff",
    b"x-frame-options": b"DENY",
    b"referrer-policy": b"same-origin",
}


class SecurityHeadersMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self._app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self._app(scope, receive, send)
            return

        async def send_with_headers(message: Any) -> None:
            if message["type"] == "http.response.start":
                headers = [(k, v) for k, v in message["headers"] if k not in _SECURITY_HEADERS]
                message["headers"] = [*headers, *_SECURITY_HEADERS.items()]
            await send(message)

        await self._app(scope, receive, send_with_headers)


def _add_middleware(app: FastAPI, mode: AppMode) -> None:
    config = get_config()
    if mode is AppMode.SERVER:
        # Reachable over the network: refuse any Host we were not told about, and harden the responses.
        app.add_middleware(cast(Any, SecurityHeadersMiddleware))
        app.add_middleware(cast(Any, TrustedHostMiddleware), allowed_hosts=config.network.allowed_hosts)
        return

    app.add_middleware(
        cast(Any, TrustedHostMiddleware),
        allowed_hosts=sorted({config.network.host, "127.0.0.1", "localhost"}),
    )
    if config.network.enable_cors and not IS_PACKAGED:  # only `ng serve` is ever a different origin
        app.add_middleware(
            cast(Any, CORSMiddleware),
            allow_origins=config.network.allowed_origins,
            allow_credentials=config.network.allowed_credentials,
            allow_methods=["*"],
            allow_headers=config.network.allowed_headers,
        )


def create_app() -> FastAPI:
    config = get_config()
    mode = get_app_mode()
    enable_swagger = config.network.enable_swagger and (
        config.general.is_development if mode is AppMode.SERVER else not IS_PACKAGED
    )

    app = FastAPI(
        title=config.general.name,
        version=config.general.version,
        description=config.general.description,
        docs_url="/api/docs" if enable_swagger else None,
        redoc_url="/api/redoc" if enable_swagger else None,
        openapi_url="/api/openapi.json" if enable_swagger else None,
        lifespan=lifespan,
    )

    _add_middleware(app, mode)

    # Register global exception handlers (unified Result responses)
    app.add_exception_handler(HTTPException, http_exception_handler)
    app.add_exception_handler(RequestValidationError, validation_exception_handler)
    app.add_exception_handler(Exception, general_exception_handler)

    # Register routers
    register(app)

    @app.get("/health")
    async def health_check():
        return {
            "status": "healthy",
            "service": config.general.name,
            "version": config.general.version,
        }

    if FRONTEND_DIST_DIR.is_dir():
        app.mount("/", RevalidatedStaticFiles(directory=FRONTEND_DIST_DIR, html=True), name="frontend")

    return app


# Create application instance
app = create_app()
