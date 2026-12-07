"""Create persistent B02 AI intelligence, review, priority assessment, and override tables.

Revision ID: 0004_case_ai_and_priority
Revises: 0003_case_intake_records
Create Date: 2026-12-05
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0004_case_ai_and_priority"
down_revision: str | Sequence[str] | None = "0003_case_intake_records"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "ai_intelligence_records",
        sa.Column("assessment_id", sa.String(length=64), nullable=False),
        sa.Column("grievance_id", sa.String(length=64), nullable=False),
        sa.Column("assessment_version", sa.Integer(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("is_stale", sa.Boolean(), nullable=False),
        sa.Column("source_grievance_version", sa.Integer(), nullable=False),
        sa.Column("availability_status", sa.String(length=32), nullable=False),
        sa.Column("unavailable_reason", sa.Text(), nullable=True),
        sa.Column("provider_id", sa.String(length=80), nullable=True),
        sa.Column("model_version", sa.String(length=80), nullable=True),
        sa.Column("data_provenance", sa.String(length=32), nullable=False),
        sa.Column("is_demo", sa.Boolean(), nullable=False),
        sa.Column("suggested_domain_id", sa.String(length=64), nullable=True),
        sa.Column("suggested_category_id", sa.String(length=80), nullable=True),
        sa.Column("summary_text", sa.Text(), nullable=True),
        sa.Column("summary_has_sensitive_pii", sa.Boolean(), nullable=False),
        sa.Column("classification_confidence", sa.Float(), nullable=True),
        sa.Column(
            "classification_confidence_calibration", sa.String(length=24), nullable=False
        ),
        sa.Column("confidence_unavailable_reason", sa.Text(), nullable=True),
        sa.Column(
            "raw_ai_payload_json", postgresql.JSONB(astext_type=sa.Text()), nullable=False
        ),
        sa.Column(
            "source_references_json", postgresql.JSONB(astext_type=sa.Text()), nullable=False
        ),
        sa.Column("current_review_status", sa.String(length=24), nullable=False),
        sa.Column("review_version", sa.Integer(), nullable=False),
        sa.Column("assessed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "availability_status IN ('AVAILABLE','UNAVAILABLE','NOT_ASSESSED','PROVIDER_ERROR','RESTRICTED_REDACTION')",
            name=op.f("ck_ai_intelligence_records_valid_ai_availability_status"),
        ),
        sa.CheckConstraint(
            "current_review_status IN ('NOT_ASSESSED','REVIEW_PENDING','ACCEPTED','CORRECTED','REJECTED')",
            name=op.f("ck_ai_intelligence_records_valid_ai_review_status"),
        ),
        sa.CheckConstraint(
            "data_provenance IN ('NONE','DEMONSTRATION','SYNTHETIC','VERIFIED_REAL')",
            name=op.f("ck_ai_intelligence_records_valid_ai_data_provenance"),
        ),
        sa.CheckConstraint(
            "classification_confidence_calibration IN ('CALIBRATED','UNCALIBRATED','UNAVAILABLE')",
            name=op.f("ck_ai_intelligence_records_valid_ai_confidence_calibration"),
        ),
        sa.CheckConstraint(
            "classification_confidence IS NULL OR (classification_confidence >= 0.0 AND classification_confidence <= 1.0)",
            name=op.f("ck_ai_intelligence_records_valid_ai_confidence_range"),
        ),
        sa.ForeignKeyConstraint(
            ["grievance_id"],
            ["grievances.grievance_id"],
            name=op.f("fk_ai_intelligence_records_grievance_id_grievances"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("assessment_id", name=op.f("pk_ai_intelligence_records")),
        sa.UniqueConstraint(
            "grievance_id",
            "assessment_version",
            name="uq_ai_intelligence_grievance_version",
        ),
    )
    op.create_index(
        "ix_ai_intelligence_grievance_created",
        "ai_intelligence_records",
        ["grievance_id", "created_at"],
        unique=False,
    )
    op.create_index(
        "ux_ai_intelligence_active_grievance",
        "ai_intelligence_records",
        ["grievance_id"],
        unique=True,
        postgresql_where=sa.text("is_active IS TRUE"),
    )

    op.create_table(
        "ai_review_events",
        sa.Column("review_event_id", sa.String(length=64), nullable=False),
        sa.Column("assessment_id", sa.String(length=64), nullable=False),
        sa.Column("grievance_id", sa.String(length=64), nullable=False),
        sa.Column("assessment_version", sa.Integer(), nullable=False),
        sa.Column("actor_id", sa.String(length=80), nullable=False),
        sa.Column("actor_name", sa.String(length=160), nullable=False),
        sa.Column("actor_role", sa.String(length=80), nullable=False),
        sa.Column("previous_review_status", sa.String(length=24), nullable=False),
        sa.Column("updated_review_status", sa.String(length=24), nullable=False),
        sa.Column("correction_reason", sa.Text(), nullable=False),
        sa.Column("corrected_summary_text", sa.Text(), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "previous_review_status IN ('NOT_ASSESSED','REVIEW_PENDING','ACCEPTED','CORRECTED','REJECTED')",
            name=op.f("ck_ai_review_events_valid_previous_review_status"),
        ),
        sa.CheckConstraint(
            "updated_review_status IN ('ACCEPTED','CORRECTED','REJECTED')",
            name=op.f("ck_ai_review_events_valid_updated_review_status"),
        ),
        sa.ForeignKeyConstraint(
            ["assessment_id"],
            ["ai_intelligence_records.assessment_id"],
            name=op.f("fk_ai_review_events_assessment_id_ai_intelligence_records"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["grievance_id"],
            ["grievances.grievance_id"],
            name=op.f("fk_ai_review_events_grievance_id_grievances"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("review_event_id", name=op.f("pk_ai_review_events")),
    )
    op.create_index(
        "ix_ai_review_events_assessment_reviewed",
        "ai_review_events",
        ["assessment_id", "reviewed_at"],
        unique=False,
    )
    op.create_index(
        "ix_ai_review_events_grievance_reviewed",
        "ai_review_events",
        ["grievance_id", "reviewed_at"],
        unique=False,
    )

    op.create_table(
        "priority_assessments",
        sa.Column("assessment_id", sa.String(length=64), nullable=False),
        sa.Column("grievance_id", sa.String(length=64), nullable=False),
        sa.Column("assessment_version", sa.Integer(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("is_stale", sa.Boolean(), nullable=False),
        sa.Column("source_grievance_version", sa.Integer(), nullable=False),
        sa.Column("availability_status", sa.String(length=32), nullable=False),
        sa.Column("unavailable_reason", sa.Text(), nullable=True),
        sa.Column("recommended_priority", sa.String(length=8), nullable=True),
        sa.Column("recommended_severity", sa.String(length=16), nullable=True),
        sa.Column(
            "urgency_assessment_json", postgresql.JSONB(astext_type=sa.Text()), nullable=True
        ),
        sa.Column(
            "affected_population_json", postgresql.JSONB(astext_type=sa.Text()), nullable=True
        ),
        sa.Column("assessment_explanation", sa.Text(), nullable=True),
        sa.Column("assessment_source", sa.String(length=120), nullable=True),
        sa.Column("policy_or_model_version", sa.String(length=80), nullable=True),
        sa.Column("data_provenance", sa.String(length=32), nullable=False),
        sa.Column("is_demo", sa.Boolean(), nullable=False),
        sa.Column("review_status", sa.String(length=24), nullable=False),
        sa.Column("assessed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "availability_status IN ('AVAILABLE','UNAVAILABLE','NOT_ASSESSED','PROVIDER_ERROR','RESTRICTED_REDACTION')",
            name=op.f("ck_priority_assessments_valid_priority_availability_status"),
        ),
        sa.CheckConstraint(
            "recommended_priority IS NULL OR recommended_priority IN ('P1','P2','P3','P4')",
            name=op.f("ck_priority_assessments_valid_recommended_priority"),
        ),
        sa.CheckConstraint(
            "recommended_severity IS NULL OR recommended_severity IN ('CRITICAL','HIGH','MEDIUM','LOW','UNKNOWN')",
            name=op.f("ck_priority_assessments_valid_recommended_severity"),
        ),
        sa.CheckConstraint(
            "data_provenance IN ('NONE','DEMONSTRATION','SYNTHETIC','VERIFIED_REAL')",
            name=op.f("ck_priority_assessments_valid_priority_data_provenance"),
        ),
        sa.ForeignKeyConstraint(
            ["grievance_id"],
            ["grievances.grievance_id"],
            name=op.f("fk_priority_assessments_grievance_id_grievances"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("assessment_id", name=op.f("pk_priority_assessments")),
        sa.UniqueConstraint(
            "grievance_id",
            "assessment_version",
            name="uq_priority_assessment_grievance_version",
        ),
    )
    op.create_index(
        "ix_priority_assessments_grievance_created",
        "priority_assessments",
        ["grievance_id", "created_at"],
        unique=False,
    )
    op.create_index(
        "ux_priority_assessments_active_grievance",
        "priority_assessments",
        ["grievance_id"],
        unique=True,
        postgresql_where=sa.text("is_active IS TRUE"),
    )

    op.create_table(
        "priority_override_logs",
        sa.Column("override_id", sa.String(length=64), nullable=False),
        sa.Column("grievance_id", sa.String(length=64), nullable=False),
        sa.Column("assessment_id", sa.String(length=64), nullable=True),
        sa.Column("previous_priority", sa.String(length=8), nullable=False),
        sa.Column("updated_priority", sa.String(length=8), nullable=False),
        sa.Column("actor_id", sa.String(length=80), nullable=False),
        sa.Column("actor_name", sa.String(length=160), nullable=False),
        sa.Column("actor_role", sa.String(length=80), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("grievance_version_before", sa.Integer(), nullable=False),
        sa.Column("grievance_version_after", sa.Integer(), nullable=False),
        sa.Column("overridden_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "previous_priority IN ('P1','P2','P3','P4')",
            name=op.f("ck_priority_override_logs_valid_override_previous_priority"),
        ),
        sa.CheckConstraint(
            "updated_priority IN ('P1','P2','P3','P4')",
            name=op.f("ck_priority_override_logs_valid_override_updated_priority"),
        ),
        sa.ForeignKeyConstraint(
            ["assessment_id"],
            ["priority_assessments.assessment_id"],
            name=op.f("fk_priority_override_logs_assessment_id_priority_assessments"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["grievance_id"],
            ["grievances.grievance_id"],
            name=op.f("fk_priority_override_logs_grievance_id_grievances"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("override_id", name=op.f("pk_priority_override_logs")),
    )
    op.create_index(
        "ix_priority_override_logs_grievance_overridden",
        "priority_override_logs",
        ["grievance_id", "overridden_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        "ix_priority_override_logs_grievance_overridden", table_name="priority_override_logs"
    )
    op.drop_table("priority_override_logs")
    op.drop_index(
        "ux_priority_assessments_active_grievance", table_name="priority_assessments"
    )
    op.drop_index(
        "ix_priority_assessments_grievance_created", table_name="priority_assessments"
    )
    op.drop_table("priority_assessments")
    op.drop_index("ix_ai_review_events_grievance_reviewed", table_name="ai_review_events")
    op.drop_index("ix_ai_review_events_assessment_reviewed", table_name="ai_review_events")
    op.drop_table("ai_review_events")
    op.drop_index("ux_ai_intelligence_active_grievance", table_name="ai_intelligence_records")
    op.drop_index("ix_ai_intelligence_grievance_created", table_name="ai_intelligence_records")
    op.drop_table("ai_intelligence_records")
