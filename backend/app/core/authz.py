import secrets
from typing import Annotated, Protocol

from fastapi import Depends, Request

from app.core.audit import InMemoryAuditLog
from app.core.config import Settings
from app.core.errors import AppError
from app.core.logging import request_id_ctx
from app.schemas.auth import AdministratorIdentity
from app.services.auth import AuthService, SessionRecord


class GrievanceAccessSubject(Protocol):
    """Minimum attributes required to evaluate backend RBAC+ABAC policy."""

    grievance_id: str
    domain_id: str
    category_id: str
    workspace_id: str
    jurisdiction_id: str
    is_restricted: bool


def get_request_id(request: Request) -> str:
    return str(getattr(request.state, "request_id", None) or request_id_ctx.get())


def can_actor_access_grievance(
    actor: AdministratorIdentity,
    grievance: GrievanceAccessSubject,
) -> tuple[bool, str]:
    """Deny-by-default RBAC+ABAC evaluation for individual grievance records."""
    if not actor.is_active or not actor.permissions.can_view_cases:
        return False, "INSUFFICIENT_ROLE_PERMISSION"

    if (
        "ALL" not in actor.jurisdiction_scopes
        and grievance.jurisdiction_id not in actor.jurisdiction_scopes
    ):
        return False, "JURISDICTION_SCOPE_MISMATCH"

    if grievance.is_restricted:
        has_clearance = (
            actor.sensitive_clearance and actor.permissions.can_view_sensitive_fields
        )
        in_scope = (
            grievance.workspace_id in actor.workspace_ids
            and grievance.domain_id in actor.allowed_domains
            and grievance.category_id in actor.allowed_categories
        )
        if not (has_clearance and in_scope):
            return False, "RESTRICTED_CASE_HIDDEN"
        return True, "AUTHORIZED_RESTRICTED"

    in_domain = grievance.domain_id in actor.allowed_domains
    in_category = grievance.category_id in actor.allowed_categories
    in_workspace = grievance.workspace_id in actor.workspace_ids
    if not (in_domain and in_category and in_workspace):
        return False, "DOMAIN_OR_WORKSPACE_MISMATCH"

    return True, "AUTHORIZED"


def get_current_session(request: Request) -> SessionRecord:
    """Resolve authenticated administrator exclusively from the server session store."""
    settings: Settings = request.app.state.settings
    auth_service: AuthService = request.app.state.auth_service
    audit_log: InMemoryAuditLog = request.app.state.audit_log
    req_id = get_request_id(request)

    session_cookie = request.cookies.get(settings.session_cookie_name)
    session, reason_code = auth_service.resolve_session_with_reason(session_cookie)
    if session is None:
        audit_log.record(
            event_type="ACCESS_DENIED",
            actor_id=None,
            persona_id=None,
            target_resource=request.url.path,
            outcome="DENIED",
            reason_code=reason_code or "AUTHENTICATION_REQUIRED",
            request_id=req_id,
        )
        raise AppError(
            status_code=401,
            code=reason_code or "AUTHENTICATION_REQUIRED",
            title="Authentication Required",
            message="An active authenticated administrator session is required.",
        )

    if not session.identity.is_active:
        audit_log.record(
            event_type="ACCESS_DENIED",
            actor_id=session.identity.actor_id,
            persona_id=session.identity.persona_id,
            target_resource=request.url.path,
            outcome="DENIED",
            reason_code="ACCOUNT_INACTIVE",
            request_id=req_id,
        )
        raise AppError(
            status_code=403,
            code="ACCOUNT_INACTIVE",
            title="Account Inactive",
            message="This administrator account is currently inactive.",
        )

    return session


def get_current_admin(
    session: Annotated[SessionRecord, Depends(get_current_session)],
) -> AdministratorIdentity:
    """Dependency returning the server-verified administrator identity."""
    return session.identity


def require_csrf(
    request: Request,
    session: Annotated[SessionRecord, Depends(get_current_session)],
) -> SessionRecord:
    """Enforce CSRF token verification for cookie-authenticated state-changing endpoints."""
    settings: Settings = request.app.state.settings
    audit_log: InMemoryAuditLog = request.app.state.audit_log
    req_id = get_request_id(request)

    header_token = request.headers.get("X-CSRF-Token", "")
    cookie_token = request.cookies.get(settings.csrf_cookie_name, "")
    expected = session.csrf_token

    header_valid = bool(header_token) and secrets.compare_digest(header_token, expected)
    cookie_valid = bool(cookie_token) and secrets.compare_digest(cookie_token, expected)

    if not (header_valid and cookie_valid):
        audit_log.record(
            event_type="ACCESS_DENIED",
            actor_id=session.identity.actor_id,
            persona_id=session.identity.persona_id,
            target_resource=request.url.path,
            outcome="DENIED",
            reason_code="CSRF_VALIDATION_FAILED",
            request_id=req_id,
        )
        raise AppError(
            status_code=403,
            code="CSRF_VALIDATION_FAILED",
            title="CSRF Verification Failed",
            message="A valid X-CSRF-Token header matching the active session is required.",
        )

    return session


def authorize_case_read(
    *,
    actor: AdministratorIdentity,
    grievance: GrievanceAccessSubject,
    audit_log: InMemoryAuditLog,
    request_id: str,
) -> None:
    """Enforce read authorization with 404 masking on unauthorized restricted records."""
    allowed, reason = can_actor_access_grievance(actor, grievance)
    if allowed:
        return

    audit_log.record(
        event_type="ACCESS_DENIED",
        actor_id=actor.actor_id,
        persona_id=actor.persona_id,
        target_resource=f"grievance:{grievance.grievance_id}",
        outcome="DENIED",
        reason_code=reason,
        request_id=request_id,
    )

    if grievance.is_restricted:
        # Mask the existence of restricted special-cell records from unauthorized personas.
        raise AppError(
            status_code=404,
            code="CASE_NOT_FOUND",
            title="Case Not Found",
            message=f"Grievance '{grievance.grievance_id}' was not found.",
        )

    raise AppError(
        status_code=403,
        code="FORBIDDEN_CASE_ACCESS",
        title="Case Access Denied",
        message="You do not have permission to access this grievance.",
    )


def authorize_case_mutation(
    *,
    actor: AdministratorIdentity,
    grievance: GrievanceAccessSubject,
    audit_log: InMemoryAuditLog,
    request_id: str,
) -> None:
    """Enforce read scope and explicit mutation capability (blocks read-only auditors)."""
    authorize_case_read(
        actor=actor,
        grievance=grievance,
        audit_log=audit_log,
        request_id=request_id,
    )
    if not actor.permissions.can_update_status or "ROLE_READONLY_AUDITOR" in actor.roles:
        audit_log.record(
            event_type="ACCESS_DENIED",
            actor_id=actor.actor_id,
            persona_id=actor.persona_id,
            target_resource=f"grievance:{grievance.grievance_id}:status",
            outcome="DENIED",
            reason_code="READONLY_MUTATION_BLOCKED",
            request_id=request_id,
        )
        raise AppError(
            status_code=403,
            code="FORBIDDEN_CASE_MUTATION",
            title="Mutation Not Permitted",
            message="Your active role has read-only access and cannot modify case status.",
        )


def authorize_priority_override(
    *,
    actor: AdministratorIdentity,
    grievance: GrievanceAccessSubject,
    audit_log: InMemoryAuditLog,
    request_id: str,
) -> None:
    """Enforce explicit priority override permission separate from generic writes."""
    authorize_case_mutation(
        actor=actor,
        grievance=grievance,
        audit_log=audit_log,
        request_id=request_id,
    )
    if not actor.permissions.can_escalate_cases:
        audit_log.record(
            event_type="ACCESS_DENIED",
            actor_id=actor.actor_id,
            persona_id=actor.persona_id,
            target_resource=f"grievance:{grievance.grievance_id}:priority",
            outcome="DENIED",
            reason_code="PRIORITY_OVERRIDE_PERMISSION_REQUIRED",
            request_id=request_id,
        )
        raise AppError(
            status_code=403,
            code="FORBIDDEN_PRIORITY_OVERRIDE",
            title="Priority Override Permission Required",
            message=(
                "Manual operational priority overrides require explicit escalation/priority "
                "override authorization beyond generic case status updates."
            ),
        )


def authorize_location_mutation(
    *,
    actor: AdministratorIdentity,
    grievance: GrievanceAccessSubject,
    audit_log: InMemoryAuditLog,
    request_id: str,
) -> None:
    """Enforce explicit location-edit permission separate from generic case mutation."""
    authorize_case_mutation(
        actor=actor,
        grievance=grievance,
        audit_log=audit_log,
        request_id=request_id,
    )
    if not actor.permissions.can_edit_location:
        audit_log.record(
            event_type="ACCESS_DENIED",
            actor_id=actor.actor_id,
            persona_id=actor.persona_id,
            target_resource=f"grievance:{grievance.grievance_id}:location",
            outcome="DENIED",
            reason_code="LOCATION_EDIT_PERMISSION_REQUIRED",
            request_id=request_id,
        )
        raise AppError(
            status_code=403,
            code="FORBIDDEN_LOCATION_MUTATION",
            title="Location Edit Permission Required",
            message=(
                "Updating incident location or geographic coordinates requires explicit "
                "location-edit authorization beyond generic case mutation privileges."
            ),
        )


def authorize_location_recurrence_review(
    *,
    actor: AdministratorIdentity,
    grievance: GrievanceAccessSubject,
    audit_log: InMemoryAuditLog,
    request_id: str,
) -> None:
    """Enforce explicit permission for confirming or dismissing recurring location patterns."""
    authorize_case_mutation(
        actor=actor,
        grievance=grievance,
        audit_log=audit_log,
        request_id=request_id,
    )
    if not actor.permissions.can_review_location_recurrence:
        audit_log.record(
            event_type="ACCESS_DENIED",
            actor_id=actor.actor_id,
            persona_id=actor.persona_id,
            target_resource=f"grievance:{grievance.grievance_id}:location:recurrence-review",
            outcome="DENIED",
            reason_code="LOCATION_RECURRENCE_REVIEW_PERMISSION_REQUIRED",
            request_id=request_id,
        )
        raise AppError(
            status_code=403,
            code="FORBIDDEN_LOCATION_REVIEW",
            title="Recurrence Review Permission Required",
            message=("Reviewing recurring-location patterns requires explicit authorization."),
        )
