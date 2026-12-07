from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.grievance import CaseTimelineEvent, GrievanceDetail

AdminQueueSortByLiteral = Literal[
    "sla_due_at",
    "priority",
    "created_at",
    "updated_at",
    "status",
]
AdminQueueSortDirLiteral = Literal["asc", "desc"]
AdminSlaFilterLiteral = Literal[
    "AT_RISK_OR_BREACHED",
    "BREACHED",
    "AT_RISK",
    "ON_TRACK",
    "PAUSED",
]


class EligibleOfficerItem(BaseModel):
    """Assignable officer candidate with live workload and authorization attributes."""

    officer_id: str
    persona_id: str
    display_name: str
    role_label: str
    roles: list[str]
    department_id: str
    jurisdiction_scopes: list[str]
    sensitive_clearance: bool
    open_case_count: int
    emergency_case_count: int


class EligibleOfficersResponse(BaseModel):
    """Workload-sorted list of scope-safe eligible officers."""

    grievance_id: str | None = None
    officers: list[EligibleOfficerItem] = Field(default_factory=list)
    total: int


class GrievanceAssignmentUpdate(BaseModel):
    """Authorized administrator case assignment or unassignment request."""

    assigned_officer_id: str | None = Field(default=None, max_length=80)
    reason: str = Field(min_length=3, max_length=500)
    expected_version: int | None = None


class GrievanceAssignmentUpdateResponse(BaseModel):
    """Result of an authorized officer assignment or unassignment."""

    grievance: GrievanceDetail
    timeline_event: CaseTimelineEvent
    audit_event_id: str
