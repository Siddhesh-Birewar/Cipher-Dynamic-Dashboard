"""M21 Secure Report Generation, Redaction, PDF Rendering & Bounded CSV/JSON Export."""

from __future__ import annotations

import csv
import io
import uuid
from datetime import UTC, datetime
from typing import Any

from app.core.audit import AuditEventRecord, InMemoryAuditLog
from app.core.authz import authorize_case_read
from app.core.config import Settings
from app.core.errors import AppError
from app.schemas.analytics_reports import (
    CaseReportPreviewResponse,
    ExportGenerateRequest,
    RedactionProfileLiteral,
    ReportGenerateRequest,
    ReportProvenanceBannerModel,
    ReportSectionModel,
    ReportTableModel,
    ReportTypeLiteral,
)
from app.schemas.auth import AdministratorIdentity
from app.services.analytics_service import CaseAnalyticsService, _ensure_utc
from app.services.communication_service import CommunicationService
from app.services.communication_store import AuditRecordRequest
from app.services.evidence_service import EvidenceService
from app.services.grievance_repo import GrievanceRepository, StoredGrievance
from app.services.grievance_service import GrievanceService
from app.services.location_service import LocationService
from app.services.pdf_renderer import render_case_report_pdf
from app.services.sla_service import SlaMonitoringService
from app.services.workflow_service import InvestigationWorkflowService

_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")

_REPORT_TITLES: dict[ReportTypeLiteral, str] = {
    "CASE_SUMMARY": "Case Executive & Analytics Summary Report",
    "DETAILED_INVESTIGATION": "Detailed Case Investigation Dossier",
    "INVESTIGATION_HISTORY": "Chronological Investigation & Audit History Report",
    "EVIDENCE_INVENTORY": "Verified Clean Evidence Inventory & Integrity Report",
    "RESOLUTION_SUMMARY": "Case Resolution & Closure Summary Report",
}


def _fmt_utc_iso(value: datetime | None, fallback: str = "") -> str:
    dt = _ensure_utc(value)
    return dt.isoformat() if dt is not None else fallback


def _fmt_utc_short(value: datetime | None) -> str:
    dt = _ensure_utc(value)
    return dt.strftime("%Y-%m-%d %H:%M UTC") if dt is not None else "N/A"


def neutralize_csv_cell(value: Any) -> str:
    """Neutralize spreadsheet formula injection vectors on every exported CSV cell."""
    if value is None:
        return ""
    text = str(value).replace("\r\n", "\n").replace("\r", "\n")
    if text and (text[0] in _FORMULA_PREFIXES or text.lstrip()[:1] in ("=", "+", "-", "@")):
        return f"'{text}"
    return text


def serialize_report_to_csv(report: CaseReportPreviewResponse) -> bytes:
    """Serialize a structured, already-redacted report payload to formula-safe UTF-8 CSV."""
    output = io.StringIO()
    writer = csv.writer(output)
    meta_rows = [
        ["EXPORT_SCHEMA_VERSION", report.export_schema_version],
        ["REPORT_ID", report.report_id],
        ["GRIEVANCE_ID", report.grievance_id],
        ["CASE_REFERENCE", report.case_reference],
        ["REPORT_TYPE", report.report_type],
        ["REDACTION_PROFILE", report.redaction_profile],
        ["DATA_PROVENANCE", report.provenance.data_provenance_label],
        ["SLA_WORKFLOW_PROVENANCE", report.provenance.sla_workflow_provenance],
        ["ML_PREDICTION_STATUS", report.provenance.ml_prediction_status],
        ["OFFICIAL_ENDORSEMENT", report.provenance.official_endorsement_disclaimer],
        ["GENERATED_AT_UTC", report.provenance.generated_at.isoformat()],
    ]
    writer.writerow(["Section", "Field_Or_Column", "Value"])
    for key, val in meta_rows:
        writer.writerow(
            [
                neutralize_csv_cell("PROVENANCE"),
                neutralize_csv_cell(key),
                neutralize_csv_cell(val),
            ]
        )

    for section in report.sections:
        for kv in section.key_values:
            writer.writerow(
                [
                    neutralize_csv_cell(section.title),
                    neutralize_csv_cell(kv.get("label", "")),
                    neutralize_csv_cell(kv.get("value", "")),
                ]
            )
        for tbl in section.tables:
            writer.writerow([])
            writer.writerow([neutralize_csv_cell(f"TABLE: {tbl.title}")])
            writer.writerow([neutralize_csv_cell(col) for col in tbl.columns])
            for row in tbl.rows:
                writer.writerow([neutralize_csv_cell(cell) for cell in row])

    return ("\ufeff" + output.getvalue()).encode("utf-8")


class CaseReportService:
    """Generates server-redacted report previews, A4 PDFs, JSON, and CSV exports."""

    def __init__(
        self,
        *,
        settings: Settings,
        repo: GrievanceRepository,
        grievance_service: GrievanceService,
        audit_log: InMemoryAuditLog,
        analytics_service: CaseAnalyticsService,
        sla_service: SlaMonitoringService,
        workflow_service: InvestigationWorkflowService,
        communication_service: CommunicationService,
        evidence_service: EvidenceService,
        location_service: LocationService,
    ) -> None:
        self._settings = settings
        self._repo = repo
        self._grievance_service = grievance_service
        self._audit_log = audit_log
        self._analytics_service = analytics_service
        self._sla_service = sla_service
        self._workflow_service = workflow_service
        self._communication_service = communication_service
        self._evidence_service = evidence_service
        self._location_service = location_service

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
                source_provenance="B09_REPORT_EXPORT",
                created_at=now_utc,
            ),
        )
        self._audit_log.append_committed_entry(entry)

    def _enforce_profile_and_export_policy(
        self,
        *,
        actor: AdministratorIdentity,
        item: StoredGrievance,
        profile: RedactionProfileLiteral,
        require_export_permission: bool,
        target_resource: str,
        request_id: str,
    ) -> None:
        is_auditor = "ROLE_READONLY_AUDITOR" in actor.roles
        is_supervisor = any(
            role in actor.roles
            for role in (
                "ROLE_SUPERVISOR",
                "ROLE_DISTRICT_ADMIN",
                "ROLE_CYBER_SUPERVISOR",
                "ROLE_SPECIAL_CELL_SUPERVISOR",
                "ROLE_SYSTEM_ADMIN",
            )
        )

        if profile == "SUPERVISOR_AUTHORIZED" and (is_auditor or not is_supervisor):
            self._record_audit(
                actor=actor,
                grievance_id=item.grievance_id,
                event_type="REPORT_EXPORT_DENIED",
                outcome="DENIED",
                target_resource=target_resource,
                reason="PROFILE_NOT_AUTHORIZED",
                request_id=request_id,
                updated_value={"requested_profile": profile},
            )
            raise AppError(
                status_code=403,
                code="PROFILE_NOT_AUTHORIZED",
                title="Report Profile Unauthorized",
                message=(
                    "SUPERVISOR_AUTHORIZED profile requires supervisor privileges "
                    "and is prohibited for read-only auditors."
                ),
            )

        if item.is_restricted and (
            profile in ("CITIZEN_SAFE", "REDACTED_EXTERNAL") or require_export_permission
        ):
            can_export_restricted = (
                actor.sensitive_clearance
                and actor.permissions.can_view_sensitive_fields
                and actor.permissions.can_export_masked
                and not is_auditor
            )
            if not can_export_restricted:
                self._record_audit(
                    actor=actor,
                    grievance_id=item.grievance_id,
                    event_type="REPORT_EXPORT_DENIED",
                    outcome="DENIED",
                    target_resource=target_resource,
                    reason="RESTRICTED_EXPORT_BLOCKED",
                    request_id=request_id,
                    updated_value={"requested_profile": profile, "is_restricted": True},
                )
                raise AppError(
                    status_code=403,
                    code="RESTRICTED_EXPORT_BLOCKED",
                    title="Restricted Case Export Blocked",
                    message=(
                        "External disclosure or structured export is blocked for restricted "
                        "safeguarding cases without explicit sensitive-export clearance."
                    ),
                )

        if require_export_permission and not actor.permissions.can_export_masked:
            self._record_audit(
                actor=actor,
                grievance_id=item.grievance_id,
                event_type="REPORT_EXPORT_DENIED",
                outcome="DENIED",
                target_resource=target_resource,
                reason="EXPORT_NOT_AUTHORIZED",
                request_id=request_id,
                updated_value={"requested_profile": profile},
            )
            raise AppError(
                status_code=403,
                code="EXPORT_NOT_AUTHORIZED",
                title="Export Permission Required",
                message="Your role does not hold case export permission (can_export_masked).",
            )

    def _build_redacted_report(
        self,
        *,
        actor: AdministratorIdentity,
        grievance_id: str,
        report_type: ReportTypeLiteral,
        redaction_profile: RedactionProfileLiteral,
        max_records: int,
        include_related_summary: bool,
        target_resource: str,
        require_export_permission: bool,
        request_id: str,
    ) -> tuple[StoredGrievance, CaseReportPreviewResponse]:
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
        self._enforce_profile_and_export_policy(
            actor=actor,
            item=item,
            profile=redaction_profile,
            require_export_permission=require_export_permission,
            target_resource=target_resource,
            request_id=request_id,
        )

        now_utc = datetime.now(UTC)
        is_auditor = "ROLE_READONLY_AUDITOR" in actor.roles
        can_reveal_pii = (
            redaction_profile == "SUPERVISOR_AUTHORIZED"
            and actor.sensitive_clearance
            and actor.permissions.can_view_sensitive_fields
            and not is_auditor
            and not item.is_restricted
        )
        is_external = redaction_profile == "REDACTED_EXTERNAL"
        is_citizen_safe = redaction_profile == "CITIZEN_SAFE"

        analytics = self._analytics_service.get_case_analytics(
            actor=actor,
            grievance_id=grievance_id,
            request_id=request_id,
            record_audit=False,
        )
        intake = self._grievance_service.get_grievance_intake(
            actor=actor,
            grievance_id=grievance_id,
            request_id=request_id,
        )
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
        timeline_scope = (
            "CITIZEN_SAFE" if (is_citizen_safe or is_external) else "OFFICER_INTERNAL"
        )
        timeline_resp = self._communication_service.get_consolidated_timeline(
            actor=actor,
            grievance_id=grievance_id,
            visibility_scope=timeline_scope,  # type: ignore[arg-type]
            page=1,
            page_size=min(max_records, 100),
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
        dashboard_def = self._grievance_service.get_case_dashboard_definition(
            actor=actor,
            grievance_id=grievance_id,
            request_id=request_id,
        )

        # Redaction policy metadata
        effective_rules: list[str] = [
            "T13 synthetic research prediction outputs excluded from operational reports",
            "Quarantined, unscanned, and blocked evidence excluded; raw storage paths omitted",
        ]
        excluded_summary: list[str] = [
            "T13 synthetic research preview",
            "Raw evidence storage keys and quarantined files",
        ]
        if is_external:
            effective_rules.extend(
                [
                    "All complainant/officer names, emails, phones & IDs set to [REDACTED]",
                    "Exact coordinates masked to coarse jurisdiction only",
                    "All internal/supervisor notes and citizen message bodies excluded",
                ]
            )
            excluded_summary.extend(
                [
                    "Complainant & officer identities",
                    "Contact phone/email & GPS coordinates",
                    "Internal officer notes & citizen message bodies",
                ]
            )
        elif is_citizen_safe:
            effective_rules.extend(
                [
                    "Internal/supervisor officer notes and internal actor IDs excluded",
                    "Exact coordinates & unverified internal risk alerts omitted",
                ]
            )
            excluded_summary.extend(
                [
                    "Internal & supervisor investigation notes",
                    "Internal officer actor IDs",
                    "Precise GPS coordinates",
                ]
            )
        elif redaction_profile == "INTERNAL_INVESTIGATION" or is_auditor:
            effective_rules.append("SUPERVISOR_ONLY notes excluded")
            excluded_summary.append("SUPERVISOR_ONLY notes")
            if not can_reveal_pii:
                effective_rules.append(
                    "Citizen contact remains strictly masked per clearance policy"
                )
                excluded_summary.append("Unmasked citizen contact phone/email")

        # Identity & location sanitization BEFORE rendering/serialization
        complainant_val = (
            "[REDACTED]"
            if is_external
            else (
                intake.complainant_display_name
                if can_reveal_pii and intake.complainant_display_name
                else (intake.complainant_reference or "Masked Citizen Reference")
            )
        )
        contact_val = (
            "[REDACTED]"
            if is_external
            else (
                intake.contact_authorized_detail
                if can_reveal_pii and intake.contact_authorized_detail
                else item.citizen_contact_masked
            )
        )
        officer_val = (
            "[REDACTED]"
            if is_external
            else (
                "Assigned Investigation Unit"
                if is_citizen_safe
                else (item.assigned_officer_name or "UNASSIGNED")
            )
        )
        location_val = (
            f"[REDACTED STREET] — {item.jurisdiction_label}"
            if (is_external or is_citizen_safe)
            else f"{location_resp.location_summary.reported_location_label} "
            f"({item.jurisdiction_label})"
        )
        narrative_val = (
            "[REDACTED EXTERNAL — Verbatim narrative withheld under external policy]"
            if is_external
            else (intake.original_complaint_text or item.summary)
        )

        sections: list[ReportSectionModel] = []
        included_count = 0
        truncated = False

        # Section 1: Core Case Header (all 5 report types)
        header_kvs = [
            {"label": "Case Reference", "value": item.case_reference},
            {
                "label": "Title",
                "value": "[REDACTED TITLE]"
                if (is_external and item.is_restricted)
                else item.title,
            },
            {
                "label": "Domain / Category",
                "value": f"{item.domain_label} / {item.category_label}",
            },
            {
                "label": "Current Status / Stage",
                "value": f"{item.status} ({item.workflow_stage_id})",
            },
            {"label": "Priority / Severity", "value": f"{item.priority} / {item.severity}"},
            {"label": "Complainant Reference", "value": complainant_val},
            {"label": "Contact Summary", "value": contact_val},
            {"label": "Assigned Officer", "value": officer_val},
            {"label": "Jurisdiction & Location", "value": location_val},
            {"label": "Submitted At (UTC)", "value": _fmt_utc_iso(item.submitted_at)},
        ]
        sections.append(
            ReportSectionModel(
                section_id="sec_case_overview",
                title="1. Case Overview & Authorized Identity Context",
                key_values=header_kvs,
                paragraphs=[]
                if report_type in ("EVIDENCE_INVENTORY", "INVESTIGATION_HISTORY")
                else [f"Narrative Summary: {narrative_val}"],
            )
        )

        # Clean released evidence subset (EVIDENCE_INVENTORY / DETAILED_INVESTIGATION)
        released_clean_evidence = [
            ev
            for ev in evidence_resp.items
            if ev.quarantine_state == "RELEASED" and ev.scan_status == "CLEAN"
        ]
        held_evidence_count = len(evidence_resp.items) - len(released_clean_evidence)

        if report_type in ("CASE_SUMMARY", "DETAILED_INVESTIGATION"):
            # Analytics & Timing Section
            timing = analytics.investigation_time
            comp = analytics.completeness
            analytics_kvs = [
                {
                    "label": "Applicable Data Completeness",
                    "value": (
                        f"{comp.overall_completeness_pct:.1f}% "
                        f"({comp.populated_fields_count}/{comp.applicable_fields_count} "
                        "applicable fields)"
                        if comp.overall_completeness_pct is not None
                        else "UNAVAILABLE"
                    ),
                },
                {
                    "label": "Required Field Completeness",
                    "value": (
                        f"{comp.required_completeness_pct:.1f}% "
                        f"({comp.required_populated_count}/{comp.required_applicable_count})"
                        if comp.required_completeness_pct is not None
                        else "UNAVAILABLE"
                    ),
                },
                {
                    "label": "Investigation Workflow Progress",
                    "value": (
                        f"{analytics.workflow_progress.overall_progress_pct:.1f}% "
                        f"(Stage: {analytics.workflow_progress.current_stage_id})"
                    ),
                },
                {
                    "label": "Calendar Elapsed / Active Hours",
                    "value": (
                        f"{timing.total_calendar_elapsed_hours}h calendar / "
                        f"{timing.active_investigation_hours}h active "
                        f"(paused {timing.sla_paused_hours}h)"
                    ),
                },
                {
                    "label": "SLA Status & Remaining",
                    "value": f"{sla_resp.sla_state} (Remaining: {sla_resp.remaining_hours}h)",
                },
                {
                    "label": "Deterministic Active Risk Indicators",
                    "value": (
                        f"{analytics.active_risk_count} triggered "
                        f"(Max severity: {analytics.highest_risk_severity}; non-ML rules)"
                    ),
                },
            ]
            stage_rows = [
                [
                    st.label,
                    f"{st.duration_hours:.2f}h",
                    str(st.interval_count),
                    "ACTIVE" if st.is_current else "HISTORICAL",
                ]
                for st in timing.stage_durations[:max_records]
            ]
            tables = [
                ReportTableModel(
                    table_id="tbl_stage_durations",
                    title="Stage Duration Breakdown (Overlaps Merged, Clamped >= 0.0h)",
                    columns=["Stage", "Duration", "Intervals", "State"],
                    rows=stage_rows,
                )
            ]
            if not is_citizen_safe:
                risk_rows = [
                    [
                        ind.indicator_code,
                        ind.title,
                        "YES" if ind.triggered else "NO",
                        ind.severity,
                        "[REDACTED OFFICER]"
                        if (
                            is_external
                            and ind.indicator_code == "RISK_UNASSIGNED_ACTIVE"
                            and ind.observed_value != "UNASSIGNED"
                        )
                        else ind.observed_value,
                    ]
                    for ind in analytics.risk_indicators
                ]
                tables.append(
                    ReportTableModel(
                        table_id="tbl_risk_indicators",
                        title="Deterministic Attention Indicators (Non-ML Rules)",
                        columns=["Code", "Indicator", "Triggered", "Severity", "Observed"],
                        rows=risk_rows,
                    )
                )

            # Dynamic fields summary respecting RBAC & redaction
            dyn_rows: list[list[str]] = []
            for sec in dashboard_def.sections:
                for fd in sec.fields:
                    if not fd.currently_visible:
                        continue
                    raw_val = item.dynamic_fields.get(fd.field_id)
                    if is_external and (
                        fd.pii_sensitive or fd.sensitivity_level != "STANDARD"
                    ):
                        val_str = "[REDACTED]"
                    elif fd.is_masked_for_current_user:
                        val_str = "[RESTRICTED/MASKED]"
                    elif raw_val is None or raw_val == "":
                        val_str = "MISSING"
                    else:
                        val_str = str(raw_val)
                    dyn_rows.append([fd.label, fd.sensitivity_level, val_str])
            if dyn_rows:
                tables.append(
                    ReportTableModel(
                        table_id="tbl_dynamic_fields",
                        title="Category-Specific Dynamic Case Fields",
                        columns=["Field", "Sensitivity", "Authorized Value"],
                        rows=dyn_rows[:max_records],
                    )
                )

            sections.append(
                ReportSectionModel(
                    section_id="sec_analytics_sla",
                    title="2. Case Analytics, Completeness & Deterministic Indicators",
                    key_values=analytics_kvs,
                    tables=tables,
                )
            )

        if report_type == "DETAILED_INVESTIGATION":
            # Tasks & Allowed Notes (filtered BEFORE render!)
            task_rows = [
                [
                    t.workflow_stage_id,
                    t.title,
                    t.status,
                    t.priority,
                    "[REDACTED]"
                    if is_external
                    else (
                        "Officer Assigned"
                        if is_citizen_safe
                        else (t.assigned_officer_name or "UNASSIGNED")
                    ),
                ]
                for t in workflow_resp.tasks[:max_records]
            ]
            allowed_vis: set[str] = set()
            if redaction_profile == "SUPERVISOR_AUTHORIZED":
                allowed_vis = {"INTERNAL_ONLY", "SUPERVISOR_ONLY", "CITIZEN_PREPARED_DRAFT"}
            elif redaction_profile == "INTERNAL_INVESTIGATION" and not is_auditor:
                allowed_vis = {"INTERNAL_ONLY", "CITIZEN_PREPARED_DRAFT"}
            elif is_citizen_safe:
                allowed_vis = {"CITIZEN_PREPARED_DRAFT"}

            note_rows = [
                [
                    n.note_type,
                    n.visibility,
                    "[REDACTED]" if is_external else n.author_name,
                    _fmt_utc_short(n.created_at),
                    n.body[:400],
                ]
                for n in workflow_resp.notes
                if n.visibility in allowed_vis
            ][:max_records]
            included_count += len(task_rows) + len(note_rows)

            inv_tables = [
                ReportTableModel(
                    table_id="tbl_tasks",
                    title="Investigation Tasks",
                    columns=["Stage", "Task", "Status", "Priority", "Assignee"],
                    rows=task_rows,
                )
            ]
            if allowed_vis:
                inv_tables.append(
                    ReportTableModel(
                        table_id="tbl_notes",
                        title="Authorized Investigation Notes",
                        columns=["Type", "Visibility", "Author", "Recorded At", "Note"],
                        rows=note_rows,
                    )
                )
            if (
                include_related_summary
                and analytics.related_grievances.items
                and not is_citizen_safe
            ):
                rel_rows = [
                    [
                        rel.case_reference,
                        rel.relationship_kind,
                        rel.status,
                        rel.similarity_or_distance_note,
                    ]
                    for rel in analytics.related_grievances.items[:max_records]
                ]
                inv_tables.append(
                    ReportTableModel(
                        table_id="tbl_related",
                        title="Authorized Related Cases (B04/B05 — No Restricted Leakage)",
                        columns=["Case Ref", "Kind", "Status", "Basis"],
                        rows=rel_rows,
                    )
                )
            sections.append(
                ReportSectionModel(
                    section_id="sec_investigation_work",
                    title="3. Investigation Tasks, Notes & Related Cases",
                    tables=inv_tables,
                )
            )

        if report_type in ("INVESTIGATION_HISTORY", "DETAILED_INVESTIGATION"):
            ev_slice = timeline_resp.items[:max_records]
            if len(timeline_resp.items) > max_records or timeline_resp.total > max_records:
                truncated = True
            tl_rows = [
                [
                    _fmt_utc_short(ev.occurred_at),
                    ev.category,
                    ev.title,
                    "[REDACTED]"
                    if is_external
                    else (
                        "Authorized Staff" if is_citizen_safe else (ev.actor_name or "System")
                    ),
                    "[REDACTED]"
                    if (is_external and ev.category == "COMMUNICATION")
                    else ev.description[:240],
                ]
                for ev in ev_slice
            ]
            included_count += len(tl_rows)
            sections.append(
                ReportSectionModel(
                    section_id="sec_timeline_history",
                    title="Chronological Investigation & Communication History",
                    key_values=[
                        {"label": "Timeline Scope Applied", "value": timeline_scope},
                        {"label": "Total Events Available", "value": str(timeline_resp.total)},
                        {"label": "Messages Logged", "value": str(len(comm_resp.messages))},
                    ],
                    tables=[
                        ReportTableModel(
                            table_id="tbl_timeline_events",
                            title="Authorized Chronological Events",
                            columns=["Timestamp", "Category", "Event", "Actor", "Summary"],
                            rows=tl_rows,
                        )
                    ],
                )
            )

        if report_type in ("EVIDENCE_INVENTORY", "DETAILED_INVESTIGATION"):
            ev_rows = [
                [
                    ev.evidence_id,
                    f"ARTIFACT-{idx + 1} ({ev.media_kind})"
                    if is_external
                    else ev.original_display_filename,
                    ev.validated_mime_type,
                    str(ev.size_bytes),
                    ev.sha256_checksum,
                    _fmt_utc_short(ev.uploaded_at),
                ]
                for idx, ev in enumerate(released_clean_evidence[:max_records])
            ]
            if len(released_clean_evidence) > max_records:
                truncated = True
            included_count += len(ev_rows)
            sections.append(
                ReportSectionModel(
                    section_id="sec_evidence_inventory",
                    title="Verified Clean Evidence Inventory (Quarantined & Paths Excluded)",
                    key_values=[
                        {
                            "label": "Clean Released Evidence Count",
                            "value": str(len(released_clean_evidence)),
                        },
                        {
                            "label": "Quarantined / Blocked Excluded",
                            "value": str(max(0, held_evidence_count)),
                        },
                        {"label": "Scanner Note", "value": evidence_resp.scanner_status_note},
                    ],
                    tables=[
                        ReportTableModel(
                            table_id="tbl_evidence_manifest",
                            title="Released Evidence Manifest (SHA-256 Verified)",
                            columns=[
                                "Evidence ID",
                                "Filename / Label",
                                "MIME Type",
                                "Size (B)",
                                "SHA-256 Digest",
                                "Uploaded",
                            ],
                            rows=ev_rows,
                        )
                    ],
                )
            )

        if report_type == "RESOLUTION_SUMMARY":
            prop_rows = [
                [
                    p.proposal_id,
                    p.outcome_category,
                    p.status,
                    "[REDACTED]"
                    if is_external
                    else ("Authorized Staff" if is_citizen_safe else p.proposed_by_name),
                    p.findings_summary[:260]
                    if not is_external
                    else "[REDACTED FINDINGS DETAIL]",
                    p.action_taken[:260] if not is_external else "[REDACTED ACTION DETAIL]",
                ]
                for p in workflow_resp.resolution_proposals[:max_records]
            ]
            included_count += len(prop_rows)
            sections.append(
                ReportSectionModel(
                    section_id="sec_resolution_summary",
                    title="Resolution Proposals & Disposition Summary",
                    key_values=[
                        {"label": "Case Status", "value": item.status},
                        {
                            "label": "First Resolved At",
                            "value": _fmt_utc_iso(item.first_resolved_at, "NOT_RESOLVED_YET"),
                        },
                        {
                            "label": "Verified Closed At",
                            "value": _fmt_utc_iso(item.verified_closed_at, "NOT_CLOSED_YET"),
                        },
                        {
                            "label": "Workflow Progress",
                            "value": (
                                f"{analytics.workflow_progress.overall_progress_pct:.1f}%"
                            ),
                        },
                    ],
                    tables=[
                        ReportTableModel(
                            table_id="tbl_resolution_proposals",
                            title="Recorded Resolution Proposals",
                            columns=[
                                "Proposal ID",
                                "Outcome",
                                "Status",
                                "Proposed By",
                                "Findings",
                                "Action Taken",
                            ],
                            rows=prop_rows,
                        )
                    ],
                )
            )

        cal_elapsed = analytics.investigation_time.total_calendar_elapsed_hours
        provenance = ReportProvenanceBannerModel(
            is_demo_record=item.is_demo,
            data_provenance_label="DEMONSTRATION FIXTURE"
            if item.is_demo
            else "OPERATIONAL RECORD",
            sla_workflow_provenance=sla_resp.policy.policy_provenance,
            redaction_profile_applied=redaction_profile,
            provenance_notice=(
                f"Source: {item.demo_provenance if item.is_demo else 'POSTGRES_OPERATIONAL'}. "
                "SLA/Workflow configs carry explicit provenance; "
                "unverified policies are not official directives."
            ),
            generated_at=now_utc,
            generated_by_actor_id="[REDACTED]" if is_external else actor.actor_id,
            generated_by_role=actor.role_label,
        )

        report = CaseReportPreviewResponse(
            report_id=f"rpt_{uuid.uuid4().hex[:14]}",
            grievance_id=item.grievance_id,
            case_reference=item.case_reference,
            report_type=report_type,
            report_title=_REPORT_TITLES[report_type],
            redaction_profile=redaction_profile,
            effective_redaction_rules=effective_rules,
            excluded_fields_summary=excluded_summary,
            record_limit_applied=max_records,
            records_included_count=max(included_count, 1),
            records_truncated=truncated,
            is_restricted_case=item.is_restricted,
            provenance=provenance,
            sections=sections,
            analytics_snapshot={
                "overall_completeness_pct": analytics.completeness.overall_completeness_pct,
                "workflow_progress_pct": analytics.workflow_progress.overall_progress_pct,
                "active_risk_count": analytics.active_risk_count,
                "highest_risk_severity": analytics.highest_risk_severity,
                "total_calendar_elapsed_hours": cal_elapsed,
                "ml_prediction_status": "UNAVAILABLE",
            },
        )
        return item, report

    def generate_report_preview(
        self,
        *,
        actor: AdministratorIdentity,
        grievance_id: str,
        payload: ReportGenerateRequest,
        request_id: str,
    ) -> CaseReportPreviewResponse:
        target = f"grievance:{grievance_id}:reports:preview"
        _, report = self._build_redacted_report(
            actor=actor,
            grievance_id=grievance_id,
            report_type=payload.report_type,
            redaction_profile=payload.redaction_profile,
            max_records=payload.max_timeline_events,
            include_related_summary=payload.include_related_summary,
            target_resource=target,
            require_export_permission=False,
            request_id=request_id,
        )
        self._record_audit(
            actor=actor,
            grievance_id=grievance_id,
            event_type="REPORT_PREVIEWED",
            outcome="SUCCESS",
            target_resource=target,
            reason=f"REPORT_PREVIEW_{payload.report_type}",
            request_id=request_id,
            updated_value={
                "report_id": report.report_id,
                "report_type": payload.report_type,
                "redaction_profile": payload.redaction_profile,
            },
        )
        return report

    def generate_report_pdf(
        self,
        *,
        actor: AdministratorIdentity,
        grievance_id: str,
        payload: ReportGenerateRequest,
        request_id: str,
    ) -> tuple[bytes, str, CaseReportPreviewResponse]:
        target = f"grievance:{grievance_id}:reports:pdf"
        require_export = payload.redaction_profile in ("CITIZEN_SAFE", "REDACTED_EXTERNAL")
        item, report = self._build_redacted_report(
            actor=actor,
            grievance_id=grievance_id,
            report_type=payload.report_type,
            redaction_profile=payload.redaction_profile,
            max_records=payload.max_timeline_events,
            include_related_summary=payload.include_related_summary,
            target_resource=target,
            require_export_permission=require_export,
            request_id=request_id,
        )
        pdf_bytes = render_case_report_pdf(report)
        filename = (
            f"{item.case_reference}_{payload.report_type.lower()}_"
            f"{payload.redaction_profile.lower()}.pdf"
        )
        self._record_audit(
            actor=actor,
            grievance_id=grievance_id,
            event_type="REPORT_GENERATED",
            outcome="SUCCESS",
            target_resource=target,
            reason=f"REPORT_PDF_{payload.report_type}",
            request_id=request_id,
            updated_value={
                "report_id": report.report_id,
                "report_type": payload.report_type,
                "redaction_profile": payload.redaction_profile,
                "byte_length": len(pdf_bytes),
            },
        )
        return pdf_bytes, filename, report

    def generate_export(
        self,
        *,
        actor: AdministratorIdentity,
        grievance_id: str,
        payload: ExportGenerateRequest,
        request_id: str,
    ) -> tuple[bytes, str, str]:
        target = f"grievance:{grievance_id}:exports:{payload.export_format.lower()}"
        item, report = self._build_redacted_report(
            actor=actor,
            grievance_id=grievance_id,
            report_type=payload.report_type,
            redaction_profile=payload.redaction_profile,
            max_records=payload.max_records,
            include_related_summary=True,
            target_resource=target,
            require_export_permission=True,
            request_id=request_id,
        )
        if payload.export_format == "CSV":
            data_bytes = serialize_report_to_csv(report)
            media_type = "text/csv; charset=utf-8"
            ext = "csv"
        else:
            data_bytes = report.model_dump_json(indent=2).encode("utf-8")
            media_type = "application/json; charset=utf-8"
            ext = "json"

        filename = (
            f"{item.case_reference}_{payload.report_type.lower()}_"
            f"{payload.redaction_profile.lower()}.{ext}"
        )
        self._record_audit(
            actor=actor,
            grievance_id=grievance_id,
            event_type="REPORT_EXPORTED",
            outcome="SUCCESS",
            target_resource=target,
            reason=f"EXPORT_{payload.export_format}_{payload.report_type}",
            request_id=request_id,
            updated_value={
                "report_id": report.report_id,
                "export_format": payload.export_format,
                "report_type": payload.report_type,
                "redaction_profile": payload.redaction_profile,
                "byte_length": len(data_bytes),
            },
        )
        return data_bytes, media_type, filename
