from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class PermissionSummary(BaseModel):
    """Explicit capability flags derived strictly on the backend from RBAC+ABAC policy."""

    can_view_cases: bool
    can_update_status: bool
    can_assign_cases: bool
    can_escalate_cases: bool
    can_view_sensitive_fields: bool
    can_export_masked: bool
    can_edit_location: bool = False
    can_review_location_recurrence: bool = False
    can_review_duplicates: bool = False
    can_manage_sla: bool = False
    can_view_research_preview: bool = False


class DevelopmentPersonaOption(BaseModel):
    """Non-secret canonical development persona option for isolated dev/test login."""

    persona_id: str
    display_name: str
    role_label: str
    roles: list[str]
    department_id: str
    department_name: str
    workspace_ids: list[str]
    allowed_domains: list[str]
    jurisdiction_scopes: list[str]
    sensitive_clearance: bool
    summary: str
    permissions: PermissionSummary
    is_active: bool


class AdministratorIdentity(BaseModel):
    """Authenticated administrator identity and attribute claims."""

    actor_id: str
    persona_id: str
    display_name: str
    role_label: str
    roles: list[str]
    department_id: str
    department_name: str
    workspace_ids: list[str]
    allowed_domains: list[str]
    allowed_categories: list[str]
    jurisdiction_scopes: list[str]
    sensitive_clearance: bool
    is_active: bool
    permissions: PermissionSummary


class DevelopmentPersonasResponse(BaseModel):
    """Available fictional development personas (disabled outside development/test)."""

    auth_mode: Literal["development", "production", "disabled"]
    dev_warning: str
    personas: list[DevelopmentPersonaOption] = Field(default_factory=list)


class LoginRequest(BaseModel):
    """Explicit development persona sign-in payload (zero client-supplied roles)."""

    persona_id: str = Field(min_length=3, max_length=64)


class AuthSessionResponse(BaseModel):
    """Active session payload returned from /auth/login and /auth/me."""

    authenticated: bool = True
    auth_mode: Literal["development", "production", "disabled"]
    session_expires_at: datetime
    csrf_token: str
    user: AdministratorIdentity
    dev_warning: str


class LogoutResponse(BaseModel):
    """Session termination confirmation payload."""

    logged_out: bool = True
    message: str
