"""B06 SLA monitoring, deadline persistence, and rule-based escalation tables.

Revision ID: 0008_case_sla_monitoring
Revises: 0007_case_historical_duplicates
Create Date: 2026-12-08 00:20:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0008_case_sla_monitoring"
down_revision: str | None = "0007_case_historical_duplicates"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.drop_constraint("valid_sla_state", "grievances", type_="check")
    op.create_check_constraint(
        "valid_sla_state",
        "grievances",
        "sla_state IN ('ON_TRACK','AT_RISK','BREACHED','PAUSED','COMPLETED','UNAVAILABLE')",
    )

    op.create_table(
        "case_sla_records",
        sa.Column("sla_record_id", sa.String(length=64), nullable=False),
        sa.Column("grievance_id", sa.String(length=64), nullable=False),
        sa.Column("policy_id", sa.String(length=80), nullable=True),
        sa.Column("policy_version", sa.String(length=40), nullable=True),
        sa.Column(
            "policy_provenance",
            sa.String(length=32),
            nullable=False,
            server_default="DEMONSTRATION",
        ),
        sa.Column("clock_started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("original_deadline_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("effective_deadline_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("current_stage_id", sa.String(length=80), nullable=True),
        sa.Column("current_stage_deadline_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("is_paused", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("paused_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("total_paused_seconds", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("total_extension_hours", sa.Integer(), nullable=False, server_default="0"),
        sa.Column(
            "approved_extensions_count", sa.Integer(), nullable=False, server_default="0"
        ),
        sa.Column(
            "computed_state", sa.String(length=16), nullable=False, server_default="ON_TRACK"
        ),
        sa.Column("breached_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("responsible_officer_id", sa.String(length=80), nullable=True),
        sa.Column("record_version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("sla_record_id"),
        sa.ForeignKeyConstraint(
            ["grievance_id"], ["grievances.grievance_id"], ondelete="RESTRICT"
        ),
        sa.UniqueConstraint("grievance_id", name="uq_case_sla_grievance"),
        sa.CheckConstraint(
            "policy_provenance IN ('DEMONSTRATION','VERIFIED_OFFICIAL','UNAVAILABLE')",
            name="valid_case_sla_provenance",
        ),
        sa.CheckConstraint(
            "computed_state IN "
            "('ON_TRACK','AT_RISK','BREACHED','PAUSED','COMPLETED','UNAVAILABLE')",
            name="valid_case_sla_computed_state",
        ),
        sa.CheckConstraint("total_paused_seconds >= 0", name="valid_case_sla_paused_nonneg"),
        sa.CheckConstraint("total_extension_hours >= 0", name="valid_case_sla_ext_nonneg"),
        sa.CheckConstraint("record_version >= 1", name="valid_case_sla_version"),
    )
    op.create_index(
        "ix_case_sla_state_deadline",
        "case_sla_records",
        ["computed_state", "effective_deadline_at"],
    )

    op.create_table(
        "case_sla_events",
        sa.Column("event_id", sa.String(length=64), nullable=False),
        sa.Column("grievance_id", sa.String(length=64), nullable=False),
        sa.Column("event_type", sa.String(length=32), nullable=False),
        sa.Column(
            "event_status", sa.String(length=24), nullable=False, server_default="RECORDED"
        ),
        sa.Column("actor_id", sa.String(length=80), nullable=False),
        sa.Column("actor_name", sa.String(length=160), nullable=False),
        sa.Column("actor_role", sa.String(length=80), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("previous_state", sa.String(length=16), nullable=True),
        sa.Column("new_state", sa.String(length=16), nullable=True),
        sa.Column("previous_deadline_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("new_deadline_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("extension_hours", sa.Integer(), nullable=True),
        sa.Column("idempotency_key", sa.String(length=120), nullable=True),
        sa.Column(
            "metadata_json",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("event_id"),
        sa.ForeignKeyConstraint(
            ["grievance_id"], ["grievances.grievance_id"], ondelete="RESTRICT"
        ),
        sa.UniqueConstraint("idempotency_key", name="uq_case_sla_event_idempotency"),
        sa.CheckConstraint(
            "event_type IN ('PAUSE','RESUME','EXTENSION_REQUESTED',"
            "'EXTENSION_APPROVED','EXTENSION_REJECTED','STAGE_DEADLINE_CHANGED',"
            "'BREACH_RECORDED')",
            name="valid_case_sla_event_type",
        ),
        sa.CheckConstraint(
            "event_status IN ('RECORDED','PENDING_APPROVAL','APPROVED','REJECTED')",
            name="valid_case_sla_event_status",
        ),
        sa.CheckConstraint("length(trim(reason)) > 0", name="valid_case_sla_event_reason"),
    )
    op.create_index(
        "ix_case_sla_events_grievance_time",
        "case_sla_events",
        ["grievance_id", "created_at"],
    )

    op.create_table(
        "case_sla_escalations",
        sa.Column("escalation_id", sa.String(length=64), nullable=False),
        sa.Column("grievance_id", sa.String(length=64), nullable=False),
        sa.Column("trigger_code", sa.String(length=32), nullable=False),
        sa.Column("dedupe_key", sa.String(length=120), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False, server_default="OPEN"),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("triggered_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("responsible_officer_id", sa.String(length=80), nullable=True),
        sa.Column("acknowledged_by_actor_id", sa.String(length=80), nullable=True),
        sa.Column("acknowledged_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("acknowledgment_note", sa.Text(), nullable=True),
        sa.Column("resolved_by_actor_id", sa.String(length=80), nullable=True),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("resolution_note", sa.Text(), nullable=True),
        sa.Column("record_version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("escalation_id"),
        sa.ForeignKeyConstraint(
            ["grievance_id"], ["grievances.grievance_id"], ondelete="RESTRICT"
        ),
        sa.UniqueConstraint("grievance_id", "dedupe_key", name="uq_case_sla_esc_dedupe"),
        sa.CheckConstraint(
            "trigger_code IN ('APPROACHING_DEADLINE','BREACHED_DEADLINE',"
            "'STAGE_DELAY','UNASSIGNED_APPROACHING')",
            name="valid_case_sla_esc_trigger",
        ),
        sa.CheckConstraint(
            "status IN ('OPEN','ACKNOWLEDGED','RESOLVED')",
            name="valid_case_sla_esc_status",
        ),
        sa.CheckConstraint("record_version >= 1", name="valid_case_sla_esc_version"),
    )
    op.create_index(
        "ix_case_sla_esc_grievance_status",
        "case_sla_escalations",
        ["grievance_id", "status"],
    )


def downgrade() -> None:
    op.drop_index("ix_case_sla_esc_grievance_status", table_name="case_sla_escalations")
    op.drop_table("case_sla_escalations")
    op.drop_index("ix_case_sla_events_grievance_time", table_name="case_sla_events")
    op.drop_table("case_sla_events")
    op.drop_index("ix_case_sla_state_deadline", table_name="case_sla_records")
    op.drop_table("case_sla_records")
    op.execute(
        "UPDATE grievances SET sla_state = 'ON_TRACK' "
        "WHERE sla_state NOT IN ('ON_TRACK','AT_RISK','BREACHED')"
    )
    op.drop_constraint("valid_sla_state", "grievances", type_="check")
    op.create_check_constraint(
        "valid_sla_state",
        "grievances",
        "sla_state IN ('ON_TRACK','AT_RISK','BREACHED')",
    )
