"""Create core D05 persistent grievance, configuration, timeline, lifecycle, and audit tables.

Revision ID: 0002_core_grievance_persistence
Revises: 0001_baseline_foundation
Create Date: 2026-12-04
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0002_core_grievance_persistence"
down_revision: str | Sequence[str] | None = "0001_baseline_foundation"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "departments",
        sa.Column("department_id", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("domain_id", sa.String(length=64), nullable=False),
        sa.Column("is_restricted", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("department_id", name=op.f("pk_departments")),
    )

    op.create_table(
        "configuration_references",
        sa.Column("config_id", sa.String(length=80), nullable=False),
        sa.Column("schema_version", sa.String(length=32), nullable=False),
        sa.Column("domain_id", sa.String(length=64), nullable=True),
        sa.Column("category_id", sa.String(length=80), nullable=True),
        sa.Column("content_hash", sa.String(length=64), nullable=False),
        sa.Column("source_filename", sa.String(length=160), nullable=False),
        sa.Column("registered_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("config_id", name=op.f("pk_configuration_references")),
    )

    op.create_table(
        "grievances",
        sa.Column("grievance_id", sa.String(length=64), nullable=False),
        sa.Column("case_reference", sa.String(length=64), nullable=False),
        sa.Column("title", sa.String(length=240), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("domain_id", sa.String(length=64), nullable=False),
        sa.Column("domain_label", sa.String(length=120), nullable=False),
        sa.Column("category_id", sa.String(length=80), nullable=False),
        sa.Column("category_label", sa.String(length=160), nullable=False),
        sa.Column("workspace_id", sa.String(length=80), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("priority", sa.String(length=8), nullable=False),
        sa.Column("severity", sa.String(length=16), nullable=False),
        sa.Column("is_emergency", sa.Boolean(), nullable=False),
        sa.Column("is_restricted", sa.Boolean(), nullable=False),
        sa.Column("jurisdiction_id", sa.String(length=64), nullable=False),
        sa.Column("jurisdiction_label", sa.String(length=160), nullable=False),
        sa.Column("department_id", sa.String(length=64), nullable=False),
        sa.Column("assigned_officer_id", sa.String(length=80), nullable=True),
        sa.Column("assigned_officer_name", sa.String(length=160), nullable=True),
        sa.Column("citizen_contact_masked", sa.String(length=160), nullable=False),
        sa.Column("incident_location_label", sa.String(length=200), nullable=False),
        sa.Column("intake_channel", sa.String(length=80), nullable=False),
        sa.Column("evidence_count", sa.Integer(), nullable=False),
        sa.Column("optional_fields_notes", sa.Text(), nullable=True),
        sa.Column("classification_confidence_note", sa.Text(), nullable=True),
        sa.Column("classification_status", sa.String(length=32), nullable=False),
        sa.Column("config_id", sa.String(length=80), nullable=True),
        sa.Column("config_version", sa.String(length=32), nullable=False),
        sa.Column("workflow_stage_id", sa.String(length=80), nullable=False),
        sa.Column(
            "dynamic_fields_json",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
        ),
        sa.Column("sla_state", sa.String(length=16), nullable=False),
        sa.Column("sla_remaining_hours", sa.Integer(), nullable=False),
        sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("classified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("first_assigned_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("first_resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("verified_closed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("reopened_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("is_demo", sa.Boolean(), nullable=False),
        sa.Column("demo_provenance", sa.String(length=120), nullable=True),
        sa.CheckConstraint(
            "status IN ('SUBMITTED','TRIAGE','IN_REVIEW','CLARIFICATION_REQUESTED',"
            "'ASSIGNED','ESCALATED','RESOLVED','REOPENED','CLOSED')",
            name=op.f("ck_grievances_valid_status"),
        ),
        sa.CheckConstraint(
            "priority IN ('P1','P2','P3','P4')",
            name=op.f("ck_grievances_valid_priority"),
        ),
        sa.CheckConstraint(
            "severity IN ('CRITICAL','HIGH','MEDIUM','LOW','UNKNOWN')",
            name=op.f("ck_grievances_valid_severity"),
        ),
        sa.CheckConstraint(
            "sla_state IN ('ON_TRACK','AT_RISK','BREACHED')",
            name=op.f("ck_grievances_valid_sla_state"),
        ),
        sa.ForeignKeyConstraint(
            ["config_id"],
            ["configuration_references.config_id"],
            name=op.f("fk_grievances_config_id_configuration_references"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["department_id"],
            ["departments.department_id"],
            name=op.f("fk_grievances_department_id_departments"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("grievance_id", name=op.f("pk_grievances")),
        sa.UniqueConstraint("case_reference", name=op.f("uq_grievances_case_reference")),
    )
    op.create_index(
        "ix_grievances_domain_restricted",
        "grievances",
        ["domain_id", "is_restricted"],
        unique=False,
    )
    op.create_index(
        "ix_grievances_jurisdiction_workspace",
        "grievances",
        ["jurisdiction_id", "workspace_id"],
        unique=False,
    )
    op.create_index(
        "ix_grievances_status_updated",
        "grievances",
        ["status", "updated_at"],
        unique=False,
    )

    op.create_table(
        "case_timeline_events",
        sa.Column("event_id", sa.String(length=64), nullable=False),
        sa.Column("grievance_id", sa.String(length=64), nullable=False),
        sa.Column("event_type", sa.String(length=64), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("actor_id", sa.String(length=80), nullable=False),
        sa.Column("actor_name", sa.String(length=160), nullable=False),
        sa.Column("actor_role", sa.String(length=80), nullable=False),
        sa.Column(
            "metadata_json",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["grievance_id"],
            ["grievances.grievance_id"],
            name=op.f("fk_case_timeline_events_grievance_id_grievances"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("event_id", name=op.f("pk_case_timeline_events")),
    )
    op.create_index(
        "ix_case_timeline_grievance_created",
        "case_timeline_events",
        ["grievance_id", "created_at"],
        unique=False,
    )

    op.create_table(
        "grievance_lifecycle_events",
        sa.Column("lifecycle_event_id", sa.String(length=64), nullable=False),
        sa.Column("grievance_id", sa.String(length=64), nullable=False),
        sa.Column("event_kind", sa.String(length=64), nullable=False),
        sa.Column("case_status_at_observation", sa.String(length=32), nullable=False),
        sa.Column("workflow_stage_id", sa.String(length=80), nullable=True),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("observed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("actor_id", sa.String(length=80), nullable=False),
        sa.Column("actor_role", sa.String(length=80), nullable=False),
        sa.Column("provenance", sa.String(length=32), nullable=False),
        sa.Column("is_training_eligible", sa.Boolean(), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(
            ["grievance_id"],
            ["grievances.grievance_id"],
            name=op.f("fk_grievance_lifecycle_events_grievance_id_grievances"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint(
            "lifecycle_event_id", name=op.f("pk_grievance_lifecycle_events")
        ),
    )
    op.create_index(
        "ix_lifecycle_grievance_occurred",
        "grievance_lifecycle_events",
        ["grievance_id", "occurred_at"],
        unique=False,
    )

    op.create_table(
        "audit_logs",
        sa.Column("audit_id", sa.String(length=64), nullable=False),
        sa.Column("event_type", sa.String(length=48), nullable=False),
        sa.Column("actor_id", sa.String(length=80), nullable=True),
        sa.Column("persona_id", sa.String(length=80), nullable=True),
        sa.Column("target_resource", sa.String(length=160), nullable=False),
        sa.Column("outcome", sa.String(length=24), nullable=False),
        sa.Column("reason_code", sa.String(length=80), nullable=False),
        sa.Column("request_id", sa.String(length=64), nullable=False),
        sa.Column(
            "details_json",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("audit_id", name=op.f("pk_audit_logs")),
    )
    op.create_index(
        "ix_audit_logs_actor_created",
        "audit_logs",
        ["actor_id", "created_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_audit_logs_actor_created", table_name="audit_logs")
    op.drop_table("audit_logs")
    op.drop_index("ix_lifecycle_grievance_occurred", table_name="grievance_lifecycle_events")
    op.drop_table("grievance_lifecycle_events")
    op.drop_index("ix_case_timeline_grievance_created", table_name="case_timeline_events")
    op.drop_table("case_timeline_events")
    op.drop_index("ix_grievances_status_updated", table_name="grievances")
    op.drop_index("ix_grievances_jurisdiction_workspace", table_name="grievances")
    op.drop_index("ix_grievances_domain_restricted", table_name="grievances")
    op.drop_table("grievances")
    op.drop_table("configuration_references")
    op.drop_table("departments")
