import asyncio
import contextlib
import os
from contextlib import asynccontextmanager

from src.api.routers.routers import register
from src.api.static_files import RevalidatedStaticFiles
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
from src.infrastructure.database.core import engine as db_engine
from src.infrastructure.database.migrations import migrate_database
from src.infrastructure.repositories.app_configuration_repository import SQLAppConfigurationRepository
from src.infrastructure.repositories.app_vault_repository import SQLAppVaultRepository
from src.infrastructure.services.security.vault_crypto_service import VaultCryptoService
from src.infrastructure.tasks.retention_prune_executor import prune_expired_check_runs
from src.infrastructure.tasks.schedule_registration import register_schedules
from src.infrastructure.tasks.vault_auto_lock_executor import run_auto_lock_loop

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.trustedhost import TrustedHostMiddleware
from typing import Any, cast

from src.application.common.constants.path import FRONTEND_DIST_DIR, IS_PACKAGED


@asynccontextmanager
async def lifespan(app: FastAPI):
    install_intercept_handler()

    logger.info("Application startup complete - PID: {cpid}", cpid=os.getpid())

    try:
        await migrate_database()
    except Exception as e:
        logger.error("Could not bring the database up to date at startup: {error}", error=e)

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

    auto_lock_task = asyncio.create_task(run_auto_lock_loop(), name="vault-auto-lock")

    yield
    # Shutdown
    logger.info("Application shutdown")
    auto_lock_task.cancel()
    with contextlib.suppress(asyncio.CancelledError):
        await auto_lock_task
    try:
        scheduler.shutdown()
    except Exception as e:
        logger.warning("Error while shutting down scheduler: {error}", error=e)
    try:
        await db_engine.dispose()
        logger.info("Database engine disposed gracefully")
    except Exception as e:
        logger.warning("Error while disposing DB engine: {error}", error=e)


async def _prune_at_startup() -> None:
    try:
        await prune_expired_check_runs()
    except Exception as e:
        logger.warning("Error while pruning old check runs at startup: {error}", error=e)


def create_app() -> FastAPI:
    config = get_config()
    enable_swagger = config.network.enable_swagger and not IS_PACKAGED
    enable_cors = config.network.enable_cors and not IS_PACKAGED

    app = FastAPI(
        title=config.general.name,
        version=config.general.version,
        description=config.general.description,
        docs_url="/api/docs" if enable_swagger else None,
        redoc_url="/api/redoc" if enable_swagger else None,
        openapi_url="/api/openapi.json" if enable_swagger else None,
        lifespan=lifespan,
    )

    app.add_middleware(
        cast(Any, TrustedHostMiddleware),
        allowed_hosts=sorted({config.network.host, "127.0.0.1", "localhost"}),
    )

    if enable_cors:
        app.add_middleware(
            cast(Any, CORSMiddleware),
            allow_origins=config.network.allowed_origins,
            allow_credentials=config.network.allowed_credentials,
            allow_methods=["*"],
            allow_headers=config.network.allowed_headers,
        )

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
