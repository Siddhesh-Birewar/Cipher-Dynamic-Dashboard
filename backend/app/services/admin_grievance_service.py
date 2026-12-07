from datetime import UTC, datetime

from app.core.audit import InMemoryAuditLog
from app.core.authz import authorize_case_read, can_actor_access_grievance
from app.core.config_registry import BackendConfigRegistry
from app.core.errors import AppError
from app.core.personas import (
    DEV_PERSONAS,
    PersonaDefinition,
    list_active_persona_definitions,
)
from app.schemas.admin import (
    EligibleOfficerItem,
    EligibleOfficersResponse,
    GrievanceAssignmentUpdate,
    GrievanceAssignmentUpdateResponse,
)
from app.schemas.auth import AdministratorIdentity
from app.schemas.grievance import CaseTimelineEvent, GrievanceDetail
from app.services.grievance_repo import (
    GrievanceRepository,
    StoredGrievance,
    VersionConflictError,
    build_timeline_event_id,
)
from app.services.grievance_service import ALLOWED_STATUS_TRANSITIONS, GrievanceService
from app.services.postgres_grievance_repo import PostgresGrievanceRepository

CLOSED_STATUSES = {"RESOLVED", "CLOSED"}


class AdminGrievanceService:
    """Administrator-specific workload inspection and scope-safe assignment service."""

    def __init__(
        self,
        *,
        repo: GrievanceRepository,
        audit_log: InMemoryAuditLog,
        registry: BackendConfigRegistry | None = None,
    ) -> None:
        self._repo = repo
        self._audit_log = audit_log
        if registry is None:
            from app.core.config import get_settings

            self._registry = BackendConfigRegistry(get_settings().shared_configs_dir)
        else:
            self._registry = registry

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

    @staticmethod
    def _is_assignable_persona(persona: PersonaDefinition) -> bool:
        return (
            persona.is_active
            and "ROLE_READONLY_AUDITOR" not in persona.roles
            and persona.permissions.can_view_cases
        )

    @staticmethod
    def _is_officer_within_caller_scope(
        actor: AdministratorIdentity, persona: PersonaDefinition
    ) -> bool:
        if persona.sensitive_clearance and not (
            actor.sensitive_clearance and actor.permissions.can_view_sensitive_fields
        ):
            return False
        if not (set(persona.allowed_domains) & set(actor.allowed_domains)):
            return False
        if not (set(persona.workspace_ids) & set(actor.workspace_ids)):
            return False
        return bool(
            "ALL" in actor.jurisdiction_scopes
            or "ALL" in persona.jurisdiction_scopes
            or (set(persona.jurisdiction_scopes) & set(actor.jurisdiction_scopes))
        )

    @staticmethod
    def _evaluate_officer_eligibility(
        persona: PersonaDefinition, grievance: StoredGrievance
    ) -> tuple[bool, str]:
        if not persona.is_active:
            return False, "Target officer account is inactive and cannot receive assignments."
        if "ROLE_READONLY_AUDITOR" in persona.roles:
            return False, "Read-only auditor accounts cannot be assigned to grievances."
        if grievance.is_restricted and not (
            persona.sensitive_clearance and persona.permissions.can_view_sensitive_fields
        ):
            return (
                False,
                "Target officer lacks sensitive clearance required for restricted cases.",
            )
        allowed, reason = can_actor_access_grievance(persona.to_identity(), grievance)
        if not allowed:
            return (
                False,
                "Target officer is outside case domain/category/jurisdiction scope "
                f"({reason}).",
            )
        return True, "ELIGIBLE"

    def _compute_workloads(self, officer_ids: list[str]) -> dict[str, tuple[int, int]]:
        if isinstance(self._repo, PostgresGrievanceRepository):
            return self._repo.get_officer_workloads(officer_ids)

        target_set = set(officer_ids)
        counts: dict[str, list[int]] = {oid: [0, 0] for oid in target_set}
        for item in self._repo.list_all():
            oid = item.assigned_officer_id
            if oid is None or oid not in target_set:
                continue
            if item.status in CLOSED_STATUSES:
                continue
            counts[oid][0] += 1
            if item.is_emergency:
                counts[oid][1] += 1
        return {oid: (pair[0], pair[1]) for oid, pair in counts.items()}

    def _to_grievance_detail(
        self, actor: AdministratorIdentity, item: StoredGrievance
    ) -> GrievanceDetail:
        can_mutate = (
            actor.permissions.can_update_status and "ROLE_READONLY_AUDITOR" not in actor.roles
        )
        allowed_next = ALLOWED_STATUS_TRANSITIONS.get(item.status, []) if can_mutate else []
        recent_timeline = sorted(item.timeline, key=lambda evt: evt.created_at, reverse=True)
        resolved_cfg, _, _ = self._registry.resolve_case_config(
            explicit_config_id=item.config_id,
            domain_id=item.domain_id,
            category_id=item.category_id,
            workspace_id=item.workspace_id,
            is_restricted=item.is_restricted,
        )
        filtered_fields = self._registry.filter_case_field_values(
            config=resolved_cfg,
            actor=actor,
            raw_values=item.dynamic_fields,
        )
        return GrievanceDetail(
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
            summary=item.summary,
            citizen_contact_masked=item.citizen_contact_masked,
            incident_location_label=item.incident_location_label,
            intake_channel=item.intake_channel,
            evidence_count=item.evidence_count,
            optional_fields_notes=item.optional_fields_notes,
            classification_confidence_note=item.classification_confidence_note,
            classification_status=item.classification_status,
            config_id=resolved_cfg.config_id,
            workflow_stage_id=item.workflow_stage_id,
            dynamic_fields=filtered_fields,
            is_demo=item.is_demo,
            prediction_status=item.prediction_status,
            prediction_contract=GrievanceService.build_prediction_contract(item),
            allowed_next_statuses=allowed_next,
            can_current_user_mutate=can_mutate,
            recent_timeline=recent_timeline,
        )

    def _apply_assignment(
        self,
        *,
        grievance_id: str,
        assigned_officer_id: str | None,
        assigned_officer_name: str | None,
        department_id: str | None,
        updated_at: datetime,
        event: CaseTimelineEvent,
        expected_version: int | None,
    ) -> StoredGrievance:
        if isinstance(self._repo, PostgresGrievanceRepository):
            return self._repo.update_assignment(
                grievance_id=grievance_id,
                assigned_officer_id=assigned_officer_id,
                assigned_officer_name=assigned_officer_name,
                department_id=department_id,
                updated_at=updated_at,
                event=event,
                expected_version=expected_version,
            )

        item = self._repo.get_by_id(grievance_id)
        if item is None:
            raise KeyError(grievance_id)
        if expected_version is not None and item.version != expected_version:
            raise VersionConflictError(
                f"Expected version {expected_version}, found {item.version}."
            )
        item.assigned_officer_id = assigned_officer_id
        item.assigned_officer_name = assigned_officer_name
        if department_id is not None:
            item.department_id = department_id
        if assigned_officer_id is not None and item.first_assigned_at is None:
            item.first_assigned_at = updated_at
        item.updated_at = updated_at
        item.version += 1
        item.timeline.append(event)
        return item

    def list_eligible_officers(
        self,
        *,
        actor: AdministratorIdentity,
        grievance_id: str | None,
        request_id: str,
    ) -> EligibleOfficersResponse:
        candidates: list[PersonaDefinition] = []
        active_personas = list_active_persona_definitions()

        if grievance_id is not None:
            grievance = self._require_existing(grievance_id)
            authorize_case_read(
                actor=actor,
                grievance=grievance,
                audit_log=self._audit_log,
                request_id=request_id,
            )
            for persona in active_personas:
                if not self._is_assignable_persona(persona):
                    continue
                eligible, _ = self._evaluate_officer_eligibility(persona, grievance)
                if eligible:
                    candidates.append(persona)
        else:
            for persona in active_personas:
                if not self._is_assignable_persona(persona):
                    continue
                if self._is_officer_within_caller_scope(actor, persona):
                    candidates.append(persona)

        workloads = self._compute_workloads([p.actor_id for p in candidates])
        officer_items = [
            EligibleOfficerItem(
                officer_id=persona.actor_id,
                persona_id=persona.persona_id,
                display_name=persona.display_name,
                role_label=persona.role_label,
                roles=list(persona.roles),
                department_id=persona.department_id,
                jurisdiction_scopes=list(persona.jurisdiction_scopes),
                sensitive_clearance=persona.sensitive_clearance,
                open_case_count=workloads.get(persona.actor_id, (0, 0))[0],
                emergency_case_count=workloads.get(persona.actor_id, (0, 0))[1],
            )
            for persona in candidates
        ]
        officer_items.sort(
            key=lambda o: (o.open_case_count, o.emergency_case_count, o.display_name.lower())
        )
        return EligibleOfficersResponse(
            grievance_id=grievance_id,
            officers=officer_items,
            total=len(officer_items),
        )

    @staticmethod
    def _find_persona_by_officer_identifier(identifier: str) -> PersonaDefinition | None:
        for persona in DEV_PERSONAS.values():
            if persona.actor_id == identifier or persona.persona_id == identifier:
                return persona
        return None

    def update_grievance_assignment(
        self,
        *,
        actor: AdministratorIdentity,
        grievance_id: str,
        payload: GrievanceAssignmentUpdate,
        request_id: str,
    ) -> GrievanceAssignmentUpdateResponse:
        item = self._require_existing(grievance_id)
        authorize_case_read(
            actor=actor,
            grievance=item,
            audit_log=self._audit_log,
            request_id=request_id,
        )

        if "ROLE_READONLY_AUDITOR" in actor.roles or not actor.permissions.can_assign_cases:
            self._audit_log.record(
                event_type="ACCESS_DENIED",
                actor_id=actor.actor_id,
                persona_id=actor.persona_id,
                target_resource=f"grievance:{item.grievance_id}:assignment",
                outcome="DENIED",
                reason_code="FORBIDDEN_CASE_ASSIGNMENT",
                request_id=request_id,
            )
            raise AppError(
                status_code=403,
                code="FORBIDDEN_CASE_ASSIGNMENT",
                title="Assignment Not Permitted",
                message="Your active role does not have permission to assign grievances.",
            )

        reason_clean = payload.reason.strip()
        if len(reason_clean) < 3:
            raise AppError(
                status_code=422,
                code="INVALID_ASSIGNMENT_REASON",
                title="Reason Required",
                message=(
                    "Assignment reason must contain at least 3 non-whitespace characters."
                ),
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

        new_officer_id: str | None = None
        new_officer_name: str | None = None
        new_department_id: str | None = None

        if payload.assigned_officer_id is not None:
            requested_id = payload.assigned_officer_id.strip()
            target_persona = self._find_persona_by_officer_identifier(requested_id)
            if target_persona is None:
                raise AppError(
                    status_code=422,
                    code="INVALID_TARGET_OFFICER",
                    title="Unknown Target Officer",
                    message=f"Officer '{requested_id}' does not exist.",
                )
            eligible, detail_msg = self._evaluate_officer_eligibility(target_persona, item)
            if not eligible:
                raise AppError(
                    status_code=422,
                    code="INELIGIBLE_TARGET_OFFICER",
                    title="Ineligible Target Officer",
                    message=detail_msg,
                )
            new_officer_id = target_persona.actor_id
            new_officer_name = target_persona.display_name
            new_department_id = target_persona.department_id

        now = datetime.now(UTC)
        previous_officer_id = item.assigned_officer_id or "UNASSIGNED"
        event_type = "CASE_ASSIGNED" if new_officer_id is not None else "CASE_UNASSIGNED"
        title = (
            f"Assigned to {new_officer_name}"
            if new_officer_id is not None
            else "Officer assignment cleared"
        )
        timeline_event = CaseTimelineEvent(
            event_id=build_timeline_event_id(),
            grievance_id=item.grievance_id,
            event_type=event_type,
            title=title,
            description=reason_clean,
            actor_id=actor.actor_id,
            actor_name=actor.display_name,
            actor_role=actor.roles[0] if actor.roles else actor.role_label,
            created_at=now,
            metadata={
                "previous_officer_id": previous_officer_id,
                "new_officer_id": new_officer_id or "UNASSIGNED",
                "persona_id": actor.persona_id,
            },
        )

        try:
            updated_item = self._apply_assignment(
                grievance_id=item.grievance_id,
                assigned_officer_id=new_officer_id,
                assigned_officer_name=new_officer_name,
                department_id=new_department_id,
                updated_at=now,
                event=timeline_event,
                expected_version=payload.expected_version,
            )
        except VersionConflictError as exc:
            raise AppError(
                status_code=409,
                code="VERSION_CONFLICT",
                title="Case Modified Concurrently",
                message=(
                    "The grievance was updated by another request. Refresh before retrying."
                ),
            ) from exc

        audit_entry = self._audit_log.record(
            event_type="DYNAMIC_FIELDS_UPDATED",
            actor_id=actor.actor_id,
            persona_id=actor.persona_id,
            target_resource=f"grievance:{item.grievance_id}:assignment",
            outcome="SUCCESS",
            reason_code="OFFICER_ASSIGNED" if new_officer_id else "OFFICER_UNASSIGNED",
            request_id=request_id,
        )

        return GrievanceAssignmentUpdateResponse(
            grievance=self._to_grievance_detail(actor, updated_item),
            timeline_event=timeline_event,
            audit_event_id=audit_entry.audit_id,
        )
