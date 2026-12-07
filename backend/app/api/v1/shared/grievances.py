from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query, Request, Response

from app.core.authz import get_current_admin, get_request_id, require_csrf
from app.core.errors import AppError
from app.schemas.auth import AdministratorIdentity
from app.schemas.case_intelligence import (
    CaseAiIntelligenceResponse,
    CasePriorityAssessmentResponse,
    OfficerAiReviewResponse,
    OfficerReviewRequest,
    PriorityOverrideRequest,
    PriorityOverrideResponse,
)
from app.schemas.config_engine import (
    CaseDashboardDefinitionResponse,
    DynamicFieldValuesUpdateRequest,
    GrievanceLifecycleResponse,
    ResearchPreviewContract,
    ResolutionPredictionContract,
    WorkspaceDashboardDefinitionResponse,
)
from app.schemas.grievance import (
    CaseIntakeResponse,
    CaseTimelineResponse,
    DepartmentOverviewResponse,
    GrievanceDetail,
    GrievanceStatusUpdate,
    GrievanceStatusUpdateResponse,
    PaginatedGrievanceResponse,
)
from app.services.auth import SessionRecord
from app.services.grievance_service import ALLOWED_STATUS_TRANSITIONS, GrievanceService

dashboard_router = APIRouter(prefix="/dashboard", tags=["Shared Dashboard Overview"])
grievances_router = APIRouter(prefix="/grievances", tags=["Shared Grievances"])

VALID_PRIORITIES = {"P1", "P2", "P3", "P4"}


def _get_grievance_service(request: Request) -> GrievanceService:
    return request.app.state.grievance_service


def _apply_private_cache_headers(response: Response) -> None:
    response.headers["Cache-Control"] = "no-store, private"
    response.headers["Pragma"] = "no-cache"
    response.headers["Vary"] = "Cookie"


@dashboard_router.get(
    "/overview",
    response_model=DepartmentOverviewResponse,
    summary="Authorized department and workspace queue overview",
)
def get_dashboard_overview(
    request: Request,
    actor: Annotated[AdministratorIdentity, Depends(get_current_admin)],
) -> DepartmentOverviewResponse:
    service = _get_grievance_service(request)
    return service.get_overview(actor)


@dashboard_router.get(
    "/workspace-definition",
    response_model=WorkspaceDashboardDefinitionResponse,
    summary="Resolve authorized workspace metadata for Dashboard A",
)
def get_workspace_definition(
    request: Request,
    actor: Annotated[AdministratorIdentity, Depends(get_current_admin)],
    workspace_id: str | None = Query(default=None, max_length=80),
) -> WorkspaceDashboardDefinitionResponse:
    service = _get_grievance_service(request)
    return service.get_workspace_definition(actor=actor, workspace_id=workspace_id)


@grievances_router.get(
    "",
    response_model=PaginatedGrievanceResponse,
    summary="List authorized grievances matching optional queue filters",
)
def list_grievances(
    request: Request,
    actor: Annotated[AdministratorIdentity, Depends(get_current_admin)],
    search: str | None = Query(default=None, max_length=100),
    domain: str | None = Query(default=None, max_length=64),
    status: str | None = Query(default=None, max_length=64),
    priority: str | None = Query(default=None, max_length=16),
    emergency_only: bool = Query(default=False),
    page: int = Query(default=1, ge=1, le=500),
    page_size: int = Query(default=20, ge=1, le=50),
) -> PaginatedGrievanceResponse:
    if status and status not in ALLOWED_STATUS_TRANSITIONS:
        raise AppError(
            status_code=400,
            code="INVALID_FILTER",
            title="Invalid Status Filter",
            message=f"Unsupported grievance status filter '{status}'.",
        )
    if priority and priority not in VALID_PRIORITIES:
        raise AppError(
            status_code=400,
            code="INVALID_FILTER",
            title="Invalid Priority Filter",
            message=f"Unsupported priority filter '{priority}'.",
        )

    service = _get_grievance_service(request)
    return service.list_grievances(
        actor=actor,
        search=search,
        domain=domain,
        status_filter=status,
        priority=priority,
        emergency_only=emergency_only,
        page=page,
        page_size=page_size,
    )


@grievances_router.get(
    "/{grievance_id}",
    response_model=GrievanceDetail,
    summary="Retrieve authorized individual grievance intelligence record",
)
def get_grievance_detail(
    grievance_id: str,
    request: Request,
    actor: Annotated[AdministratorIdentity, Depends(get_current_admin)],
) -> GrievanceDetail:
    service = _get_grievance_service(request)
    return service.get_grievance_detail(
        actor=actor,
        grievance_id=grievance_id,
        request_id=get_request_id(request),
    )


@grievances_router.get(
    "/{grievance_id}/intake",
    response_model=CaseIntakeResponse,
    summary="Retrieve authorized complainant & immutable original grievance intake view",
)
def get_grievance_intake(
    grievance_id: str,
    request: Request,
    response: Response,
    actor: Annotated[AdministratorIdentity, Depends(get_current_admin)],
) -> CaseIntakeResponse:
    _apply_private_cache_headers(response)
    service = _get_grievance_service(request)
    return service.get_grievance_intake(
        actor=actor,
        grievance_id=grievance_id,
        request_id=get_request_id(request),
    )


@grievances_router.get(
    "/{grievance_id}/dashboard-definition",
    response_model=CaseDashboardDefinitionResponse,
    summary="Resolve authorized dynamic dashboard definition for a grievance",
)
def get_case_dashboard_definition(
    grievance_id: str,
    request: Request,
    actor: Annotated[AdministratorIdentity, Depends(get_current_admin)],
) -> CaseDashboardDefinitionResponse:
    service = _get_grievance_service(request)
    return service.get_case_dashboard_definition(
        actor=actor,
        grievance_id=grievance_id,
        request_id=get_request_id(request),
    )


@grievances_router.patch(
    "/{grievance_id}/dynamic-fields",
    response_model=GrievanceDetail,
    summary="Update validated domain-specific dynamic fields (excludes protected attributes)",
)
def update_grievance_dynamic_fields(
    grievance_id: str,
    payload: DynamicFieldValuesUpdateRequest,
    request: Request,
    session: Annotated[SessionRecord, Depends(require_csrf)],
) -> GrievanceDetail:
    service = _get_grievance_service(request)
    return service.update_dynamic_fields(
        actor=session.identity,
        grievance_id=grievance_id,
        payload=payload,
        request_id=get_request_id(request),
    )


@grievances_router.get(
    "/{grievance_id}/timeline",
    response_model=CaseTimelineResponse,
    summary="Retrieve workflow and security timeline events for an authorized grievance",
)
def get_grievance_timeline(
    grievance_id: str,
    request: Request,
    actor: Annotated[AdministratorIdentity, Depends(get_current_admin)],
) -> CaseTimelineResponse:
    service = _get_grievance_service(request)
    return service.get_grievance_timeline(
        actor=actor,
        grievance_id=grievance_id,
        request_id=get_request_id(request),
    )


@grievances_router.get(
    "/{grievance_id}/resolution-prediction",
    response_model=ResolutionPredictionContract,
    summary="Retrieve resolution-time prediction availability contract (T00-T14)",
)
def get_resolution_prediction(
    grievance_id: str,
    request: Request,
    response: Response,
    actor: Annotated[AdministratorIdentity, Depends(get_current_admin)],
) -> ResolutionPredictionContract:
    _apply_private_cache_headers(response)
    service = _get_grievance_service(request)
    return service.get_resolution_prediction(
        actor=actor,
        grievance_id=grievance_id,
        request_id=get_request_id(request),
    )


@grievances_router.get(
    "/{grievance_id}/resolution-prediction/research-preview",
    response_model=ResearchPreviewContract,
    summary="Retrieve non-operational synthetic research preview (dev/test authorized only)",
)
def get_resolution_prediction_research_preview(
    grievance_id: str,
    request: Request,
    response: Response,
    actor: Annotated[AdministratorIdentity, Depends(get_current_admin)],
    requested_mode: Literal["intake", "checkpoint"] | None = Query(default=None),
) -> ResearchPreviewContract:
    _apply_private_cache_headers(response)
    service = _get_grievance_service(request)
    return service.get_resolution_prediction_research_preview(
        actor=actor,
        grievance_id=grievance_id,
        request_id=get_request_id(request),
        requested_mode=requested_mode,
    )


@grievances_router.get(
    "/{grievance_id}/lifecycle",
    response_model=GrievanceLifecycleResponse,
    summary="Retrieve point-in-time lifecycle observation history for a grievance",
)
def get_grievance_lifecycle(
    grievance_id: str,
    request: Request,
    actor: Annotated[AdministratorIdentity, Depends(get_current_admin)],
) -> GrievanceLifecycleResponse:
    service = _get_grievance_service(request)
    return service.get_lifecycle_history(
        actor=actor,
        grievance_id=grievance_id,
        request_id=get_request_id(request),
    )


@grievances_router.patch(
    "/{grievance_id}/status",
    response_model=GrievanceStatusUpdateResponse,
    summary="Perform an authorized workflow status transition",
)
def update_grievance_status(
    grievance_id: str,
    payload: GrievanceStatusUpdate,
    request: Request,
    session: Annotated[SessionRecord, Depends(require_csrf)],
) -> GrievanceStatusUpdateResponse:
    service = _get_grievance_service(request)
    return service.update_grievance_status(
        actor=session.identity,
        grievance_id=grievance_id,
        payload=payload,
        request_id=get_request_id(request),
    )


@grievances_router.get(
    "/{grievance_id}/ai-intelligence",
    response_model=CaseAiIntelligenceResponse,
    summary="Retrieve active validated AI case summary and extractions (M04)",
)
def get_grievance_ai_intelligence(
    grievance_id: str,
    request: Request,
    response: Response,
    actor: Annotated[AdministratorIdentity, Depends(get_current_admin)],
) -> CaseAiIntelligenceResponse:
    _apply_private_cache_headers(response)
    service = _get_grievance_service(request)
    return service.get_ai_intelligence(
        actor=actor,
        grievance_id=grievance_id,
        request_id=get_request_id(request),
    )


@grievances_router.post(
    "/{grievance_id}/ai-intelligence/review",
    response_model=OfficerAiReviewResponse,
    summary="Record authorized officer AI review decision (ACCEPTED/CORRECTED/REJECTED)",
)
def review_grievance_ai_intelligence(
    grievance_id: str,
    payload: OfficerReviewRequest,
    request: Request,
    response: Response,
    session: Annotated[SessionRecord, Depends(require_csrf)],
) -> OfficerAiReviewResponse:
    _apply_private_cache_headers(response)
    service = _get_grievance_service(request)
    return service.review_ai_intelligence(
        actor=session.identity,
        grievance_id=grievance_id,
        payload=payload,
        request_id=get_request_id(request),
    )


@grievances_router.get(
    "/{grievance_id}/priority-assessment",
    response_model=CasePriorityAssessmentResponse,
    summary="Retrieve operational priority/severity alongside advisory assessment (M06)",
)
def get_grievance_priority_assessment(
    grievance_id: str,
    request: Request,
    response: Response,
    actor: Annotated[AdministratorIdentity, Depends(get_current_admin)],
) -> CasePriorityAssessmentResponse:
    _apply_private_cache_headers(response)
    service = _get_grievance_service(request)
    return service.get_priority_assessment(
        actor=actor,
        grievance_id=grievance_id,
        request_id=get_request_id(request),
    )


@grievances_router.patch(
    "/{grievance_id}/priority",
    response_model=PriorityOverrideResponse,
    summary="Perform authorized manual operational priority override with mandatory reason",
)
def override_grievance_priority(
    grievance_id: str,
    payload: PriorityOverrideRequest,
    request: Request,
    response: Response,
    session: Annotated[SessionRecord, Depends(require_csrf)],
) -> PriorityOverrideResponse:
    _apply_private_cache_headers(response)
    service = _get_grievance_service(request)
    return service.override_grievance_priority(
        actor=session.identity,
        grievance_id=grievance_id,
        payload=payload,
        request_id=get_request_id(request),
    )
