"""API v1 router for B08 Citizen Communication, Consolidated Timeline & Audit History."""

from __future__ import annotations

import json
from typing import Annotated

from fastapi import APIRouter, Depends, Header, Query, Request, Response

from app.core.authz import get_current_admin, get_request_id, require_csrf
from app.schemas.auth import AdministratorIdentity
from app.schemas.communication import (
    CaseAuditHistoryResponse,
    CaseCommunicationWorkspaceResponse,
    CitizenPortalResponseRequest,
    CommunicationMessageModel,
    ConsolidatedTimelineResponse,
    CreateCommunicationMessageRequest,
    ProviderDeliveryAckRequest,
    RetryDeliveryRequest,
    ReviewCitizenResponseRequest,
    TimelineVisibilityScopeLiteral,
    UpdateContactPreferencesRequest,
)
from app.services.auth import SessionRecord
from app.services.communication_service import CommunicationService

communication_router = APIRouter(
    prefix="/grievances/{grievance_id}",
    tags=["Shared Communications, Timeline & Audit (B08)"],
)


def _get_comm_service(request: Request) -> CommunicationService:
    return request.app.state.communication_service


def _apply_no_store(response: Response) -> None:
    response.headers["Cache-Control"] = "no-store, private"
    response.headers["Pragma"] = "no-cache"
    response.headers["Vary"] = "Cookie"


@communication_router.get(
    "/communications",
    response_model=CaseCommunicationWorkspaceResponse,
    summary="Retrieve authorized citizen contact contract, providers, templates, and threads",
)
def get_grievance_communications(
    grievance_id: str,
    request: Request,
    response: Response,
    actor: Annotated[AdministratorIdentity, Depends(get_current_admin)],
) -> CaseCommunicationWorkspaceResponse:
    _apply_no_store(response)
    return _get_comm_service(request).get_communications(
        actor=actor,
        grievance_id=grievance_id,
        request_id=get_request_id(request),
    )


@communication_router.patch(
    "/communications/contact-preferences",
    response_model=CaseCommunicationWorkspaceResponse,
    summary="Update citizen communication language, channel, or permission flags",
)
def update_citizen_contact_preferences(
    grievance_id: str,
    payload: UpdateContactPreferencesRequest,
    request: Request,
    response: Response,
    session: Annotated[SessionRecord, Depends(require_csrf)],
) -> CaseCommunicationWorkspaceResponse:
    _apply_no_store(response)
    return _get_comm_service(request).update_contact_preferences(
        actor=session.identity,
        grievance_id=grievance_id,
        payload=payload,
        request_id=get_request_id(request),
    )


@communication_router.post(
    "/communications/messages",
    response_model=CaseCommunicationWorkspaceResponse,
    summary="Create and optionally dispatch an authorized citizen message or draft",
)
def create_grievance_communication_message(
    grievance_id: str,
    payload: CreateCommunicationMessageRequest,
    request: Request,
    response: Response,
    session: Annotated[SessionRecord, Depends(require_csrf)],
) -> CaseCommunicationWorkspaceResponse:
    _apply_no_store(response)
    return _get_comm_service(request).create_message(
        actor=session.identity,
        grievance_id=grievance_id,
        payload=payload,
        request_id=get_request_id(request),
    )


@communication_router.post(
    "/communications/messages/{message_id}/retry",
    response_model=CaseCommunicationWorkspaceResponse,
    summary="Retry delivery for a queued, failed, or unavailable message within retry limits",
)
def retry_grievance_communication_delivery(
    grievance_id: str,
    message_id: str,
    payload: RetryDeliveryRequest,
    request: Request,
    response: Response,
    session: Annotated[SessionRecord, Depends(require_csrf)],
) -> CaseCommunicationWorkspaceResponse:
    _apply_no_store(response)
    return _get_comm_service(request).retry_message_delivery(
        actor=session.identity,
        grievance_id=grievance_id,
        message_id=message_id,
        payload=payload,
        request_id=get_request_id(request),
    )


@communication_router.post(
    "/communications/messages/{message_id}/ack",
    response_model=CommunicationMessageModel,
    summary="Authenticated HMAC-verified provider delivery acknowledgment callback",
)
async def acknowledge_provider_communication_delivery(
    grievance_id: str,
    message_id: str,
    request: Request,
    response: Response,
    x_cipher_webhook_signature: str | None = Header(default=None),
) -> CommunicationMessageModel:
    _apply_no_store(response)
    raw_body = await request.body()
    payload = ProviderDeliveryAckRequest.model_validate(json.loads(raw_body.decode("utf-8")))
    return _get_comm_service(request).acknowledge_provider_delivery(
        grievance_id=grievance_id,
        message_id=message_id,
        payload=payload,
        raw_body=raw_body,
        signature_header=x_cipher_webhook_signature,
        request_id=get_request_id(request),
    )


@communication_router.post(
    "/communications/messages/{message_id}/review",
    response_model=CaseCommunicationWorkspaceResponse,
    summary="Officer review of inbound citizen response with optional investigation resume",
)
def review_citizen_communication_response(
    grievance_id: str,
    message_id: str,
    payload: ReviewCitizenResponseRequest,
    request: Request,
    response: Response,
    session: Annotated[SessionRecord, Depends(require_csrf)],
) -> CaseCommunicationWorkspaceResponse:
    _apply_no_store(response)
    return _get_comm_service(request).review_citizen_response(
        actor=session.identity,
        grievance_id=grievance_id,
        message_id=message_id,
        payload=payload,
        request_id=get_request_id(request),
    )


@communication_router.post(
    "/communications/citizen-response",
    response_model=CommunicationMessageModel,
    summary="HMAC-authenticated trusted citizen portal response integration endpoint",
)
async def post_citizen_portal_response(
    grievance_id: str,
    request: Request,
    response: Response,
    x_cipher_portal_signature: str | None = Header(default=None),
) -> CommunicationMessageModel:
    _apply_no_store(response)
    raw_body = await request.body()
    payload = CitizenPortalResponseRequest.model_validate(json.loads(raw_body.decode("utf-8")))
    return _get_comm_service(request).record_citizen_response(
        grievance_id=grievance_id,
        payload=payload,
        raw_body=raw_body,
        signature_header=x_cipher_portal_signature,
        request_id=get_request_id(request),
    )


@communication_router.get(
    "/timeline/consolidated",
    response_model=ConsolidatedTimelineResponse,
    summary="Consolidated chronological case timeline across all subsystems (M18)",
)
def get_consolidated_case_timeline(
    grievance_id: str,
    request: Request,
    response: Response,
    actor: Annotated[AdministratorIdentity, Depends(get_current_admin)],
    visibility_scope: Annotated[TimelineVisibilityScopeLiteral, Query()] = "OFFICER_INTERNAL",
    category: Annotated[str | None, Query(max_length=32)] = None,
    page: Annotated[int, Query(ge=1, le=500)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 25,
) -> ConsolidatedTimelineResponse:
    _apply_no_store(response)
    return _get_comm_service(request).get_consolidated_timeline(
        actor=actor,
        grievance_id=grievance_id,
        visibility_scope=visibility_scope,
        category=category,
        page=page,
        page_size=page_size,
        request_id=get_request_id(request),
    )


@communication_router.get(
    "/audit",
    response_model=CaseAuditHistoryResponse,
    summary="Retrieve authorized immutable case audit history with hash-chain status (M19)",
)
def get_grievance_audit_history(
    grievance_id: str,
    request: Request,
    response: Response,
    actor: Annotated[AdministratorIdentity, Depends(get_current_admin)],
    event_type: Annotated[str | None, Query(max_length=64)] = None,
    page: Annotated[int, Query(ge=1, le=500)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 25,
) -> CaseAuditHistoryResponse:
    _apply_no_store(response)
    return _get_comm_service(request).get_audit_history(
        actor=actor,
        grievance_id=grievance_id,
        event_type=event_type,
        page=page,
        page_size=page_size,
        request_id=get_request_id(request),
    )
