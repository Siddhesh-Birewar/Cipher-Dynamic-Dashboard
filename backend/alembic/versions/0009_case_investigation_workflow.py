"""B07 dynamic investigation workflow, tasks, notes, recommendations, and resolution tables.

Revision ID: 0009_case_investigation_workflow
Revises: 0008_case_sla_monitoring
Create Date: 2026-12-08 00:45:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0009_case_investigation_workflow"
down_revision: str | None = "0008_case_sla_monitoring"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "case_workflow_states",
        sa.Column("state_id", sa.String(length=64), nullable=False),
        sa.Column("grievance_id", sa.String(length=64), nullable=False),
        sa.Column("workflow_id", sa.String(length=80), nullable=False),
        sa.Column("workflow_version", sa.String(length=40), nullable=False),
        sa.Column(
            "workflow_provenance",
            sa.String(length=32),
            nullable=False,
            server_default="DEMONSTRATION",
        ),
        sa.Column("current_stage_id", sa.String(length=80), nullable=False),
        sa.Column(
            "completed_stage_ids_json",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        sa.Column(
            "approved_checkpoints_json",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        sa.Column("record_version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("initialized_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("state_id"),
        sa.ForeignKeyConstraint(
            ["grievance_id"], ["grievances.grievance_id"], ondelete="RESTRICT"
        ),
        sa.UniqueConstraint("grievance_id", name="uq_case_wf_state_grievance"),
        sa.CheckConstraint(
            "workflow_provenance IN ('DEMONSTRATION','VERIFIED_OFFICIAL')",
            name="valid_wf_state_provenance",
        ),
        sa.CheckConstraint("record_version >= 1", name="valid_wf_state_version"),
    )

    op.create_table(
        "case_investigation_tasks",
        sa.Column("task_id", sa.String(length=64), nullable=False),
        sa.Column("grievance_id", sa.String(length=64), nullable=False),
        sa.Column("workflow_stage_id", sa.String(length=80), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("description", sa.Text(), nullable=False, server_default=""),
        sa.Column("assigned_officer_id", sa.String(length=80), nullable=True),
        sa.Column("assigned_officer_name", sa.String(length=160), nullable=True),
        sa.Column("priority", sa.String(length=16), nullable=False, server_default="MEDIUM"),
        sa.Column("due_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("status", sa.String(length=24), nullable=False, server_default="PENDING"),
        sa.Column(
            "is_required", sa.Boolean(), nullable=False, server_default=sa.text("false")
        ),
        sa.Column(
            "is_followup", sa.Boolean(), nullable=False, server_default=sa.text("false")
        ),
        sa.Column(
            "depends_on_task_ids_json",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        sa.Column(
            "evidence_ids_json",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        sa.Column("completion_notes", sa.Text(), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("cancelled_reason", sa.Text(), nullable=True),
        sa.Column("cancelled_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_by_actor_id", sa.String(length=80), nullable=False),
        sa.Column("record_version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("task_id"),
        sa.ForeignKeyConstraint(
            ["grievance_id"], ["grievances.grievance_id"], ondelete="RESTRICT"
        ),
        sa.CheckConstraint(
            "status IN ('PENDING','IN_PROGRESS','COMPLETED','CANCELLED')",
            name="valid_wf_task_status",
        ),
        sa.CheckConstraint(
            "priority IN ('HIGH','MEDIUM','LOW')", name="valid_wf_task_priority"
        ),
        sa.CheckConstraint("record_version >= 1", name="valid_wf_task_version"),
    )
    op.create_index(
        "ix_case_wf_tasks_grievance_stage",
        "case_investigation_tasks",
        ["grievance_id", "workflow_stage_id"],
    )

    op.create_table(
        "case_investigation_notes",
        sa.Column("note_id", sa.String(length=64), nullable=False),
        sa.Column("grievance_id", sa.String(length=64), nullable=False),
        sa.Column("note_type", sa.String(length=24), nullable=False),
        sa.Column(
            "visibility", sa.String(length=32), nullable=False, server_default="INTERNAL_ONLY"
        ),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column(
            "evidence_ids_json",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        sa.Column("author_actor_id", sa.String(length=80), nullable=False),
        sa.Column("author_name", sa.String(length=160), nullable=False),
        sa.Column("author_role", sa.String(length=80), nullable=False),
        sa.Column("revision_number", sa.Integer(), nullable=False, server_default="1"),
        sa.Column(
            "revision_history_json",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        sa.Column("record_version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("note_id"),
        sa.ForeignKeyConstraint(
            ["grievance_id"], ["grievances.grievance_id"], ondelete="RESTRICT"
        ),
        sa.CheckConstraint(
            "note_type IN ('OBSERVATION','INTERNAL','ACTION_RECORD','FOLLOW_UP','INFO_REQUEST')",
            name="valid_wf_note_type",
        ),
        sa.CheckConstraint(
            "visibility IN ('INTERNAL_ONLY','SUPERVISOR_ONLY','CITIZEN_PREPARED_DRAFT')",
            name="valid_wf_note_visibility",
        ),
        sa.CheckConstraint("revision_number >= 1", name="valid_wf_note_rev"),
        sa.CheckConstraint("record_version >= 1", name="valid_wf_note_version"),
    )
    op.create_index(
        "ix_case_wf_notes_grievance_created",
        "case_investigation_notes",
        ["grievance_id", "created_at"],
    )

    op.create_table(
        "case_recommendation_reviews",
        sa.Column("review_id", sa.String(length=64), nullable=False),
        sa.Column("grievance_id", sa.String(length=64), nullable=False),
        sa.Column("recommendation_key", sa.String(length=120), nullable=False),
        sa.Column("suggested_action", sa.String(length=300), nullable=False),
        sa.Column("decision", sa.String(length=24), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("actor_id", sa.String(length=80), nullable=False),
        sa.Column("actor_name", sa.String(length=160), nullable=False),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("review_id"),
        sa.ForeignKeyConstraint(
            ["grievance_id"], ["grievances.grievance_id"], ondelete="RESTRICT"
        ),
        sa.UniqueConstraint(
            "grievance_id", "recommendation_key", name="uq_wf_rec_grievance_key"
        ),
        sa.CheckConstraint(
            "decision IN ('ACCEPTED','MODIFIED','DISMISSED')",
            name="valid_wf_rec_decision",
        ),
    )

    op.create_table(
        "case_coordination_requests",
        sa.Column("request_id", sa.String(length=64), nullable=False),
        sa.Column("grievance_id", sa.String(length=64), nullable=False),
        sa.Column("request_type", sa.String(length=40), nullable=False),
        sa.Column("target_department_id", sa.String(length=80), nullable=True),
        sa.Column("target_officer_id", sa.String(length=80), nullable=True),
        sa.Column("target_jurisdiction_id", sa.String(length=80), nullable=True),
        sa.Column("status", sa.String(length=24), nullable=False, server_default="OPEN"),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("requested_by_actor_id", sa.String(length=80), nullable=False),
        sa.Column("requested_by_name", sa.String(length=160), nullable=False),
        sa.Column("decided_by_actor_id", sa.String(length=80), nullable=True),
        sa.Column("decision_note", sa.Text(), nullable=True),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("record_version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("request_id"),
        sa.ForeignKeyConstraint(
            ["grievance_id"], ["grievances.grievance_id"], ondelete="RESTRICT"
        ),
        sa.CheckConstraint(
            "request_type IN ('REASSIGNMENT_REQUEST',"
            "'INTERDEPARTMENTAL_COORDINATION','JURISDICTION_TRANSFER')",
            name="valid_wf_coord_type",
        ),
        sa.CheckConstraint(
            "status IN ('OPEN','APPROVED','REJECTED','COMPLETED')",
            name="valid_wf_coord_status",
        ),
        sa.CheckConstraint("record_version >= 1", name="valid_wf_coord_version"),
    )
    op.create_index(
        "ix_case_wf_coord_grievance_status",
        "case_coordination_requests",
        ["grievance_id", "status"],
    )

    op.create_table(
        "case_resolution_proposals",
        sa.Column("proposal_id", sa.String(length=64), nullable=False),
        sa.Column("grievance_id", sa.String(length=64), nullable=False),
        sa.Column("outcome_category", sa.String(length=32), nullable=False),
        sa.Column("findings_summary", sa.Text(), nullable=False),
        sa.Column("action_taken", sa.Text(), nullable=False),
        sa.Column(
            "evidence_ids_json",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        sa.Column("status", sa.String(length=24), nullable=False, server_default="PROPOSED"),
        sa.Column("proposed_by_actor_id", sa.String(length=80), nullable=False),
        sa.Column("proposed_by_name", sa.String(length=160), nullable=False),
        sa.Column("proposed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("reviewed_by_actor_id", sa.String(length=80), nullable=True),
        sa.Column("reviewed_by_name", sa.String(length=160), nullable=True),
        sa.Column("review_note", sa.Text(), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("record_version", sa.Integer(), nullable=False, server_default="1"),
        sa.PrimaryKeyConstraint("proposal_id"),
        sa.ForeignKeyConstraint(
            ["grievance_id"], ["grievances.grievance_id"], ondelete="RESTRICT"
        ),
        sa.CheckConstraint(
            "outcome_category IN ('SUBSTANTIVE_RESOLUTION','ADMINISTRATIVE_DISPOSAL',"
            "'DUPLICATE_LINKAGE','CITIZEN_WITHDRAWAL','JURISDICTION_TRANSFER')",
            name="valid_wf_res_outcome",
        ),
        sa.CheckConstraint(
            "status IN ('PROPOSED','APPROVED','REJECTED')",
            name="valid_wf_res_status",
        ),
        sa.CheckConstraint("record_version >= 1", name="valid_wf_res_version"),
    )
    op.create_index(
        "ix_case_wf_res_grievance_status",
        "case_resolution_proposals",
        ["grievance_id", "status"],
    )


def downgrade() -> None:
    op.drop_index("ix_case_wf_res_grievance_status", table_name="case_resolution_proposals")
    op.drop_table("case_resolution_proposals")
    op.drop_index("ix_case_wf_coord_grievance_status", table_name="case_coordination_requests")
    op.drop_table("case_coordination_requests")
    op.drop_table("case_recommendation_reviews")
    op.drop_index("ix_case_wf_notes_grievance_created", table_name="case_investigation_notes")
    op.drop_table("case_investigation_notes")
    op.drop_index("ix_case_wf_tasks_grievance_stage", table_name="case_investigation_tasks")
    op.drop_table("case_investigation_tasks")
    op.drop_table("case_workflow_states")
