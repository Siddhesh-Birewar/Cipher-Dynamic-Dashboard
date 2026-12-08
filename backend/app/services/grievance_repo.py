import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any, Literal, Protocol

from app.core.audit import AuditEventRecord
from app.schemas.auth import AdministratorIdentity
from app.schemas.case_intelligence import (
    AiReviewHistoryItem,
    CaseAiIntelligenceResponse,
    CasePriorityAssessmentResponse,
    OfficerReviewRecord,
    PriorityOverrideRecord,
)
from app.schemas.config_engine import GrievanceLifecycleEventRecord
from app.schemas.evidence import (
    EvidenceAvailabilityStatusLiteral,
    EvidenceMediaKindLiteral,
    EvidenceOcrResponse,
    EvidenceProvenanceLiteral,
    EvidenceQuarantineStateLiteral,
    EvidenceScanStatusLiteral,
    EvidenceSensitivityLiteral,
    OcrCalibrationLiteral,
    OcrModeLiteral,
    OcrStatusLiteral,
)
from app.schemas.grievance import (
    CaseTimelineEvent,
    KnownStatusLiteral,
    PredictionStatusModel,
    PriorityLiteral,
    SeverityLiteral,
    SlaStateLiteral,
)
from app.schemas.location import (
    CoordinatePrecisionLiteral,
    JurisdictionResolutionStatusLiteral,
    LocationDataProvenanceLiteral,
    LocationSourceLiteral,
    LocationTimeBasisLiteral,
    LocationVerificationStatusLiteral,
    RecurrenceReviewDecisionLiteral,
)


@dataclass(slots=True)
class StoredEvidenceRecord:
    """Persistent evidence metadata separated from private storage paths and OCR text."""

    evidence_id: str
    grievance_id: str
    original_display_filename: str
    declared_mime_type: str
    validated_mime_type: str
    media_kind: EvidenceMediaKindLiteral
    size_bytes: int
    sha256_checksum: str
    storage_provider_id: str
    opaque_quarantine_id: str | None
    opaque_storage_key: str | None
    quarantine_state: EvidenceQuarantineStateLiteral
    scan_status: EvidenceScanStatusLiteral
    scanner_id: str | None
    scanner_version: str | None
    scanner_definitions_info: str | None
    scan_detail: str | None
    scanned_at: datetime | None
    availability_status: EvidenceAvailabilityStatusLiteral
    unavailable_reason: str | None
    sensitivity_level: EvidenceSensitivityLiteral
    is_original_citizen_media: bool
    is_derived_artifact: bool
    supports_inline_preview: bool
    supports_media_streaming: bool
    data_provenance: EvidenceProvenanceLiteral
    is_demo: bool
    uploaded_by_actor_id: str
    uploaded_by_name: str
    uploaded_at: datetime
    retention_policy_code: str | None
    retention_hold_until: datetime | None
    legal_hold_active: bool
    created_at: datetime
    updated_at: datetime


@dataclass(slots=True)
class StoredEvidenceOcrRecord:
    """Versioned untrusted OCR output isolated from original immutable evidence bytes."""

    ocr_record_id: str
    evidence_id: str
    grievance_id: str
    extraction_version: int
    is_active: bool
    source_sha256_checksum: str
    extraction_mode: OcrModeLiteral
    ocr_status: OcrStatusLiteral
    provider_id: str | None
    provider_version: str | None
    model_name: str | None
    extracted_text: str | None
    pages_processed: int | None
    page_limit_applied: bool
    truncated_output: bool
    confidence_score: float | None
    confidence_calibration: OcrCalibrationLiteral
    is_untrusted_text: bool
    officer_verified_status: Literal["UNVERIFIED", "OFFICER_VERIFIED"]
    data_provenance: EvidenceProvenanceLiteral
    is_demo: bool
    unavailable_reason: str | None
    failure_reason: str | None
    processed_at: datetime | None
    created_at: datetime


@dataclass(slots=True)
class StoredIntakeRecord:
    """Immutable 1:1 intake narrative, translation, and voice metadata record."""

    grievance_id: str
    complainant_reference: str
    complainant_display_name_fictional: str | None
    authorized_contact_fictional: str | None
    precise_location_fictional: str | None
    preferred_language: str | None
    original_complaint_text: str
    original_complaint_masked_text: str | None
    narrative_has_sensitive_pii: bool
    original_language: str | None
    translated_complaint_text: str | None
    translated_complaint_masked_text: str | None
    translation_target_language: str | None
    translation_method: str | None
    voice_recording_available: bool
    voice_recording_duration_seconds: int | None
    voice_transcript_text: str | None
    transcript_has_sensitive_pii: bool
    voice_transcript_language: str | None
    submitted_at: datetime
    created_at: datetime
    data_provenance: str = "CIPHER_B01_DEV_FIXTURE"


@dataclass(slots=True)
class StoredCaseLocationRecord:
    """Persistent normalized incident location separated from citizen intake identity."""

    grievance_id: str
    reported_location_label: str
    precise_location_label: str | None
    complainant_location_note: str | None
    is_same_as_incident_location: bool | None
    locality_or_ward: str | None
    city_or_tehsil: str | None
    postal_code: str | None
    is_online_only: bool
    jurisdiction_id: str
    jurisdiction_label: str
    jurisdiction_type: str | None
    station_or_unit_name: str | None
    jurisdiction_resolution_status: JurisdictionResolutionStatusLiteral
    cross_jurisdiction_note: str | None
    latitude: float | None
    longitude: float | None
    srid: int
    coordinate_precision: CoordinatePrecisionLiteral
    accuracy_radius_meters: float | None
    location_source: LocationSourceLiteral
    coordinate_source: LocationSourceLiteral
    verification_status: LocationVerificationStatusLiteral
    incident_occurred_at: datetime | None
    data_provenance: LocationDataProvenanceLiteral
    is_demo: bool
    updated_by_actor_id: str | None
    updated_by_name: str | None
    last_change_reason: str | None
    recorded_at: datetime
    updated_at: datetime
    record_version: int = 1


@dataclass(slots=True)
class StoredLocationRecurrenceReview:
    """Officer recurrence pattern review anchored to exact spatial query fingerprint."""

    review_id: str
    grievance_id: str
    assessment_id: str
    assessment_fingerprint: str
    decision: RecurrenceReviewDecisionLiteral
    radius_meters: int
    time_window_days: int
    time_basis: LocationTimeBasisLiteral
    category_filter: str | None
    source_location_version: int
    matched_incident_count: int
    reason: str
    actor_id: str
    actor_name: str
    actor_role: str
    reviewed_at: datetime
    created_at: datetime


@dataclass(slots=True)
class StoredGrievance:
    """Internal repository model shared cleanly across Dashboard A and Dashboard B."""

    grievance_id: str
    case_reference: str
    title: str
    summary: str
    domain_id: str
    domain_label: str
    category_id: str
    category_label: str
    workspace_id: str
    status: KnownStatusLiteral
    priority: PriorityLiteral
    severity: SeverityLiteral
    is_emergency: bool
    is_restricted: bool
    jurisdiction_id: str
    jurisdiction_label: str
    department_id: str
    citizen_contact_masked: str
    incident_location_label: str
    intake_channel: str
    evidence_count: int
    assigned_officer_id: str | None
    assigned_officer_name: str | None
    sla_state: SlaStateLiteral
    sla_remaining_hours: int
    submitted_at: datetime
    updated_at: datetime
    prediction_status: PredictionStatusModel
    optional_fields_notes: str | None = None
    classification_confidence_note: str | None = None
    classification_status: str = "CLASSIFIED"
    config_id: str | None = None
    config_version: str = "1.1.0"
    workflow_stage_id: str = "STAGE_INTAKE"
    dynamic_fields: dict[str, Any] = field(default_factory=dict)
    is_demo: bool = True
    demo_provenance: str = "CIPHER_D05_DEV_FIXTURE"
    classified_at: datetime | None = None
    first_assigned_at: datetime | None = None
    first_resolved_at: datetime | None = None
    verified_closed_at: datetime | None = None
    reopened_at: datetime | None = None
    version: int = 1
    timeline: list[CaseTimelineEvent] = field(default_factory=list)
    lifecycle_events: list[GrievanceLifecycleEventRecord] = field(default_factory=list)


class VersionConflictError(Exception):
    """Raised when an optimistic concurrency update detects a stale grievance version."""


class GrievanceRepository(Protocol):
    """Repository interface shared across mock storage and PostgreSQL storage."""

    def list_all(self) -> list[StoredGrievance]: ...

    def list_authorized(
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
    ) -> tuple[list[StoredGrievance], int]: ...

    def get_by_id(self, grievance_id: str) -> StoredGrievance | None: ...

    def get_intake_by_grievance_id(self, grievance_id: str) -> StoredIntakeRecord | None: ...

    def get_timeline(self, grievance_id: str) -> list[CaseTimelineEvent]: ...

    def get_lifecycle_events(
        self, grievance_id: str
    ) -> list[GrievanceLifecycleEventRecord]: ...

    def update_status(
        self,
        *,
        grievance_id: str,
        new_status: KnownStatusLiteral,
        updated_at: datetime,
        event: CaseTimelineEvent,
        lifecycle_event: GrievanceLifecycleEventRecord | None = None,
        expected_version: int | None = None,
    ) -> StoredGrievance: ...

    def update_dynamic_fields(
        self,
        *,
        grievance_id: str,
        dynamic_fields: dict[str, Any],
        updated_at: datetime,
        event: CaseTimelineEvent,
        expected_version: int | None = None,
    ) -> StoredGrievance: ...

    def get_active_ai_intelligence(
        self, grievance_id: str
    ) -> CaseAiIntelligenceResponse | None: ...

    def list_ai_intelligence_versions(
        self, grievance_id: str
    ) -> list[CaseAiIntelligenceResponse]: ...

    def create_ai_intelligence_version(
        self,
        *,
        grievance_id: str,
        assessment: CaseAiIntelligenceResponse,
        source_grievance_version: int,
        created_at: datetime | None = None,
    ) -> CaseAiIntelligenceResponse: ...

    def record_ai_review(
        self,
        *,
        grievance_id: str,
        assessment_id: str,
        expected_assessment_version: int,
        expected_review_version: int,
        decision: Literal["ACCEPTED", "CORRECTED", "REJECTED"],
        reason: str,
        corrected_summary_text: str | None,
        actor: AdministratorIdentity,
        reviewed_at: datetime,
        timeline_event: CaseTimelineEvent,
        audit_record: AuditEventRecord,
    ) -> tuple[CaseAiIntelligenceResponse, AiReviewHistoryItem]: ...

    def get_active_priority_assessment(
        self, grievance_id: str
    ) -> tuple[CasePriorityAssessmentResponse | None, list[PriorityOverrideRecord]]: ...

    def create_priority_assessment_version(
        self,
        *,
        grievance_id: str,
        assessment: CasePriorityAssessmentResponse,
        source_grievance_version: int,
        created_at: datetime | None = None,
    ) -> CasePriorityAssessmentResponse: ...

    def override_priority(
        self,
        *,
        grievance_id: str,
        new_priority: PriorityLiteral,
        reason: str,
        actor: AdministratorIdentity,
        overridden_at: datetime,
        event: CaseTimelineEvent,
        audit_record: AuditEventRecord,
        expected_version: int,
        assessment_id: str | None = None,
    ) -> tuple[StoredGrievance, PriorityOverrideRecord]: ...

    def list_evidence_attachments(self, grievance_id: str) -> list[StoredEvidenceRecord]: ...

    def get_evidence_attachment(
        self, grievance_id: str, evidence_id: str
    ) -> StoredEvidenceRecord | None: ...

    def find_active_evidence_by_sha256(
        self, grievance_id: str, sha256_checksum: str
    ) -> StoredEvidenceRecord | None: ...

    def create_evidence_attachment(
        self,
        *,
        record: StoredEvidenceRecord,
        event: CaseTimelineEvent,
        audit_record: AuditEventRecord,
    ) -> tuple[StoredEvidenceRecord, StoredGrievance]: ...

    def update_evidence_scan_state(
        self,
        *,
        grievance_id: str,
        evidence_id: str,
        quarantine_state: EvidenceQuarantineStateLiteral,
        scan_status: EvidenceScanStatusLiteral,
        scanner_id: str | None,
        scanner_version: str | None,
        scanner_definitions_info: str | None,
        scan_detail: str | None,
        scanned_at: datetime | None,
        opaque_storage_key: str | None,
        opaque_quarantine_id: str | None,
        availability_status: EvidenceAvailabilityStatusLiteral,
        unavailable_reason: str | None,
        updated_at: datetime,
        event: CaseTimelineEvent | None,
        audit_record: AuditEventRecord,
    ) -> StoredEvidenceRecord: ...

    def mark_evidence_storage_issue(
        self,
        *,
        grievance_id: str,
        evidence_id: str,
        availability_status: EvidenceAvailabilityStatusLiteral,
        unavailable_reason: str,
        updated_at: datetime,
        audit_record: AuditEventRecord,
    ) -> StoredEvidenceRecord: ...

    def get_active_evidence_ocr(
        self, grievance_id: str, evidence_id: str
    ) -> StoredEvidenceOcrRecord | None: ...

    def create_evidence_ocr_version(
        self,
        *,
        grievance_id: str,
        evidence_id: str,
        source_sha256_checksum: str,
        ocr_output: EvidenceOcrResponse,
        audit_record: AuditEventRecord,
        created_at: datetime | None = None,
    ) -> StoredEvidenceOcrRecord: ...

    def list_evidence_access_history(
        self, grievance_id: str, evidence_id: str
    ) -> list[AuditEventRecord]: ...

    def list_referenced_quarantine_ids(self) -> set[str]: ...

    def get_location_record(self, grievance_id: str) -> StoredCaseLocationRecord | None: ...

    def list_location_candidates_in_bbox(
        self,
        *,
        min_lat: float,
        max_lat: float,
        lon_ranges: list[tuple[float, float]],
        exclude_grievance_id: str,
    ) -> list[tuple[StoredGrievance, StoredCaseLocationRecord]]: ...

    def upsert_or_update_location_record(
        self,
        *,
        record: StoredCaseLocationRecord,
        expected_version: int | None,
        grievance_location_label: str,
        updated_at: datetime,
        timeline_event: CaseTimelineEvent,
        audit_record: AuditEventRecord,
    ) -> StoredCaseLocationRecord: ...

    def get_latest_recurrence_review(
        self, grievance_id: str
    ) -> StoredLocationRecurrenceReview | None: ...

    def create_recurrence_review(
        self,
        *,
        review: StoredLocationRecurrenceReview,
        timeline_event: CaseTimelineEvent,
        audit_record: AuditEventRecord,
    ) -> StoredLocationRecurrenceReview: ...


def _build_seed_grievances() -> list[StoredGrievance]:
    """Deterministic fictional demo fixtures covering all frozen domains and edge cases."""
    base = datetime(2026, 12, 1, 9, 0, tzinfo=UTC)
    flag_disabled_pred = PredictionStatusModel(
        available=False,
        status="DISABLED_BY_FEATURE_FLAG",
        reason=(
            "Resolution-time prediction is disabled by frozen v1_feature_flags.json "
            "(enable_resolution_time_prediction=false) pending validation."
        ),
    )
    unavailable_pred = PredictionStatusModel(
        available=False,
        status="UNAVAILABLE",
        reason="No validated prediction artifact is available for this category.",
    )

    def evt(
        gid: str,
        idx: int,
        hours_offset: int,
        event_type: str,
        title: str,
        desc: str,
        actor_id: str = "system_intake",
        actor_name: str = "CIPHER Intake Router",
        actor_role: str = "SYSTEM",
    ) -> CaseTimelineEvent:
        return CaseTimelineEvent(
            event_id=f"evt_{gid.lower()}_{idx}",
            grievance_id=gid,
            event_type=event_type,
            title=title,
            description=desc,
            actor_id=actor_id,
            actor_name=actor_name,
            actor_role=actor_role,
            created_at=base + timedelta(hours=hours_offset),
        )

    fixtures: list[StoredGrievance] = [
        StoredGrievance(
            grievance_id="CIP-DEMO-2026-0042",
            case_reference="CIP-DEMO-2026-0042",
            title="Unauthorized UPI Collect Request Fraud (Demo Bank Ref 9081)",
            summary=(
                "Fictional complainant reported multiple unauthorized UPI debit "
                "authorizations totalling masked amount INR 42,500 via spoofed KYC SMS."
            ),
            domain_id="CYBERCRIME",
            domain_label="Cybercrime",
            category_id="CYBER_FINANCIAL_FRAUD",
            category_label="Online Financial Fraud",
            workspace_id="CYBERCRIME_WORKSPACE",
            status="IN_REVIEW",
            priority="P1",
            severity="CRITICAL",
            is_emergency=True,
            is_restricted=False,
            jurisdiction_id="DIST-01",
            jurisdiction_label="District-01 Metro North",
            department_id="DEPT-CYBER-FIN-FRAUD",
            citizen_contact_masked="Citizen-Demo-0042 (+91-XXXX-XX4201)",
            incident_location_label="District-01 · Sector 7 (Approximate)",
            intake_channel="Web Portal",
            evidence_count=0,
            assigned_officer_id="actor_dev_fin_fraud_officer",
            assigned_officer_name="M. Joshi",
            sla_state="AT_RISK",
            sla_remaining_hours=4,
            submitted_at=base,
            updated_at=base + timedelta(hours=6),
            config_id="CASE_CYBER_FINANCIAL_FRAUD",
            workflow_stage_id="STAGE_NODAL_FREEZE",
            dynamic_fields={
                "fraud_channel": "UPI",
                "reported_loss_inr": 42500.0,
                "disputed_txn_count": 3,
                "transaction_ref": "UTR-DEMO-9081",
                "freeze_requested": True,
                "verified_recovered_inr": 15000.0,
                "nodal_coordination_note": "Demo PSP lien request logged.",
            },
            prediction_status=flag_disabled_pred,
            optional_fields_notes="Fictional PSP freeze reference DEMO-NPCI-42 attached.",
            classification_confidence_note=(
                "Matched CYBER_FINANCIAL_FRAUD (frozen taxonomy v1)."
            ),
            timeline=[
                evt(
                    "CIP-DEMO-2026-0042",
                    1,
                    0,
                    "CASE_SUBMITTED",
                    "Grievance Submitted",
                    "Fictional grievance registered via Citizen Web Portal.",
                ),
                evt(
                    "CIP-DEMO-2026-0042",
                    2,
                    2,
                    "CASE_ASSIGNED",
                    "Assigned to Financial Fraud Unit",
                    "Routed to M. Joshi (Financial Fraud Investigator).",
                    actor_id="actor_dev_cyber_admin",
                    actor_name="R. Kulkarni",
                    actor_role="ROLE_CYBER_SUPERVISOR",
                ),
            ],
        ),
        StoredGrievance(
            grievance_id="CIP-DEMO-2026-0043",
            case_reference="CIP-DEMO-2026-0043",
            title="Fake Courier Payment Link Card Skimming Attempt",
            summary=(
                "Fictional citizen reported phishing payment URL requesting card CVV "
                "verification for a stalled parcel delivery."
            ),
            domain_id="CYBERCRIME",
            domain_label="Cybercrime",
            category_id="CYBER_FINANCIAL_FRAUD",
            category_label="Online Financial Fraud",
            workspace_id="CYBERCRIME_WORKSPACE",
            status="SUBMITTED",
            priority="P2",
            severity="HIGH",
            is_emergency=False,
            is_restricted=False,
            jurisdiction_id="DIST-01",
            jurisdiction_label="District-01 Metro North",
            department_id="DEPT-CYBER-FIN-FRAUD",
            citizen_contact_masked="Citizen-Demo-0043 (+91-XXXX-XX4308)",
            incident_location_label="District-01 · Ward 12",
            intake_channel="Helpline 1930",
            evidence_count=0,
            assigned_officer_id=None,
            assigned_officer_name=None,
            sla_state="ON_TRACK",
            sla_remaining_hours=18,
            submitted_at=base + timedelta(hours=4),
            updated_at=base + timedelta(hours=4),
            config_id="CASE_CYBER_FINANCIAL_FRAUD",
            workflow_stage_id="STAGE_INTAKE",
            dynamic_fields={
                "fraud_channel": "Debit/Credit Card",
                "reported_loss_inr": 12000.0,
                "freeze_requested": False,
            },
            prediction_status=flag_disabled_pred,
            optional_fields_notes="UTR/Transaction ID intentionally absent in demo fixture.",
            timeline=[
                evt(
                    "CIP-DEMO-2026-0043",
                    1,
                    4,
                    "CASE_SUBMITTED",
                    "Grievance Submitted",
                    "Awaiting officer assignment in Financial Fraud intake queue.",
                )
            ],
        ),
        StoredGrievance(
            grievance_id="CIP-DEMO-2026-0051",
            case_reference="CIP-DEMO-2026-0051",
            title="Social Profile Impersonation & Lookalike Account Fraud",
            summary=(
                "Fictional report of an unauthorized social media handle mimicking a "
                "local civic official to solicit donations."
            ),
            domain_id="CYBERCRIME",
            domain_label="Cybercrime",
            category_id="CYBER_IDENTITY_THEFT",
            category_label="Identity Theft & Impersonation",
            workspace_id="CYBERCRIME_WORKSPACE",
            status="ASSIGNED",
            priority="P2",
            severity="HIGH",
            is_emergency=False,
            is_restricted=False,
            jurisdiction_id="DIST-01",
            jurisdiction_label="District-01 Metro North",
            department_id="DEPT-CYBER-CELL",
            citizen_contact_masked="Citizen-Demo-0051 (+91-XXXX-XX5112)",
            incident_location_label="District-01 · Civic Zone",
            intake_channel="Web Portal",
            evidence_count=0,
            assigned_officer_id="actor_dev_cyber_admin",
            assigned_officer_name="R. Kulkarni",
            sla_state="ON_TRACK",
            sla_remaining_hours=26,
            submitted_at=base + timedelta(hours=8),
            updated_at=base + timedelta(hours=10),
            config_id="CASE_CYBER_IDENTITY_THEFT",
            workflow_stage_id="STAGE_PLATFORM_NOTICE",
            dynamic_fields={
                "impersonated_platform": "SocialMesh Demo",
                "suspect_handle_or_url": "@civic_demo_fake",
                "affected_identity_docs": ["Social Profile", "Business Branding"],
                "account_takeover_confirmed": True,
                "takedown_notice_ref": "TD-DEMO-051",
                "incident_detected_date": "2026-12-01",
            },
            prediction_status=flag_disabled_pred,
            timeline=[
                evt(
                    "CIP-DEMO-2026-0051",
                    1,
                    8,
                    "CASE_SUBMITTED",
                    "Grievance Submitted",
                    "Impersonation URL screenshot hashes recorded.",
                )
            ],
        ),
        StoredGrievance(
            grievance_id="CIP-DEMO-2026-0060",
            case_reference="CIP-DEMO-2026-0060",
            title="Municipal Clinic Portal Credential Stuffing Incident",
            summary=(
                "Fictional unauthorized login spike against a community clinic "
                "appointment portal causing temporary account lockouts."
            ),
            domain_id="CYBERCRIME",
            domain_label="Cybercrime",
            category_id="CYBER_SECURITY_ATTACKS",
            category_label="Cybersecurity & Account Attacks",
            workspace_id="CYBERCRIME_WORKSPACE",
            status="ESCALATED",
            priority="P1",
            severity="CRITICAL",
            is_emergency=True,
            is_restricted=False,
            jurisdiction_id="DIST-01",
            jurisdiction_label="District-01 Metro North",
            department_id="DEPT-CYBER-CELL",
            citizen_contact_masked="Clinic-Admin-Demo-0060 (+91-XXXX-XX6015)",
            incident_location_label="District-01 · Central Hub",
            intake_channel="CERT Escalation",
            evidence_count=0,
            assigned_officer_id="actor_dev_cyber_admin",
            assigned_officer_name="R. Kulkarni",
            sla_state="BREACHED",
            sla_remaining_hours=-3,
            submitted_at=base - timedelta(hours=20),
            updated_at=base + timedelta(hours=12),
            config_id="CASE_CYBER_SECURITY_ATTACKS",
            workflow_stage_id="STAGE_LOG_PRESERVATION",
            dynamic_fields={
                "target_asset_type": "Public Portal",
                "attack_vector": "Credential Stuffing",
                "affected_endpoints_count": 140,
                "cvss_severity_score": 7.8,
                "containment_active": True,
                "cert_incident_ref": "CERT-DEMO-060",
            },
            prediction_status=flag_disabled_pred,
            timeline=[
                evt(
                    "CIP-DEMO-2026-0060",
                    1,
                    -20,
                    "CASE_SUBMITTED",
                    "Grievance Submitted",
                    "Incident logs packaged for Cybercrime Cell triage.",
                ),
                evt(
                    "CIP-DEMO-2026-0060",
                    2,
                    12,
                    "STATUS_CHANGED",
                    "Escalated for CERT Review",
                    "Marked emergency due to public service disruption.",
                    actor_id="actor_dev_district_admin",
                    actor_name="A. Deshmukh",
                    actor_role="ROLE_DISTRICT_ADMIN",
                ),
            ],
        ),
        StoredGrievance(
            grievance_id="CIP-DEMO-2026-0065",
            case_reference="CIP-DEMO-2026-0065",
            title="Coordinated Defamatory Messaging Across Community Groups",
            summary=(
                "Fictional harassment complaint involving repeated anonymous threats across "
                "messaging channels; human review recommended."
            ),
            domain_id="CYBERCRIME",
            domain_label="Cybercrime",
            category_id="CYBER_HARASSMENT_SOCIAL",
            category_label="Online Harassment & Social Media Abuse",
            workspace_id="CYBERCRIME_WORKSPACE",
            status="CLARIFICATION_REQUESTED",
            priority="P3",
            severity="MEDIUM",
            is_emergency=False,
            is_restricted=False,
            jurisdiction_id="DIST-01",
            jurisdiction_label="District-01 Metro North",
            department_id="DEPT-CYBER-CELL",
            citizen_contact_masked="Citizen-Demo-0065 (+91-XXXX-XX6590)",
            incident_location_label="District-01 · South Market",
            intake_channel="Web Portal",
            evidence_count=0,
            assigned_officer_id=None,
            assigned_officer_name=None,
            sla_state="AT_RISK",
            sla_remaining_hours=6,
            submitted_at=base + timedelta(hours=1),
            updated_at=base + timedelta(hours=14),
            config_id="CASE_CYBER_HARASSMENT_SOCIAL",
            workflow_stage_id="STAGE_THREAT_SCREEN",
            dynamic_fields={
                "platform_name": "CommunityGram Demo",
                "immediate_threat_flag": False,
                "abusive_handles_count": 4,
            },
            prediction_status=flag_disabled_pred,
            timeline=[
                evt(
                    "CIP-DEMO-2026-0065",
                    1,
                    1,
                    "CASE_SUBMITTED",
                    "Grievance Submitted",
                    "Citizen requested follow-up confirmation on message timestamps.",
                )
            ],
        ),
        StoredGrievance(
            grievance_id="CIP-DEMO-2026-0071",
            case_reference="CIP-DEMO-2026-0071",
            title="Unlicensed Digital Classifieds Listing Dispute",
            summary=(
                "Fictional complaint regarding deceptive electronics listing resolved "
                "via platform takedown confirmation."
            ),
            domain_id="CYBERCRIME",
            domain_label="Cybercrime",
            category_id="CYBER_OTHER",
            category_label="Other Cybercrime",
            workspace_id="CYBERCRIME_WORKSPACE",
            status="RESOLVED",
            priority="P4",
            severity="LOW",
            is_emergency=False,
            is_restricted=False,
            jurisdiction_id="DIST-01",
            jurisdiction_label="District-01 Metro North",
            department_id="DEPT-CYBER-CELL",
            citizen_contact_masked="Citizen-Demo-0071 (+91-XXXX-XX7104)",
            incident_location_label="District-01 · West Extension",
            intake_channel="Web Portal",
            evidence_count=0,
            assigned_officer_id="actor_dev_cyber_admin",
            assigned_officer_name="R. Kulkarni",
            sla_state="ON_TRACK",
            sla_remaining_hours=40,
            submitted_at=base - timedelta(days=2),
            updated_at=base + timedelta(hours=16),
            config_id="CASE_CYBER_OTHER_DEFAULT",
            workflow_stage_id="STAGE_RESOLUTION",
            dynamic_fields={
                "digital_channel": "Classifieds Demo",
                "takedown_confirmed": True,
                "review_timestamp_utc": "2026-12-02T01:00:00Z",
            },
            prediction_status=flag_disabled_pred,
            timeline=[
                evt(
                    "CIP-DEMO-2026-0071",
                    1,
                    -40,
                    "CASE_SUBMITTED",
                    "Grievance Submitted",
                    "Initial classifieds complaint registered.",
                ),
                evt(
                    "CIP-DEMO-2026-0071",
                    2,
                    16,
                    "STATUS_CHANGED",
                    "Marked Resolved",
                    "Marketplace confirmed listing deactivation.",
                    actor_id="actor_dev_cyber_admin",
                    actor_name="R. Kulkarni",
                    actor_role="ROLE_CYBER_SUPERVISOR",
                ),
            ],
        ),
        StoredGrievance(
            grievance_id="CIP-DEMO-2026-0078",
            case_reference="CIP-DEMO-2026-0078",
            title="District-02 Cross-Jurisdiction Wallet Mule Alert",
            summary=(
                "Fictional financial fraud report originating in District-02 involving rapid "
                "prepaid wallet transfers; included to enforce jurisdiction scoping."
            ),
            domain_id="CYBERCRIME",
            domain_label="Cybercrime",
            category_id="CYBER_FINANCIAL_FRAUD",
            category_label="Online Financial Fraud",
            workspace_id="CYBERCRIME_WORKSPACE",
            status="TRIAGE",
            priority="P2",
            severity="HIGH",
            is_emergency=False,
            is_restricted=False,
            jurisdiction_id="DIST-02",
            jurisdiction_label="District-02 Riverfront",
            department_id="DEPT-CYBER-FIN-FRAUD",
            citizen_contact_masked="Citizen-Demo-0078 (+91-XXXX-XX7811)",
            incident_location_label="District-02 · Station Road",
            intake_channel="Helpline 1930",
            evidence_count=0,
            assigned_officer_id="actor_dev_fin_fraud_officer",
            assigned_officer_name="M. Joshi",
            sla_state="ON_TRACK",
            sla_remaining_hours=20,
            submitted_at=base + timedelta(hours=9),
            updated_at=base + timedelta(hours=9),
            config_id="CASE_CYBER_FINANCIAL_FRAUD",
            workflow_stage_id="STAGE_INTAKE",
            dynamic_fields={
                "fraud_channel": "E-Wallet",
                "reported_loss_inr": 19800.0,
                "freeze_requested": False,
            },
            prediction_status=flag_disabled_pred,
            timeline=[
                evt(
                    "CIP-DEMO-2026-0078",
                    1,
                    9,
                    "CASE_SUBMITTED",
                    "Grievance Submitted",
                    "Routed to cross-district financial fraud specialist queue.",
                )
            ],
        ),
        StoredGrievance(
            grievance_id="CIP-DEMO-2026-0084",
            case_reference="CIP-DEMO-2026-0084",
            title="Restricted Women Safety Online Stalking Escalation",
            summary=(
                "Restricted special-cell demo case involving targeted online stalking and "
                "doxxing threats; visible only to Women Safety cleared officers."
            ),
            domain_id="WOMEN_SAFETY",
            domain_label="Women Safety",
            category_id="RESTRICTED_WOMEN_HARASSMENT_ONLINE",
            category_label="Restricted Women Safety Online Harassment",
            workspace_id="WOMEN_SAFETY",
            status="IN_REVIEW",
            priority="P1",
            severity="CRITICAL",
            is_emergency=True,
            is_restricted=True,
            jurisdiction_id="DIST-01",
            jurisdiction_label="District-01 Metro North",
            department_id="DEPT-WOMEN-SAFETY",
            citizen_contact_masked="Protected-Survivor-0084 (Masked)",
            incident_location_label="District-01 · Redacted Special Cell",
            intake_channel="Special Cell Helpline",
            evidence_count=0,
            assigned_officer_id="actor_dev_women_safety_officer",
            assigned_officer_name="S. Nair",
            sla_state="AT_RISK",
            sla_remaining_hours=2,
            submitted_at=base + timedelta(hours=5),
            updated_at=base + timedelta(hours=7),
            config_id="CASE_WOMEN_SAFETY",
            workflow_stage_id="STAGE_PROTECTION_ACTION",
            dynamic_fields={
                "confidentiality_requested": True,
                "support_referral_status": "Referred",
                "safeguarding_notes": "Restricted cell protection review underway.",
            },
            prediction_status=unavailable_pred,
            timeline=[
                evt(
                    "CIP-DEMO-2026-0084",
                    1,
                    5,
                    "CASE_SUBMITTED",
                    "Restricted Intake Logged",
                    "Protected record isolated inside WOMEN_SAFETY workspace.",
                )
            ],
        ),
        StoredGrievance(
            grievance_id="CIP-DEMO-2026-0092",
            case_reference="CIP-DEMO-2026-0092",
            title="Restricted Child Safeguarding Priority Alert (Zero Preview)",
            summary=(
                "Restricted POCSO/IT Act Sec 67B safeguarding demo case requiring strict "
                "child-protection clearance; evidence preview permanently disabled in D04."
            ),
            domain_id="CHILD_PROTECTION",
            domain_label="Child Protection",
            category_id="RESTRICTED_CSAM",
            category_label="Restricted Child Safeguarding (CSAM)",
            workspace_id="CHILD_PROTECTION",
            status="ESCALATED",
            priority="P1",
            severity="CRITICAL",
            is_emergency=True,
            is_restricted=True,
            jurisdiction_id="DIST-01",
            jurisdiction_label="District-01 Metro North",
            department_id="DEPT-CHILD-PROTECTION",
            citizen_contact_masked="Protected-Minor-Guard-0092 (Masked)",
            incident_location_label="District-01 · Redacted Safeguarding Cell",
            intake_channel="Mandatory Cyber Tipline",
            evidence_count=0,
            assigned_officer_id="actor_dev_child_protection_officer",
            assigned_officer_name="K. Verma",
            sla_state="AT_RISK",
            sla_remaining_hours=1,
            submitted_at=base + timedelta(hours=11),
            updated_at=base + timedelta(hours=11),
            config_id="CASE_CHILD_PROTECTION",
            workflow_stage_id="STAGE_SAFEGUARD_HOLD",
            dynamic_fields={
                "tipline_source_ref": "TIPLINE-DEMO-092",
                "safeguarding_liaison_status": "Pending Specialist Review",
            },
            prediction_status=unavailable_pred,
            optional_fields_notes="Evidence previews disabled per 09_child_protection policy.",
            timeline=[
                evt(
                    "CIP-DEMO-2026-0092",
                    1,
                    11,
                    "CASE_SUBMITTED",
                    "Safeguarding Alert Created",
                    "Mandatory human review initiated under Child Protection clearance.",
                )
            ],
        ),
        StoredGrievance(
            grievance_id="CIP-DEMO-2026-0099",
            case_reference="CIP-DEMO-2026-0099",
            title="Restricted Non-Consensual Content Takedown Review",
            summary=(
                "Restricted specialist queue case requiring urgent platform preservation and "
                "sensitive content review clearance."
            ),
            domain_id="WOMEN_SAFETY",
            domain_label="Women Safety",
            category_id="RESTRICTED_ONLINE_SEXUAL_ABUSE",
            category_label="Restricted Online Sexual Abuse",
            workspace_id="SENSITIVE_CONTENT_REVIEW",
            status="IN_REVIEW",
            priority="P1",
            severity="HIGH",
            is_emergency=True,
            is_restricted=True,
            jurisdiction_id="DIST-02",
            jurisdiction_label="District-02 Riverfront",
            department_id="DEPT-SENSITIVE-REVIEW",
            citizen_contact_masked="Protected-Reporter-0099 (Masked)",
            incident_location_label="District-02 · Redacted Specialist Queue",
            intake_channel="Special Cell Intake",
            evidence_count=0,
            assigned_officer_id="actor_dev_sensitive_reviewer",
            assigned_officer_name="N. Iyer",
            sla_state="ON_TRACK",
            sla_remaining_hours=10,
            submitted_at=base + timedelta(hours=13),
            updated_at=base + timedelta(hours=13),
            config_id="CASE_SENSITIVE_CONTENT_REVIEW",
            workflow_stage_id="STAGE_SPECIALIST_REVIEW",
            dynamic_fields={
                "preservation_notice_sent": True,
                "specialist_review_note": "Priority specialist takedown review.",
            },
            prediction_status=unavailable_pred,
            timeline=[
                evt(
                    "CIP-DEMO-2026-0099",
                    1,
                    13,
                    "CASE_SUBMITTED",
                    "Restricted Specialist Intake",
                    "Assigned to Sensitive Content Review Cell for human oversight.",
                )
            ],
        ),
        StoredGrievance(
            grievance_id="CIP-DEMO-2026-0110",
            case_reference="CIP-DEMO-2026-0110",
            title="Reopened Commuter Locker Device Theft Complaint",
            summary=(
                "Fictional property & theft grievance reopened after serial identifier "
                "verification from municipal transit counter."
            ),
            domain_id="PROPERTY_THEFT",
            domain_label="Property & Theft",
            category_id="PROPERTY_THEFT_OTHER",
            category_label="Property & Physical Theft",
            workspace_id="GENERAL_GRIEVANCES",
            status="REOPENED",
            priority="P3",
            severity="MEDIUM",
            is_emergency=False,
            is_restricted=False,
            jurisdiction_id="DIST-01",
            jurisdiction_label="District-01 Metro North",
            department_id="DEPT-GENERAL-TRIAGE",
            citizen_contact_masked="Citizen-Demo-0110 (+91-XXXX-XX1105)",
            incident_location_label="District-01 · Transit Terminal 2",
            intake_channel="Walk-In Counter",
            evidence_count=0,
            assigned_officer_id="actor_dev_general_admin",
            assigned_officer_name="P. Gokhale",
            sla_state="ON_TRACK",
            sla_remaining_hours=32,
            submitted_at=base - timedelta(days=5),
            updated_at=base + timedelta(hours=15),
            config_id="CASE_GENERAL_PROPERTY",
            workflow_stage_id="STAGE_TRANSIT_RECOVERY",
            dynamic_fields={
                "asset_category": "Transit Locker Item",
                "serial_or_imei_ref": "ASSET-DEMO-110",
                "estimated_item_value_inr": 28000.0,
                "cctv_available": True,
                "location_notes": "Terminal 2 CCTV timestamp matched.",
            },
            prediction_status=unavailable_pred,
            timeline=[
                evt(
                    "CIP-DEMO-2026-0110",
                    1,
                    -100,
                    "CASE_SUBMITTED",
                    "Grievance Submitted",
                    "Initial property loss complaint filed.",
                ),
                evt(
                    "CIP-DEMO-2026-0110",
                    2,
                    15,
                    "STATUS_CHANGED",
                    "Case Reopened",
                    "Reopened following CCTV timestamp match at Transit Terminal 2.",
                    actor_id="actor_dev_general_admin",
                    actor_name="P. Gokhale",
                    actor_role="ROLE_INTAKE_TRIAGE_OFFICER",
                ),
            ],
        ),
        StoredGrievance(
            grievance_id="CIP-DEMO-2026-0115",
            case_reference="CIP-DEMO-2026-0115",
            title="Ambiguous Cross-Channel Account Lockout Submission",
            summary=(
                "Fictional unassigned intake case with ambiguous wording spanning "
                "utility billing and email lockout; pending human triage classification."
            ),
            domain_id="CYBERCRIME",
            domain_label="Cybercrime",
            category_id="UNCLASSIFIED",
            category_label="Unclassified / Ambiguous Intake",
            workspace_id="GENERAL_GRIEVANCES",
            status="TRIAGE",
            priority="P4",
            severity="UNKNOWN",
            is_emergency=False,
            is_restricted=False,
            jurisdiction_id="DIST-01",
            jurisdiction_label="District-01 Metro North",
            department_id="DEPT-GENERAL-TRIAGE",
            citizen_contact_masked="Citizen-Demo-0115 (+91-XXXX-XX1159)",
            incident_location_label="District-01 · Unspecified",
            intake_channel="Email Intake",
            evidence_count=0,
            assigned_officer_id=None,
            assigned_officer_name=None,
            sla_state="ON_TRACK",
            sla_remaining_hours=44,
            submitted_at=base + timedelta(hours=17),
            updated_at=base + timedelta(hours=17),
            classification_status="AMBIGUOUS",
            config_id=None,
            workflow_stage_id="STAGE_FALLBACK_TRIAGE",
            dynamic_fields={
                "proposed_domain_hint": "CYBERCRIME",
                "requires_manual_reclassification": True,
                "triage_notes": "Awaiting manual domain routing confirmation.",
            },
            prediction_status=unavailable_pred,
            optional_fields_notes="No supporting attachments or device telemetry supplied.",
            classification_confidence_note=(
                "Ambiguous intake description; automated taxonomy assignment deferred."
            ),
            timeline=[
                evt(
                    "CIP-DEMO-2026-0115",
                    1,
                    17,
                    "CASE_SUBMITTED",
                    "Intake Queued for Classification",
                    "Held in GENERAL_GRIEVANCES triage desk for manual domain routing.",
                )
            ],
        ),
    ]
    for fixture in fixtures:
        fixture.classified_at = fixture.submitted_at
        if fixture.assigned_officer_id:
            fixture.first_assigned_at = fixture.submitted_at + timedelta(hours=1)
        if fixture.status == "RESOLVED":
            fixture.first_resolved_at = fixture.updated_at
        if fixture.status == "CLOSED":
            fixture.verified_closed_at = fixture.updated_at
        if fixture.status == "REOPENED":
            fixture.reopened_at = fixture.updated_at

        fixture.lifecycle_events.append(
            GrievanceLifecycleEventRecord(
                lifecycle_event_id=f"lce_{fixture.grievance_id.lower()}_reg",
                grievance_id=fixture.grievance_id,
                event_kind="REGISTERED",
                case_status_at_observation="SUBMITTED",
                workflow_stage_id=fixture.workflow_stage_id,
                occurred_at=fixture.submitted_at,
                observed_at=fixture.submitted_at,
                actor_id="system_intake",
                actor_role="SYSTEM",
                provenance="DEMO_SIMULATION",
                is_training_eligible=False,
                notes="Fictional demonstration intake registration timestamp.",
            )
        )
        fixture.lifecycle_events.append(
            GrievanceLifecycleEventRecord(
                lifecycle_event_id=f"lce_{fixture.grievance_id.lower()}_cls",
                grievance_id=fixture.grievance_id,
                event_kind="CLASSIFIED",
                case_status_at_observation=fixture.status,
                workflow_stage_id=fixture.workflow_stage_id,
                occurred_at=fixture.classified_at,
                observed_at=fixture.classified_at,
                actor_id="system_intake",
                actor_role="SYSTEM",
                provenance="DEMO_SIMULATION",
                is_training_eligible=False,
                notes=f"Demo classification status: {fixture.classification_status}.",
            )
        )
    return fixtures


def _build_seed_intake_records() -> dict[str, StoredIntakeRecord]:
    """Deterministic fictional intake fixtures for B01; strictly omits CIP-DEMO-2026-0115."""
    base = datetime(2026, 12, 1, 9, 0, tzinfo=UTC)

    def rec(
        grievance_id: str,
        hours_offset: int,
        complainant_ref: str,
        original_text: str,
        *,
        display_name: str | None = None,
        authorized_contact: str | None = None,
        precise_location: str | None = None,
        preferred_language: str | None = "English (en)",
        masked_text: str | None = None,
        narrative_sensitive: bool = False,
        original_language: str | None = "English (en)",
        translated_text: str | None = None,
        translated_masked_text: str | None = None,
        translation_target_language: str | None = None,
        translation_method: str | None = None,
        voice_recording_available: bool = False,
        voice_duration: int | None = None,
        voice_transcript_text: str | None = None,
        transcript_sensitive: bool = False,
        voice_transcript_language: str | None = None,
    ) -> StoredIntakeRecord:
        ts = base + timedelta(hours=hours_offset)
        return StoredIntakeRecord(
            grievance_id=grievance_id,
            complainant_reference=complainant_ref,
            complainant_display_name_fictional=display_name,
            authorized_contact_fictional=authorized_contact,
            precise_location_fictional=precise_location,
            preferred_language=preferred_language,
            original_complaint_text=original_text,
            original_complaint_masked_text=masked_text,
            narrative_has_sensitive_pii=narrative_sensitive,
            original_language=original_language,
            translated_complaint_text=translated_text,
            translated_complaint_masked_text=translated_masked_text,
            translation_target_language=translation_target_language,
            translation_method=translation_method,
            voice_recording_available=voice_recording_available,
            voice_recording_duration_seconds=voice_duration,
            voice_transcript_text=voice_transcript_text,
            transcript_has_sensitive_pii=transcript_sensitive,
            voice_transcript_language=voice_transcript_language,
            submitted_at=ts,
            created_at=ts,
        )

    records = [
        # Bilingual financial fraud case (no audio/transcript)
        rec(
            "CIP-DEMO-2026-0042",
            0,
            "Citizen-Demo-0042",
            (
                "मदत हवी आहे — बनावट केवायसी एसएमएसद्वारे माझ्या बँक खात्यातून "
                "परवानगीशिवाय INR 42,500 यूपीआय द्वारे वळवले गेले आहेत (Demo Bank Ref DEMO-NPCI-42)."
            ),
            display_name="Fictional Citizen A. Rao (Demo)",
            authorized_contact="+91-98000-04201 · demo-0042@example.invalid",
            precise_location="Flat 4B, Demo Civic Residency, Sector 7, DIST-01 (Fictional)",
            preferred_language="Marathi (mr)",
            original_language="Marathi (mr)",
            translated_text=(
                "Assistance required — INR 42,500 was debited without authorization via UPI "
                "collect requests after a spoofed KYC SMS alert (Demo Bank Ref DEMO-NPCI-42)."
            ),
            translation_target_language="English (en)",
            translation_method="Human Intake Translation",
        ),
        # Unassigned helpline fraud case (voice recorded + transcript, no translation)
        rec(
            "CIP-DEMO-2026-0043",
            4,
            "Citizen-Demo-0043",
            (
                "Full helpline statement (fictional): Received a fake parcel verification "
                "URL requesting demo debit card CVV approval; INR 12,000 was debited later."
            ),
            display_name="Fictional Citizen R. Mehta (Demo)",
            authorized_contact="+91-98000-04308 · demo-0043@example.invalid",
            precise_location="Ward 12 Commercial Arcade, DIST-01 (Fictional)",
            voice_recording_available=True,
            voice_duration=94,
            voice_transcript_text=(
                "Helpline 1930 demo transcript: Caller reports spoofed parcel link at 12:30 "
                "IST; bank freeze ticket logged prior to helpline handoff."
            ),
            voice_transcript_language="English (en)",
        ),
        # Identity theft with narrative/transcript PII requiring field-level clearance
        rec(
            "CIP-DEMO-2026-0051",
            3,
            "Citizen-Demo-0051",
            (
                "Original report: Lookalike social profile contacted neighborhood members "
                "via direct line +91-98000-05112 and private ID REF-5112 requesting transfer."
            ),
            masked_text=(
                "Original report (masked): Lookalike social profile contacted neighborhood "
                "via [REDACTED CONTACT] and [REDACTED PRIVATE REF] requesting transfer."
            ),
            narrative_sensitive=True,
            display_name="Fictional Citizen S. Kulkarni (Demo)",
            authorized_contact="+91-98000-05112 · demo-0051@example.invalid",
            precise_location="Civic Zone Block C, DIST-01 (Fictional)",
            voice_recording_available=True,
            voice_duration=62,
            voice_transcript_text=(
                "Clearance-gated transcript containing unmasked callback +91-98000-05112 "
                "and complainant household contact details."
            ),
            transcript_sensitive=True,
            voice_transcript_language="English (en)",
        ),
        rec(
            "CIP-DEMO-2026-0060",
            1,
            "Municipal-Ops-0060",
            (
                "Original CERT intake note: Anomalous credential stuffing spike logged "
                "against municipal clinic SSO."
            ),
            authorized_contact="security-desk-0060@example.invalid",
        ),
        rec(
            "CIP-DEMO-2026-0065",
            6,
            "Citizen-Demo-0065",
            (
                "Original intake statement: Coordinated defamatory threads reported on "
                "neighborhood board."
            ),
            authorized_contact="+91-98000-06509 · demo-0065@example.invalid",
        ),
        rec(
            "CIP-DEMO-2026-0071",
            8,
            "Citizen-Demo-0071",
            (
                "Original intake statement: Classifieds listing collected advance fee "
                "without fulfilment."
            ),
            authorized_contact="+91-98000-07104 · demo-0071@example.invalid",
        ),
        rec(
            "CIP-DEMO-2026-0078",
            2,
            "Citizen-Demo-0078",
            (
                "Original District-02 helpline intake: Multi-hop mule wallet alert "
                "totaling INR 88,000."
            ),
            display_name="Fictional Citizen D. Sawant (Demo)",
            authorized_contact="+91-98000-07803 · demo-0078@example.invalid",
            precise_location="Transit Node Sector 4, DIST-02 (Fictional)",
        ),
        # Restricted special-cell intake records
        rec(
            "CIP-DEMO-2026-0084",
            5,
            "Protected-Survivor-0084",
            (
                "मूल विवरण (काल्पनिक डेमो): ऑनलाइन पीछा करने और निजी संपर्क सार्वजनिक करने "
                "की धमकियां प्राप्त हुई हैं; विशेष प्रकोष्ठ सहायता आवश्यक है।"
            ),
            masked_text=(
                "Restricted special-cell submission; clearance required to inspect full "
                "statement."
            ),
            narrative_sensitive=True,
            display_name="Protected Witness 0084 (Fictional Demo)",
            authorized_contact="Women Safety Liaison Desk Ext-8401 (Demo Only)",
            precise_location="DIST-01 Safezone Liaison Point 4 (Fictional)",
            preferred_language="Hindi (hi)",
            original_language="Hindi (hi)",
            translated_text=(
                "Original statement (fictional demo): Sustained online stalking and "
                "doxxing threats reported via special cell helpline; protective triage "
                "requested."
            ),
            translated_masked_text="Restricted translation; clearance required.",
            translation_target_language="English (en)",
            translation_method="Special Cell Translator",
            voice_recording_available=True,
            voice_duration=118,
            voice_transcript_text=(
                "Cleared special-cell transcript (fictional): Caller requested urgent digital "
                "takedown coordination and anonymized contact handling."
            ),
            transcript_sensitive=True,
            voice_transcript_language="English (en)",
        ),
        rec(
            "CIP-DEMO-2026-0092",
            7,
            "Protected-Reporter-0092",
            (
                "Mandatory cyber tipline referral statement (fictional safeguarded "
                "demonstration fixture)."
            ),
            narrative_sensitive=True,
            display_name="Protected Safeguarding Reporter 0092 (Demo)",
            authorized_contact="Child Safeguarding Helpline Ext-9201 (Demo Only)",
        ),
        rec(
            "CIP-DEMO-2026-0099",
            9,
            "Protected-Complainant-0099",
            (
                "Original special-cell takedown intake requesting urgent image hash block "
                "and isolation."
            ),
            narrative_sensitive=True,
            display_name="Protected Complainant 0099 (Demo)",
            authorized_contact="Sensitive Review Liaison Ext-9901 (Demo Only)",
        ),
        # General grievance walk-in (no translation, no recording/transcript)
        rec(
            "CIP-DEMO-2026-0110",
            10,
            "Citizen-Demo-0110",
            (
                "Immutable Walk-In Desk Statement: Commuter locker B-14 showed duplicate-key "
                "tampering between 17:15 and 18:10 IST; tablet serial ref DEMO-TAB-110 "
                "logged by clerk."
            ),
            display_name="Fictional Citizen P. Nair (Demo)",
            authorized_contact="+91-98000-11014 · demo-0110@example.invalid",
            precise_location="Metro North Commuter Concourse B-14, DIST-01 (Fictional)",
            preferred_language="English (en)",
            original_language="English (en)",
        ),
    ]
    return {item.grievance_id: item for item in records}


def _build_seed_location_records() -> dict[str, StoredCaseLocationRecord]:
    """Build explicit fictional geospatial & jurisdiction fixtures across all 10 demo cases."""
    base = datetime(2026, 12, 1, 9, 0, tzinfo=UTC)

    def loc(
        gid: str,
        reported: str,
        jurisdiction_id: str,
        jurisdiction_label: str,
        *,
        precise: str | None = None,
        complainant_note: str | None = None,
        same_as_incident: bool | None = None,
        locality: str | None = None,
        city: str | None = "Metro North (Demo)",
        postal: str | None = None,
        online_only: bool = False,
        j_type: str = "POLICE_DISTRICT",
        station: str | None = None,
        j_status: JurisdictionResolutionStatusLiteral = "MATCHED",
        cross_note: str | None = None,
        lat: float | None = None,
        lng: float | None = None,
        precision: CoordinatePrecisionLiteral = "UNAVAILABLE",
        accuracy: float | None = None,
        loc_src: LocationSourceLiteral = "CITIZEN_REPORTED",
        coord_src: LocationSourceLiteral = "NONE",
        verif: LocationVerificationStatusLiteral = "UNVERIFIED",
        occurred_offset_hours: float | None = 0.0,
    ) -> StoredCaseLocationRecord:
        occurred = (
            base + timedelta(hours=occurred_offset_hours)
            if occurred_offset_hours is not None
            else None
        )
        return StoredCaseLocationRecord(
            grievance_id=gid,
            reported_location_label=reported,
            precise_location_label=precise,
            complainant_location_note=complainant_note,
            is_same_as_incident_location=same_as_incident,
            locality_or_ward=locality,
            city_or_tehsil=city,
            postal_code=postal,
            is_online_only=online_only,
            jurisdiction_id=jurisdiction_id,
            jurisdiction_label=jurisdiction_label,
            jurisdiction_type=j_type,
            station_or_unit_name=station,
            jurisdiction_resolution_status=j_status,
            cross_jurisdiction_note=cross_note,
            latitude=lat,
            longitude=lng,
            srid=4326,
            coordinate_precision=precision,
            accuracy_radius_meters=accuracy,
            location_source=loc_src,
            coordinate_source=coord_src,
            verification_status=verif,
            incident_occurred_at=occurred,
            data_provenance="DEMONSTRATION",
            is_demo=True,
            updated_by_actor_id="system_seed",
            updated_by_name="CIPHER Demo Seed",
            last_change_reason="Initial fictional B04 location seed fixture.",
            recorded_at=base,
            updated_at=base,
            record_version=1,
        )

    rows = [
        # 1. Exact coordinates in DIST-01 (financial fraud cluster center)
        loc(
            "CIP-DEMO-2026-0042",
            "District-01 · Sector 7 (Approximate)",
            "DIST-01",
            "District-01 Metro North",
            precise="ATM Kiosk #4, Sector 7 Shopping Arcade, DIST-01 (Fictional)",
            complainant_note="Complainant resides in Ward 9 (distinct from kiosk site).",
            same_as_incident=False,
            locality="Sector 7 / Ward 14",
            postal="400001",
            station="Metro North Financial Cyber Desk",
            lat=19.07602,
            lng=72.87771,
            precision="EXACT_POINT",
            accuracy=45.0,
            loc_src="OFFICER_VERIFIED",
            coord_src="OFFICER_VERIFIED",
            verif="OFFICER_VERIFIED",
            occurred_offset_hours=-3.0,
        ),
        # 2. Approximate coordinates in DIST-01 (~1.01 km from 0042, same category)
        loc(
            "CIP-DEMO-2026-0043",
            "District-01 · Ward 12",
            "DIST-01",
            "District-01 Metro North",
            precise="Parcel Courier Hub 12, Eastern Link Road, DIST-01 (Fictional)",
            complainant_note="Reported via citizen mobile helpline.",
            same_as_incident=True,
            locality="Ward 12",
            postal="400012",
            station="Metro North Financial Cyber Desk",
            lat=19.08420,
            lng=72.88190,
            precision="APPROXIMATE_LOCALITY",
            accuracy=650.0,
            loc_src="CITIZEN_REPORTED",
            coord_src="CITIZEN_REPORTED",
            verif="UNVERIFIED",
            occurred_offset_hours=-1.0,
        ),
        # 3. Geocoder-suggested locality in DIST-01 (~0.60 km from 0042)
        loc(
            "CIP-DEMO-2026-0051",
            "District-01 · Civic Zone",
            "DIST-01",
            "District-01 Metro North",
            precise="Civic Auditorium Block C, Civic Zone, DIST-01 (Fictional)",
            complainant_note="Office location separate from complainant residence.",
            same_as_incident=False,
            locality="Civic Zone",
            postal="400003",
            station="Cybercrime Investigation Cell (DIST-01)",
            lat=19.07180,
            lng=72.87420,
            precision="APPROXIMATE_LOCALITY",
            accuracy=500.0,
            loc_src="INTAKE_PARSED",
            coord_src="GEOCODER_VERIFIED",
            verif="GEOCODER_SUGGESTED",
            occurred_offset_hours=2.0,
        ),
        # 4. Exact point in DIST-01 (~0.66 km from 0042)
        loc(
            "CIP-DEMO-2026-0060",
            "District-01 · Central Hub",
            "DIST-01",
            "District-01 Metro North",
            precise="Municipal Clinic Gate 2, Central Hub, DIST-01 (Fictional)",
            locality="Central Hub",
            postal="400004",
            station="Cybercrime Investigation Cell (DIST-01)",
            lat=19.08110,
            lng=72.88090,
            precision="EXACT_POINT",
            accuracy=60.0,
            loc_src="OFFICER_VERIFIED",
            coord_src="OFFICER_VERIFIED",
            verif="OFFICER_VERIFIED",
            occurred_offset_hours=-48.0,
        ),
        # 5. Online-only incident (explicit non-physical incident -> no coordinates)
        loc(
            "CIP-DEMO-2026-0065",
            "District-01 · South Market (Online Channels)",
            "DIST-01",
            "District-01 Metro North",
            online_only=True,
            locality="South Market",
            station="Cybercrime Investigation Cell (DIST-01)",
            lat=None,
            lng=None,
            precision="UNAVAILABLE",
            accuracy=None,
            loc_src="CITIZEN_REPORTED",
            coord_src="NONE",
            verif="UNVERIFIED",
            occurred_offset_hours=0.0,
        ),
        # 6. Older historical incident outside 7d/30d window (-45 days)
        loc(
            "CIP-DEMO-2026-0071",
            "District-01 · West Extension",
            "DIST-01",
            "District-01 Metro North",
            locality="West Extension",
            station="Cybercrime Investigation Cell (DIST-01)",
            lat=19.07850,
            lng=72.87910,
            precision="APPROXIMATE_LOCALITY",
            accuracy=400.0,
            loc_src="CITIZEN_REPORTED",
            coord_src="INTAKE_PARSED",
            verif="UNVERIFIED",
            occurred_offset_hours=-(45 * 24.0),
        ),
        # 7. Cross-jurisdiction DIST-02 (~19 km away)
        loc(
            "CIP-DEMO-2026-0078",
            "District-02 · Station Road",
            "DIST-02",
            "District-02 Riverfront",
            precise="Riverfront Station ATM Concourse, DIST-02 (Fictional)",
            locality="Station Road",
            city="Riverfront (Demo)",
            postal="400201",
            station="District-02 Riverfront Station",
            j_status="CROSS_JURISDICTION",
            cross_note="Wallet transfer traced across DIST-01/DIST-02 boundary.",
            lat=19.21830,
            lng=72.97810,
            precision="APPROXIMATE_LOCALITY",
            accuracy=500.0,
            loc_src="OFFICER_VERIFIED",
            coord_src="GEOCODER_VERIFIED",
            verif="GEOCODER_SUGGESTED",
            occurred_offset_hours=5.0,
        ),
        # 8. Restricted Women Safety location (near DIST-01; strictly isolated)
        loc(
            "CIP-DEMO-2026-0084",
            "District-01 · Redacted Special Cell",
            "DIST-01",
            "District-01 Metro North",
            precise="Restricted Survivor Residence Block W-4, DIST-01 (Demo Cleared Only)",
            complainant_note="Survivor home address redacted outside Women Safety Cell.",
            same_as_incident=True,
            locality="Protected Zone DIST-01",
            station="Women Safety Special Cell",
            lat=19.07720,
            lng=72.87840,
            precision="EXACT_POINT",
            accuracy=35.0,
            loc_src="OFFICER_VERIFIED",
            coord_src="OFFICER_VERIFIED",
            verif="OFFICER_VERIFIED",
            occurred_offset_hours=3.0,
        ),
        # 9. Restricted Child Protection location without physical coordinates
        loc(
            "CIP-DEMO-2026-0092",
            "District-01 · Redacted Safeguarding Cell",
            "DIST-01",
            "District-01 Metro North",
            station="Child Safeguarding Unit",
            lat=None,
            lng=None,
            precision="UNAVAILABLE",
            accuracy=None,
            loc_src="INTAKE_PARSED",
            coord_src="NONE",
            verif="UNVERIFIED",
            occurred_offset_hours=10.0,
        ),
        # 10. Restricted Sensitive Content Review online-only case (DIST-02)
        loc(
            "CIP-DEMO-2026-0099",
            "District-02 · Redacted Specialist Queue",
            "DIST-02",
            "District-02 Riverfront",
            city="Riverfront (Demo)",
            online_only=True,
            station="Sensitive Content Review Cell",
            lat=None,
            lng=None,
            precision="UNAVAILABLE",
            accuracy=None,
            loc_src="INTAKE_PARSED",
            coord_src="NONE",
            verif="UNVERIFIED",
            occurred_offset_hours=12.0,
        ),
        # 11. Property theft physical hub location in DIST-01
        loc(
            "CIP-DEMO-2026-0110",
            "District-01 · Transit Terminal 2",
            "DIST-01",
            "District-01 Metro North",
            precise="Commuter Concourse Locker Bank B-14, Terminal 2, DIST-01 (Fictional)",
            locality="Transit Terminal 2",
            postal="400019",
            station="General Intake & Triage Desk",
            lat=19.06950,
            lng=72.86620,
            precision="EXACT_POINT",
            accuracy=30.0,
            loc_src="OFFICER_VERIFIED",
            coord_src="OFFICER_VERIFIED",
            verif="OFFICER_VERIFIED",
            occurred_offset_hours=-120.0,
        ),
        # 12. Ambiguous intake with missing coordinates AND missing occurrence timestamp
        loc(
            "CIP-DEMO-2026-0115",
            "District-01 · Unspecified",
            "DIST-01",
            "District-01 Metro North",
            j_status="UNRESOLVED",
            station="General Intake & Triage Desk",
            lat=None,
            lng=None,
            precision="UNAVAILABLE",
            accuracy=None,
            loc_src="NONE",
            coord_src="NONE",
            verif="UNVERIFIED",
            occurred_offset_hours=None,
        ),
    ]
    return {row.grievance_id: row for row in rows}


def _format_stale_reason(
    grievance_version: int, assessment_version: int, source_version: int
) -> str:
    return (
        f"Grievance updated to v{grievance_version} after assessment "
        f"v{assessment_version} (source v{source_version})."
    )


class InMemoryMockGrievanceRepository:
    """Deterministic mock repository backing isolated tests and offline development."""

    def __init__(self) -> None:
        self._items: dict[str, StoredGrievance] = {
            item.grievance_id: item for item in _build_seed_grievances()
        }
        self._intake_records: dict[str, StoredIntakeRecord] = _build_seed_intake_records()
        self._ai_assessments: dict[str, list[CaseAiIntelligenceResponse]] = {}
        self._priority_assessments: dict[str, list[CasePriorityAssessmentResponse]] = {}
        self._priority_overrides: dict[str, list[PriorityOverrideRecord]] = {}
        self._evidence_attachments: dict[str, list[StoredEvidenceRecord]] = {}
        self._evidence_ocr_records: dict[str, list[StoredEvidenceOcrRecord]] = {}
        self._evidence_audit_events: dict[str, list[AuditEventRecord]] = {}
        self._location_records: dict[str, StoredCaseLocationRecord] = (
            _build_seed_location_records()
        )
        self._location_recurrence_reviews: dict[str, list[StoredLocationRecurrenceReview]] = {}

    def list_all(self) -> list[StoredGrievance]:
        return list(self._items.values())

    def list_authorized(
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
    ) -> tuple[list[StoredGrievance], int]:
        from app.core.authz import can_actor_access_grievance

        priority_order = {"P1": 0, "P2": 1, "P3": 2, "P4": 3}
        search_lower = search.strip().lower() if search else ""
        filtered: list[StoredGrievance] = []
        for item in self._items.values():
            if not can_actor_access_grievance(actor, item)[0]:
                continue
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
                priority_order.get(item.priority, 99),
                -item.updated_at.timestamp(),
            )
        )
        total = len(filtered)
        start = (page - 1) * page_size
        return filtered[start : start + page_size], total

    def get_by_id(self, grievance_id: str) -> StoredGrievance | None:
        return self._items.get(grievance_id)

    def get_intake_by_grievance_id(self, grievance_id: str) -> StoredIntakeRecord | None:
        return self._intake_records.get(grievance_id)

    def get_timeline(self, grievance_id: str) -> list[CaseTimelineEvent]:
        item = self._items.get(grievance_id)
        if item is None:
            return []
        return sorted(item.timeline, key=lambda evt: evt.created_at, reverse=True)

    def get_lifecycle_events(self, grievance_id: str) -> list[GrievanceLifecycleEventRecord]:
        item = self._items.get(grievance_id)
        if item is None:
            return []
        return sorted(item.lifecycle_events, key=lambda evt: evt.occurred_at)

    def _mark_active_assessments_stale(self, grievance_id: str, new_version: int) -> None:
        ai_versions = self._ai_assessments.get(grievance_id, [])
        for idx, rec in enumerate(ai_versions):
            if rec.is_active and rec.source_grievance_version < new_version:
                ai_versions[idx] = rec.model_copy(
                    update={
                        "is_stale": True,
                        "stale_reason": _format_stale_reason(
                            new_version,
                            rec.assessment_version,
                            rec.source_grievance_version,
                        ),
                    }
                )
        prio_versions = self._priority_assessments.get(grievance_id, [])
        for idx, rec in enumerate(prio_versions):
            if rec.is_active and rec.source_grievance_version < new_version:
                prio_versions[idx] = rec.model_copy(
                    update={
                        "is_stale": True,
                        "stale_reason": _format_stale_reason(
                            new_version,
                            rec.assessment_version,
                            rec.source_grievance_version,
                        ),
                    }
                )

    def update_status(
        self,
        *,
        grievance_id: str,
        new_status: KnownStatusLiteral,
        updated_at: datetime,
        event: CaseTimelineEvent,
        lifecycle_event: GrievanceLifecycleEventRecord | None = None,
        expected_version: int | None = None,
    ) -> StoredGrievance:
        item = self._items[grievance_id]
        if expected_version is not None and item.version != expected_version:
            raise VersionConflictError(
                f"Expected version {expected_version}, found {item.version}."
            )
        item.status = new_status
        item.updated_at = updated_at
        if new_status == "RESOLVED":
            if item.first_resolved_at is None:
                item.first_resolved_at = updated_at
            item.sla_state = "COMPLETED"
        elif new_status == "CLOSED":
            item.verified_closed_at = updated_at
            item.sla_state = "COMPLETED"
        elif new_status == "REOPENED":
            item.reopened_at = updated_at
            if item.sla_state == "COMPLETED":
                item.sla_state = "ON_TRACK"
        item.version += 1
        item.timeline.append(event)
        if lifecycle_event is not None:
            item.lifecycle_events.append(lifecycle_event)
        self._mark_active_assessments_stale(grievance_id, item.version)
        return item

    def update_dynamic_fields(
        self,
        *,
        grievance_id: str,
        dynamic_fields: dict[str, Any],
        updated_at: datetime,
        event: CaseTimelineEvent,
        expected_version: int | None = None,
    ) -> StoredGrievance:
        item = self._items[grievance_id]
        if expected_version is not None and item.version != expected_version:
            raise VersionConflictError(
                f"Expected version {expected_version}, found {item.version}."
            )
        item.dynamic_fields = dict(dynamic_fields)
        item.updated_at = updated_at
        item.version += 1
        item.timeline.append(event)
        self._mark_active_assessments_stale(grievance_id, item.version)
        return item

    def get_active_ai_intelligence(
        self, grievance_id: str
    ) -> CaseAiIntelligenceResponse | None:
        item = self._items.get(grievance_id)
        versions = self._ai_assessments.get(grievance_id, [])
        active = next((rec for rec in versions if rec.is_active), None)
        if active is None or item is None:
            return None
        stale = active.is_stale or active.source_grievance_version < item.version
        return active.model_copy(
            update={
                "is_stale": stale,
                "stale_reason": (
                    _format_stale_reason(
                        item.version,
                        active.assessment_version,
                        active.source_grievance_version,
                    )
                    if stale
                    else None
                ),
            }
        )

    def list_ai_intelligence_versions(
        self, grievance_id: str
    ) -> list[CaseAiIntelligenceResponse]:
        return list(self._ai_assessments.get(grievance_id, []))

    def create_ai_intelligence_version(
        self,
        *,
        grievance_id: str,
        assessment: CaseAiIntelligenceResponse,
        source_grievance_version: int,
        created_at: datetime | None = None,
    ) -> CaseAiIntelligenceResponse:
        if grievance_id not in self._items:
            raise KeyError(grievance_id)
        existing = self._ai_assessments.setdefault(grievance_id, [])
        for idx, rec in enumerate(existing):
            if rec.is_active:
                existing[idx] = rec.model_copy(update={"is_active": False})
        next_ver = (max((r.assessment_version for r in existing), default=0)) + 1
        asm_id = build_ai_assessment_id()
        ts = created_at or datetime.now(UTC)
        review_state: Literal["NOT_ASSESSED", "REVIEW_PENDING"] = (
            "REVIEW_PENDING"
            if assessment.availability_status in {"AVAILABLE", "RESTRICTED_REDACTION"}
            else "NOT_ASSESSED"
        )
        created = assessment.model_copy(
            update={
                "grievance_id": grievance_id,
                "assessment_id": asm_id,
                "assessment_version": next_ver,
                "source_grievance_version": source_grievance_version,
                "is_active": True,
                "is_stale": False,
                "stale_reason": None,
                "created_at": ts,
                "record_version": 1,
                "review_status": review_state,
                "officer_review": OfficerReviewRecord(
                    assessment_id=asm_id,
                    assessment_version=next_ver,
                    review_status=review_state,
                    record_version=1,
                ),
                "review_history": [],
            }
        )
        existing.append(created)
        return created

    def record_ai_review(
        self,
        *,
        grievance_id: str,
        assessment_id: str,
        expected_assessment_version: int,
        expected_review_version: int,
        decision: Literal["ACCEPTED", "CORRECTED", "REJECTED"],
        reason: str,
        corrected_summary_text: str | None,
        actor: AdministratorIdentity,
        reviewed_at: datetime,
        timeline_event: CaseTimelineEvent,
        audit_record: AuditEventRecord,
    ) -> tuple[CaseAiIntelligenceResponse, AiReviewHistoryItem]:
        item = self._items[grievance_id]
        versions = self._ai_assessments.get(grievance_id, [])
        active_idx = next((i for i, r in enumerate(versions) if r.is_active), None)
        if active_idx is None:
            raise KeyError(f"No active AI assessment for {grievance_id}")
        active = versions[active_idx]
        if (
            active.assessment_id != assessment_id
            or active.assessment_version != expected_assessment_version
            or active.record_version != expected_review_version
        ):
            raise VersionConflictError(
                f"Expected assessment {assessment_id} v{expected_assessment_version} "
                f"(review v{expected_review_version}), found {active.assessment_id} "
                f"v{active.assessment_version} (review v{active.record_version})."
            )
        next_review_ver = active.record_version + 1
        history_item = AiReviewHistoryItem(
            review_event_id=build_ai_review_event_id(),
            assessment_id=assessment_id,
            assessment_version=active.assessment_version,
            actor_id=actor.actor_id,
            actor_name=actor.display_name,
            actor_role=actor.roles[0] if actor.roles else actor.role_label,
            previous_review_status=active.review_status,
            updated_review_status=decision,
            correction_reason=reason,
            corrected_summary_text=corrected_summary_text if decision == "CORRECTED" else None,
            reviewed_at=reviewed_at,
        )
        updated_review = OfficerReviewRecord(
            assessment_id=assessment_id,
            assessment_version=active.assessment_version,
            review_status=decision,
            reviewer_actor_id=actor.actor_id,
            reviewer_name=actor.display_name,
            reviewed_at=reviewed_at,
            previous_summary_reference=active.summary_text,
            corrected_summary_text=history_item.corrected_summary_text,
            correction_reason=reason,
            record_version=next_review_ver,
        )
        updated = active.model_copy(
            update={
                "review_status": decision,
                "record_version": next_review_ver,
                "officer_review": updated_review,
                "review_history": [history_item, *active.review_history],
            }
        )
        versions[active_idx] = updated
        item.timeline.append(timeline_event)
        _ = audit_record
        return updated, history_item

    def get_active_priority_assessment(
        self, grievance_id: str
    ) -> tuple[CasePriorityAssessmentResponse | None, list[PriorityOverrideRecord]]:
        item = self._items.get(grievance_id)
        overrides = list(self._priority_overrides.get(grievance_id, []))
        versions = self._priority_assessments.get(grievance_id, [])
        active = next((rec for rec in versions if rec.is_active), None)
        if active is None or item is None:
            return None, overrides
        stale = active.is_stale or active.source_grievance_version < item.version
        return (
            active.model_copy(
                update={
                    "current_priority": item.priority,
                    "current_severity": item.severity,
                    "is_emergency": item.is_emergency,
                    "record_version": item.version,
                    "is_stale": stale,
                    "stale_reason": (
                        _format_stale_reason(
                            item.version,
                            active.assessment_version,
                            active.source_grievance_version,
                        )
                        if stale
                        else None
                    ),
                    "latest_override": overrides[0] if overrides else None,
                    "override_history": overrides,
                }
            ),
            overrides,
        )

    def create_priority_assessment_version(
        self,
        *,
        grievance_id: str,
        assessment: CasePriorityAssessmentResponse,
        source_grievance_version: int,
        created_at: datetime | None = None,
    ) -> CasePriorityAssessmentResponse:
        item = self._items[grievance_id]
        existing = self._priority_assessments.setdefault(grievance_id, [])
        for idx, rec in enumerate(existing):
            if rec.is_active:
                existing[idx] = rec.model_copy(update={"is_active": False})
        next_ver = (max((r.assessment_version for r in existing), default=0)) + 1
        ts = created_at or datetime.now(UTC)
        created = assessment.model_copy(
            update={
                "grievance_id": grievance_id,
                "assessment_id": build_priority_assessment_id(),
                "assessment_version": next_ver,
                "source_grievance_version": source_grievance_version,
                "is_active": True,
                "is_stale": False,
                "stale_reason": None,
                "current_priority": item.priority,
                "current_severity": item.severity,
                "is_emergency": item.is_emergency,
                "record_version": item.version,
                "created_at": ts,
            }
        )
        existing.append(created)
        return created

    def override_priority(
        self,
        *,
        grievance_id: str,
        new_priority: PriorityLiteral,
        reason: str,
        actor: AdministratorIdentity,
        overridden_at: datetime,
        event: CaseTimelineEvent,
        audit_record: AuditEventRecord,
        expected_version: int,
        assessment_id: str | None = None,
    ) -> tuple[StoredGrievance, PriorityOverrideRecord]:
        item = self._items[grievance_id]
        if item.version != expected_version:
            raise VersionConflictError(
                f"Expected version {expected_version}, found {item.version}."
            )
        previous_priority = item.priority
        item.priority = new_priority
        item.updated_at = overridden_at
        item.version += 1
        item.timeline.append(event)
        self._mark_active_assessments_stale(grievance_id, item.version)
        override_entry = PriorityOverrideRecord(
            override_id=build_priority_override_id(),
            assessment_id=assessment_id,
            previous_priority=previous_priority,
            updated_priority=new_priority,
            actor_id=actor.actor_id,
            actor_name=actor.display_name,
            actor_role=actor.roles[0] if actor.roles else actor.role_label,
            reason=reason,
            overridden_at=overridden_at,
            record_version=item.version,
        )
        self._priority_overrides.setdefault(grievance_id, []).insert(0, override_entry)
        _ = audit_record
        return item, override_entry

    def list_evidence_attachments(self, grievance_id: str) -> list[StoredEvidenceRecord]:
        return list(self._evidence_attachments.get(grievance_id, []))

    def get_evidence_attachment(
        self, grievance_id: str, evidence_id: str
    ) -> StoredEvidenceRecord | None:
        for row in self._evidence_attachments.get(grievance_id, []):
            if row.evidence_id == evidence_id:
                return row
        return None

    def find_active_evidence_by_sha256(
        self, grievance_id: str, sha256_checksum: str
    ) -> StoredEvidenceRecord | None:
        for row in self._evidence_attachments.get(grievance_id, []):
            if row.sha256_checksum == sha256_checksum and row.quarantine_state != "REJECTED":
                return row
        return None

    def _reconcile_mock_evidence_count(self, grievance_id: str) -> int:
        count = sum(
            1
            for row in self._evidence_attachments.get(grievance_id, [])
            if row.quarantine_state != "REJECTED"
        )
        self._items[grievance_id].evidence_count = count
        return count

    def create_evidence_attachment(
        self,
        *,
        record: StoredEvidenceRecord,
        event: CaseTimelineEvent,
        audit_record: AuditEventRecord,
    ) -> tuple[StoredEvidenceRecord, StoredGrievance]:
        item = self._items[record.grievance_id]
        self._evidence_attachments.setdefault(record.grievance_id, []).insert(0, record)
        self._reconcile_mock_evidence_count(record.grievance_id)
        item.updated_at = record.updated_at
        item.timeline.append(event)
        self._evidence_audit_events.setdefault(record.evidence_id, []).insert(0, audit_record)
        return record, item

    def update_evidence_scan_state(
        self,
        *,
        grievance_id: str,
        evidence_id: str,
        quarantine_state: EvidenceQuarantineStateLiteral,
        scan_status: EvidenceScanStatusLiteral,
        scanner_id: str | None,
        scanner_version: str | None,
        scanner_definitions_info: str | None,
        scan_detail: str | None,
        scanned_at: datetime | None,
        opaque_storage_key: str | None,
        opaque_quarantine_id: str | None,
        availability_status: EvidenceAvailabilityStatusLiteral,
        unavailable_reason: str | None,
        updated_at: datetime,
        event: CaseTimelineEvent | None,
        audit_record: AuditEventRecord,
    ) -> StoredEvidenceRecord:
        target = self.get_evidence_attachment(grievance_id, evidence_id)
        if target is None:
            raise KeyError(evidence_id)
        target.quarantine_state = quarantine_state
        target.scan_status = scan_status
        target.scanner_id = scanner_id
        target.scanner_version = scanner_version
        target.scanner_definitions_info = scanner_definitions_info
        target.scan_detail = scan_detail
        target.scanned_at = scanned_at
        target.opaque_storage_key = opaque_storage_key
        target.opaque_quarantine_id = opaque_quarantine_id
        target.availability_status = availability_status
        target.unavailable_reason = unavailable_reason
        target.updated_at = updated_at
        self._reconcile_mock_evidence_count(grievance_id)
        if event is not None:
            self._items[grievance_id].timeline.append(event)
        self._evidence_audit_events.setdefault(evidence_id, []).insert(0, audit_record)
        return target

    def mark_evidence_storage_issue(
        self,
        *,
        grievance_id: str,
        evidence_id: str,
        availability_status: EvidenceAvailabilityStatusLiteral,
        unavailable_reason: str,
        updated_at: datetime,
        audit_record: AuditEventRecord,
    ) -> StoredEvidenceRecord:
        target = self.get_evidence_attachment(grievance_id, evidence_id)
        if target is None:
            raise KeyError(evidence_id)
        target.availability_status = availability_status
        target.unavailable_reason = unavailable_reason
        target.updated_at = updated_at
        self._evidence_audit_events.setdefault(evidence_id, []).insert(0, audit_record)
        return target

    def get_active_evidence_ocr(
        self, grievance_id: str, evidence_id: str
    ) -> StoredEvidenceOcrRecord | None:
        for row in self._evidence_ocr_records.get(evidence_id, []):
            if row.grievance_id == grievance_id and row.is_active:
                return row
        return None

    def create_evidence_ocr_version(
        self,
        *,
        grievance_id: str,
        evidence_id: str,
        source_sha256_checksum: str,
        ocr_output: EvidenceOcrResponse,
        audit_record: AuditEventRecord,
        created_at: datetime | None = None,
    ) -> StoredEvidenceOcrRecord:
        target = self.get_evidence_attachment(grievance_id, evidence_id)
        if target is None:
            raise KeyError(evidence_id)
        existing = self._evidence_ocr_records.setdefault(evidence_id, [])
        for row in existing:
            row.is_active = False
        next_ver = (max((r.extraction_version for r in existing), default=0)) + 1
        ts = created_at or datetime.now(UTC)
        rec = StoredEvidenceOcrRecord(
            ocr_record_id=build_evidence_ocr_id(),
            evidence_id=evidence_id,
            grievance_id=grievance_id,
            extraction_version=next_ver,
            is_active=True,
            source_sha256_checksum=source_sha256_checksum,
            extraction_mode=ocr_output.extraction_mode,
            ocr_status=ocr_output.ocr_status,
            provider_id=ocr_output.provider_id,
            provider_version=ocr_output.provider_version,
            model_name=ocr_output.model_name,
            extracted_text=ocr_output.extracted_text,
            pages_processed=ocr_output.pages_processed,
            page_limit_applied=ocr_output.page_limit_applied,
            truncated_output=ocr_output.truncated_output,
            confidence_score=ocr_output.confidence_score,
            confidence_calibration=ocr_output.confidence_calibration,
            is_untrusted_text=True,
            officer_verified_status="UNVERIFIED",
            data_provenance=ocr_output.data_provenance,
            is_demo=ocr_output.is_demo,
            unavailable_reason=ocr_output.unavailable_reason,
            failure_reason=ocr_output.failure_reason,
            processed_at=ocr_output.processed_at,
            created_at=ts,
        )
        existing.append(rec)
        self._evidence_audit_events.setdefault(evidence_id, []).insert(0, audit_record)
        return rec

    def list_evidence_access_history(
        self, grievance_id: str, evidence_id: str
    ) -> list[AuditEventRecord]:
        target = f"grievance:{grievance_id}:evidence:{evidence_id}"
        return [
            evt
            for evt in self._evidence_audit_events.get(evidence_id, [])
            if evt.target_resource == target
        ]

    def list_referenced_quarantine_ids(self) -> set[str]:
        return {
            row.opaque_quarantine_id
            for rows in self._evidence_attachments.values()
            for row in rows
            if row.opaque_quarantine_id and row.quarantine_state == "QUARANTINED"
        }

    def get_location_record(self, grievance_id: str) -> StoredCaseLocationRecord | None:
        return self._location_records.get(grievance_id)

    def list_location_candidates_in_bbox(
        self,
        *,
        min_lat: float,
        max_lat: float,
        lon_ranges: list[tuple[float, float]],
        exclude_grievance_id: str,
    ) -> list[tuple[StoredGrievance, StoredCaseLocationRecord]]:
        candidates: list[tuple[StoredGrievance, StoredCaseLocationRecord]] = []
        for gid, loc in self._location_records.items():
            if gid == exclude_grievance_id:
                continue
            if loc.latitude is None or loc.longitude is None or loc.is_online_only:
                continue
            if not (min_lat <= loc.latitude <= max_lat):
                continue
            if not any(lo <= loc.longitude <= hi for lo, hi in lon_ranges):
                continue
            grievance = self._items.get(gid)
            if grievance is None:
                continue
            candidates.append((grievance, loc))
        return candidates

    def upsert_or_update_location_record(
        self,
        *,
        record: StoredCaseLocationRecord,
        expected_version: int | None,
        grievance_location_label: str,
        updated_at: datetime,
        timeline_event: CaseTimelineEvent,
        audit_record: AuditEventRecord,
    ) -> StoredCaseLocationRecord:
        existing = self._location_records.get(record.grievance_id)
        if (
            existing is not None
            and expected_version is not None
            and existing.record_version != expected_version
        ):
            raise VersionConflictError(
                f"Location record version conflict: expected {expected_version}, "
                f"found {existing.record_version}."
            )
        next_version = (existing.record_version + 1) if existing is not None else 1
        updated = StoredCaseLocationRecord(
            grievance_id=record.grievance_id,
            reported_location_label=record.reported_location_label,
            precise_location_label=record.precise_location_label,
            complainant_location_note=record.complainant_location_note,
            is_same_as_incident_location=record.is_same_as_incident_location,
            locality_or_ward=record.locality_or_ward,
            city_or_tehsil=record.city_or_tehsil,
            postal_code=record.postal_code,
            is_online_only=record.is_online_only,
            jurisdiction_id=record.jurisdiction_id,
            jurisdiction_label=record.jurisdiction_label,
            jurisdiction_type=record.jurisdiction_type,
            station_or_unit_name=record.station_or_unit_name,
            jurisdiction_resolution_status=record.jurisdiction_resolution_status,
            cross_jurisdiction_note=record.cross_jurisdiction_note,
            latitude=record.latitude,
            longitude=record.longitude,
            srid=record.srid,
            coordinate_precision=record.coordinate_precision,
            accuracy_radius_meters=record.accuracy_radius_meters,
            location_source=record.location_source,
            coordinate_source=record.coordinate_source,
            verification_status=record.verification_status,
            incident_occurred_at=record.incident_occurred_at,
            data_provenance=record.data_provenance,
            is_demo=record.is_demo,
            updated_by_actor_id=record.updated_by_actor_id,
            updated_by_name=record.updated_by_name,
            last_change_reason=record.last_change_reason,
            recorded_at=existing.recorded_at if existing is not None else record.recorded_at,
            updated_at=updated_at,
            record_version=next_version,
        )
        self._location_records[record.grievance_id] = updated
        grievance = self._items.get(record.grievance_id)
        if grievance is not None:
            grievance.incident_location_label = grievance_location_label
            grievance.updated_at = updated_at
            grievance.timeline.append(timeline_event)
        _ = audit_record
        return updated

    def get_latest_recurrence_review(
        self, grievance_id: str
    ) -> StoredLocationRecurrenceReview | None:
        reviews = self._location_recurrence_reviews.get(grievance_id, [])
        if not reviews:
            return None
        return reviews[-1]

    def create_recurrence_review(
        self,
        *,
        review: StoredLocationRecurrenceReview,
        timeline_event: CaseTimelineEvent,
        audit_record: AuditEventRecord,
    ) -> StoredLocationRecurrenceReview:
        self._location_recurrence_reviews.setdefault(review.grievance_id, []).append(review)
        grievance = self._items.get(review.grievance_id)
        if grievance is not None:
            grievance.timeline.append(timeline_event)
        _ = audit_record
        return review


def build_timeline_event_id() -> str:
    return f"evt_{uuid.uuid4().hex[:14]}"


def build_lifecycle_event_id() -> str:
    return f"lce_{uuid.uuid4().hex[:14]}"


def build_ai_assessment_id() -> str:
    return f"ai_asm_{uuid.uuid4().hex[:14]}"


def build_ai_review_event_id() -> str:
    return f"air_{uuid.uuid4().hex[:14]}"


def build_priority_assessment_id() -> str:
    return f"pri_asm_{uuid.uuid4().hex[:14]}"


def build_priority_override_id() -> str:
    return f"pri_ovr_{uuid.uuid4().hex[:14]}"


def build_evidence_id() -> str:
    return f"evd_{uuid.uuid4().hex[:14]}"


def build_evidence_ocr_id() -> str:
    return f"ocr_{uuid.uuid4().hex[:14]}"


def build_location_review_id() -> str:
    return f"lrev_{uuid.uuid4().hex[:14]}"
