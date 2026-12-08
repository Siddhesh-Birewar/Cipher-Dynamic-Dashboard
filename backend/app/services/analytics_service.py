"""M20 Case Analytics service computing deterministic metrics from live records."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from app.core.audit import AuditEventRecord, InMemoryAuditLog
from app.core.authz import authorize_case_read
from app.core.config import Settings
from app.core.errors import AppError
from app.schemas.analytics_reports import (
    CaseAnalyticsResponse,
    CaseCompletenessAnalyticsModel,
    CaseInvestigationTimeAnalyticsModel,
    CaseRelatedAnalyticsModel,
    CaseWorkflowProgressAnalyticsModel,
    CompletenessCategoryBreakdownModel,
    DeterministicRiskIndicatorModel,
    DurationStageEntryModel,
    FieldApplicabilityStatusLiteral,
    FieldCompletenessDetailModel,
    RelatedGrievanceSummaryItemModel,
    RiskSeverityLiteral,
    WorkflowProgressStageBreakdownModel,
)
from app.schemas.auth import AdministratorIdentity
from app.services.case_historical_duplicate_service import CaseHistoricalDuplicateService
from app.services.communication_service import CommunicationService
from app.services.communication_store import AuditRecordRequest
from app.services.evidence_service import EvidenceService
from app.services.grievance_repo import GrievanceRepository, StoredGrievance
from app.services.grievance_service import GrievanceService
from app.services.location_service import LocationService
from app.services.sla_service import SlaMonitoringService
from app.services.workflow_service import InvestigationWorkflowService

_CLOSED_STATUSES = {"RESOLVED", "CLOSED"}


def _ensure_utc(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def _is_populated_value(value: Any) -> bool:
    if value is None:
        return False
    if isinstance(value, str):
        return bool(value.strip())
    if isinstance(value, (list, dict, tuple, set)):
        return len(value) > 0
    return True


def _merge_intervals(
    intervals: list[tuple[datetime, datetime]],
) -> list[tuple[datetime, datetime]]:
    if not intervals:
        return []
    ordered = sorted(intervals, key=lambda pair: (pair[0], pair[1]))
    merged: list[tuple[datetime, datetime]] = [ordered[0]]
    for start, end in ordered[1:]:
        prev_start, prev_end = merged[-1]
        if start <= prev_end:
            merged[-1] = (prev_start, max(prev_end, end))
        else:
            merged.append((start, end))
    return merged


def _duration_hours(
    *,
    start: datetime | None,
    end: datetime | None,
    label: str,
    anomalies: list[str],
) -> float | None:
    if start is None or end is None:
        return None
    s_utc = _ensure_utc(start)
    e_utc = _ensure_utc(end)
    assert s_utc is not None and e_utc is not None
    raw_seconds = (e_utc - s_utc).total_seconds()
    if raw_seconds < 0:
        anomalies.append(
            f"Clock anomaly on '{label}': end timestamp precedes start timestamp; "
            "duration clamped to 0.0 hours."
        )
        return 0.0
    return round(raw_seconds / 3600.0, 2)


def _max_risk_severity(
    indicators: list[DeterministicRiskIndicatorModel],
) -> RiskSeverityLiteral:
    rank: dict[RiskSeverityLiteral, int] = {
        "LOW": 0,
        "MODERATE": 1,
        "HIGH": 2,
        "CRITICAL": 3,
    }
    best: RiskSeverityLiteral = "LOW"
    for item in indicators:
        if item.triggered and rank[item.severity] > rank[best]:
            best = item.severity
    return best


class CaseAnalyticsService:
    """Computes M20 completeness, investigation timing, workflow progress, risk, and links."""

    def __init__(
        self,
        *,
        settings: Settings,
        repo: GrievanceRepository,
        grievance_service: GrievanceService,
        audit_log: InMemoryAuditLog,
        sla_service: SlaMonitoringService,
        workflow_service: InvestigationWorkflowService,
        communication_service: CommunicationService,
        evidence_service: EvidenceService,
        location_service: LocationService,
        historical_duplicate_service: CaseHistoricalDuplicateService,
    ) -> None:
        self._settings = settings
        self._repo = repo
        self._grievance_service = grievance_service
        self._audit_log = audit_log
        self._sla_service = sla_service
        self._workflow_service = workflow_service
        self._communication_service = communication_service
        self._evidence_service = evidence_service
        self._location_service = location_service
        self._historical_duplicate_service = historical_duplicate_service

    def _require_authorized_case(
        self,
        *,
        actor: AdministratorIdentity,
        grievance_id: str,
        request_id: str,
    ) -> StoredGrievance:
        item = self._repo.get_by_id(grievance_id)
        if item is None:
            raise AppError(
                status_code=404,
                code="CASE_NOT_FOUND",
                title="Case Not Found",
                message=f"Grievance '{grievance_id}' was not found.",
            )
        authorize_case_read(
            actor=actor,
            grievance=item,
            audit_log=self._audit_log,
            request_id=request_id,
        )
        return item

    def _record_audit(
        self,
        *,
        actor: AdministratorIdentity,
        grievance_id: str,
        event_type: str,
        outcome: str,
        target_resource: str,
        reason: str,
        request_id: str,
        updated_value: dict[str, Any] | None = None,
    ) -> None:
        now_utc = datetime.now(UTC)
        entry: AuditEventRecord = self._audit_log.build_entry(
            event_type=event_type,  # type: ignore[arg-type]
            actor_id=actor.actor_id,
            persona_id=actor.persona_id,
            target_resource=target_resource,
            outcome=outcome,  # type: ignore[arg-type]
            reason_code=reason,
            request_id=request_id,
        )
        store = self._communication_service._store
        store.record_standalone_audit(
            audit_entry=entry,
            case_audit=AuditRecordRequest(
                grievance_id=grievance_id,
                event_type=event_type,
                outcome="DENIED" if outcome == "DENIED" else "SUCCESS",
                actor_id=actor.actor_id,
                actor_role=actor.role_label,
                target_resource=target_resource,
                previous_value={},
                updated_value=updated_value or {},
                reason=reason,
                correlation_id=request_id,
                relevant_record_version=None,
                source_provenance="B09_ANALYTICS_REPORTS",
                created_at=now_utc,
            ),
        )
        self._audit_log.append_committed_entry(entry)

    def _compute_completeness(
        self,
        *,
        actor: AdministratorIdentity,
        item: StoredGrievance,
        request_id: str,
        workflow_resp: Any,
        location_resp: Any,
        evidence_resp: Any,
        ai_resp: Any,
    ) -> CaseCompletenessAnalyticsModel:
        dashboard_def = self._grievance_service.get_case_dashboard_definition(
            actor=actor,
            grievance_id=item.grievance_id,
            request_id=request_id,
        )
        intake = self._repo.get_intake_by_grievance_id(item.grievance_id)
        can_view_sensitive = (
            actor.permissions.can_view_sensitive_fields
            and actor.sensitive_clearance
            and "ROLE_READONLY_AUDITOR" not in actor.roles
        )

        details: list[FieldCompletenessDetailModel] = []

        # 1. Dynamic category-specific fields from resolved configuration
        for section in dashboard_def.sections:
            for field_desc in section.fields:
                raw_val = item.dynamic_fields.get(field_desc.field_id)
                if not section.currently_visible or not field_desc.currently_visible:
                    status: FieldApplicabilityStatusLiteral = "NOT_APPLICABLE"
                    counts = False
                    note = "Condition does not apply to current case category or state."
                elif field_desc.is_masked_for_current_user or (
                    item.is_restricted
                    and field_desc.sensitivity_level == "RESTRICTED"
                    and not can_view_sensitive
                ):
                    status = "RESTRICTED"
                    counts = False
                    note = "Excluded from completeness denominator due to clearance policy."
                elif _is_populated_value(raw_val):
                    status = "POPULATED"
                    counts = True
                    note = None
                else:
                    status = "MISSING"
                    counts = True
                    note = None

                details.append(
                    FieldCompletenessDetailModel(
                        field_key=f"dynamic:{field_desc.field_id}",
                        label=field_desc.label,
                        section="config_fields",
                        required=field_desc.required,
                        status=status,
                        counts_toward_denominator=counts,
                        note=note,
                    )
                )

        # 2. Intake & spatial core metadata (never penalizing anonymous / restricted cases)
        if intake is None:
            details.append(
                FieldCompletenessDetailModel(
                    field_key="intake:original_narrative",
                    label="Original Citizen Narrative",
                    section="intake_record",
                    required=True,
                    status="UNAVAILABLE",
                    counts_toward_denominator=False,
                    note="Immutable intake record absent for this legacy or seeded item.",
                )
            )
            details.append(
                FieldCompletenessDetailModel(
                    field_key="intake:preferred_language",
                    label="Citizen Preferred Language",
                    section="intake_record",
                    required=False,
                    status="UNAVAILABLE",
                    counts_toward_denominator=False,
                    note="Unavailable without intake record.",
                )
            )
        else:
            details.append(
                FieldCompletenessDetailModel(
                    field_key="intake:original_narrative",
                    label="Original Citizen Narrative",
                    section="intake_record",
                    required=True,
                    status=(
                        "POPULATED"
                        if _is_populated_value(intake.original_complaint_text)
                        else "MISSING"
                    ),
                    counts_toward_denominator=True,
                )
            )
            details.append(
                FieldCompletenessDetailModel(
                    field_key="intake:preferred_language",
                    label="Citizen Preferred Language",
                    section="intake_record",
                    required=False,
                    status=(
                        "POPULATED"
                        if _is_populated_value(
                            intake.preferred_language or intake.original_language
                        )
                        else "MISSING"
                    ),
                    counts_toward_denominator=True,
                )
            )
            # Anonymous complainants legitimately omit named identity without penalty
            is_anonymous = item.citizen_contact_masked.lower().startswith("anon") or (
                intake.complainant_display_name_fictional is None and item.is_restricted
            )
            if item.is_restricted and not can_view_sensitive:
                id_status: FieldApplicabilityStatusLiteral = "RESTRICTED"
                id_counts = False
                id_note: str | None = "Safeguarded identity excluded from denominator."
            elif is_anonymous:
                id_status = "NOT_APPLICABLE"
                id_counts = False
                id_note = "Anonymous intake excluded without penalty."
            else:
                id_status = (
                    "POPULATED"
                    if _is_populated_value(intake.complainant_display_name_fictional)
                    else "MISSING"
                )
                id_counts = True
                id_note = None
            details.append(
                FieldCompletenessDetailModel(
                    field_key="intake:complainant_identity",
                    label="Complainant Identity Reference",
                    section="intake_record",
                    required=False,
                    status=id_status,
                    counts_toward_denominator=id_counts,
                    note=id_note,
                )
            )

        # Online-only incidents treat physical coordinates as NOT_APPLICABLE
        loc_online = getattr(location_resp.location_summary, "is_online_only", False)
        if location_resp.availability_status != "AVAILABLE":
            details.append(
                FieldCompletenessDetailModel(
                    field_key="location:coordinates",
                    label="Verified Incident Coordinates",
                    section="location_record",
                    required=False,
                    status="UNAVAILABLE",
                    counts_toward_denominator=False,
                    note="Location intelligence record unavailable.",
                )
            )
        elif loc_online:
            details.append(
                FieldCompletenessDetailModel(
                    field_key="location:coordinates",
                    label="Verified Incident Coordinates",
                    section="location_record",
                    required=False,
                    status="NOT_APPLICABLE",
                    counts_toward_denominator=False,
                    note="Online-only incident does not require physical coordinates.",
                )
            )
        else:
            has_coords = (
                location_resp.coordinates.latitude is not None
                and location_resp.coordinates.longitude is not None
            )
            details.append(
                FieldCompletenessDetailModel(
                    field_key="location:coordinates",
                    label="Verified Incident Coordinates",
                    section="location_record",
                    required=False,
                    status="POPULATED" if has_coords else "MISSING",
                    counts_toward_denominator=True,
                )
            )

        # 3. Operational Investigation Coverage (clean evidence, officer assignment, AI review)
        details.append(
            FieldCompletenessDetailModel(
                field_key="ops:assigned_officer",
                label="Assigned Investigation Officer",
                section="operational_records",
                required=item.status != "SUBMITTED",
                status="POPULATED"
                if _is_populated_value(item.assigned_officer_id)
                else "MISSING",
                counts_toward_denominator=True,
            )
        )
        clean_evidence = [
            ev
            for ev in getattr(evidence_resp, "items", [])
            if ev.quarantine_state == "RELEASED" and ev.scan_status == "CLEAN"
        ]
        if evidence_resp.availability_status == "RESTRICTED_REDACTION":
            details.append(
                FieldCompletenessDetailModel(
                    field_key="ops:clean_evidence",
                    label="Verified Clean Evidence Attachments",
                    section="operational_records",
                    required=False,
                    status="RESTRICTED",
                    counts_toward_denominator=False,
                    note="Evidence metadata restricted for current caller.",
                )
            )
        else:
            details.append(
                FieldCompletenessDetailModel(
                    field_key="ops:clean_evidence",
                    label="Verified Clean Evidence Attachments",
                    section="operational_records",
                    required=False,
                    status="POPULATED" if clean_evidence else "MISSING",
                    counts_toward_denominator=True,
                )
            )

        ai_avail = getattr(ai_resp, "availability_status", "UNAVAILABLE")
        if ai_avail == "UNAVAILABLE":
            details.append(
                FieldCompletenessDetailModel(
                    field_key="ops:ai_summary",
                    label="Structured Case Extraction / Summary",
                    section="operational_records",
                    required=False,
                    status="UNAVAILABLE",
                    counts_toward_denominator=False,
                    note="AI assessment not yet generated or unavailable.",
                )
            )
        else:
            details.append(
                FieldCompletenessDetailModel(
                    field_key="ops:ai_summary",
                    label="Structured Case Extraction / Summary",
                    section="operational_records",
                    required=False,
                    status="POPULATED"
                    if _is_populated_value(ai_resp.summary_text)
                    else "MISSING",
                    counts_toward_denominator=True,
                )
            )

        applicable = [d for d in details if d.counts_toward_denominator]
        populated = [d for d in applicable if d.status == "POPULATED"]
        missing = [d for d in applicable if d.status == "MISSING"]
        req_app = [d for d in applicable if d.required]
        req_pop = [d for d in req_app if d.status == "POPULATED"]

        buckets_meta = [
            ("config_fields", "Category Configuration Fields"),
            ("intake_record", "Citizen Intake & Identity"),
            ("location_record", "Spatial & Jurisdiction Metadata"),
            ("operational_records", "Operational Investigation Records"),
        ]
        by_category: list[CompletenessCategoryBreakdownModel] = []
        for b_key, b_label in buckets_meta:
            b_items = [d for d in details if d.section == b_key]
            b_app = [d for d in b_items if d.counts_toward_denominator]
            b_pop = [d for d in b_app if d.status == "POPULATED"]
            b_mis = [d for d in b_app if d.status == "MISSING"]
            b_exc = [d for d in b_items if not d.counts_toward_denominator]
            pct = round((len(b_pop) / len(b_app)) * 100.0, 1) if b_app else None
            by_category.append(
                CompletenessCategoryBreakdownModel(
                    bucket_key=b_key,
                    label=b_label,
                    applicable_count=len(b_app),
                    populated_count=len(b_pop),
                    missing_count=len(b_mis),
                    excluded_count=len(b_exc),
                    completeness_pct=pct,
                )
            )

        overall_pct = (
            round((len(populated) / len(applicable)) * 100.0, 1) if applicable else None
        )
        req_pct = round((len(req_pop) / len(req_app)) * 100.0, 1) if req_app else None

        return CaseCompletenessAnalyticsModel(
            applicable_fields_count=len(applicable),
            populated_fields_count=len(populated),
            missing_fields_count=len(missing),
            excluded_not_applicable_count=sum(
                1 for d in details if d.status == "NOT_APPLICABLE"
            ),
            excluded_restricted_count=sum(1 for d in details if d.status == "RESTRICTED"),
            excluded_unavailable_count=sum(1 for d in details if d.status == "UNAVAILABLE"),
            overall_completeness_pct=overall_pct,
            required_applicable_count=len(req_app),
            required_populated_count=len(req_pop),
            required_completeness_pct=req_pct,
            missing_required_labels=[d.label for d in missing if d.required],
            by_category=by_category,
            field_details=details,
            completeness_vs_progress_note=(
                f"Case data completeness measures populated applicable fields "
                f"({len(populated)}/{len(applicable)}), whereas workflow progress "
                f"measures stage/task advancement ({workflow_resp.progress_pct:.1f}%)."
            ),
        )

    def _compute_investigation_time(
        self,
        *,
        item: StoredGrievance,
        sla_resp: Any,
        now_utc: datetime,
    ) -> CaseInvestigationTimeAnalyticsModel:
        anomalies: list[str] = []
        missing_ts: list[str] = []

        submitted_at = _ensure_utc(item.submitted_at)
        first_assigned_at = _ensure_utc(item.first_assigned_at)
        first_resolved_at = _ensure_utc(item.first_resolved_at)
        verified_closed_at = _ensure_utc(item.verified_closed_at)
        reopened_at = _ensure_utc(item.reopened_at)

        if first_assigned_at is None:
            missing_ts.append("first_assigned_at")
        if first_resolved_at is None:
            missing_ts.append("first_resolved_at")
        if verified_closed_at is None and item.status in _CLOSED_STATUSES:
            missing_ts.append("verified_closed_at")

        is_closed = item.status in _CLOSED_STATUSES
        effective_end = (
            (verified_closed_at or first_resolved_at or now_utc) if is_closed else now_utc
        )

        total_elapsed = _duration_hours(
            start=submitted_at,
            end=effective_end,
            label="total_calendar_elapsed_hours",
            anomalies=anomalies,
        )
        t_assign = _duration_hours(
            start=submitted_at,
            end=first_assigned_at,
            label="time_to_first_assignment_hours",
            anomalies=anomalies,
        )
        t_resolve = _duration_hours(
            start=submitted_at,
            end=first_resolved_at,
            label="time_to_first_resolution_hours",
            anomalies=anomalies,
        )

        lifecycle_events = sorted(
            self._repo.get_lifecycle_events(item.grievance_id),
            key=lambda ev: _ensure_utc(ev.occurred_at) or now_utc,
        )
        reopening_cycles = sum(
            1
            for ev in lifecycle_events
            if ev.case_status_at_observation == "REOPENED" or ev.event_kind == "REOPENED"
        )
        if reopened_at is not None and reopening_cycles == 0:
            reopening_cycles = 1
        is_reopened = reopening_cycles > 0

        # Merge intervals per status so concurrent/re-entered stages never double-count
        raw_intervals_by_status: dict[str, list[tuple[datetime, datetime]]] = {}
        current_status = "SUBMITTED"
        cursor_time = submitted_at or now_utc
        for ev in lifecycle_events:
            ev_time = _ensure_utc(ev.occurred_at) or cursor_time
            ev_status = ev.case_status_at_observation
            if ev_status and ev_status != current_status:
                if ev_time < cursor_time:
                    anomalies.append(
                        f"Status transition to '{ev_status}' occurred before previous "
                        "stage timestamp; interval clamped to 0.0h."
                    )
                else:
                    raw_intervals_by_status.setdefault(current_status, []).append(
                        (cursor_time, ev_time)
                    )
                    cursor_time = ev_time
                current_status = ev_status

        if effective_end < cursor_time:
            anomalies.append(
                f"Current status '{current_status}' interval end precedes transition time; "
                "clamped to 0.0h."
            )
        else:
            raw_intervals_by_status.setdefault(item.status, []).append(
                (cursor_time, effective_end)
            )

        stage_labels = {
            "SUBMITTED": "Submitted / Intake Queue",
            "TRIAGE": "Initial Triage & Classification",
            "IN_REVIEW": "Initial Review & Assignment",
            "CLARIFICATION_REQUESTED": "Awaiting Citizen Clarification",
            "ASSIGNED": "Assigned Investigation",
            "ESCALATED": "Escalated Review",
            "RESOLVED": "Substantive Resolution Proposed",
            "REOPENED": "Reopened Investigation Cycle",
            "CLOSED": "Verified Closure",
        }
        stage_durations: list[DurationStageEntryModel] = []
        for s_key, intervals in raw_intervals_by_status.items():
            merged = _merge_intervals(intervals)
            hrs = round(
                sum(max(0.0, (e - s).total_seconds()) / 3600.0 for s, e in merged),
                2,
            )
            stage_durations.append(
                DurationStageEntryModel(
                    stage_key=s_key,
                    label=stage_labels.get(s_key, s_key.replace("_", " ").title()),
                    duration_hours=hrs,
                    interval_count=len(merged),
                    is_current=(s_key == item.status and not is_closed),
                    has_missing_timestamps=False,
                )
            )

        sla_paused = float(getattr(sla_resp, "total_paused_hours", 0.0) or 0.0)
        active_hours = (
            max(0.0, round(total_elapsed - sla_paused, 2))
            if total_elapsed is not None
            else None
        )

        return CaseInvestigationTimeAnalyticsModel(
            submitted_at=submitted_at,
            first_assigned_at=first_assigned_at,
            first_resolved_at=first_resolved_at,
            verified_closed_at=verified_closed_at,
            reopened_at=reopened_at,
            computed_at=now_utc,
            is_closed=is_closed,
            is_reopened=is_reopened,
            reopening_cycles=reopening_cycles,
            total_calendar_elapsed_hours=total_elapsed,
            time_to_first_assignment_hours=t_assign,
            time_to_first_resolution_hours=t_resolve,
            sla_paused_hours=round(sla_paused, 2),
            active_investigation_hours=active_hours,
            sla_elapsed_hours=getattr(sla_resp, "elapsed_hours", None),
            sla_remaining_hours=getattr(sla_resp, "remaining_hours", None),
            sla_overdue_hours=float(getattr(sla_resp, "overdue_hours", 0.0) or 0.0),
            sla_state=str(getattr(sla_resp, "sla_state", "UNAVAILABLE")),
            clock_anomaly_detected=bool(anomalies),
            clock_anomaly_notes=anomalies,
            missing_timestamp_fields=missing_ts,
            stage_durations=stage_durations,
            timing_basis_note=(
                "Calendar elapsed hours measure wall-clock time since submission; active "
                "hours subtract verified SLA pause hours; overlapping intervals are merged "
                "and negative skews are clamped to 0.0h."
            ),
        )

    def _compute_workflow_progress(
        self,
        *,
        workflow_resp: Any,
        comm_resp: Any,
    ) -> CaseWorkflowProgressAnalyticsModel:
        stages = list(workflow_resp.stages)
        tasks = list(workflow_resp.tasks)
        breakdown: list[WorkflowProgressStageBreakdownModel] = []
        for st in stages:
            st_tasks = [t for t in tasks if t.workflow_stage_id == st.stage_id]
            breakdown.append(
                WorkflowProgressStageBreakdownModel(
                    stage_id=st.stage_id,
                    label=st.label,
                    order=st.order,
                    required=st.required,
                    is_current=st.is_current,
                    is_completed=st.is_completed,
                    checkpoint_approved=st.checkpoint_approved,
                    total_tasks=len(st_tasks),
                    completed_tasks=sum(1 for t in st_tasks if t.status == "COMPLETED"),
                )
            )

        open_info = sum(
            1
            for m in comm_resp.messages
            if m.message_kind == "INFO_REQUEST"
            and not any(r.reply_to_message_id == m.message_id for r in comm_resp.messages)
        )
        unreviewed_resp = sum(
            1
            for m in comm_resp.messages
            if m.direction == "INBOUND_CITIZEN" and m.review_status == "PENDING_REVIEW"
        )
        return CaseWorkflowProgressAnalyticsModel(
            workflow_id=workflow_resp.workflow_id,
            workflow_label=workflow_resp.workflow_label,
            workflow_provenance=workflow_resp.workflow_provenance,
            current_stage_id=workflow_resp.current_stage_id,
            overall_progress_pct=round(float(workflow_resp.progress_pct), 1),
            required_stages_total=sum(1 for st in stages if st.required),
            required_stages_completed=sum(
                1 for st in stages if st.required and st.is_completed
            ),
            total_tasks=len(tasks),
            completed_tasks=sum(1 for t in tasks if t.status == "COMPLETED"),
            pending_tasks=sum(1 for t in tasks if t.status == "PENDING"),
            in_progress_tasks=sum(1 for t in tasks if t.status == "IN_PROGRESS"),
            cancelled_tasks=sum(1 for t in tasks if t.status == "CANCELLED"),
            open_coordination_requests=sum(
                1 for c in workflow_resp.coordination_requests if c.status == "OPEN"
            ),
            open_info_requests=open_info,
            unreviewed_citizen_responses=unreviewed_resp,
            total_notes=len(workflow_resp.notes),
            pending_recommendations=sum(
                1 for r in workflow_resp.recommendations if r.review_decision is None
            ),
            resolution_proposals_count=len(workflow_resp.resolution_proposals),
            stage_breakdown=breakdown,
        )

    def _compute_related_grievances(
        self,
        *,
        actor: AdministratorIdentity,
        grievance_id: str,
        request_id: str,
        location_resp: Any,
    ) -> CaseRelatedAnalyticsModel:
        dup_resp = self._historical_duplicate_service.get_duplicate_candidates(
            actor=actor,
            grievance_id=grievance_id,
            request_id=request_id,
        )
        hist_resp = self._historical_duplicate_service.get_historical_cases(
            actor=actor,
            grievance_id=grievance_id,
            request_id=request_id,
        )
        items: list[RelatedGrievanceSummaryItemModel] = []
        seen_ids: set[str] = set()
        confirmed_count = 0

        for cand in dup_resp.candidates:
            if cand.relationship_type == "CONFIRMED_DUPLICATE":
                confirmed_count += 1
            seen_ids.add(cand.target_grievance_id)
            items.append(
                RelatedGrievanceSummaryItemModel(
                    grievance_id=cand.target_grievance_id,
                    case_reference=cand.target_case_reference,
                    relationship_kind="DUPLICATE_CANDIDATE",
                    status=cand.target_status,
                    category_label=cand.target_category_label,
                    jurisdiction_label=cand.target_jurisdiction_id,
                    similarity_or_distance_note=f"Status: {cand.relationship_type}",
                    review_decision=cand.review_status,
                )
            )

        for nb in location_resp.nearby_incidents.items:
            if nb.grievance_id in seen_ids:
                continue
            seen_ids.add(nb.grievance_id)
            items.append(
                RelatedGrievanceSummaryItemModel(
                    grievance_id=nb.grievance_id,
                    case_reference=nb.case_reference,
                    relationship_kind="SPATIAL_CLUSTER_MATCH",
                    status=nb.status,
                    category_label=nb.category_label,
                    jurisdiction_label=nb.coarse_location_label,
                    similarity_or_distance_note=(
                        f"{round(nb.distance_meters)}m radius ({nb.match_basis})"
                    ),
                    review_decision=location_resp.recurrence.officer_review_status,
                )
            )

        rec_count = int(location_resp.recurrence.matched_incident_count or 0)
        op_matches = [m for m in hist_resp.matches if m.source_kind == "OPERATIONAL_CASE"]
        return CaseRelatedAnalyticsModel(
            duplicate_candidates_count=len(dup_resp.candidates),
            confirmed_duplicates_count=confirmed_count,
            historical_matches_count=len(op_matches),
            location_recurrence_count=rec_count,
            location_recurrence_status=location_resp.recurrence.status,
            hidden_restricted_excluded=True,
            corpus_isolation_notice=(
                "Only authorized operational cases visible to the caller are counted. "
                "Restricted cases outside clearance and synthetic ML corpora are excluded."
            ),
            items=items[:25],
        )

    def _compute_risk_indicators(
        self,
        *,
        item: StoredGrievance,
        completeness: CaseCompletenessAnalyticsModel,
        timing: CaseInvestigationTimeAnalyticsModel,
        progress: CaseWorkflowProgressAnalyticsModel,
        related: CaseRelatedAnalyticsModel,
        sla_resp: Any,
        workflow_resp: Any,
        evidence_resp: Any,
        now_utc: datetime,
    ) -> list[DeterministicRiskIndicatorModel]:
        sla_state = timing.sla_state
        overdue_tasks = [
            t
            for t in workflow_resp.tasks
            if t.status in ("PENDING", "IN_PROGRESS")
            and t.due_at is not None
            and _ensure_utc(t.due_at) is not None
            and _ensure_utc(t.due_at) < now_utc  # type: ignore[operator]
        ]
        open_escs = [e for e in sla_resp.escalations if e.status in ("OPEN", "ACKNOWLEDGED")]
        quarantined_or_blocked = [
            ev
            for ev in getattr(evidence_resp, "items", [])
            if ev.quarantine_state != "RELEASED" or ev.scan_status != "CLEAN"
        ]
        min_rec = self._settings.location_recurrence_min_count

        return [
            DeterministicRiskIndicatorModel(
                indicator_code="RISK_SLA_PRESSURE",
                title="SLA Deadline Pressure",
                triggered=sla_state in ("BREACHED", "AT_RISK"),
                severity=(
                    "CRITICAL"
                    if sla_state == "BREACHED"
                    else ("HIGH" if sla_state == "AT_RISK" else "LOW")
                ),
                rationale=(
                    f"SLA state is {sla_state} (overdue {timing.sla_overdue_hours:.1f}h)."
                    if sla_state in ("BREACHED", "AT_RISK")
                    else f"SLA state is {sla_state}."
                ),
                threshold_rule="Triggered when SLA state is BREACHED or AT_RISK.",
                observed_value=sla_state,
            ),
            DeterministicRiskIndicatorModel(
                indicator_code="RISK_EMERGENCY_PRIORITY",
                title="Emergency or High Priority Flag",
                triggered=item.is_emergency or item.priority in ("P1", "P2"),
                severity=(
                    "CRITICAL"
                    if (item.is_emergency or item.priority == "P1")
                    else ("HIGH" if item.priority == "P2" else "LOW")
                ),
                rationale=(f"Emergency={item.is_emergency}, priority={item.priority}."),
                threshold_rule="Triggered when is_emergency=True or priority in ('P1', 'P2').",
                observed_value=f"emergency={item.is_emergency}, priority={item.priority}",
            ),
            DeterministicRiskIndicatorModel(
                indicator_code="RISK_UNASSIGNED_ACTIVE",
                title="Unassigned Active Case",
                triggered=item.assigned_officer_id is None and not timing.is_closed,
                severity="HIGH"
                if (item.assigned_officer_id is None and not timing.is_closed)
                else "LOW",
                rationale=(
                    "Active case currently has no assigned investigating officer."
                    if item.assigned_officer_id is None and not timing.is_closed
                    else f"Officer: {item.assigned_officer_name or item.assigned_officer_id}."
                ),
                threshold_rule=(
                    "Triggered when assigned_officer_id is empty on a non-closed case."
                ),
                observed_value=str(item.assigned_officer_id or "UNASSIGNED"),
            ),
            DeterministicRiskIndicatorModel(
                indicator_code="RISK_OVERDUE_TASKS",
                title="Overdue Investigation Tasks",
                triggered=len(overdue_tasks) > 0,
                severity="HIGH" if len(overdue_tasks) > 0 else "LOW",
                rationale=f"{len(overdue_tasks)} active investigation task(s) past due_at.",
                threshold_rule=(
                    "Triggered when >= 1 pending or in-progress task has due_at < now."
                ),
                observed_value=f"{len(overdue_tasks)} overdue task(s)",
            ),
            DeterministicRiskIndicatorModel(
                indicator_code="RISK_REOPENED_CASE",
                title="Reopened Investigation Cycle",
                triggered=timing.is_reopened,
                severity="MODERATE" if timing.is_reopened else "LOW",
                rationale=(
                    f"Case has {timing.reopening_cycles} reopening cycle(s)."
                    if timing.is_reopened
                    else "Case has not been reopened."
                ),
                threshold_rule="Triggered when reopening_cycles >= 1 or reopened_at is set.",
                observed_value=f"{timing.reopening_cycles} cycle(s)",
            ),
            DeterministicRiskIndicatorModel(
                indicator_code="RISK_ESCALATION_OPEN",
                title="Open SLA Escalation Alert",
                triggered=len(open_escs) > 0,
                severity="HIGH" if len(open_escs) > 0 else "LOW",
                rationale=f"{len(open_escs)} open or acknowledged SLA escalation(s).",
                threshold_rule="Triggered when >= 1 escalation is OPEN or ACKNOWLEDGED.",
                observed_value=f"{len(open_escs)} active escalation(s)",
            ),
            DeterministicRiskIndicatorModel(
                indicator_code="RISK_CITIZEN_RESPONSE_PENDING",
                title="Unreviewed Citizen Communication",
                triggered=progress.unreviewed_citizen_responses > 0
                or progress.open_info_requests > 0,
                severity=(
                    "MODERATE"
                    if (
                        progress.unreviewed_citizen_responses > 0
                        or progress.open_info_requests > 0
                    )
                    else "LOW"
                ),
                rationale=(
                    f"{progress.unreviewed_citizen_responses} unreviewed citizen reply(ies), "
                    f"{progress.open_info_requests} awaiting info request(s)."
                ),
                threshold_rule=(
                    "Triggered when pending citizen reply > 0 or info request > 0."
                ),
                observed_value=(
                    f"{progress.unreviewed_citizen_responses} pending / "
                    f"{progress.open_info_requests} open"
                ),
            ),
            DeterministicRiskIndicatorModel(
                indicator_code="RISK_DUPLICATE_OR_CLUSTER",
                title="Recurring Incident / Duplicate Cluster",
                triggered=(
                    related.confirmed_duplicates_count > 0
                    or related.location_recurrence_count >= min_rec
                ),
                severity=(
                    "MODERATE"
                    if (
                        related.confirmed_duplicates_count > 0
                        or related.location_recurrence_count >= min_rec
                    )
                    else "LOW"
                ),
                rationale=(
                    f"Confirmed duplicates={related.confirmed_duplicates_count}, "
                    f"spatial recurrence={related.location_recurrence_count} (min {min_rec})."
                ),
                threshold_rule=(
                    f"Triggered on confirmed duplicate or >= {min_rec} nearby incidents."
                ),
                observed_value=(
                    f"{related.confirmed_duplicates_count} dup / "
                    f"{related.location_recurrence_count} nearby"
                ),
            ),
            DeterministicRiskIndicatorModel(
                indicator_code="RISK_EVIDENCE_QUARANTINE_OR_MISSING",
                title="Evidence Quarantine or Missing Proof",
                triggered=len(quarantined_or_blocked) > 0 or item.evidence_count == 0,
                severity=(
                    "HIGH"
                    if len(quarantined_or_blocked) > 0
                    else ("MODERATE" if item.evidence_count == 0 else "LOW")
                ),
                rationale=(
                    f"{len(quarantined_or_blocked)} unverified/quarantined artifact(s), "
                    f"total evidence={item.evidence_count}."
                ),
                threshold_rule=(
                    "Triggered when non-clean evidence exists or total evidence == 0."
                ),
                observed_value=(
                    f"{len(quarantined_or_blocked)} held / {item.evidence_count} total"
                ),
            ),
            DeterministicRiskIndicatorModel(
                indicator_code="RISK_LOW_COMPLETENESS_OR_CLOCK_ANOMALY",
                title="Incomplete Required Data or Clock Skew",
                triggered=(
                    (completeness.required_completeness_pct or 100.0) < 100.0
                    or timing.clock_anomaly_detected
                ),
                severity=(
                    "HIGH"
                    if timing.clock_anomaly_detected
                    else (
                        "MODERATE"
                        if (completeness.required_completeness_pct or 100.0) < 100.0
                        else "LOW"
                    )
                ),
                rationale=(
                    f"Required field completeness={completeness.required_completeness_pct}%, "
                    f"clock_anomaly={timing.clock_anomaly_detected}."
                ),
                threshold_rule=(
                    "Triggered when required completeness < 100% or skew detected."
                ),
                observed_value=(
                    f"{completeness.required_completeness_pct}% req / "
                    f"skew={timing.clock_anomaly_detected}"
                ),
            ),
        ]

    def compute_case_analytics_with_context(
        self,
        *,
        actor: AdministratorIdentity,
        grievance_id: str,
        request_id: str,
        record_audit: bool = True,
    ) -> tuple[CaseAnalyticsResponse, Any, Any, Any, Any, Any]:
        """Compute analytics and return fetched sibling module payloads for reuse."""
        item = self._require_authorized_case(
            actor=actor,
            grievance_id=grievance_id,
            request_id=request_id,
        )
        now_utc = datetime.now(UTC)

        sla_resp = self._sla_service.get_case_sla(
            actor=actor,
            grievance_id=grievance_id,
            request_id=request_id,
            emit_audit=False,
        )
        workflow_resp = self._workflow_service.get_case_workflow(
            actor=actor,
            grievance_id=grievance_id,
            request_id=request_id,
        )
        comm_resp = self._communication_service.get_communications(
            actor=actor,
            grievance_id=grievance_id,
            request_id=request_id,
        )
        evidence_resp = self._evidence_service.get_evidence_inventory(
            actor=actor,
            grievance_id=grievance_id,
            request_id=request_id,
        )
        location_resp = self._location_service.get_case_location_intelligence(
            actor=actor,
            grievance_id=grievance_id,
            request_id=request_id,
        )
        ai_resp = self._grievance_service.get_ai_intelligence(
            actor=actor,
            grievance_id=grievance_id,
            request_id=request_id,
        )

        completeness = self._compute_completeness(
            actor=actor,
            item=item,
            request_id=request_id,
            workflow_resp=workflow_resp,
            location_resp=location_resp,
            evidence_resp=evidence_resp,
            ai_resp=ai_resp,
        )
        timing = self._compute_investigation_time(
            item=item,
            sla_resp=sla_resp,
            now_utc=now_utc,
        )
        progress = self._compute_workflow_progress(
            workflow_resp=workflow_resp,
            comm_resp=comm_resp,
        )
        related = self._compute_related_grievances(
            actor=actor,
            grievance_id=grievance_id,
            request_id=request_id,
            location_resp=location_resp,
        )
        indicators = self._compute_risk_indicators(
            item=item,
            completeness=completeness,
            timing=timing,
            progress=progress,
            related=related,
            sla_resp=sla_resp,
            workflow_resp=workflow_resp,
            evidence_resp=evidence_resp,
            now_utc=now_utc,
        )

        if record_audit:
            self._record_audit(
                actor=actor,
                grievance_id=grievance_id,
                event_type="ANALYTICS_ACCESSED",
                outcome="SUCCESS",
                target_resource=f"grievance:{grievance_id}:analytics",
                reason="AUTHORIZED_CASE_ANALYTICS_READ",
                request_id=request_id,
                updated_value={
                    "active_risk_count": sum(1 for r in indicators if r.triggered),
                    "overall_completeness_pct": completeness.overall_completeness_pct,
                },
            )

        analytics = CaseAnalyticsResponse(
            grievance_id=item.grievance_id,
            case_reference=item.case_reference,
            title=item.title,
            status=item.status,
            priority=item.priority,
            severity=item.severity,
            domain_label=item.domain_label,
            category_label=item.category_label,
            is_restricted=item.is_restricted,
            is_demo=item.is_demo,
            sla_workflow_provenance_notice=(
                f"SLA policy provenance: {sla_resp.policy.policy_provenance}; "
                f"Workflow provenance: {workflow_resp.workflow_provenance}. "
                "Demonstration configs are not officially ratified SLA or SOP directives."
            ),
            completeness=completeness,
            investigation_time=timing,
            workflow_progress=progress,
            risk_indicators=indicators,
            active_risk_count=sum(1 for r in indicators if r.triggered),
            highest_risk_severity=_max_risk_severity(indicators),
            related_grievances=related,
            generated_at=now_utc,
        )
        return analytics, sla_resp, workflow_resp, comm_resp, evidence_resp, location_resp

    def get_case_analytics(
        self,
        *,
        actor: AdministratorIdentity,
        grievance_id: str,
        request_id: str,
        record_audit: bool = True,
    ) -> CaseAnalyticsResponse:
        analytics, _, _, _, _, _ = self.compute_case_analytics_with_context(
            actor=actor,
            grievance_id=grievance_id,
            request_id=request_id,
            record_audit=record_audit,
        )
        return analytics
