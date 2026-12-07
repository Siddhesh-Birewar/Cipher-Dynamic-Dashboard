from datetime import datetime
from typing import Any

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class DepartmentModel(Base):
    """Normalized department reference table."""

    __tablename__ = "departments"

    department_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    domain_id: Mapped[str] = mapped_column(String(64), nullable=False)
    is_restricted: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class ConfigurationReferenceModel(Base):
    """Persisted metadata references for active D05 v1.1.0 case configurations."""

    __tablename__ = "configuration_references"

    config_id: Mapped[str] = mapped_column(String(80), primary_key=True)
    schema_version: Mapped[str] = mapped_column(String(32), nullable=False)
    domain_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    category_id: Mapped[str | None] = mapped_column(String(80), nullable=True)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    source_filename: Mapped[str] = mapped_column(String(160), nullable=False)
    registered_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class GrievanceModel(Base):
    """Core persistent grievance table combining typed relational columns with JSONB fields."""

    __tablename__ = "grievances"
    __table_args__ = (
        CheckConstraint(
            "status IN ('SUBMITTED','TRIAGE','IN_REVIEW','CLARIFICATION_REQUESTED',"
            "'ASSIGNED','ESCALATED','RESOLVED','REOPENED','CLOSED')",
            name="valid_status",
        ),
        CheckConstraint("priority IN ('P1','P2','P3','P4')", name="valid_priority"),
        CheckConstraint(
            "severity IN ('CRITICAL','HIGH','MEDIUM','LOW','UNKNOWN')",
            name="valid_severity",
        ),
        CheckConstraint(
            "sla_state IN ('ON_TRACK','AT_RISK','BREACHED',"
            "'PAUSED','COMPLETED','UNAVAILABLE')",
            name="valid_sla_state",
        ),
        Index("ix_grievances_domain_restricted", "domain_id", "is_restricted"),
        Index("ix_grievances_status_updated", "status", "updated_at"),
        Index("ix_grievances_jurisdiction_workspace", "jurisdiction_id", "workspace_id"),
    )

    grievance_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    case_reference: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    title: Mapped[str] = mapped_column(String(240), nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    domain_id: Mapped[str] = mapped_column(String(64), nullable=False)
    domain_label: Mapped[str] = mapped_column(String(120), nullable=False)
    category_id: Mapped[str] = mapped_column(String(80), nullable=False)
    category_label: Mapped[str] = mapped_column(String(160), nullable=False)
    workspace_id: Mapped[str] = mapped_column(String(80), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    priority: Mapped[str] = mapped_column(String(8), nullable=False)
    severity: Mapped[str] = mapped_column(String(16), nullable=False)
    is_emergency: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_restricted: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    jurisdiction_id: Mapped[str] = mapped_column(String(64), nullable=False)
    jurisdiction_label: Mapped[str] = mapped_column(String(160), nullable=False)
    department_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("departments.department_id", ondelete="RESTRICT"),
        nullable=False,
    )
    assigned_officer_id: Mapped[str | None] = mapped_column(String(80), nullable=True)
    assigned_officer_name: Mapped[str | None] = mapped_column(String(160), nullable=True)
    citizen_contact_masked: Mapped[str] = mapped_column(String(160), nullable=False)
    incident_location_label: Mapped[str] = mapped_column(String(200), nullable=False)
    intake_channel: Mapped[str] = mapped_column(String(80), nullable=False)
    evidence_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    optional_fields_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    classification_confidence_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    classification_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="CLASSIFIED"
    )
    config_id: Mapped[str | None] = mapped_column(
        String(80),
        ForeignKey("configuration_references.config_id", ondelete="SET NULL"),
        nullable=True,
    )
    config_version: Mapped[str] = mapped_column(String(32), nullable=False, default="1.1.0")
    workflow_stage_id: Mapped[str] = mapped_column(
        String(80), nullable=False, default="STAGE_INTAKE"
    )
    dynamic_fields_json: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, default=dict
    )
    sla_state: Mapped[str] = mapped_column(String(16), nullable=False, default="ON_TRACK")
    sla_remaining_hours: Mapped[int] = mapped_column(Integer, nullable=False, default=24)
    submitted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    classified_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    first_assigned_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    first_resolved_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    verified_closed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    reopened_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    demo_provenance: Mapped[str | None] = mapped_column(String(120), nullable=True)


class CaseTimelineEventModel(Base):
    """Append-only durable case workflow & mutation timeline events."""

    __tablename__ = "case_timeline_events"
    __table_args__ = (
        Index("ix_case_timeline_grievance_created", "grievance_id", "created_at"),
    )

    event_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    grievance_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("grievances.grievance_id", ondelete="CASCADE"),
        nullable=False,
    )
    event_type: Mapped[str] = mapped_column(String(64), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    actor_id: Mapped[str] = mapped_column(String(80), nullable=False)
    actor_name: Mapped[str] = mapped_column(String(160), nullable=False)
    actor_role: Mapped[str] = mapped_column(String(80), nullable=False)
    metadata_json: Mapped[dict[str, str]] = mapped_column(JSONB, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class GrievanceLifecycleEventModel(Base):
    """Point-in-time lifecycle observation records prepared for T00-T14 without leakage."""

    __tablename__ = "grievance_lifecycle_events"
    __table_args__ = (Index("ix_lifecycle_grievance_occurred", "grievance_id", "occurred_at"),)

    lifecycle_event_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    grievance_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("grievances.grievance_id", ondelete="CASCADE"),
        nullable=False,
    )
    event_kind: Mapped[str] = mapped_column(String(64), nullable=False)
    case_status_at_observation: Mapped[str] = mapped_column(String(32), nullable=False)
    workflow_stage_id: Mapped[str | None] = mapped_column(String(80), nullable=True)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    actor_id: Mapped[str] = mapped_column(String(80), nullable=False)
    actor_role: Mapped[str] = mapped_column(String(80), nullable=False)
    provenance: Mapped[str] = mapped_column(String(32), nullable=False)
    is_training_eligible: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)


class AuditLogModel(Base):
    """Durable security and action audit trail (excludes tokens, passwords, and raw PII)."""

    __tablename__ = "audit_logs"
    __table_args__ = (Index("ix_audit_logs_actor_created", "actor_id", "created_at"),)

    audit_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    event_type: Mapped[str] = mapped_column(String(48), nullable=False)
    actor_id: Mapped[str | None] = mapped_column(String(80), nullable=True)
    persona_id: Mapped[str | None] = mapped_column(String(80), nullable=True)
    target_resource: Mapped[str] = mapped_column(String(160), nullable=False)
    outcome: Mapped[str] = mapped_column(String(24), nullable=False)
    reason_code: Mapped[str] = mapped_column(String(80), nullable=False)
    request_id: Mapped[str] = mapped_column(String(64), nullable=False)
    details_json: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class GrievanceIntakeRecordModel(Base):
    """Normalized 1:1 immutable citizen intake, translation, and voice metadata."""

    __tablename__ = "grievance_intake_records"

    grievance_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("grievances.grievance_id", ondelete="CASCADE"),
        primary_key=True,
    )
    complainant_reference: Mapped[str] = mapped_column(String(120), nullable=False)
    complainant_display_name_fictional: Mapped[str | None] = mapped_column(
        String(160), nullable=True
    )
    authorized_contact_fictional: Mapped[str | None] = mapped_column(
        String(160), nullable=True
    )
    precise_location_fictional: Mapped[str | None] = mapped_column(String(200), nullable=True)
    preferred_language: Mapped[str | None] = mapped_column(String(64), nullable=True)
    original_complaint_text: Mapped[str] = mapped_column(Text, nullable=False)
    original_complaint_masked_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    narrative_has_sensitive_pii: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False
    )
    original_language: Mapped[str | None] = mapped_column(String(64), nullable=True)
    translated_complaint_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    translated_complaint_masked_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    translation_target_language: Mapped[str | None] = mapped_column(String(64), nullable=True)
    translation_method: Mapped[str | None] = mapped_column(String(64), nullable=True)
    voice_recording_available: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False
    )
    voice_recording_duration_seconds: Mapped[int | None] = mapped_column(
        Integer, nullable=True
    )
    voice_transcript_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    transcript_has_sensitive_pii: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False
    )
    voice_transcript_language: Mapped[str | None] = mapped_column(String(64), nullable=True)
    data_provenance: Mapped[str] = mapped_column(
        String(64), nullable=False, default="CIPHER_B01_DEV_FIXTURE"
    )
    submitted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class AiIntelligenceRecordModel(Base):
    """Immutable versioned AI case intelligence assessment record (M04)."""

    __tablename__ = "ai_intelligence_records"
    __table_args__ = (
        CheckConstraint(
            "availability_status IN ('AVAILABLE','UNAVAILABLE','NOT_ASSESSED',"
            "'PROVIDER_ERROR','RESTRICTED_REDACTION')",
            name="valid_ai_availability_status",
        ),
        CheckConstraint(
            "current_review_status IN ('NOT_ASSESSED','REVIEW_PENDING','ACCEPTED',"
            "'CORRECTED','REJECTED')",
            name="valid_ai_review_status",
        ),
        CheckConstraint(
            "data_provenance IN ('NONE','DEMONSTRATION','SYNTHETIC','VERIFIED_REAL')",
            name="valid_ai_data_provenance",
        ),
        CheckConstraint(
            "classification_confidence_calibration IN "
            "('CALIBRATED','UNCALIBRATED','UNAVAILABLE')",
            name="valid_ai_confidence_calibration",
        ),
        CheckConstraint(
            "classification_confidence IS NULL OR "
            "(classification_confidence >= 0.0 AND classification_confidence <= 1.0)",
            name="valid_ai_confidence_range",
        ),
        UniqueConstraint(
            "grievance_id",
            "assessment_version",
            name="uq_ai_intelligence_grievance_version",
        ),
        Index("ix_ai_intelligence_grievance_created", "grievance_id", "created_at"),
        Index(
            "ux_ai_intelligence_active_grievance",
            "grievance_id",
            unique=True,
            postgresql_where=text("is_active IS TRUE"),
        ),
    )

    assessment_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    grievance_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("grievances.grievance_id", ondelete="CASCADE"),
        nullable=False,
    )
    assessment_version: Mapped[int] = mapped_column(Integer, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    is_stale: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    source_grievance_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    availability_status: Mapped[str] = mapped_column(String(32), nullable=False)
    unavailable_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    provider_id: Mapped[str | None] = mapped_column(String(80), nullable=True)
    model_version: Mapped[str | None] = mapped_column(String(80), nullable=True)
    data_provenance: Mapped[str] = mapped_column(String(32), nullable=False, default="NONE")
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    suggested_domain_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    suggested_category_id: Mapped[str | None] = mapped_column(String(80), nullable=True)
    summary_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    summary_has_sensitive_pii: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False
    )
    classification_confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    classification_confidence_calibration: Mapped[str] = mapped_column(
        String(24), nullable=False, default="UNAVAILABLE"
    )
    confidence_unavailable_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    raw_ai_payload_json: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, default=dict
    )
    source_references_json: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONB, nullable=False, default=list
    )
    current_review_status: Mapped[str] = mapped_column(
        String(24), nullable=False, default="REVIEW_PENDING"
    )
    review_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    assessed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class AiReviewEventModel(Base):
    """Append-only officer review trail referencing exact assessment versions."""

    __tablename__ = "ai_review_events"
    __table_args__ = (
        CheckConstraint(
            "previous_review_status IN ('NOT_ASSESSED','REVIEW_PENDING','ACCEPTED',"
            "'CORRECTED','REJECTED')",
            name="valid_previous_review_status",
        ),
        CheckConstraint(
            "updated_review_status IN ('ACCEPTED','CORRECTED','REJECTED')",
            name="valid_updated_review_status",
        ),
        Index("ix_ai_review_events_assessment_reviewed", "assessment_id", "reviewed_at"),
        Index("ix_ai_review_events_grievance_reviewed", "grievance_id", "reviewed_at"),
    )

    review_event_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    assessment_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("ai_intelligence_records.assessment_id", ondelete="CASCADE"),
        nullable=False,
    )
    grievance_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("grievances.grievance_id", ondelete="CASCADE"),
        nullable=False,
    )
    assessment_version: Mapped[int] = mapped_column(Integer, nullable=False)
    actor_id: Mapped[str] = mapped_column(String(80), nullable=False)
    actor_name: Mapped[str] = mapped_column(String(160), nullable=False)
    actor_role: Mapped[str] = mapped_column(String(80), nullable=False)
    previous_review_status: Mapped[str] = mapped_column(String(24), nullable=False)
    updated_review_status: Mapped[str] = mapped_column(String(24), nullable=False)
    correction_reason: Mapped[str] = mapped_column(Text, nullable=False)
    corrected_summary_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    reviewed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class PriorityAssessmentModel(Base):
    """Immutable versioned advisory priority assessment separate from operational state."""

    __tablename__ = "priority_assessments"
    __table_args__ = (
        CheckConstraint(
            "availability_status IN ('AVAILABLE','UNAVAILABLE','NOT_ASSESSED',"
            "'PROVIDER_ERROR','RESTRICTED_REDACTION')",
            name="valid_priority_availability_status",
        ),
        CheckConstraint(
            "recommended_priority IS NULL OR recommended_priority IN ('P1','P2','P3','P4')",
            name="valid_recommended_priority",
        ),
        CheckConstraint(
            "recommended_severity IS NULL OR recommended_severity IN "
            "('CRITICAL','HIGH','MEDIUM','LOW','UNKNOWN')",
            name="valid_recommended_severity",
        ),
        CheckConstraint(
            "data_provenance IN ('NONE','DEMONSTRATION','SYNTHETIC','VERIFIED_REAL')",
            name="valid_priority_data_provenance",
        ),
        UniqueConstraint(
            "grievance_id",
            "assessment_version",
            name="uq_priority_assessment_grievance_version",
        ),
        Index("ix_priority_assessments_grievance_created", "grievance_id", "created_at"),
        Index(
            "ux_priority_assessments_active_grievance",
            "grievance_id",
            unique=True,
            postgresql_where=text("is_active IS TRUE"),
        ),
    )

    assessment_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    grievance_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("grievances.grievance_id", ondelete="CASCADE"),
        nullable=False,
    )
    assessment_version: Mapped[int] = mapped_column(Integer, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    is_stale: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    source_grievance_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    availability_status: Mapped[str] = mapped_column(String(32), nullable=False)
    unavailable_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    recommended_priority: Mapped[str | None] = mapped_column(String(8), nullable=True)
    recommended_severity: Mapped[str | None] = mapped_column(String(16), nullable=True)
    urgency_assessment_json: Mapped[dict[str, Any] | None] = mapped_column(
        JSONB, nullable=True
    )
    affected_population_json: Mapped[dict[str, Any] | None] = mapped_column(
        JSONB, nullable=True
    )
    assessment_explanation: Mapped[str | None] = mapped_column(Text, nullable=True)
    assessment_source: Mapped[str | None] = mapped_column(String(120), nullable=True)
    policy_or_model_version: Mapped[str | None] = mapped_column(String(80), nullable=True)
    data_provenance: Mapped[str] = mapped_column(String(32), nullable=False, default="NONE")
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    review_status: Mapped[str] = mapped_column(
        String(24), nullable=False, default="NOT_ASSESSED"
    )
    assessed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class PriorityOverrideLogModel(Base):
    """Append-only audit history of authorized human operational priority overrides."""

    __tablename__ = "priority_override_logs"
    __table_args__ = (
        CheckConstraint(
            "previous_priority IN ('P1','P2','P3','P4')",
            name="valid_override_previous_priority",
        ),
        CheckConstraint(
            "updated_priority IN ('P1','P2','P3','P4')",
            name="valid_override_updated_priority",
        ),
        Index(
            "ix_priority_override_logs_grievance_overridden", "grievance_id", "overridden_at"
        ),
    )

    override_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    grievance_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("grievances.grievance_id", ondelete="CASCADE"),
        nullable=False,
    )
    assessment_id: Mapped[str | None] = mapped_column(
        String(64),
        ForeignKey("priority_assessments.assessment_id", ondelete="SET NULL"),
        nullable=True,
    )
    previous_priority: Mapped[str] = mapped_column(String(8), nullable=False)
    updated_priority: Mapped[str] = mapped_column(String(8), nullable=False)
    actor_id: Mapped[str] = mapped_column(String(80), nullable=False)
    actor_name: Mapped[str] = mapped_column(String(160), nullable=False)
    actor_role: Mapped[str] = mapped_column(String(80), nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    grievance_version_before: Mapped[int] = mapped_column(Integer, nullable=False)
    grievance_version_after: Mapped[int] = mapped_column(Integer, nullable=False)
    overridden_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class EvidenceAttachmentModel(Base):
    """Immutable evidence attachment metadata isolated from raw binary storage and OCR."""

    __tablename__ = "evidence_attachments"
    __table_args__ = (
        CheckConstraint("size_bytes > 0", name="valid_evidence_size_positive"),
        CheckConstraint(
            "media_kind IN ('document','image','audio','video')",
            name="valid_evidence_media_kind",
        ),
        CheckConstraint(
            "quarantine_state IN ('QUARANTINED','RELEASED','REJECTED')",
            name="valid_evidence_quarantine_state",
        ),
        CheckConstraint(
            "scan_status IN ('PENDING_SCAN','SCAN_UNAVAILABLE','CLEAN','INFECTED',"
            "'SCAN_FAILED')",
            name="valid_evidence_scan_status",
        ),
        CheckConstraint(
            "availability_status IN ('AVAILABLE','PENDING_SCAN','SCAN_BLOCKED',"
            "'UNAVAILABLE','MISSING_STORAGE_OBJECT','RESTRICTED_REDACTION')",
            name="valid_evidence_availability_status",
        ),
        CheckConstraint(
            "sensitivity_level IN ('STANDARD','SENSITIVE_PII','RESTRICTED_SAFEGUARDING')",
            name="valid_evidence_sensitivity_level",
        ),
        CheckConstraint(
            "data_provenance IN ('NONE','DEMONSTRATION','SYNTHETIC','VERIFIED_REAL')",
            name="valid_evidence_data_provenance",
        ),
        CheckConstraint(
            "availability_status != 'AVAILABLE' OR "
            "(quarantine_state = 'RELEASED' AND scan_status = 'CLEAN' AND "
            "opaque_storage_key IS NOT NULL)",
            name="valid_evidence_release_gate",
        ),
        UniqueConstraint(
            "grievance_id",
            "evidence_id",
            name="uq_evidence_grievance_evidence_id",
        ),
        Index("ix_evidence_attachments_grievance_uploaded", "grievance_id", "uploaded_at"),
        Index("ix_evidence_attachments_grievance_sha256", "grievance_id", "sha256_checksum"),
        Index("ix_evidence_attachments_scan_state", "quarantine_state", "scan_status"),
    )

    evidence_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    grievance_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("grievances.grievance_id", ondelete="RESTRICT"),
        nullable=False,
    )
    original_display_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    declared_mime_type: Mapped[str] = mapped_column(String(120), nullable=False)
    validated_mime_type: Mapped[str] = mapped_column(String(120), nullable=False)
    media_kind: Mapped[str] = mapped_column(String(24), nullable=False)
    size_bytes: Mapped[int] = mapped_column(BigInteger, nullable=False)
    sha256_checksum: Mapped[str] = mapped_column(String(64), nullable=False)
    storage_provider_id: Mapped[str] = mapped_column(String(64), nullable=False)
    opaque_quarantine_id: Mapped[str | None] = mapped_column(String(120), nullable=True)
    opaque_storage_key: Mapped[str | None] = mapped_column(String(255), nullable=True)
    quarantine_state: Mapped[str] = mapped_column(
        String(24), nullable=False, default="QUARANTINED"
    )
    scan_status: Mapped[str] = mapped_column(
        String(24), nullable=False, default="SCAN_UNAVAILABLE"
    )
    scanner_id: Mapped[str | None] = mapped_column(String(80), nullable=True)
    scanner_version: Mapped[str | None] = mapped_column(String(80), nullable=True)
    scanner_definitions_info: Mapped[str | None] = mapped_column(String(160), nullable=True)
    scan_detail: Mapped[str | None] = mapped_column(Text, nullable=True)
    scanned_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    availability_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="PENDING_SCAN"
    )
    unavailable_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    sensitivity_level: Mapped[str] = mapped_column(
        String(32), nullable=False, default="STANDARD"
    )
    is_original_citizen_media: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False
    )
    is_derived_artifact: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    supports_inline_preview: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False
    )
    supports_media_streaming: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False
    )
    data_provenance: Mapped[str] = mapped_column(String(32), nullable=False, default="NONE")
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    uploaded_by_actor_id: Mapped[str] = mapped_column(String(80), nullable=False)
    uploaded_by_name: Mapped[str] = mapped_column(String(160), nullable=False)
    uploaded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    retention_policy_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    retention_hold_until: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    legal_hold_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class EvidenceOcrRecordModel(Base):
    """Versioned untrusted OCR extraction isolated from original bytes and verified facts."""

    __tablename__ = "evidence_ocr_records"
    __table_args__ = (
        ForeignKeyConstraint(
            ["grievance_id", "evidence_id"],
            ["evidence_attachments.grievance_id", "evidence_attachments.evidence_id"],
            ondelete="RESTRICT",
            name="fk_ocr_attachment_grievance_scope",
        ),
        CheckConstraint(
            "extraction_mode IN ('NATIVE_PDF_TEXT','SCANNED_DOCUMENT_OCR',"
            "'IMAGE_OCR','UNSUPPORTED_MEDIA')",
            name="valid_ocr_extraction_mode",
        ),
        CheckConstraint(
            "ocr_status IN ('UNAVAILABLE','PENDING','COMPLETED','FAILED','UNSUPPORTED')",
            name="valid_ocr_status",
        ),
        CheckConstraint(
            "confidence_calibration IN ('CALIBRATED','UNCALIBRATED','UNAVAILABLE')",
            name="valid_ocr_confidence_calibration",
        ),
        CheckConstraint(
            "confidence_score IS NULL OR "
            "(confidence_score >= 0.0 AND confidence_score <= 1.0)",
            name="valid_ocr_confidence_range",
        ),
        CheckConstraint("is_untrusted_text IS TRUE", name="valid_ocr_untrusted_marker"),
        CheckConstraint(
            "officer_verified_status IN ('UNVERIFIED','OFFICER_VERIFIED')",
            name="valid_ocr_officer_verified_status",
        ),
        CheckConstraint(
            "data_provenance IN ('NONE','DEMONSTRATION','SYNTHETIC','VERIFIED_REAL')",
            name="valid_ocr_data_provenance",
        ),
        UniqueConstraint("evidence_id", "extraction_version", name="uq_evidence_ocr_version"),
        Index("ix_evidence_ocr_grievance_created", "grievance_id", "created_at"),
        Index(
            "ux_evidence_ocr_active",
            "evidence_id",
            unique=True,
            postgresql_where=text("is_active IS TRUE"),
        ),
    )

    ocr_record_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    evidence_id: Mapped[str] = mapped_column(String(64), nullable=False)
    grievance_id: Mapped[str] = mapped_column(String(64), nullable=False)
    extraction_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    source_sha256_checksum: Mapped[str] = mapped_column(String(64), nullable=False)
    extraction_mode: Mapped[str] = mapped_column(String(32), nullable=False)
    ocr_status: Mapped[str] = mapped_column(String(24), nullable=False, default="UNAVAILABLE")
    provider_id: Mapped[str | None] = mapped_column(String(80), nullable=True)
    provider_version: Mapped[str | None] = mapped_column(String(80), nullable=True)
    model_name: Mapped[str | None] = mapped_column(String(80), nullable=True)
    extracted_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    pages_processed: Mapped[int | None] = mapped_column(Integer, nullable=True)
    page_limit_applied: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    truncated_output: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    confidence_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    confidence_calibration: Mapped[str] = mapped_column(
        String(24), nullable=False, default="UNAVAILABLE"
    )
    is_untrusted_text: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    officer_verified_status: Mapped[str] = mapped_column(
        String(24), nullable=False, default="UNVERIFIED"
    )
    data_provenance: Mapped[str] = mapped_column(String(32), nullable=False, default="NONE")
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    unavailable_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    failure_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    processed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class CaseLocationRecordModel(Base):
    """Persistent normalized incident location, coords, and jurisdiction metadata."""

    __tablename__ = "case_location_records"
    __table_args__ = (
        CheckConstraint(
            "(latitude IS NULL AND longitude IS NULL) OR "
            "(latitude IS NOT NULL AND longitude IS NOT NULL AND "
            "latitude >= -90.0 AND latitude <= 90.0 AND "
            "longitude >= -180.0 AND longitude <= 180.0)",
            name="valid_location_lat_lng_pair",
        ),
        CheckConstraint(
            "accuracy_radius_meters IS NULL OR accuracy_radius_meters >= 0.0",
            name="valid_location_accuracy_nonnegative",
        ),
        CheckConstraint(
            "coordinate_precision IN ('EXACT_POINT','APPROXIMATE_LOCALITY',"
            "'COARSE_GRID','JURISDICTION_CENTROID','UNAVAILABLE')",
            name="valid_location_coordinate_precision",
        ),
        CheckConstraint(
            "location_source IN ('CITIZEN_REPORTED','INTAKE_PARSED',"
            "'GEOCODER_VERIFIED','OFFICER_VERIFIED','NONE')",
            name="valid_location_source",
        ),
        CheckConstraint(
            "coordinate_source IN ('CITIZEN_REPORTED','INTAKE_PARSED',"
            "'GEOCODER_VERIFIED','OFFICER_VERIFIED','NONE')",
            name="valid_coordinate_source",
        ),
        CheckConstraint(
            "verification_status IN ('UNVERIFIED','GEOCODER_SUGGESTED',"
            "'OFFICER_VERIFIED','DISPUTED')",
            name="valid_location_verification_status",
        ),
        CheckConstraint(
            "jurisdiction_resolution_status IN ('MATCHED','AMBIGUOUS',"
            "'CROSS_JURISDICTION','UNRESOLVED')",
            name="valid_location_jurisdiction_status",
        ),
        CheckConstraint(
            "data_provenance IN ('NONE','DEMONSTRATION','SYNTHETIC','VERIFIED_REAL')",
            name="valid_location_data_provenance",
        ),
        Index("ix_case_location_lat_lng", "latitude", "longitude"),
        Index("ix_case_location_jurisdiction", "jurisdiction_id", "is_online_only"),
    )

    grievance_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("grievances.grievance_id", ondelete="RESTRICT"),
        primary_key=True,
    )
    reported_location_label: Mapped[str] = mapped_column(String(200), nullable=False)
    precise_location_label: Mapped[str | None] = mapped_column(String(255), nullable=True)
    complainant_location_note: Mapped[str | None] = mapped_column(String(200), nullable=True)
    is_same_as_incident_location: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    locality_or_ward: Mapped[str | None] = mapped_column(String(120), nullable=True)
    city_or_tehsil: Mapped[str | None] = mapped_column(String(120), nullable=True)
    postal_code: Mapped[str | None] = mapped_column(String(24), nullable=True)
    is_online_only: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    jurisdiction_id: Mapped[str] = mapped_column(String(64), nullable=False)
    jurisdiction_label: Mapped[str] = mapped_column(String(160), nullable=False)
    jurisdiction_type: Mapped[str | None] = mapped_column(String(64), nullable=True)
    station_or_unit_name: Mapped[str | None] = mapped_column(String(160), nullable=True)
    jurisdiction_resolution_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="MATCHED"
    )
    cross_jurisdiction_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    latitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    longitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    srid: Mapped[int] = mapped_column(Integer, nullable=False, default=4326)
    coordinate_precision: Mapped[str] = mapped_column(
        String(32), nullable=False, default="UNAVAILABLE"
    )
    accuracy_radius_meters: Mapped[float | None] = mapped_column(Float, nullable=True)
    location_source: Mapped[str] = mapped_column(
        String(32), nullable=False, default="CITIZEN_REPORTED"
    )
    coordinate_source: Mapped[str] = mapped_column(String(32), nullable=False, default="NONE")
    verification_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="UNVERIFIED"
    )
    incident_occurred_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    data_provenance: Mapped[str] = mapped_column(String(32), nullable=False, default="NONE")
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    updated_by_actor_id: Mapped[str | None] = mapped_column(String(80), nullable=True)
    updated_by_name: Mapped[str | None] = mapped_column(String(160), nullable=True)
    last_change_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    record_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)


class LocationRecurrenceReviewModel(Base):
    """Append-only officer review trail linked to exact assessment fingerprints."""

    __tablename__ = "location_recurrence_reviews"
    __table_args__ = (
        CheckConstraint(
            "decision IN ('CONFIRMED_HOTSPOT','DISMISSED_COINCIDENCE')",
            name="valid_recurrence_review_decision",
        ),
        CheckConstraint(
            "time_basis IN ('INCIDENT_OCCURRED_AT','REGISTERED_AT')",
            name="valid_recurrence_time_basis",
        ),
        CheckConstraint("radius_meters > 0", name="valid_recurrence_radius_positive"),
        CheckConstraint("time_window_days > 0", name="valid_recurrence_window_positive"),
        Index(
            "ix_location_recurrence_grievance_reviewed",
            "grievance_id",
            "reviewed_at",
        ),
        Index(
            "ix_location_recurrence_assessment_id",
            "grievance_id",
            "assessment_id",
        ),
    )

    review_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    grievance_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("grievances.grievance_id", ondelete="RESTRICT"),
        nullable=False,
    )
    assessment_id: Mapped[str] = mapped_column(String(80), nullable=False)
    assessment_fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    decision: Mapped[str] = mapped_column(String(32), nullable=False)
    radius_meters: Mapped[int] = mapped_column(Integer, nullable=False)
    time_window_days: Mapped[int] = mapped_column(Integer, nullable=False)
    time_basis: Mapped[str] = mapped_column(String(32), nullable=False)
    category_filter: Mapped[str | None] = mapped_column(String(80), nullable=True)
    source_location_version: Mapped[int] = mapped_column(Integer, nullable=False)
    matched_incident_count: Mapped[int] = mapped_column(Integer, nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    actor_id: Mapped[str] = mapped_column(String(80), nullable=False)
    actor_name: Mapped[str] = mapped_column(String(160), nullable=False)
    actor_role: Mapped[str] = mapped_column(String(80), nullable=False)
    reviewed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class GrievanceRelationshipLinkModel(Base):
    """Canonical pair relationship state for B05 duplicate and related incident links."""

    __tablename__ = "grievance_relationship_links"
    __table_args__ = (
        CheckConstraint(
            "canonical_low_grievance_id < canonical_high_grievance_id",
            name="ck_grievance_rel_no_self_or_swap",
        ),
        CheckConstraint(
            "relationship_type IN ('POTENTIAL_DUPLICATE','CONFIRMED_DUPLICATE',"
            "'RELATED_INCIDENT','DISMISSED','INSUFFICIENT_INFORMATION')",
            name="valid_grievance_rel_type",
        ),
        CheckConstraint(
            "review_status IN ('UNREVIEWED_CANDIDATE','CONFIRMED_DUPLICATE',"
            "'CONFIRMED_RELATED','DISMISSED','REVERSED')",
            name="valid_grievance_rel_review_status",
        ),
        CheckConstraint(
            "candidate_provenance IN ('RULE_BASED_SIGNALS','RAG_SEMANTIC_PROVIDER',"
            "'OFFICER_MANUAL_LINK')",
            name="valid_grievance_rel_candidate_provenance",
        ),
        CheckConstraint(
            "data_provenance IN ('NONE','DEMONSTRATION','SYNTHETIC','VERIFIED_REAL')",
            name="valid_grievance_rel_data_provenance",
        ),
        CheckConstraint("link_version >= 1", name="valid_grievance_rel_link_version"),
        UniqueConstraint(
            "canonical_low_grievance_id",
            "canonical_high_grievance_id",
            name="uq_grievance_rel_pair",
        ),
        Index(
            "ix_grievance_rel_low_type",
            "canonical_low_grievance_id",
            "relationship_type",
        ),
        Index(
            "ix_grievance_rel_high_type",
            "canonical_high_grievance_id",
            "relationship_type",
        ),
    )

    link_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    canonical_low_grievance_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("grievances.grievance_id", ondelete="RESTRICT"),
        nullable=False,
    )
    canonical_high_grievance_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("grievances.grievance_id", ondelete="RESTRICT"),
        nullable=False,
    )
    relationship_type: Mapped[str] = mapped_column(String(32), nullable=False)
    review_status: Mapped[str] = mapped_column(String(32), nullable=False)
    candidate_provenance: Mapped[str] = mapped_column(
        String(32), nullable=False, default="RULE_BASED_SIGNALS"
    )
    data_provenance: Mapped[str] = mapped_column(String(32), nullable=False, default="NONE")
    signals_snapshot_json: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, default=dict
    )
    source_grievance_version_snapshot: Mapped[int] = mapped_column(Integer, nullable=False)
    target_grievance_version_snapshot: Mapped[int] = mapped_column(Integer, nullable=False)
    link_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    last_reviewed_by_actor_id: Mapped[str | None] = mapped_column(String(80), nullable=True)
    last_reviewed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    last_review_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class GrievanceRelationshipReviewModel(Base):
    """Append-only human review & reversal history for duplicate/related links."""

    __tablename__ = "grievance_relationship_reviews"
    __table_args__ = (
        CheckConstraint(
            "previous_relationship_type IS NULL OR previous_relationship_type IN "
            "('POTENTIAL_DUPLICATE','CONFIRMED_DUPLICATE','RELATED_INCIDENT',"
            "'DISMISSED','INSUFFICIENT_INFORMATION')",
            name="valid_grievance_rel_rev_prev_type",
        ),
        CheckConstraint(
            "new_relationship_type IN ('POTENTIAL_DUPLICATE','CONFIRMED_DUPLICATE',"
            "'RELATED_INCIDENT','DISMISSED','INSUFFICIENT_INFORMATION')",
            name="valid_grievance_rel_rev_new_type",
        ),
        CheckConstraint("length(trim(reason)) > 0", name="valid_grievance_rel_rev_reason"),
        CheckConstraint("link_version_after >= 1", name="valid_grievance_rel_rev_version"),
        Index("ix_grievance_rel_rev_link_time", "link_id", "reviewed_at"),
        Index(
            "ix_grievance_rel_rev_initiated_time",
            "initiated_from_grievance_id",
            "reviewed_at",
        ),
    )

    review_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    link_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("grievance_relationship_links.link_id", ondelete="RESTRICT"),
        nullable=False,
    )
    initiated_from_grievance_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("grievances.grievance_id", ondelete="RESTRICT"),
        nullable=False,
    )
    previous_relationship_type: Mapped[str | None] = mapped_column(String(32), nullable=True)
    new_relationship_type: Mapped[str] = mapped_column(String(32), nullable=False)
    actor_id: Mapped[str] = mapped_column(String(80), nullable=False)
    actor_role: Mapped[str] = mapped_column(String(80), nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    source_version_at_review: Mapped[int] = mapped_column(Integer, nullable=False)
    target_version_at_review: Mapped[int] = mapped_column(Integer, nullable=False)
    link_version_after: Mapped[int] = mapped_column(Integer, nullable=False)
    reviewed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class CaseSlaRecordModel(Base):
    """Persistent SLA policy snapshot, pause accumulator, and effective deadline per case."""

    __tablename__ = "case_sla_records"
    __table_args__ = (
        CheckConstraint(
            "policy_provenance IN ('DEMONSTRATION','VERIFIED_OFFICIAL','UNAVAILABLE')",
            name="valid_case_sla_provenance",
        ),
        CheckConstraint(
            "computed_state IN "
            "('ON_TRACK','AT_RISK','BREACHED','PAUSED','COMPLETED','UNAVAILABLE')",
            name="valid_case_sla_computed_state",
        ),
        CheckConstraint("total_paused_seconds >= 0", name="valid_case_sla_paused_nonneg"),
        CheckConstraint("total_extension_hours >= 0", name="valid_case_sla_ext_nonneg"),
        CheckConstraint("record_version >= 1", name="valid_case_sla_version"),
        UniqueConstraint("grievance_id", name="uq_case_sla_grievance"),
        Index("ix_case_sla_state_deadline", "computed_state", "effective_deadline_at"),
    )

    sla_record_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    grievance_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("grievances.grievance_id", ondelete="RESTRICT"),
        nullable=False,
    )
    policy_id: Mapped[str | None] = mapped_column(String(80), nullable=True)
    policy_version: Mapped[str | None] = mapped_column(String(40), nullable=True)
    policy_provenance: Mapped[str] = mapped_column(
        String(32), nullable=False, default="DEMONSTRATION"
    )
    clock_started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    original_deadline_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    effective_deadline_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    current_stage_id: Mapped[str | None] = mapped_column(String(80), nullable=True)
    current_stage_deadline_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    is_paused: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    paused_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    total_paused_seconds: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    total_extension_hours: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    approved_extensions_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    computed_state: Mapped[str] = mapped_column(String(16), nullable=False, default="ON_TRACK")
    breached_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    responsible_officer_id: Mapped[str | None] = mapped_column(String(80), nullable=True)
    record_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class CaseSlaEventModel(Base):
    """Append-only SLA pause, resume, extension request/decision, and breach event log."""

    __tablename__ = "case_sla_events"
    __table_args__ = (
        CheckConstraint(
            "event_type IN ('PAUSE','RESUME','EXTENSION_REQUESTED',"
            "'EXTENSION_APPROVED','EXTENSION_REJECTED','STAGE_DEADLINE_CHANGED',"
            "'BREACH_RECORDED')",
            name="valid_case_sla_event_type",
        ),
        CheckConstraint(
            "event_status IN ('RECORDED','PENDING_APPROVAL','APPROVED','REJECTED')",
            name="valid_case_sla_event_status",
        ),
        CheckConstraint("length(trim(reason)) > 0", name="valid_case_sla_event_reason"),
        UniqueConstraint("idempotency_key", name="uq_case_sla_event_idempotency"),
        Index("ix_case_sla_events_grievance_time", "grievance_id", "created_at"),
    )

    event_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    grievance_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("grievances.grievance_id", ondelete="RESTRICT"),
        nullable=False,
    )
    event_type: Mapped[str] = mapped_column(String(32), nullable=False)
    event_status: Mapped[str] = mapped_column(String(24), nullable=False, default="RECORDED")
    actor_id: Mapped[str] = mapped_column(String(80), nullable=False)
    actor_name: Mapped[str] = mapped_column(String(160), nullable=False)
    actor_role: Mapped[str] = mapped_column(String(80), nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    previous_state: Mapped[str | None] = mapped_column(String(16), nullable=True)
    new_state: Mapped[str | None] = mapped_column(String(16), nullable=True)
    previous_deadline_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    new_deadline_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    extension_hours: Mapped[int | None] = mapped_column(Integer, nullable=True)
    idempotency_key: Mapped[str | None] = mapped_column(String(120), nullable=True)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class CaseSlaEscalationModel(Base):
    """Deduplicated rule-based SLA escalation alerts with acknowledge/resolve trail."""

    __tablename__ = "case_sla_escalations"
    __table_args__ = (
        CheckConstraint(
            "trigger_code IN ('APPROACHING_DEADLINE','BREACHED_DEADLINE',"
            "'STAGE_DELAY','UNASSIGNED_APPROACHING')",
            name="valid_case_sla_esc_trigger",
        ),
        CheckConstraint(
            "status IN ('OPEN','ACKNOWLEDGED','RESOLVED')",
            name="valid_case_sla_esc_status",
        ),
        CheckConstraint("record_version >= 1", name="valid_case_sla_esc_version"),
        UniqueConstraint("grievance_id", "dedupe_key", name="uq_case_sla_esc_dedupe"),
        Index("ix_case_sla_esc_grievance_status", "grievance_id", "status"),
    )

    escalation_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    grievance_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("grievances.grievance_id", ondelete="RESTRICT"),
        nullable=False,
    )
    trigger_code: Mapped[str] = mapped_column(String(32), nullable=False)
    dedupe_key: Mapped[str] = mapped_column(String(120), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="OPEN")
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    triggered_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    responsible_officer_id: Mapped[str | None] = mapped_column(String(80), nullable=True)
    acknowledged_by_actor_id: Mapped[str | None] = mapped_column(String(80), nullable=True)
    acknowledged_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    acknowledgment_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    resolved_by_actor_id: Mapped[str | None] = mapped_column(String(80), nullable=True)
    resolved_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    resolution_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    record_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class CaseWorkflowStateModel(Base):
    """Persisted applied workflow version, current stage, and checkpoint approvals."""

    __tablename__ = "case_workflow_states"
    __table_args__ = (
        CheckConstraint(
            "workflow_provenance IN ('DEMONSTRATION','VERIFIED_OFFICIAL')",
            name="valid_wf_state_provenance",
        ),
        CheckConstraint("record_version >= 1", name="valid_wf_state_version"),
        UniqueConstraint("grievance_id", name="uq_case_wf_state_grievance"),
    )

    state_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    grievance_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("grievances.grievance_id", ondelete="RESTRICT"),
        nullable=False,
    )
    workflow_id: Mapped[str] = mapped_column(String(80), nullable=False)
    workflow_version: Mapped[str] = mapped_column(String(40), nullable=False)
    workflow_provenance: Mapped[str] = mapped_column(
        String(32), nullable=False, default="DEMONSTRATION"
    )
    current_stage_id: Mapped[str] = mapped_column(String(80), nullable=False)
    completed_stage_ids_json: Mapped[list[str]] = mapped_column(
        JSONB, nullable=False, default=list
    )
    approved_checkpoints_json: Mapped[list[str]] = mapped_column(
        JSONB, nullable=False, default=list
    )
    record_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    initialized_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class CaseInvestigationTaskModel(Base):
    """Persistent investigation tasks (cancelled tasks preserved, never hard-deleted)."""

    __tablename__ = "case_investigation_tasks"
    __table_args__ = (
        CheckConstraint(
            "status IN ('PENDING','IN_PROGRESS','COMPLETED','CANCELLED')",
            name="valid_wf_task_status",
        ),
        CheckConstraint("priority IN ('HIGH','MEDIUM','LOW')", name="valid_wf_task_priority"),
        CheckConstraint("record_version >= 1", name="valid_wf_task_version"),
        Index("ix_case_wf_tasks_grievance_stage", "grievance_id", "workflow_stage_id"),
    )

    task_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    grievance_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("grievances.grievance_id", ondelete="RESTRICT"),
        nullable=False,
    )
    workflow_stage_id: Mapped[str] = mapped_column(String(80), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    assigned_officer_id: Mapped[str | None] = mapped_column(String(80), nullable=True)
    assigned_officer_name: Mapped[str | None] = mapped_column(String(160), nullable=True)
    priority: Mapped[str] = mapped_column(String(16), nullable=False, default="MEDIUM")
    due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="PENDING")
    is_required: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_followup: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    depends_on_task_ids_json: Mapped[list[str]] = mapped_column(
        JSONB, nullable=False, default=list
    )
    evidence_ids_json: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    completion_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    cancelled_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    cancelled_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_by_actor_id: Mapped[str] = mapped_column(String(80), nullable=False)
    record_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class CaseInvestigationNoteModel(Base):
    """Persistent officer investigation notes with append-only revision history."""

    __tablename__ = "case_investigation_notes"
    __table_args__ = (
        CheckConstraint(
            (
                "note_type IN "
                "('OBSERVATION','INTERNAL','ACTION_RECORD','FOLLOW_UP','INFO_REQUEST')"
            ),
            name="valid_wf_note_type",
        ),
        CheckConstraint(
            "visibility IN ('INTERNAL_ONLY','SUPERVISOR_ONLY','CITIZEN_PREPARED_DRAFT')",
            name="valid_wf_note_visibility",
        ),
        CheckConstraint("revision_number >= 1", name="valid_wf_note_rev"),
        CheckConstraint("record_version >= 1", name="valid_wf_note_version"),
        Index("ix_case_wf_notes_grievance_created", "grievance_id", "created_at"),
    )

    note_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    grievance_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("grievances.grievance_id", ondelete="RESTRICT"),
        nullable=False,
    )
    note_type: Mapped[str] = mapped_column(String(24), nullable=False)
    visibility: Mapped[str] = mapped_column(
        String(32), nullable=False, default="INTERNAL_ONLY"
    )
    body: Mapped[str] = mapped_column(Text, nullable=False)
    evidence_ids_json: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    author_actor_id: Mapped[str] = mapped_column(String(80), nullable=False)
    author_name: Mapped[str] = mapped_column(String(160), nullable=False)
    author_role: Mapped[str] = mapped_column(String(80), nullable=False)
    revision_number: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    revision_history_json: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONB, nullable=False, default=list
    )
    record_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class CaseRecommendationReviewModel(Base):
    """Persisted officer feedback on M14 intelligent recommendations."""

    __tablename__ = "case_recommendation_reviews"
    __table_args__ = (
        CheckConstraint(
            "decision IN ('ACCEPTED','MODIFIED','DISMISSED')",
            name="valid_wf_rec_decision",
        ),
        UniqueConstraint("grievance_id", "recommendation_key", name="uq_wf_rec_grievance_key"),
    )

    review_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    grievance_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("grievances.grievance_id", ondelete="RESTRICT"),
        nullable=False,
    )
    recommendation_key: Mapped[str] = mapped_column(String(120), nullable=False)
    suggested_action: Mapped[str] = mapped_column(String(300), nullable=False)
    decision: Mapped[str] = mapped_column(String(24), nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    actor_id: Mapped[str] = mapped_column(String(80), nullable=False)
    actor_name: Mapped[str] = mapped_column(String(160), nullable=False)
    reviewed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class CaseCoordinationRequestModel(Base):
    """Reassignment, interdepartmental coordination, and jurisdiction transfer requests."""

    __tablename__ = "case_coordination_requests"
    __table_args__ = (
        CheckConstraint(
            "request_type IN ('REASSIGNMENT_REQUEST',"
            "'INTERDEPARTMENTAL_COORDINATION','JURISDICTION_TRANSFER')",
            name="valid_wf_coord_type",
        ),
        CheckConstraint(
            "status IN ('OPEN','APPROVED','REJECTED','COMPLETED')",
            name="valid_wf_coord_status",
        ),
        CheckConstraint("record_version >= 1", name="valid_wf_coord_version"),
        Index("ix_case_wf_coord_grievance_status", "grievance_id", "status"),
    )

    request_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    grievance_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("grievances.grievance_id", ondelete="RESTRICT"),
        nullable=False,
    )
    request_type: Mapped[str] = mapped_column(String(40), nullable=False)
    target_department_id: Mapped[str | None] = mapped_column(String(80), nullable=True)
    target_officer_id: Mapped[str | None] = mapped_column(String(80), nullable=True)
    target_jurisdiction_id: Mapped[str | None] = mapped_column(String(80), nullable=True)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="OPEN")
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    requested_by_actor_id: Mapped[str] = mapped_column(String(80), nullable=False)
    requested_by_name: Mapped[str] = mapped_column(String(160), nullable=False)
    decided_by_actor_id: Mapped[str | None] = mapped_column(String(80), nullable=True)
    decision_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    record_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class CaseResolutionProposalModel(Base):
    """Resolution proposals & supervisory decisions by outcome category."""

    __tablename__ = "case_resolution_proposals"
    __table_args__ = (
        CheckConstraint(
            "outcome_category IN ('SUBSTANTIVE_RESOLUTION','ADMINISTRATIVE_DISPOSAL',"
            "'DUPLICATE_LINKAGE','CITIZEN_WITHDRAWAL','JURISDICTION_TRANSFER')",
            name="valid_wf_res_outcome",
        ),
        CheckConstraint(
            "status IN ('PROPOSED','APPROVED','REJECTED')",
            name="valid_wf_res_status",
        ),
        CheckConstraint("record_version >= 1", name="valid_wf_res_version"),
        Index("ix_case_wf_res_grievance_status", "grievance_id", "status"),
    )

    proposal_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    grievance_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("grievances.grievance_id", ondelete="RESTRICT"),
        nullable=False,
    )
    outcome_category: Mapped[str] = mapped_column(String(32), nullable=False)
    findings_summary: Mapped[str] = mapped_column(Text, nullable=False)
    action_taken: Mapped[str] = mapped_column(Text, nullable=False)
    evidence_ids_json: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="PROPOSED")
    proposed_by_actor_id: Mapped[str] = mapped_column(String(80), nullable=False)
    proposed_by_name: Mapped[str] = mapped_column(String(160), nullable=False)
    proposed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    reviewed_by_actor_id: Mapped[str | None] = mapped_column(String(80), nullable=True)
    reviewed_by_name: Mapped[str | None] = mapped_column(String(160), nullable=True)
    review_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    record_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)


class CaseCitizenContactProfileModel(Base):
    """Authorized citizen contact preferences & permissions derived from intake records."""

    __tablename__ = "case_citizen_contact_profiles"
    __table_args__ = (
        CheckConstraint(
            "preferred_channel IN ('INTERNAL_PORTAL','EMAIL','SMS')",
            name="valid_comm_pref_channel",
        ),
        CheckConstraint(
            "phone_verification_status IN "
            "('VERIFIED','UNVERIFIED','NOT_PROVIDED','RESTRICTED','UNAVAILABLE')",
            name="valid_comm_phone_verif",
        ),
        CheckConstraint(
            "email_verification_status IN "
            "('VERIFIED','UNVERIFIED','NOT_PROVIDED','RESTRICTED','UNAVAILABLE')",
            name="valid_comm_email_verif",
        ),
        CheckConstraint("record_version >= 1", name="valid_comm_contact_version"),
    )

    grievance_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("grievances.grievance_id", ondelete="RESTRICT"),
        primary_key=True,
    )
    citizen_identifier: Mapped[str] = mapped_column(String(120), nullable=False)
    preferred_language: Mapped[str] = mapped_column(String(16), nullable=False, default="en")
    preferred_channel: Mapped[str] = mapped_column(
        String(24), nullable=False, default="INTERNAL_PORTAL"
    )
    phone_verification_status: Mapped[str] = mapped_column(
        String(24), nullable=False, default="NOT_PROVIDED"
    )
    email_verification_status: Mapped[str] = mapped_column(
        String(24), nullable=False, default="NOT_PROVIDED"
    )
    allow_portal_messages: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    allow_email_messages: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    allow_sms_messages: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    communication_restriction_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    contact_provenance: Mapped[str] = mapped_column(
        String(64), nullable=False, default="INTAKE_RECORD"
    )
    record_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class CaseCommunicationMessageModel(Base):
    """Persistent grievance-specific communication threads and delivery states (M17)."""

    __tablename__ = "case_communication_messages"
    __table_args__ = (
        UniqueConstraint(
            "grievance_id", "idempotency_key", name="uq_case_comm_grievance_idempotency"
        ),
        CheckConstraint(
            "direction IN ('OUTBOUND_OFFICER','INBOUND_CITIZEN','INTERNAL_DRAFT')",
            name="valid_comm_msg_direction",
        ),
        CheckConstraint(
            "channel IN ('INTERNAL_PORTAL','EMAIL','SMS')",
            name="valid_comm_msg_channel",
        ),
        CheckConstraint(
            "delivery_status IN "
            "('DRAFT','QUEUED','SENT','DELIVERED','FAILED','UNAVAILABLE','CANCELLED')",
            name="valid_comm_msg_delivery_status",
        ),
        CheckConstraint(
            "review_status IN "
            "('NOT_APPLICABLE','PENDING_REVIEW','ACCEPTED','NEEDS_CLARIFICATION')",
            name="valid_comm_msg_review_status",
        ),
        CheckConstraint("record_version >= 1", name="valid_comm_msg_version"),
        Index("ix_case_comm_msg_grievance_created", "grievance_id", "created_at"),
        Index("ix_case_comm_msg_thread", "thread_id", "created_at"),
    )

    message_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    grievance_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("grievances.grievance_id", ondelete="RESTRICT"),
        nullable=False,
    )
    thread_id: Mapped[str] = mapped_column(String(64), nullable=False)
    reply_to_message_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    linked_info_request_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    direction: Mapped[str] = mapped_column(String(24), nullable=False)
    message_kind: Mapped[str] = mapped_column(String(32), nullable=False)
    is_citizen_visible: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    channel: Mapped[str] = mapped_column(String(24), nullable=False)
    language: Mapped[str] = mapped_column(String(16), nullable=False, default="en")
    sender_type: Mapped[str] = mapped_column(String(16), nullable=False)
    sender_id: Mapped[str] = mapped_column(String(120), nullable=False)
    sender_display_name: Mapped[str] = mapped_column(String(160), nullable=False)
    recipient_ref: Mapped[str] = mapped_column(String(160), nullable=False)
    template_id: Mapped[str | None] = mapped_column(String(80), nullable=True)
    template_version: Mapped[str | None] = mapped_column(String(40), nullable=True)
    subject: Mapped[str] = mapped_column(String(250), nullable=False)
    original_body: Mapped[str] = mapped_column(Text, nullable=False)
    translated_body: Mapped[str | None] = mapped_column(Text, nullable=True)
    translation_language: Mapped[str | None] = mapped_column(String(16), nullable=True)
    translation_provenance: Mapped[str] = mapped_column(
        String(40), nullable=False, default="NONE"
    )
    translation_reviewed_by_actor_id: Mapped[str | None] = mapped_column(
        String(80), nullable=True
    )
    attachment_evidence_ids_json: Mapped[list[str]] = mapped_column(
        JSONB, nullable=False, default=list
    )
    delivery_status: Mapped[str] = mapped_column(String(24), nullable=False)
    delivery_mode_label: Mapped[str] = mapped_column(String(32), nullable=False)
    is_simulated: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    provider_name: Mapped[str] = mapped_column(String(80), nullable=False)
    provider_message_ref: Mapped[str | None] = mapped_column(String(120), nullable=True)
    retry_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    max_retries: Mapped[int] = mapped_column(Integer, nullable=False, default=3)
    failure_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    correlation_id: Mapped[str] = mapped_column(String(80), nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String(120), nullable=False)
    response_deadline_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    required_evidence_items_json: Mapped[list[str]] = mapped_column(
        JSONB, nullable=False, default=list
    )
    review_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="NOT_APPLICABLE"
    )
    reviewed_by_actor_id: Mapped[str | None] = mapped_column(String(80), nullable=True)
    review_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    record_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class CaseCommunicationDeliveryAttemptModel(Base):
    """Append-only durable outbox/delivery attempt history per communication message."""

    __tablename__ = "case_communication_delivery_attempts"
    __table_args__ = (
        CheckConstraint(
            "status IN "
            "('DRAFT','QUEUED','SENT','DELIVERED','FAILED','UNAVAILABLE','CANCELLED')",
            name="valid_comm_attempt_status",
        ),
        Index("ix_case_comm_attempt_msg", "message_id", "attempt_number"),
    )

    attempt_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    message_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("case_communication_messages.message_id", ondelete="RESTRICT"),
        nullable=False,
    )
    grievance_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("grievances.grievance_id", ondelete="RESTRICT"),
        nullable=False,
    )
    attempt_number: Mapped[int] = mapped_column(Integer, nullable=False)
    channel: Mapped[str] = mapped_column(String(24), nullable=False)
    provider_name: Mapped[str] = mapped_column(String(80), nullable=False)
    is_simulated: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False)
    provider_message_ref: Mapped[str | None] = mapped_column(String(120), nullable=True)
    failure_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    acknowledged_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class CaseAuditEntryModel(Base):
    """Append-only grievance-scoped structured audit entries with SHA-256 hash chaining."""

    __tablename__ = "case_audit_entries"
    __table_args__ = (
        UniqueConstraint(
            "grievance_id", "sequence_number", name="uq_case_audit_grievance_seq"
        ),
        CheckConstraint("outcome IN ('SUCCESS','DENIED')", name="valid_case_audit_outcome"),
        Index("ix_case_audit_grievance_seq", "grievance_id", "sequence_number"),
    )

    audit_entry_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    grievance_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("grievances.grievance_id", ondelete="RESTRICT"),
        nullable=False,
    )
    sequence_number: Mapped[int] = mapped_column(Integer, nullable=False)
    event_type: Mapped[str] = mapped_column(String(64), nullable=False)
    outcome: Mapped[str] = mapped_column(String(24), nullable=False)
    actor_id: Mapped[str | None] = mapped_column(String(80), nullable=True)
    actor_role: Mapped[str | None] = mapped_column(String(80), nullable=True)
    target_resource: Mapped[str] = mapped_column(String(160), nullable=False)
    previous_value_json: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, default=dict
    )
    updated_value_json: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, default=dict
    )
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    correlation_id: Mapped[str] = mapped_column(String(80), nullable=False)
    relevant_record_version: Mapped[int | None] = mapped_column(Integer, nullable=True)
    source_provenance: Mapped[str] = mapped_column(String(80), nullable=False)
    prev_entry_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    entry_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
