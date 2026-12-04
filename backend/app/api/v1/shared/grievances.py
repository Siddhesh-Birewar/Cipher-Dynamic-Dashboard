from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request

from app.core.authz import get_current_admin, get_request_id, require_csrf
from app.core.errors import AppError
from app.schemas.auth import AdministratorIdentity
from app.schemas.grievance import (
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
