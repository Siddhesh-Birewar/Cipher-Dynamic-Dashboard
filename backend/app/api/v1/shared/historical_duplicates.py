"""Shared B05 API routes for Historical Case Memory (M09) and Duplicate Detection (M10)."""

from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query, Request, Response

from app.core.authz import get_current_admin, get_request_id, require_csrf
from app.schemas.auth import AdministratorIdentity
from app.schemas.historical_duplicate import (
    CaseDuplicateDetectionResponse,
    CaseHistoricalMemoryResponse,
    DuplicateReviewRequest,
    HistoricalRetrievalFilterModel,
    HistoricalSourceKindLiteral,
)
from app.services.auth import SessionRecord
from app.services.case_historical_duplicate_service import CaseHistoricalDuplicateService

historical_duplicates_router = APIRouter(
    prefix="/grievances", tags=["Historical Memory & Duplicates"]
)


def _get_b05_service(request: Request) -> CaseHistoricalDuplicateService:
    return request.app.state.historical_duplicate_service


def _apply_private_cache_headers(response: Response) -> None:
    response.headers["Cache-Control"] = "no-store, private"
    response.headers["Pragma"] = "no-cache"
    response.headers["Vary"] = "Cookie"


@historical_duplicates_router.get(
    "/{grievance_id}/historical-cases",
    response_model=CaseHistoricalMemoryResponse,
    summary="Retrieve authorized historical case references and SOP precedents (M09)",
)
def get_grievance_historical_cases(
    grievance_id: str,
    request: Request,
    response: Response,
    actor: Annotated[AdministratorIdentity, Depends(get_current_admin)],
    domain_id: Annotated[str | None, Query(max_length=64)] = None,
    category_id: Annotated[str | None, Query(max_length=80)] = None,
    source_kind: Annotated[HistoricalSourceKindLiteral | None, Query()] = None,
    verified_resolution_only: Annotated[bool, Query()] = False,
    time_window_days: Annotated[int | None, Query(ge=1, le=3650)] = None,
    jurisdiction_scope: Annotated[
        Literal["SAME_JURISDICTION", "ALL_AUTHORIZED"], Query()
    ] = "ALL_AUTHORIZED",
    limit: Annotated[int, Query(ge=1, le=25)] = 10,
) -> CaseHistoricalMemoryResponse:
    _apply_private_cache_headers(response)
    service = _get_b05_service(request)
    filters = HistoricalRetrievalFilterModel(
        domain_id=domain_id,
        category_id=category_id,
        source_kind=source_kind or "ALL",
        verified_resolution_only=verified_resolution_only,
        time_window_days=time_window_days,
        jurisdiction_scope=jurisdiction_scope,
        limit=limit,
    )
    return service.get_historical_cases(
        actor=actor,
        grievance_id=grievance_id,
        filters=filters,
        request_id=get_request_id(request),
    )


@historical_duplicates_router.get(
    "/{grievance_id}/duplicates",
    response_model=CaseDuplicateDetectionResponse,
    summary="Retrieve authorized duplicate/related candidates and review history (M10)",
)
def get_grievance_duplicates(
    grievance_id: str,
    request: Request,
    response: Response,
    actor: Annotated[AdministratorIdentity, Depends(get_current_admin)],
) -> CaseDuplicateDetectionResponse:
    _apply_private_cache_headers(response)
    service = _get_b05_service(request)
    return service.get_duplicate_candidates(
        actor=actor,
        grievance_id=grievance_id,
        request_id=get_request_id(request),
    )


@historical_duplicates_router.post(
    "/{grievance_id}/duplicates/review",
    response_model=CaseDuplicateDetectionResponse,
    summary="Confirm, dismiss, or reverse a duplicate/related case relationship (M10)",
)
def review_grievance_duplicate_relationship(
    grievance_id: str,
    payload: DuplicateReviewRequest,
    request: Request,
    response: Response,
    session: Annotated[SessionRecord, Depends(require_csrf)],
) -> CaseDuplicateDetectionResponse:
    _apply_private_cache_headers(response)
    service = _get_b05_service(request)
    return service.review_duplicate_relationship(
        actor=session.identity,
        grievance_id=grievance_id,
        payload=payload,
        can_review_duplicates=bool(session.identity.permissions.can_review_duplicates),
        request_id=get_request_id(request),
    )
