"""Shared B07 API routes for Dynamic Investigation Workflow & Officer Actions (M13–M16)."""

from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response

from app.core.authz import get_current_admin, get_request_id, require_csrf
from app.schemas.auth import AdministratorIdentity
from app.schemas.workflow import (
    CaseWorkflowResponse,
    CheckpointApprovalRequest,
    CreateCoordinationRequest,
    CreateNoteRequest,
    CreateResolutionProposalRequest,
    CreateTaskRequest,
    DecideCoordinationRequest,
    InfoRequestPayload,
    ReviewRecommendationRequest,
    ReviewResolutionProposalRequest,
    ReviseNoteRequest,
    StageTransitionRequest,
    UpdateTaskRequest,
)
from app.services.auth import SessionRecord
from app.services.workflow_service import InvestigationWorkflowService

workflow_router = APIRouter(prefix="/grievances", tags=["Investigation Workflow & Actions"])


def _get_workflow_service(request: Request) -> InvestigationWorkflowService:
    return request.app.state.workflow_service


def _apply_private_cache_headers(response: Response) -> None:
    response.headers["Cache-Control"] = "no-store, private"
    response.headers["Pragma"] = "no-cache"
    response.headers["Vary"] = "Cookie"


@workflow_router.get(
    "/{grievance_id}/workflow",
    response_model=CaseWorkflowResponse,
    summary="Retrieve dynamic workflow state, tasks, notes, recommendations, and proposals",
)
def get_grievance_workflow(
    grievance_id: str,
    request: Request,
    response: Response,
    actor: Annotated[AdministratorIdentity, Depends(get_current_admin)],
) -> CaseWorkflowResponse:
    _apply_private_cache_headers(response)
    return _get_workflow_service(request).get_case_workflow(
        actor=actor, grievance_id=grievance_id, request_id=get_request_id(request)
    )


@workflow_router.post(
    "/{grievance_id}/workflow/transition",
    response_model=CaseWorkflowResponse,
    summary="Transition case to next allowed investigation workflow stage",
)
def transition_grievance_workflow_stage(
    grievance_id: str,
    payload: StageTransitionRequest,
    request: Request,
    response: Response,
    session: Annotated[SessionRecord, Depends(require_csrf)],
) -> CaseWorkflowResponse:
    _apply_private_cache_headers(response)
    return _get_workflow_service(request).transition_stage(
        actor=session.identity,
        grievance_id=grievance_id,
        payload=payload,
        request_id=get_request_id(request),
    )


@workflow_router.post(
    "/{grievance_id}/workflow/checkpoints/{stage_id}/approve",
    response_model=CaseWorkflowResponse,
    summary="Supervisory approval of a mandatory workflow checkpoint",
)
def approve_grievance_workflow_checkpoint(
    grievance_id: str,
    stage_id: str,
    payload: CheckpointApprovalRequest,
    request: Request,
    response: Response,
    session: Annotated[SessionRecord, Depends(require_csrf)],
) -> CaseWorkflowResponse:
    _apply_private_cache_headers(response)
    return _get_workflow_service(request).approve_checkpoint(
        actor=session.identity,
        grievance_id=grievance_id,
        stage_id=stage_id,
        payload=payload,
        request_id=get_request_id(request),
    )


@workflow_router.post(
    "/{grievance_id}/workflow/tasks",
    response_model=CaseWorkflowResponse,
    summary="Create an investigation or follow-up task",
)
def create_grievance_workflow_task(
    grievance_id: str,
    payload: CreateTaskRequest,
    request: Request,
    response: Response,
    session: Annotated[SessionRecord, Depends(require_csrf)],
) -> CaseWorkflowResponse:
    _apply_private_cache_headers(response)
    return _get_workflow_service(request).create_task(
        actor=session.identity,
        grievance_id=grievance_id,
        payload=payload,
        request_id=get_request_id(request),
    )


@workflow_router.patch(
    "/{grievance_id}/workflow/tasks/{task_id}",
    response_model=CaseWorkflowResponse,
    summary="Update, assign, complete, or cancel an investigation task",
)
def update_grievance_workflow_task(
    grievance_id: str,
    task_id: str,
    payload: UpdateTaskRequest,
    request: Request,
    response: Response,
    session: Annotated[SessionRecord, Depends(require_csrf)],
) -> CaseWorkflowResponse:
    _apply_private_cache_headers(response)
    return _get_workflow_service(request).update_task(
        actor=session.identity,
        grievance_id=grievance_id,
        task_id=task_id,
        payload=payload,
        request_id=get_request_id(request),
    )


@workflow_router.post(
    "/{grievance_id}/workflow/notes",
    response_model=CaseWorkflowResponse,
    summary="Add an internal or action investigation note",
)
def create_grievance_workflow_note(
    grievance_id: str,
    payload: CreateNoteRequest,
    request: Request,
    response: Response,
    session: Annotated[SessionRecord, Depends(require_csrf)],
) -> CaseWorkflowResponse:
    _apply_private_cache_headers(response)
    return _get_workflow_service(request).create_note(
        actor=session.identity,
        grievance_id=grievance_id,
        payload=payload,
        request_id=get_request_id(request),
    )


@workflow_router.patch(
    "/{grievance_id}/workflow/notes/{note_id}",
    response_model=CaseWorkflowResponse,
    summary="Revise an investigation note preserving append-only revision history",
)
def revise_grievance_workflow_note(
    grievance_id: str,
    note_id: str,
    payload: ReviseNoteRequest,
    request: Request,
    response: Response,
    session: Annotated[SessionRecord, Depends(require_csrf)],
) -> CaseWorkflowResponse:
    _apply_private_cache_headers(response)
    return _get_workflow_service(request).revise_note(
        actor=session.identity,
        grievance_id=grievance_id,
        note_id=note_id,
        payload=payload,
        request_id=get_request_id(request),
    )


@workflow_router.post(
    "/{grievance_id}/workflow/recommendations/review",
    response_model=CaseWorkflowResponse,
    summary="Accept, modify, or dismiss an M14 intelligent recommendation",
)
def review_grievance_workflow_recommendation(
    grievance_id: str,
    payload: ReviewRecommendationRequest,
    request: Request,
    response: Response,
    session: Annotated[SessionRecord, Depends(require_csrf)],
) -> CaseWorkflowResponse:
    _apply_private_cache_headers(response)
    return _get_workflow_service(request).review_recommendation(
        actor=session.identity,
        grievance_id=grievance_id,
        payload=payload,
        request_id=get_request_id(request),
    )


@workflow_router.post(
    "/{grievance_id}/workflow/coordination",
    response_model=CaseWorkflowResponse,
    summary="Create a reassignment, cross-department coordination, or transfer request",
)
def create_grievance_coordination_request(
    grievance_id: str,
    payload: CreateCoordinationRequest,
    request: Request,
    response: Response,
    session: Annotated[SessionRecord, Depends(require_csrf)],
) -> CaseWorkflowResponse:
    _apply_private_cache_headers(response)
    return _get_workflow_service(request).create_coordination_request(
        actor=session.identity,
        grievance_id=grievance_id,
        payload=payload,
        request_id=get_request_id(request),
    )


@workflow_router.post(
    "/{grievance_id}/workflow/coordination/{request_id}/decision",
    response_model=CaseWorkflowResponse,
    summary="Supervisory decision on a coordination or jurisdiction transfer request",
)
def decide_grievance_coordination_request(
    grievance_id: str,
    request_id: str,
    payload: DecideCoordinationRequest,
    request: Request,
    response: Response,
    session: Annotated[SessionRecord, Depends(require_csrf)],
) -> CaseWorkflowResponse:
    _apply_private_cache_headers(response)
    return _get_workflow_service(request).decide_coordination_request(
        actor=session.identity,
        grievance_id=grievance_id,
        coord_request_id=request_id,
        payload=payload,
        request_id=get_request_id(request),
    )


@workflow_router.post(
    "/{grievance_id}/workflow/info-requests",
    response_model=CaseWorkflowResponse,
    summary="Persist a request for additional citizen information (B08 delivery boundary)",
)
def request_grievance_additional_info(
    grievance_id: str,
    payload: InfoRequestPayload,
    request: Request,
    response: Response,
    session: Annotated[SessionRecord, Depends(require_csrf)],
) -> CaseWorkflowResponse:
    _apply_private_cache_headers(response)
    return _get_workflow_service(request).request_additional_info(
        actor=session.identity,
        grievance_id=grievance_id,
        payload=payload,
        request_id=get_request_id(request),
    )


@workflow_router.post(
    "/{grievance_id}/workflow/resolutions",
    response_model=CaseWorkflowResponse,
    summary="Submit a structured resolution proposal distinguishing outcome category",
)
def propose_grievance_resolution(
    grievance_id: str,
    payload: CreateResolutionProposalRequest,
    request: Request,
    response: Response,
    session: Annotated[SessionRecord, Depends(require_csrf)],
) -> CaseWorkflowResponse:
    _apply_private_cache_headers(response)
    return _get_workflow_service(request).propose_resolution(
        actor=session.identity,
        grievance_id=grievance_id,
        payload=payload,
        request_id=get_request_id(request),
    )


@workflow_router.post(
    "/{grievance_id}/workflow/resolutions/{proposal_id}/decision",
    response_model=CaseWorkflowResponse,
    summary="Supervisory approval or rejection of a resolution proposal",
)
def review_grievance_resolution_proposal(
    grievance_id: str,
    proposal_id: str,
    payload: ReviewResolutionProposalRequest,
    request: Request,
    response: Response,
    session: Annotated[SessionRecord, Depends(require_csrf)],
) -> CaseWorkflowResponse:
    _apply_private_cache_headers(response)
    return _get_workflow_service(request).review_resolution_proposal(
        actor=session.identity,
        grievance_id=grievance_id,
        proposal_id=proposal_id,
        payload=payload,
        request_id=get_request_id(request),
    )
