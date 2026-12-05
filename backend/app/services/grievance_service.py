from collections import Counter
from datetime import UTC, datetime
from typing import Literal

from app.core.audit import InMemoryAuditLog
from app.core.authz import (
    authorize_case_mutation,
    authorize_case_read,
)
from app.core.config_registry import BackendConfigRegistry
from app.core.errors import AppError
from app.schemas.auth import AdministratorIdentity
from app.schemas.config_engine import (
    CaseDashboardDefinitionResponse,
    DynamicFieldValuesUpdateRequest,
    GrievanceLifecycleEventRecord,
    GrievanceLifecycleResponse,
    ResolutionPredictionContract,
    WorkspaceDashboardDefinitionResponse,
)
from app.schemas.grievance import (
    CaseIntakeResponse,
    CaseTimelineEvent,
    CaseTimelineResponse,
    DepartmentOverviewResponse,
    FieldAccessStatusLiteral,
    GrievanceDetail,
    GrievanceListItem,
    GrievanceStatusUpdate,
    GrievanceStatusUpdateResponse,
    IntakeFieldVisibility,
    KnownStatusLiteral,
    OverviewCountItem,
    PaginatedGrievanceResponse,
)
from app.services.grievance_repo import (
    GrievanceRepository,
    StoredGrievance,
    VersionConflictError,
    build_lifecycle_event_id,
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


class GrievanceService:
    """Shared grievance query, overview, dynamic definition, and lifecycle service."""

    def __init__(
        self,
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

    @staticmethod
    def build_prediction_contract(item: StoredGrievance) -> ResolutionPredictionContract:
        return ResolutionPredictionContract(
            grievance_id=item.grievance_id,
            availability_status="UNAVAILABLE",
            prediction_source="NONE",
            supported_domain=False,
            estimated_remaining_duration_hours=None,
            prediction_range_hours=None,
            model_version=None,
            prediction_timestamp=datetime.now(UTC),
            uncertainty_info=None,
            sla_breach_probability=None,
            unavailable_reason=item.prediction_status.reason,
            is_demo=item.is_demo,
        )

    def _to_detail(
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
            **self._to_list_item(item).model_dump(),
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
            prediction_contract=self.build_prediction_contract(item),
            allowed_next_statuses=allowed_next,
            can_current_user_mutate=can_mutate,
            recent_timeline=recent_timeline,
        )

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
        authorized, _ = self._repo.list_authorized(actor=actor, page=1, page_size=500)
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
        rows, total = self._repo.list_authorized(
            actor=actor,
            search=search,
            domain=domain,
            status_filter=status_filter,
            priority=priority,
            emergency_only=emergency_only,
            page=page,
            page_size=page_size,
        )
        end = page * page_size
        return PaginatedGrievanceResponse(
            items=[self._to_list_item(item) for item in rows],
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

    def get_grievance_intake(
        self,
        *,
        actor: AdministratorIdentity,
        grievance_id: str,
        request_id: str,
    ) -> CaseIntakeResponse:
        item = self._require_existing(grievance_id)
        authorize_case_read(
            actor=actor,
            grievance=item,
            audit_log=self._audit_log,
            request_id=request_id,
        )

        # Field-level PII clearance strictly preserves existing persona privileges.
        can_view_sensitive = (
            actor.permissions.can_view_sensitive_fields
            and actor.sensitive_clearance
            and "ROLE_READONLY_AUDITOR" not in actor.roles
        )
        policy: Literal[
            "STANDARD_MASKED",
            "CLEARANCE_SCOPED_REVEAL",
            "RESTRICTED_SAFEGUARDED",
        ] = (
            "RESTRICTED_SAFEGUARDED"
            if item.is_restricted
            else ("CLEARANCE_SCOPED_REVEAL" if can_view_sensitive else "STANDARD_MASKED")
        )

        intake = self._repo.get_intake_by_grievance_id(item.grievance_id)
        if intake is None:
            self._audit_log.record(
                event_type="INTAKE_ACCESSED",
                actor_id=actor.actor_id,
                persona_id=actor.persona_id,
                target_resource=f"grievance:{item.grievance_id}:intake",
                outcome="SUCCESS",
                reason_code="INTAKE_RECORD_MISSING",
                request_id=request_id,
            )
            return CaseIntakeResponse(
                grievance_id=item.grievance_id,
                case_reference=item.case_reference,
                intake_available=False,
                unavailable_reason=(
                    "No immutable original citizen intake record is stored for this grievance."
                ),
                data_provenance=None,
                complainant_reference=None,
                complainant_display_name=None,
                is_identity_masked=True,
                contact_summary_masked=item.citizen_contact_masked,
                contact_authorized_detail=None,
                preferred_language=None,
                jurisdiction_id=item.jurisdiction_id,
                jurisdiction_label=item.jurisdiction_label,
                incident_location_label=item.incident_location_label,
                precise_location_label=None,
                field_masking_policy=policy,
                field_visibility=IntakeFieldVisibility(
                    complainant_identity="MASKED",
                    contact_details="MASKED",
                    precise_location="UNAVAILABLE" if can_view_sensitive else "REDACTED",
                    original_narrative="UNAVAILABLE",
                    translation="UNAVAILABLE",
                    voice_transcript="UNAVAILABLE",
                    media_reference="UNAVAILABLE",
                ),
                intake_channel=item.intake_channel,
                submitted_at=item.submitted_at,
                original_complaint_text=None,
                original_language=None,
                translated_complaint_text=None,
                translation_target_language=None,
                translation_method=None,
                voice_recording_available=False,
                voice_media_status="UNAVAILABLE",
                voice_media_stream_path=None,
                voice_recording_duration_seconds=None,
                voice_transcript_text=None,
                voice_transcript_language=None,
            )

        # 1. Complainant identity
        if can_view_sensitive and intake.complainant_display_name_fictional:
            complainant_display_name: str | None = intake.complainant_display_name_fictional
            is_identity_masked = False
            identity_vis: FieldAccessStatusLiteral = "VISIBLE"
        else:
            complainant_display_name = None
            is_identity_masked = True
            identity_vis = (
                "REDACTED" if intake.complainant_display_name_fictional else "MASKED"
            )

        # 2. Contact details
        if can_view_sensitive and intake.authorized_contact_fictional:
            contact_authorized_detail: str | None = intake.authorized_contact_fictional
            contact_vis: FieldAccessStatusLiteral = "VISIBLE"
        else:
            contact_authorized_detail = None
            contact_vis = "REDACTED" if intake.authorized_contact_fictional else "MASKED"

        # 3. Precise location
        if can_view_sensitive and intake.precise_location_fictional:
            precise_location_label: str | None = intake.precise_location_fictional
            location_vis: FieldAccessStatusLiteral = "VISIBLE"
        elif intake.precise_location_fictional:
            precise_location_label = None
            location_vis = "REDACTED"
        else:
            precise_location_label = None
            location_vis = "UNAVAILABLE"

        # 4. Original narrative & 5. Translation (narratives may themselves hold PII)
        if intake.narrative_has_sensitive_pii and not can_view_sensitive:
            original_text: str | None = intake.original_complaint_masked_text
            narrative_vis: FieldAccessStatusLiteral = (
                "MASKED" if intake.original_complaint_masked_text else "REDACTED"
            )
            if intake.translated_complaint_text:
                translated_text: str | None = intake.translated_complaint_masked_text
                translation_vis: FieldAccessStatusLiteral = (
                    "MASKED" if intake.translated_complaint_masked_text else "REDACTED"
                )
            else:
                translated_text = None
                translation_vis = "UNAVAILABLE"
        else:
            original_text = intake.original_complaint_text
            narrative_vis = "VISIBLE"
            translated_text = intake.translated_complaint_text
            translation_vis = "VISIBLE" if translated_text else "UNAVAILABLE"

        # 6. Voice transcript
        if not intake.voice_transcript_text:
            transcript_text: str | None = None
            transcript_vis: FieldAccessStatusLiteral = "UNAVAILABLE"
        elif intake.transcript_has_sensitive_pii and not can_view_sensitive:
            transcript_text = None
            transcript_vis = "REDACTED"
        else:
            transcript_text = intake.voice_transcript_text
            transcript_vis = "VISIBLE"

        # 7. Media reference & streaming path (deferred until M07 media storage infrastructure)
        media_status: Literal["UNAVAILABLE", "DEFERRED_MEDIA_INFRA"] = (
            "DEFERRED_MEDIA_INFRA" if intake.voice_recording_available else "UNAVAILABLE"
        )
        media_vis: FieldAccessStatusLiteral = (
            "DEFERRED" if intake.voice_recording_available else "UNAVAILABLE"
        )

        self._audit_log.record(
            event_type="INTAKE_ACCESSED",
            actor_id=actor.actor_id,
            persona_id=actor.persona_id,
            target_resource=f"grievance:{item.grievance_id}:intake",
            outcome="SUCCESS",
            reason_code="INTAKE_RECORD_FOUND_CLEARED"
            if can_view_sensitive
            else "INTAKE_RECORD_FOUND_MASKED",
            request_id=request_id,
        )

        return CaseIntakeResponse(
            grievance_id=item.grievance_id,
            case_reference=item.case_reference,
            intake_available=True,
            unavailable_reason=None,
            data_provenance=intake.data_provenance,
            complainant_reference=intake.complainant_reference,
            complainant_display_name=complainant_display_name,
            is_identity_masked=is_identity_masked,
            contact_summary_masked=item.citizen_contact_masked,
            contact_authorized_detail=contact_authorized_detail,
            preferred_language=intake.preferred_language,
            jurisdiction_id=item.jurisdiction_id,
            jurisdiction_label=item.jurisdiction_label,
            incident_location_label=item.incident_location_label,
            precise_location_label=precise_location_label,
            field_masking_policy=policy,
            field_visibility=IntakeFieldVisibility(
                complainant_identity=identity_vis,
                contact_details=contact_vis,
                precise_location=location_vis,
                original_narrative=narrative_vis,
                translation=translation_vis,
                voice_transcript=transcript_vis,
                media_reference=media_vis,
            ),
            intake_channel=item.intake_channel,
            submitted_at=intake.submitted_at,
            original_complaint_text=original_text,
            original_language=intake.original_language,
            translated_complaint_text=translated_text,
            translation_target_language=intake.translation_target_language,
            translation_method=intake.translation_method,
            voice_recording_available=intake.voice_recording_available,
            voice_media_status=media_status,
            voice_media_stream_path=None,
            voice_recording_duration_seconds=intake.voice_recording_duration_seconds,
            voice_transcript_text=transcript_text,
            voice_transcript_language=intake.voice_transcript_language,
        )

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

    def get_case_dashboard_definition(
        self,
        *,
        actor: AdministratorIdentity,
        grievance_id: str,
        request_id: str,
    ) -> CaseDashboardDefinitionResponse:
        item = self._require_existing(grievance_id)
        authorize_case_read(
            actor=actor,
            grievance=item,
            audit_log=self._audit_log,
            request_id=request_id,
        )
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
        return self._registry.build_authorized_case_definition(
            grievance_id=item.grievance_id,
            explicit_config_id=item.config_id,
            domain_id=item.domain_id,
            category_id=item.category_id,
            workspace_id=item.workspace_id,
            is_restricted=item.is_restricted,
            workflow_stage_id=item.workflow_stage_id,
            case_context={
                "grievance_id": item.grievance_id,
                "status": item.status,
                "priority": item.priority,
                "is_emergency": item.is_emergency,
                "dynamic_fields": filtered_fields,
            },
            actor=actor,
        )

    def get_workspace_definition(
        self,
        *,
        actor: AdministratorIdentity,
        workspace_id: str | None = None,
    ) -> WorkspaceDashboardDefinitionResponse:
        return self._registry.resolve_authorized_workspace_definition(
            actor=actor,
            requested_workspace_id=workspace_id,
        )

    def get_resolution_prediction(
        self,
        *,
        actor: AdministratorIdentity,
        grievance_id: str,
        request_id: str,
    ) -> ResolutionPredictionContract:
        item = self._require_existing(grievance_id)
        authorize_case_read(
            actor=actor,
            grievance=item,
            audit_log=self._audit_log,
            request_id=request_id,
        )
        return self.build_prediction_contract(item)

    def get_lifecycle_history(
        self,
        *,
        actor: AdministratorIdentity,
        grievance_id: str,
        request_id: str,
    ) -> GrievanceLifecycleResponse:
        item = self._require_existing(grievance_id)
        authorize_case_read(
            actor=actor,
            grievance=item,
            audit_log=self._audit_log,
            request_id=request_id,
        )
        return GrievanceLifecycleResponse(
            grievance_id=item.grievance_id,
            is_demo_record=item.is_demo,
            sla_vs_prediction_note=(
                "Lifecycle timestamps track UTC state transitions for future T00-T14 "
                "research; demo records have is_training_eligible=false and SLA policy "
                "deadlines stay strictly separate."
            ),
            events=self._repo.get_lifecycle_events(item.grievance_id),
        )

    def update_dynamic_fields(
        self,
        *,
        actor: AdministratorIdentity,
        grievance_id: str,
        payload: DynamicFieldValuesUpdateRequest,
        request_id: str,
    ) -> GrievanceDetail:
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

        resolved_cfg, _, _ = self._registry.resolve_case_config(
            explicit_config_id=item.config_id,
            domain_id=item.domain_id,
            category_id=item.category_id,
            workspace_id=item.workspace_id,
            is_restricted=item.is_restricted,
        )
        merged_values = self._registry.validate_and_extract_editable_fields(
            config=resolved_cfg,
            actor=actor,
            submitted_values=payload.values,
            current_values=item.dynamic_fields,
        )
        now = datetime.now(UTC)
        changed_keys = sorted(payload.values.keys())
        timeline_event = CaseTimelineEvent(
            event_id=build_timeline_event_id(),
            grievance_id=item.grievance_id,
            event_type="DYNAMIC_FIELDS_UPDATED",
            title="Case telemetry fields updated",
            description=f"Updated schema fields: {', '.join(changed_keys) or 'none'}.",
            actor_id=actor.actor_id,
            actor_name=actor.display_name,
            actor_role=actor.roles[0] if actor.roles else actor.role_label,
            created_at=now,
            metadata={"updated_fields": ",".join(changed_keys)},
        )
        try:
            updated_item = self._repo.update_dynamic_fields(
                grievance_id=item.grievance_id,
                dynamic_fields=merged_values,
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
        self._audit_log.record(
            event_type="DYNAMIC_FIELDS_UPDATED",
            actor_id=actor.actor_id,
            persona_id=actor.persona_id,
            target_resource=f"grievance:{item.grievance_id}",
            outcome="SUCCESS",
            reason_code="VALIDATED_DYNAMIC_FIELDS_SAVED",
            request_id=request_id,
        )
        return self._to_detail(actor, updated_item)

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
        event_kind = (
            "RESOLUTION_PROPOSED"
            if payload.new_status == "RESOLVED"
            else "VERIFIED_CLOSURE"
            if payload.new_status == "CLOSED"
            else "REOPENED"
            if payload.new_status == "REOPENED"
            else "STATUS_TRANSITION"
        )
        lifecycle_event = GrievanceLifecycleEventRecord(
            lifecycle_event_id=build_lifecycle_event_id(),
            grievance_id=item.grievance_id,
            event_kind=event_kind,
            case_status_at_observation=payload.new_status,
            workflow_stage_id=item.workflow_stage_id,
            occurred_at=now,
            observed_at=now,
            actor_id=actor.actor_id,
            actor_role=actor.roles[0] if actor.roles else actor.role_label,
            provenance="DEMO_SIMULATION" if item.is_demo else "OPERATIONAL",
            is_training_eligible=not item.is_demo,
            notes=reason_clean,
        )
        try:
            updated_item = self._repo.update_status(
                grievance_id=item.grievance_id,
                new_status=payload.new_status,
                updated_at=now,
                event=timeline_event,
                lifecycle_event=lifecycle_event,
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
