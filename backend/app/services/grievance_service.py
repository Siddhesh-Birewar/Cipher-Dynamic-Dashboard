from collections import Counter
from datetime import UTC, datetime

from app.core.audit import InMemoryAuditLog
from app.core.authz import (
    authorize_case_mutation,
    authorize_case_read,
    can_actor_access_grievance,
)
from app.core.errors import AppError
from app.schemas.auth import AdministratorIdentity
from app.schemas.grievance import (
    CaseTimelineEvent,
    CaseTimelineResponse,
    DepartmentOverviewResponse,
    GrievanceDetail,
    GrievanceListItem,
    GrievanceStatusUpdate,
    GrievanceStatusUpdateResponse,
    KnownStatusLiteral,
    OverviewCountItem,
    PaginatedGrievanceResponse,
)
from app.services.grievance_repo import (
    GrievanceRepository,
    StoredGrievance,
    build_timeline_event_id,
)

ALLOWED_STATUS_TRANSITIONS: dict[KnownStatusLiteral, list[KnownStatusLiteral]] = {
    "SUBMITTED": ["TRIAGE", "IN_REVIEW", "ASSIGNED", "ESCALATED"],
    "TRIAGE": ["IN_REVIEW", "CLARIFICATION_REQUESTED", "ASSIGNED", "ESCALATED", "CLOSED"],
    "IN_REVIEW": ["CLARIFICATION_REQUESTED", "ASSIGNED", "ESCALATED", "RESOLVED", "CLOSED"],
    "CLARIFICATION_REQUESTED": ["IN_REVIEW", "ASSIGNED", "ESCALATED", "CLOSED"],
    "ASSIGNED": ["IN_REVIEW", "CLARIFICATION_REQUESTED", "ESCALATED", "RESOLVED"],
    "ESCALATED": ["IN_REVIEW", "ASSIGNED", "RESOLVED", "CLOSED"],
    "RESOLVED": ["REOPENED", "CLOSED"],
    "REOPENED": ["IN_REVIEW", "ASSIGNED", "ESCALATED", "RESOLVED"],
    "CLOSED": ["REOPENED"],
}

DOMAIN_LABELS: dict[str, str] = {
    "CYBERCRIME": "Cybercrime",
    "WOMEN_SAFETY": "Women Safety",
    "CHILD_PROTECTION": "Child Protection",
    "PROPERTY_THEFT": "Property & Theft",
}

STATUS_LABELS: dict[str, str] = {
    "SUBMITTED": "Submitted",
    "TRIAGE": "Triage",
    "IN_REVIEW": "In Review",
    "CLARIFICATION_REQUESTED": "Clarification Requested",
    "ASSIGNED": "Assigned",
    "ESCALATED": "Escalated",
    "RESOLVED": "Resolved",
    "REOPENED": "Reopened",
    "CLOSED": "Closed",
}

PRIORITY_ORDER: dict[str, int] = {"P1": 0, "P2": 1, "P3": 2, "P4": 3}


class GrievanceService:
    """Shared grievance query, overview, detail, and status transition service."""

    def __init__(self, repo: GrievanceRepository, audit_log: InMemoryAuditLog) -> None:
        self._repo = repo
        self._audit_log = audit_log

    @staticmethod
    def _to_list_item(item: StoredGrievance) -> GrievanceListItem:
        return GrievanceListItem(
            grievance_id=item.grievance_id,
            case_reference=item.case_reference,
            title=item.title,
            domain_id=item.domain_id,
            domain_label=item.domain_label,
            category_id=item.category_id,
            category_label=item.category_label,
            workspace_id=item.workspace_id,
            status=item.status,
            priority=item.priority,
            severity=item.severity,
            is_emergency=item.is_emergency,
            is_restricted=item.is_restricted,
            jurisdiction_id=item.jurisdiction_id,
            jurisdiction_label=item.jurisdiction_label,
            department_id=item.department_id,
            assigned_officer_id=item.assigned_officer_id,
            assigned_officer_name=item.assigned_officer_name,
            sla_state=item.sla_state,
            sla_remaining_hours=item.sla_remaining_hours,
            submitted_at=item.submitted_at,
            updated_at=item.updated_at,
            version=item.version,
        )

    def _to_detail(
        self, actor: AdministratorIdentity, item: StoredGrievance
    ) -> GrievanceDetail:
        can_mutate = (
            actor.permissions.can_update_status and "ROLE_READONLY_AUDITOR" not in actor.roles
        )
        allowed_next = ALLOWED_STATUS_TRANSITIONS.get(item.status, []) if can_mutate else []
        recent_timeline = sorted(item.timeline, key=lambda evt: evt.created_at, reverse=True)
        return GrievanceDetail(
            **self._to_list_item(item).model_dump(),
            summary=item.summary,
            citizen_contact_masked=item.citizen_contact_masked,
            incident_location_label=item.incident_location_label,
            intake_channel=item.intake_channel,
            evidence_count=item.evidence_count,
            optional_fields_notes=item.optional_fields_notes,
            classification_confidence_note=item.classification_confidence_note,
            prediction_status=item.prediction_status,
            allowed_next_statuses=allowed_next,
            can_current_user_mutate=can_mutate,
            recent_timeline=recent_timeline,
        )

    def _authorized_records(self, actor: AdministratorIdentity) -> list[StoredGrievance]:
        return [
            item
            for item in self._repo.list_all()
            if can_actor_access_grievance(actor, item)[0]
        ]

    def _require_existing(self, grievance_id: str) -> StoredGrievance:
        item = self._repo.get_by_id(grievance_id)
        if item is None:
            raise AppError(
                status_code=404,
                code="CASE_NOT_FOUND",
                title="Case Not Found",
                message=f"Grievance '{grievance_id}' was not found.",
            )
        return item

    def get_overview(self, actor: AdministratorIdentity) -> DepartmentOverviewResponse:
        authorized = self._authorized_records(actor)
        domain_counts = Counter(item.domain_id for item in authorized)
        status_counts = Counter(item.status for item in authorized)

        restricted_note: str | None = None
        if not actor.sensitive_clearance:
            restricted_note = (
                "Restricted special-cell queues (Women Safety, Child Protection, Sensitive "
                "Content Review) are excluded from row-level results without clearance."
            )

        return DepartmentOverviewResponse(
            total_accessible_cases=len(authorized),
            emergency_cases=sum(1 for item in authorized if item.is_emergency),
            unassigned_cases=sum(1 for item in authorized if item.assigned_officer_id is None),
            sla_at_risk_or_breached=sum(
                1 for item in authorized if item.sla_state in {"AT_RISK", "BREACHED"}
            ),
            by_domain=[
                OverviewCountItem(
                    key=domain_id,
                    label=DOMAIN_LABELS.get(domain_id, domain_id),
                    count=count,
                )
                for domain_id, count in sorted(domain_counts.items())
            ],
            by_status=[
                OverviewCountItem(
                    key=status_id,
                    label=STATUS_LABELS.get(status_id, status_id),
                    count=count,
                )
                for status_id, count in sorted(status_counts.items())
            ],
            restricted_aggregate_note=restricted_note,
            generated_at=datetime.now(UTC),
        )

    def list_grievances(
        self,
        *,
        actor: AdministratorIdentity,
        search: str | None = None,
        domain: str | None = None,
        status_filter: str | None = None,
        priority: str | None = None,
        emergency_only: bool = False,
        page: int = 1,
        page_size: int = 20,
    ) -> PaginatedGrievanceResponse:
        # Filter strictly after RBAC+ABAC authorization so counts never leak hidden records.
        authorized = self._authorized_records(actor)
        filtered: list[StoredGrievance] = []
        search_lower = search.strip().lower() if search else ""

        for item in authorized:
            if domain and item.domain_id != domain:
                continue
            if status_filter and item.status != status_filter:
                continue
            if priority and item.priority != priority:
                continue
            if emergency_only and not item.is_emergency:
                continue
            if search_lower:
                haystack = (
                    f"{item.grievance_id} {item.title} {item.category_label} "
                    f"{item.domain_label} {item.jurisdiction_label}"
                ).lower()
                if search_lower not in haystack:
                    continue
            filtered.append(item)

        filtered.sort(
            key=lambda item: (
                not item.is_emergency,
                PRIORITY_ORDER.get(item.priority, 99),
                -item.updated_at.timestamp(),
            )
        )

        total = len(filtered)
        start = (page - 1) * page_size
        end = start + page_size
        page_items = [self._to_list_item(item) for item in filtered[start:end]]

        return PaginatedGrievanceResponse(
            items=page_items,
            total=total,
            page=page,
            page_size=page_size,
            has_next=end < total,
        )

    def get_grievance_detail(
        self,
        *,
        actor: AdministratorIdentity,
        grievance_id: str,
        request_id: str,
    ) -> GrievanceDetail:
        item = self._require_existing(grievance_id)
        authorize_case_read(
            actor=actor,
            grievance=item,
            audit_log=self._audit_log,
            request_id=request_id,
        )
        return self._to_detail(actor, item)

    def get_grievance_timeline(
        self,
        *,
        actor: AdministratorIdentity,
        grievance_id: str,
        request_id: str,
    ) -> CaseTimelineResponse:
        item = self._require_existing(grievance_id)
        authorize_case_read(
            actor=actor,
            grievance=item,
            audit_log=self._audit_log,
            request_id=request_id,
        )
        return CaseTimelineResponse(
            grievance_id=item.grievance_id,
            events=self._repo.get_timeline(item.grievance_id),
        )

    def update_grievance_status(
        self,
        *,
        actor: AdministratorIdentity,
        grievance_id: str,
        payload: GrievanceStatusUpdate,
        request_id: str,
    ) -> GrievanceStatusUpdateResponse:
        item = self._require_existing(grievance_id)
        authorize_case_mutation(
            actor=actor,
            grievance=item,
            audit_log=self._audit_log,
            request_id=request_id,
        )

        if payload.expected_version is not None and payload.expected_version != item.version:
            raise AppError(
                status_code=409,
                code="VERSION_CONFLICT",
                title="Case Modified Concurrently",
                message=(
                    "The grievance was updated by another request. Refresh before retrying."
                ),
            )

        previous_status = item.status
        allowed_next = ALLOWED_STATUS_TRANSITIONS.get(previous_status, [])
        if payload.new_status == previous_status or payload.new_status not in allowed_next:
            raise AppError(
                status_code=400,
                code="INVALID_STATUS_TRANSITION",
                title="Invalid Workflow Transition",
                message=(
                    f"Cannot transition grievance from '{previous_status}' "
                    f"to '{payload.new_status}'."
                ),
                details={
                    "current_status": previous_status,
                    "allowed_next_statuses": allowed_next,
                },
            )

        reason_clean = payload.reason.strip()
        if len(reason_clean) < 5:
            raise AppError(
                status_code=400,
                code="INVALID_TRANSITION_REASON",
                title="Reason Required",
                message=(
                    "Status change reason must contain at least 5 non-whitespace characters."
                ),
            )

        now = datetime.now(UTC)
        timeline_event = CaseTimelineEvent(
            event_id=build_timeline_event_id(),
            grievance_id=item.grievance_id,
            event_type="STATUS_CHANGED",
            title=f"Status updated: {previous_status} -> {payload.new_status}",
            description=reason_clean,
            actor_id=actor.actor_id,
            actor_name=actor.display_name,
            actor_role=actor.roles[0] if actor.roles else actor.role_label,
            created_at=now,
            metadata={
                "from_status": previous_status,
                "to_status": payload.new_status,
                "persona_id": actor.persona_id,
            },
        )
        updated_item = self._repo.update_status(
            grievance_id=item.grievance_id,
            new_status=payload.new_status,
            updated_at=now,
            event=timeline_event,
        )
        audit_entry = self._audit_log.record(
            event_type="STATUS_CHANGED",
            actor_id=actor.actor_id,
            persona_id=actor.persona_id,
            target_resource=f"grievance:{item.grievance_id}",
            outcome="SUCCESS",
            reason_code=f"{previous_status}_TO_{payload.new_status}",
            request_id=request_id,
        )

        return GrievanceStatusUpdateResponse(
            grievance=self._to_detail(actor, updated_item),
            timeline_event=timeline_event,
            audit_event_id=audit_entry.audit_id,
        )
