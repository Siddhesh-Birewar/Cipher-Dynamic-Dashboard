from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request, Response

from app.core.authz import get_current_admin, get_request_id, require_csrf
from app.schemas.auth import AdministratorIdentity
from app.schemas.location import (
    CaseLocationIntelligenceResponse,
    CaseLocationUpdateRequest,
    CaseLocationUpdateResponse,
    LocationRecurrenceReviewRequest,
    LocationRecurrenceReviewResponse,
    LocationTimeBasisLiteral,
)
from app.services.auth import SessionRecord
from app.services.location_service import LocationService

location_router = APIRouter(prefix="/grievances", tags=["Location Intelligence"])


def _get_location_service(request: Request) -> LocationService:
    return request.app.state.location_service


def _apply_private_cache_headers(response: Response) -> None:
    response.headers["Cache-Control"] = "no-store, private"
    response.headers["Pragma"] = "no-cache"
    response.headers["Vary"] = "Cookie"


@location_router.get(
    "/{grievance_id}/location",
    response_model=CaseLocationIntelligenceResponse,
    summary="Retrieve privacy-aware incident location, nearby cases, and recurrence analysis",
)
def get_grievance_location(
    grievance_id: str,
    request: Request,
    response: Response,
    actor: Annotated[AdministratorIdentity, Depends(get_current_admin)],
    radius_meters: Annotated[int | None, Query(ge=500, le=25_000)] = None,
    time_window_days: Annotated[int | None, Query(ge=1, le=365)] = None,
    time_basis: Annotated[LocationTimeBasisLiteral, Query()] = "INCIDENT_OCCURRED_AT",
    category_filter: Annotated[str | None, Query(max_length=80)] = None,
) -> CaseLocationIntelligenceResponse:
    _apply_private_cache_headers(response)
    service = _get_location_service(request)
    return service.get_case_location_intelligence(
        actor=actor,
        grievance_id=grievance_id,
        request_id=get_request_id(request),
        radius_meters=radius_meters,
        time_window_days=time_window_days,
        time_basis=time_basis,
        category_filter=category_filter,
    )


@location_router.patch(
    "/{grievance_id}/location",
    response_model=CaseLocationUpdateResponse,
    summary="Authorized officer update of verified incident location and coordinates",
)
def update_grievance_location(
    grievance_id: str,
    payload: CaseLocationUpdateRequest,
    request: Request,
    response: Response,
    session: Annotated[SessionRecord, Depends(require_csrf)],
) -> CaseLocationUpdateResponse:
    _apply_private_cache_headers(response)
    service = _get_location_service(request)
    return service.update_case_location(
        actor=session.identity,
        grievance_id=grievance_id,
        payload=payload,
        request_id=get_request_id(request),
    )


@location_router.post(
    "/{grievance_id}/location/recurrence-review",
    response_model=LocationRecurrenceReviewResponse,
    summary="Confirm or dismiss an observed recurring-location pattern with human review",
)
def review_grievance_location_recurrence(
    grievance_id: str,
    payload: LocationRecurrenceReviewRequest,
    request: Request,
    response: Response,
    session: Annotated[SessionRecord, Depends(require_csrf)],
) -> LocationRecurrenceReviewResponse:
    _apply_private_cache_headers(response)
    service = _get_location_service(request)
    return service.review_location_recurrence(
        actor=session.identity,
        grievance_id=grievance_id,
        payload=payload,
        request_id=get_request_id(request),
    )
