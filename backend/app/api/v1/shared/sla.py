"""Shared B06 API routes for SLA Monitoring, Deadline Management, and Escalation."""

from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response

from app.core.authz import get_current_admin, get_request_id, require_csrf
from app.schemas.auth import AdministratorIdentity
from app.schemas.sla import (
    CaseSlaStatusResponse,
    SlaEscalationActionPayload,
    SlaExtensionDecisionPayload,
    SlaExtensionRequestPayload,
    SlaPauseRequest,
    SlaResumeRequest,
)
from app.services.auth import SessionRecord
from app.services.sla_service import SlaMonitoringService

sla_router = APIRouter(prefix="/grievances", tags=["SLA Monitoring & Escalation"])


def _get_sla_service(request: Request) -> SlaMonitoringService:
    return request.app.state.sla_service


def _apply_private_cache_headers(response: Response) -> None:
    response.headers["Cache-Control"] = "no-store, private"
    response.headers["Pragma"] = "no-cache"
    response.headers["Vary"] = "Cookie"


@sla_router.get(
    "/{grievance_id}/sla",
    response_model=CaseSlaStatusResponse,
    summary="Retrieve authoritative SLA status, deadlines, history, and escalations (M12)",
)
def get_grievance_sla(
    grievance_id: str,
    request: Request,
    response: Response,
    actor: Annotated[AdministratorIdentity, Depends(get_current_admin)],
) -> CaseSlaStatusResponse:
    _apply_private_cache_headers(response)
    return _get_sla_service(request).get_case_sla(
        actor=actor,
        grievance_id=grievance_id,
        request_id=get_request_id(request),
    )


@sla_router.post(
    "/{grievance_id}/sla/pause",
    response_model=CaseSlaStatusResponse,
    summary="Pause SLA clock when authorized by role and policy",
)
def pause_grievance_sla(
    grievance_id: str,
    payload: SlaPauseRequest,
    request: Request,
    response: Response,
    session: Annotated[SessionRecord, Depends(require_csrf)],
) -> CaseSlaStatusResponse:
    _apply_private_cache_headers(response)
    return _get_sla_service(request).pause_sla(
        actor=session.identity,
        grievance_id=grievance_id,
        payload=payload,
        request_id=get_request_id(request),
    )


@sla_router.post(
    "/{grievance_id}/sla/resume",
    response_model=CaseSlaStatusResponse,
    summary="Resume a paused SLA clock with audit rationale",
)
def resume_grievance_sla(
    grievance_id: str,
    payload: SlaResumeRequest,
    request: Request,
    response: Response,
    session: Annotated[SessionRecord, Depends(require_csrf)],
) -> CaseSlaStatusResponse:
    _apply_private_cache_headers(response)
    return _get_sla_service(request).resume_sla(
        actor=session.identity,
        grievance_id=grievance_id,
        payload=payload,
        request_id=get_request_id(request),
    )


@sla_router.post(
    "/{grievance_id}/sla/extensions",
    response_model=CaseSlaStatusResponse,
    summary="Submit an SLA deadline extension request for supervisory decision",
)
def request_grievance_sla_extension(
    grievance_id: str,
    payload: SlaExtensionRequestPayload,
    request: Request,
    response: Response,
    session: Annotated[SessionRecord, Depends(require_csrf)],
) -> CaseSlaStatusResponse:
    _apply_private_cache_headers(response)
    return _get_sla_service(request).request_extension(
        actor=session.identity,
        grievance_id=grievance_id,
        payload=payload,
        request_id=get_request_id(request),
    )


@sla_router.post(
    "/{grievance_id}/sla/extensions/{event_id}/decision",
    response_model=CaseSlaStatusResponse,
    summary="Approve or reject a pending SLA deadline extension request",
)
def decide_grievance_sla_extension(
    grievance_id: str,
    event_id: str,
    payload: SlaExtensionDecisionPayload,
    request: Request,
    response: Response,
    session: Annotated[SessionRecord, Depends(require_csrf)],
) -> CaseSlaStatusResponse:
    _apply_private_cache_headers(response)
    return _get_sla_service(request).decide_extension(
        actor=session.identity,
        grievance_id=grievance_id,
        event_id=event_id,
        payload=payload,
        request_id=get_request_id(request),
    )


@sla_router.post(
    "/{grievance_id}/sla/escalations/{escalation_id}/action",
    response_model=CaseSlaStatusResponse,
    summary="Acknowledge or resolve a rule-based SLA escalation alert",
)
def act_on_grievance_sla_escalation(
    grievance_id: str,
    escalation_id: str,
    payload: SlaEscalationActionPayload,
    request: Request,
    response: Response,
    session: Annotated[SessionRecord, Depends(require_csrf)],
) -> CaseSlaStatusResponse:
    _apply_private_cache_headers(response)
    return _get_sla_service(request).act_on_escalation(
        actor=session.identity,
        grievance_id=grievance_id,
        escalation_id=escalation_id,
        payload=payload,
        request_id=get_request_id(request),
    )
