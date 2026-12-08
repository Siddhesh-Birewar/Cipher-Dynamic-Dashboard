import logging
import time
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import inspect
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.api.v1.router import api_v1_router
from app.api.v1.shared.health import health_router
from app.core.audit import InMemoryAuditLog
from app.core.config import Settings, get_settings
from app.core.config_loader import load_and_validate_frozen_configs
from app.core.config_registry import BackendConfigRegistry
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
from app.db.seed import seed_development_data
from app.services.analytics_service import CaseAnalyticsService
from app.services.auth import create_auth_service
from app.services.case_historical_duplicate_service import (
    CaseHistoricalDuplicateService,
    InMemoryDuplicateRelationshipStore,
)
from app.services.communication_provider import CommunicationProviderRouter
from app.services.communication_service import CommunicationService
from app.services.communication_store import (
    InMemoryCommunicationStore,
    PostgresCommunicationStore,
)
from app.services.communication_templates import CommunicationTemplateEngine
from app.services.evidence_security import resolve_malware_scanner
from app.services.evidence_service import EvidenceService
from app.services.evidence_storage import LocalPrivateEvidenceStorageProvider
from app.services.grievance_repo import InMemoryMockGrievanceRepository
from app.services.grievance_service import GrievanceService
from app.services.historical_case_provider import (
    CompositeHistoricalCaseProvider,
    RepositoryHistoricalCaseProvider,
)
from app.services.location_service import LocationService
from app.services.ocr_provider import resolve_ocr_provider
from app.services.postgres_duplicate_store import PostgresDuplicateRelationshipStore
from app.services.postgres_grievance_repo import PostgresGrievanceRepository
from app.services.report_service import CaseReportService
from app.services.resolution_prediction_service import ResolutionPredictionService
from app.services.sla_policy_engine import SlaPolicyEngine
from app.services.sla_service import SlaMonitoringService
from app.services.sla_store import InMemorySlaStore, PostgresSlaStore
from app.services.workflow_engine import InvestigationWorkflowEngine
from app.services.workflow_service import InvestigationWorkflowService
from app.services.workflow_store import InMemoryWorkflowStore, PostgresWorkflowStore

logger = logging.getLogger("cipher.http")


def create_app(settings: Settings | None = None) -> FastAPI:
    """Application factory creating a configured CIPHER FastAPI instance."""
    resolved_settings = settings or get_settings()
    configure_logging(resolved_settings.log_level)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        app.state.settings = resolved_settings
        db_manager = create_database_manager(resolved_settings)
        app.state.db_manager = db_manager
        app.state.config_summary = load_and_validate_frozen_configs(
            resolved_settings.shared_configs_dir
        )
        registry = BackendConfigRegistry(resolved_settings.shared_configs_dir)
        app.state.config_registry = registry

        use_pg = False
        if resolved_settings.persistence_mode == "postgres":
            use_pg = True
        elif resolved_settings.persistence_mode == "auto":
            ok, _ = db_manager.check_connectivity()
            if ok:
                try:
                    use_pg = inspect(db_manager.engine).has_table("grievances")
                except Exception:
                    use_pg = False

        app.state.audit_log = InMemoryAuditLog(db_manager=db_manager if use_pg else None)
        app.state.auth_service = create_auth_service(resolved_settings)

        if use_pg:
            if resolved_settings.dev_auth_enabled and resolved_settings.seed_demo_on_startup:
                seed_development_data(
                    settings=resolved_settings,
                    db_manager=db_manager,
                    registry=registry,
                )
            app.state.grievance_repo = PostgresGrievanceRepository(db_manager)
        else:
            app.state.grievance_repo = InMemoryMockGrievanceRepository()

        prediction_service = ResolutionPredictionService(resolved_settings)
        prediction_service.initialize()
        app.state.resolution_prediction_service = prediction_service

        app.state.grievance_service = GrievanceService(
            repo=app.state.grievance_repo,
            audit_log=app.state.audit_log,
            registry=registry,
            external_ai_enabled=resolved_settings.external_ai_enabled,
            prediction_service=prediction_service,
        )
        storage_provider = LocalPrivateEvidenceStorageProvider(
            resolved_settings.evidence_storage_dir
        )
        scanner_provider = resolve_malware_scanner(resolved_settings)
        ocr_provider = resolve_ocr_provider(resolved_settings)
        app.state.evidence_storage = storage_provider
        app.state.evidence_scanner = scanner_provider
        app.state.evidence_ocr = ocr_provider
        app.state.evidence_service = EvidenceService(
            repo=app.state.grievance_repo,
            audit_log=app.state.audit_log,
            storage=storage_provider,
            scanner=scanner_provider,
            ocr_provider=ocr_provider,
            settings=resolved_settings,
        )
        app.state.evidence_service.reconcile_orphan_quarantine()
        duplicate_store: (
            PostgresDuplicateRelationshipStore | InMemoryDuplicateRelationshipStore
        ) = (
            PostgresDuplicateRelationshipStore(db_manager)
            if use_pg
            else InMemoryDuplicateRelationshipStore()
        )
        app.state.duplicate_store = duplicate_store
        app.state.historical_duplicate_service = CaseHistoricalDuplicateService(
            repo=app.state.grievance_repo,
            audit_log=app.state.audit_log,
            historical_provider=CompositeHistoricalCaseProvider(
                operational_provider=RepositoryHistoricalCaseProvider(
                    repo=app.state.grievance_repo
                ),
            ),
            relationship_store=duplicate_store,
        )
        app.state.location_service = LocationService(
            repo=app.state.grievance_repo,
            audit_log=app.state.audit_log,
            settings=resolved_settings,
            duplicate_store=duplicate_store,
        )
        sla_policy_engine = SlaPolicyEngine(
            resolved_settings.shared_configs_dir / "sla" / "sla_policies.v1.json"
        )
        sla_store: PostgresSlaStore | InMemorySlaStore = (
            PostgresSlaStore(db_manager) if use_pg else InMemorySlaStore()
        )
        app.state.sla_policy_engine = sla_policy_engine
        app.state.sla_store = sla_store
        app.state.sla_service = SlaMonitoringService(
            repo=app.state.grievance_repo,
            audit_log=app.state.audit_log,
            policy_engine=sla_policy_engine,
            store=sla_store,
        )
        workflow_engine = InvestigationWorkflowEngine(
            resolved_settings.shared_configs_dir
            / "workflows"
            / "investigation_workflows.v1.json"
        )
        workflow_store: PostgresWorkflowStore | InMemoryWorkflowStore = (
            PostgresWorkflowStore(db_manager) if use_pg else InMemoryWorkflowStore()
        )
        app.state.workflow_engine = workflow_engine
        app.state.workflow_store = workflow_store
        comm_templates = CommunicationTemplateEngine(
            resolved_settings.shared_configs_dir
            / "communications"
            / "communication_templates.v1.json"
        )
        comm_providers = CommunicationProviderRouter(resolved_settings)
        comm_store: PostgresCommunicationStore | InMemoryCommunicationStore = (
            PostgresCommunicationStore(db_manager) if use_pg else InMemoryCommunicationStore()
        )
        app.state.communication_store = comm_store
        app.state.communication_service = CommunicationService(
            settings=resolved_settings,
            repo=app.state.grievance_repo,
            grievance_service=app.state.grievance_service,
            audit_log=app.state.audit_log,
            template_engine=comm_templates,
            provider_router=comm_providers,
            store=comm_store,
            sla_store=sla_store,
            workflow_store=workflow_store,
            duplicate_store=duplicate_store,
        )
        app.state.workflow_service = InvestigationWorkflowService(
            repo=app.state.grievance_repo,
            grievance_service=app.state.grievance_service,
            audit_log=app.state.audit_log,
            engine=workflow_engine,
            store=workflow_store,
            duplicate_store=duplicate_store,
            sla_service=app.state.sla_service,
            communication_service=app.state.communication_service,
        )
        app.state.analytics_service = CaseAnalyticsService(
            settings=resolved_settings,
            repo=app.state.grievance_repo,
            grievance_service=app.state.grievance_service,
            audit_log=app.state.audit_log,
            sla_service=app.state.sla_service,
            workflow_service=app.state.workflow_service,
            communication_service=app.state.communication_service,
            evidence_service=app.state.evidence_service,
            location_service=app.state.location_service,
            historical_duplicate_service=app.state.historical_duplicate_service,
        )
        app.state.report_service = CaseReportService(
            settings=resolved_settings,
            repo=app.state.grievance_repo,
            grievance_service=app.state.grievance_service,
            audit_log=app.state.audit_log,
            analytics_service=app.state.analytics_service,
            sla_service=app.state.sla_service,
            workflow_service=app.state.workflow_service,
            communication_service=app.state.communication_service,
            evidence_service=app.state.evidence_service,
            location_service=app.state.location_service,
        )
        logger.info(
            "CIPHER backend foundation initialized (env=%s, auth_mode=%s, persistence=%s)",
            resolved_settings.env,
            resolved_settings.auth_mode,
            "postgres" if use_pg else "memory",
        )
        try:
            yield
        finally:
            if getattr(app.state, "resolution_prediction_service", None) is not None:
                app.state.resolution_prediction_service.shutdown()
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
        allow_headers=[
            "Authorization",
            "Content-Type",
            "X-Request-ID",
            "X-CSRF-Token",
            "Range",
        ],
        expose_headers=[
            "X-Request-ID",
            "Accept-Ranges",
            "Content-Range",
            "Content-Length",
            "Content-Disposition",
        ],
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
