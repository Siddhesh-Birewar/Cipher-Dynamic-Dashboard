from datetime import datetime
from typing import Any

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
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
            "sla_state IN ('ON_TRACK','AT_RISK','BREACHED')",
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
