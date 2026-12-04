import logging
import time
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.api.v1.router import api_v1_router
from app.api.v1.shared.health import health_router
from app.core.audit import InMemoryAuditLog
from app.core.config import Settings, get_settings
from app.core.config_loader import load_and_validate_frozen_configs
from app.core.database import create_database_manager
from app.core.errors import (
    ApiProblemResponse,
    AppError,
    app_error_handler,
    http_exception_handler,
    unhandled_exception_handler,
    validation_exception_handler,
)
from app.core.logging import configure_logging, request_id_ctx
from app.services.auth import create_auth_service
from app.services.grievance_repo import InMemoryMockGrievanceRepository
from app.services.grievance_service import GrievanceService

logger = logging.getLogger("cipher.http")


def create_app(settings: Settings | None = None) -> FastAPI:
    """Application factory creating a configured CIPHER FastAPI instance."""
    resolved_settings = settings or get_settings()
    configure_logging(resolved_settings.log_level)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        app.state.settings = resolved_settings
        app.state.db_manager = create_database_manager(resolved_settings)
        app.state.config_summary = load_and_validate_frozen_configs(
            resolved_settings.shared_configs_dir
        )
        app.state.audit_log = InMemoryAuditLog()
        app.state.auth_service = create_auth_service(resolved_settings)
        app.state.grievance_repo = InMemoryMockGrievanceRepository()
        app.state.grievance_service = GrievanceService(
            repo=app.state.grievance_repo,
            audit_log=app.state.audit_log,
        )
        logger.info(
            "CIPHER backend foundation initialized (env=%s, auth_mode=%s)",
            resolved_settings.env,
            resolved_settings.auth_mode,
        )
        try:
            yield
        finally:
            app.state.db_manager.dispose()
            logger.info("CIPHER backend foundation disposed")

    app = FastAPI(
        title=resolved_settings.app_name,
        version=resolved_settings.app_version,
        lifespan=lifespan,
        responses={
            422: {"model": ApiProblemResponse, "description": "Validation Error"},
            500: {"model": ApiProblemResponse, "description": "Internal Server Error"},
        },
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=resolved_settings.allowed_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "X-Request-ID", "X-CSRF-Token"],
        expose_headers=["X-Request-ID"],
    )

    @app.middleware("http")
    async def correlation_id_middleware(request: Request, call_next: object) -> Response:
        req_id = request.headers.get("X-Request-ID") or f"req_{uuid.uuid4().hex[:16]}"
        request.state.request_id = req_id
        token = request_id_ctx.set(req_id)
        started = time.perf_counter()
        try:
            response: Response = await call_next(request)  # type: ignore[operator]
        finally:
            duration_ms = round((time.perf_counter() - started) * 1000, 2)
            request_id_ctx.reset(token)
        response.headers["X-Request-ID"] = req_id
        logger.info(
            "HTTP request completed",
            extra={
                "method": request.method,
                "path": request.url.path,
                "status_code": response.status_code,
                "duration_ms": duration_ms,
            },
        )
        return response

    app.add_exception_handler(AppError, app_error_handler)  # type: ignore[arg-type]
    app.add_exception_handler(StarletteHTTPException, http_exception_handler)  # type: ignore[arg-type]
    app.add_exception_handler(
        RequestValidationError,
        validation_exception_handler,  # type: ignore[arg-type]
    )
    app.add_exception_handler(Exception, unhandled_exception_handler)

    app.include_router(health_router)
    app.include_router(api_v1_router)
    return app


app = create_app()
