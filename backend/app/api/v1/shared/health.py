from datetime import UTC, datetime

from fastapi import APIRouter, Request, status
from fastapi.responses import JSONResponse

from app.core.config_loader import FrozenConfigSummary
from app.core.database import DatabaseManager
from app.schemas.system import (
    DependencyHealth,
    LivenessResponse,
    ReadinessResponse,
    SystemInfoResponse,
)

health_router = APIRouter(tags=["Health"])
system_router = APIRouter(prefix="/system", tags=["System"])


@health_router.get(
    "/health/live",
    response_model=LivenessResponse,
    summary="Process liveness probe",
)
def get_liveness(request: Request) -> LivenessResponse:
    settings = request.app.state.settings
    return LivenessResponse(
        status="ok",
        service=settings.app_name,
        timestamp=datetime.now(UTC),
    )


@health_router.get(
    "/health/ready",
    response_model=ReadinessResponse,
    responses={
        status.HTTP_503_SERVICE_UNAVAILABLE: {
            "model": ReadinessResponse,
            "description": "Required dependency is unavailable",
        }
    },
    summary="Dependency readiness probe",
)
def get_readiness(request: Request) -> JSONResponse:
    db_manager: DatabaseManager = request.app.state.db_manager
    config_summary: FrozenConfigSummary | None = getattr(
        request.app.state, "config_summary", None
    )

    db_ok, db_detail = db_manager.check_connectivity()
    cfg_ok = config_summary is not None

    pred_service = getattr(request.app.state, "resolution_prediction_service", None)
    pred_health = (
        pred_service.get_readiness_dependency()
        if pred_service is not None
        else DependencyHealth(
            status="unavailable",
            detail="Resolution prediction service is not initialized.",
        )
    )

    dependencies = {
        "database": DependencyHealth(
            status="ok" if db_ok else "unavailable",
            detail=db_detail,
        ),
        "frozen_configs": DependencyHealth(
            status="ok" if cfg_ok else "unavailable",
            detail=(
                f"Taxonomy {config_summary.taxonomy_version} loaded."
                if config_summary is not None
                else "Frozen configurations failed to load."
            ),
        ),
        "resolution_prediction": pred_health,
    }

    overall_ready = db_ok and cfg_ok
    payload = ReadinessResponse(
        status="ready" if overall_ready else "not_ready",
        dependencies=dependencies,
        timestamp=datetime.now(UTC),
    )
    return JSONResponse(
        status_code=(
            status.HTTP_200_OK if overall_ready else status.HTTP_503_SERVICE_UNAVAILABLE
        ),
        content=payload.model_dump(mode="json"),
    )


@system_router.get(
    "/info",
    response_model=SystemInfoResponse,
    summary="Public-safe foundation system metadata",
)
def get_system_info(request: Request) -> SystemInfoResponse:
    settings = request.app.state.settings
    summary: FrozenConfigSummary = request.app.state.config_summary
    return SystemInfoResponse(
        service=settings.app_name,
        version=settings.app_version,
        environment=settings.env,
        api_prefix="/api/v1",
        taxonomy_version=summary.taxonomy_version,
        domain_count=summary.domain_count,
        workspace_config_count=summary.workspace_config_count,
        widget_count=summary.widget_count,
        implemented_endpoints=[
            "GET /health/live",
            "GET /health/ready",
            "GET /api/v1/system/info",
        ],
        compatibility_notes=summary.compatibility_notes,
        timestamp=datetime.now(UTC),
    )
