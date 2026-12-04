from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response

from app.core.audit import InMemoryAuditLog
from app.core.authz import get_current_session, get_request_id, require_csrf
from app.core.config import Settings
from app.schemas.auth import (
    AuthSessionResponse,
    DevelopmentPersonasResponse,
    LoginRequest,
    LogoutResponse,
)
from app.services.auth import AuthService, SessionRecord

auth_router = APIRouter(prefix="/auth", tags=["Authentication"])

DEV_WARNING_TEXT = (
    "ISOLATED DEVELOPMENT AUTHENTICATION ACTIVE: Fictional demo personas only. "
    "Disabled automatically in staging and production."
)


@auth_router.get(
    "/personas",
    response_model=DevelopmentPersonasResponse,
    summary="List canonical development personas (development/test only)",
)
def get_dev_personas(request: Request) -> DevelopmentPersonasResponse:
    settings: Settings = request.app.state.settings
    auth_service: AuthService = request.app.state.auth_service
    personas = auth_service.list_personas()
    return DevelopmentPersonasResponse(
        auth_mode=settings.auth_mode,
        dev_warning=DEV_WARNING_TEXT,
        personas=personas,
    )


@auth_router.post(
    "/login",
    response_model=AuthSessionResponse,
    summary="Authenticate as a fictional development persona (development/test only)",
)
def login_dev_persona(
    payload: LoginRequest,
    request: Request,
    response: Response,
) -> AuthSessionResponse:
    settings: Settings = request.app.state.settings
    auth_service: AuthService = request.app.state.auth_service
    audit_log: InMemoryAuditLog = request.app.state.audit_log
    req_id = get_request_id(request)

    try:
        session = auth_service.login(payload.persona_id)
    except Exception:
        audit_log.record(
            event_type="LOGIN",
            actor_id=None,
            persona_id=payload.persona_id,
            target_resource="auth:dev_login",
            outcome="DENIED",
            reason_code="LOGIN_REJECTED",
            request_id=req_id,
        )
        raise

    audit_log.record(
        event_type="LOGIN",
        actor_id=session.identity.actor_id,
        persona_id=session.identity.persona_id,
        target_resource="auth:dev_login",
        outcome="SUCCESS",
        reason_code="SESSION_ISSUED",
        request_id=req_id,
    )

    is_secure = settings.env in {"staging", "production"}
    response.set_cookie(
        key=settings.session_cookie_name,
        value=session.session_id,
        httponly=True,
        secure=is_secure,
        samesite="lax",
        max_age=settings.session_ttl_seconds,
        path="/",
    )
    response.set_cookie(
        key=settings.csrf_cookie_name,
        value=session.csrf_token,
        httponly=False,
        secure=is_secure,
        samesite="lax",
        max_age=settings.session_ttl_seconds,
        path="/",
    )

    return AuthSessionResponse(
        authenticated=True,
        auth_mode=settings.auth_mode,
        session_expires_at=session.expires_at,
        csrf_token=session.csrf_token,
        user=session.identity,
        dev_warning=DEV_WARNING_TEXT,
    )


@auth_router.post(
    "/logout",
    response_model=LogoutResponse,
    summary="Terminate current administrator session",
)
def logout(
    request: Request,
    response: Response,
    session: Annotated[SessionRecord, Depends(require_csrf)],
) -> LogoutResponse:
    settings: Settings = request.app.state.settings
    auth_service: AuthService = request.app.state.auth_service
    audit_log: InMemoryAuditLog = request.app.state.audit_log
    req_id = get_request_id(request)

    auth_service.logout(session.session_id)
    audit_log.record(
        event_type="LOGOUT",
        actor_id=session.identity.actor_id,
        persona_id=session.identity.persona_id,
        target_resource="auth:session",
        outcome="SUCCESS",
        reason_code="SESSION_REVOKED",
        request_id=req_id,
    )

    response.delete_cookie(key=settings.session_cookie_name, path="/")
    response.delete_cookie(key=settings.csrf_cookie_name, path="/")
    return LogoutResponse(logged_out=True, message="Session terminated.")


@auth_router.get(
    "/me",
    response_model=AuthSessionResponse,
    summary="Resolve current authenticated administrator session",
)
def get_me(
    request: Request,
    session: Annotated[SessionRecord, Depends(get_current_session)],
) -> AuthSessionResponse:
    settings: Settings = request.app.state.settings
    return AuthSessionResponse(
        authenticated=True,
        auth_mode=settings.auth_mode,
        session_expires_at=session.expires_at,
        csrf_token=session.csrf_token,
        user=session.identity,
        dev_warning=DEV_WARNING_TEXT,
    )
