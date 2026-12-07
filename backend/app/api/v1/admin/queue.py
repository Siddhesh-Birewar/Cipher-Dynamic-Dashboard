from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request

from app.api.v1.admin.deps import get_admin_service
from app.core.authz import get_current_admin
from app.core.errors import AppError
from app.schemas.admin import (
    AdminQueueSortByLiteral,
    AdminQueueSortDirLiteral,
    AdminSlaFilterLiteral,
)
from app.schemas.auth import AdministratorIdentity
from app.schemas.grievance import PaginatedGrievanceResponse
from app.services.grievance_service import ALLOWED_STATUS_TRANSITIONS

queue_router = APIRouter(tags=["Administrator Queue"])
VALID_PRIORITIES = {"P1", "P2", "P3", "P4"}


@queue_router.get(
    "/grievances",
    response_model=PaginatedGrievanceResponse,
    summary="List authorized grievances with admin SLA, assignment, and sorting controls",
)
def list_admin_grievances(
    request: Request,
    actor: Annotated[AdministratorIdentity, Depends(get_current_admin)],
    search: str | None = Query(default=None, max_length=100),
    domain: str | None = Query(default=None, max_length=64),
    status: str | None = Query(default=None, max_length=64),
    priority: str | None = Query(default=None, max_length=16),
    emergency_only: bool = Query(default=False),
    unassigned_only: bool = Query(default=False),
    sla_state: Annotated[AdminSlaFilterLiteral | None, Query()] = None,
    assigned_officer_id: str | None = Query(default=None, max_length=80),
    sort_by: Annotated[AdminQueueSortByLiteral, Query()] = "sla_due_at",
    sort_dir: Annotated[AdminQueueSortDirLiteral, Query()] = "asc",
    pin_emergency_first: bool = Query(default=True),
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

    service = get_admin_service(request)
    return service.list_admin_grievances(
        actor=actor,
        search=search,
        domain=domain,
        status_filter=status,
        priority=priority,
        emergency_only=emergency_only,
        unassigned_only=unassigned_only,
        sla_state=sla_state,
        assigned_officer_id=assigned_officer_id,
        sort_by=sort_by,
        sort_dir=sort_dir,
        pin_emergency_first=pin_emergency_first,
        page=page,
        page_size=page_size,
    )
