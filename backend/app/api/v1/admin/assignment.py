from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request

from app.api.v1.admin.deps import get_admin_service
from app.core.authz import get_current_admin, get_request_id, require_csrf
from app.schemas.admin import (
    EligibleOfficersResponse,
    GrievanceAssignmentUpdate,
    GrievanceAssignmentUpdateResponse,
)
from app.schemas.auth import AdministratorIdentity
from app.services.auth import SessionRecord

assignment_router = APIRouter(tags=["Administrator Assignment"])


@assignment_router.get(
    "/officers",
    response_model=EligibleOfficersResponse,
    summary="List scope-safe assignable officers with live workload metrics",
)
def list_eligible_officers(
    request: Request,
    actor: Annotated[AdministratorIdentity, Depends(get_current_admin)],
    grievance_id: str | None = Query(default=None, max_length=64),
) -> EligibleOfficersResponse:
    service = get_admin_service(request)
    return service.list_eligible_officers(
        actor=actor,
        grievance_id=grievance_id,
        request_id=get_request_id(request),
    )


@assignment_router.patch(
    "/grievances/{grievance_id}/assignment",
    response_model=GrievanceAssignmentUpdateResponse,
    summary="Assign or unassign an eligible officer with optimistic version locking",
)
def update_grievance_assignment(
    grievance_id: str,
    payload: GrievanceAssignmentUpdate,
    request: Request,
    session: Annotated[SessionRecord, Depends(require_csrf)],
) -> GrievanceAssignmentUpdateResponse:
    service = get_admin_service(request)
    return service.update_grievance_assignment(
        actor=session.identity,
        grievance_id=grievance_id,
        payload=payload,
        request_id=get_request_id(request),
    )
