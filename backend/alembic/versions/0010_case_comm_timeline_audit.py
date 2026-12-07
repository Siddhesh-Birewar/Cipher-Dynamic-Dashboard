"""B08 citizen contact profile, communication threads, delivery attempts & hash-chained audit.

Revision ID: 0010_case_comm_timeline_audit
Revises: 0009_case_investigation_workflow
Create Date: 2026-12-08 01:30:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0010_case_comm_timeline_audit"
down_revision: str | None = "0009_case_investigation_workflow"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "case_citizen_contact_profiles",
        sa.Column("grievance_id", sa.String(length=64), nullable=False),
        sa.Column("citizen_identifier", sa.String(length=120), nullable=False),
        sa.Column(
            "preferred_language", sa.String(length=16), nullable=False, server_default="en"
        ),
        sa.Column(
            "preferred_channel",
            sa.String(length=24),
            nullable=False,
            server_default="INTERNAL_PORTAL",
        ),
        sa.Column(
            "phone_verification_status",
            sa.String(length=24),
            nullable=False,
            server_default="NOT_PROVIDED",
        ),
        sa.Column(
            "email_verification_status",
            sa.String(length=24),
            nullable=False,
            server_default="NOT_PROVIDED",
        ),
        sa.Column(
            "allow_portal_messages",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("true"),
        ),
        sa.Column(
            "allow_email_messages",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
        sa.Column(
            "allow_sms_messages",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
        sa.Column("communication_restriction_note", sa.Text(), nullable=True),
        sa.Column(
            "contact_provenance",
            sa.String(length=64),
            nullable=False,
            server_default="INTAKE_RECORD",
        ),
        sa.Column("record_version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("grievance_id"),
        sa.ForeignKeyConstraint(
            ["grievance_id"], ["grievances.grievance_id"], ondelete="RESTRICT"
        ),
        sa.CheckConstraint(
            "preferred_channel IN ('INTERNAL_PORTAL','EMAIL','SMS')",
            name="valid_comm_pref_channel",
        ),
        sa.CheckConstraint(
            "phone_verification_status IN "
            "('VERIFIED','UNVERIFIED','NOT_PROVIDED','RESTRICTED','UNAVAILABLE')",
            name="valid_comm_phone_verif",
        ),
        sa.CheckConstraint(
            "email_verification_status IN "
            "('VERIFIED','UNVERIFIED','NOT_PROVIDED','RESTRICTED','UNAVAILABLE')",
            name="valid_comm_email_verif",
        ),
        sa.CheckConstraint("record_version >= 1", name="valid_comm_contact_version"),
    )

    op.create_table(
        "case_communication_messages",
        sa.Column("message_id", sa.String(length=64), nullable=False),
        sa.Column("grievance_id", sa.String(length=64), nullable=False),
        sa.Column("thread_id", sa.String(length=64), nullable=False),
        sa.Column("reply_to_message_id", sa.String(length=64), nullable=True),
        sa.Column("linked_info_request_id", sa.String(length=64), nullable=True),
        sa.Column("direction", sa.String(length=24), nullable=False),
        sa.Column("message_kind", sa.String(length=32), nullable=False),
        sa.Column(
            "is_citizen_visible",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
        sa.Column("channel", sa.String(length=24), nullable=False),
        sa.Column("language", sa.String(length=16), nullable=False, server_default="en"),
        sa.Column("sender_type", sa.String(length=16), nullable=False),
        sa.Column("sender_id", sa.String(length=120), nullable=False),
        sa.Column("sender_display_name", sa.String(length=160), nullable=False),
        sa.Column("recipient_ref", sa.String(length=160), nullable=False),
        sa.Column("template_id", sa.String(length=80), nullable=True),
        sa.Column("template_version", sa.String(length=40), nullable=True),
        sa.Column("subject", sa.String(length=250), nullable=False),
        sa.Column("original_body", sa.Text(), nullable=False),
        sa.Column("translated_body", sa.Text(), nullable=True),
        sa.Column("translation_language", sa.String(length=16), nullable=True),
        sa.Column(
            "translation_provenance",
            sa.String(length=40),
            nullable=False,
            server_default="NONE",
        ),
        sa.Column("translation_reviewed_by_actor_id", sa.String(length=80), nullable=True),
        sa.Column(
            "attachment_evidence_ids_json",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        sa.Column("delivery_status", sa.String(length=24), nullable=False),
        sa.Column("delivery_mode_label", sa.String(length=32), nullable=False),
        sa.Column(
            "is_simulated", sa.Boolean(), nullable=False, server_default=sa.text("false")
        ),
        sa.Column("provider_name", sa.String(length=80), nullable=False),
        sa.Column("provider_message_ref", sa.String(length=120), nullable=True),
        sa.Column("retry_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("max_retries", sa.Integer(), nullable=False, server_default="3"),
        sa.Column("failure_reason", sa.Text(), nullable=True),
        sa.Column("correlation_id", sa.String(length=80), nullable=False),
        sa.Column("idempotency_key", sa.String(length=120), nullable=False),
        sa.Column("response_deadline_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "required_evidence_items_json",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        sa.Column(
            "review_status",
            sa.String(length=32),
            nullable=False,
            server_default="NOT_APPLICABLE",
        ),
        sa.Column("reviewed_by_actor_id", sa.String(length=80), nullable=True),
        sa.Column("review_note", sa.Text(), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("record_version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("message_id"),
        sa.ForeignKeyConstraint(
            ["grievance_id"], ["grievances.grievance_id"], ondelete="RESTRICT"
        ),
        sa.UniqueConstraint(
            "grievance_id", "idempotency_key", name="uq_case_comm_grievance_idempotency"
        ),
        sa.CheckConstraint(
            "direction IN ('OUTBOUND_OFFICER','INBOUND_CITIZEN','INTERNAL_DRAFT')",
            name="valid_comm_msg_direction",
        ),
        sa.CheckConstraint(
            "channel IN ('INTERNAL_PORTAL','EMAIL','SMS')",
            name="valid_comm_msg_channel",
        ),
        sa.CheckConstraint(
            "delivery_status IN "
            "('DRAFT','QUEUED','SENT','DELIVERED','FAILED','UNAVAILABLE','CANCELLED')",
            name="valid_comm_msg_delivery_status",
        ),
        sa.CheckConstraint(
            "review_status IN "
            "('NOT_APPLICABLE','PENDING_REVIEW','ACCEPTED','NEEDS_CLARIFICATION')",
            name="valid_comm_msg_review_status",
        ),
        sa.CheckConstraint("record_version >= 1", name="valid_comm_msg_version"),
    )
    op.create_index(
        "ix_case_comm_msg_grievance_created",
        "case_communication_messages",
        ["grievance_id", "created_at"],
    )
    op.create_index(
        "ix_case_comm_msg_thread",
        "case_communication_messages",
        ["thread_id", "created_at"],
    )

    op.create_table(
        "case_communication_delivery_attempts",
        sa.Column("attempt_id", sa.String(length=64), nullable=False),
        sa.Column("message_id", sa.String(length=64), nullable=False),
        sa.Column("grievance_id", sa.String(length=64), nullable=False),
        sa.Column("attempt_number", sa.Integer(), nullable=False),
        sa.Column("channel", sa.String(length=24), nullable=False),
        sa.Column("provider_name", sa.String(length=80), nullable=False),
        sa.Column(
            "is_simulated", sa.Boolean(), nullable=False, server_default=sa.text("false")
        ),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("provider_message_ref", sa.String(length=120), nullable=True),
        sa.Column("failure_reason", sa.Text(), nullable=True),
        sa.Column("acknowledged_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("attempt_id"),
        sa.ForeignKeyConstraint(
            ["message_id"], ["case_communication_messages.message_id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["grievance_id"], ["grievances.grievance_id"], ondelete="RESTRICT"
        ),
        sa.CheckConstraint(
            "status IN "
            "('DRAFT','QUEUED','SENT','DELIVERED','FAILED','UNAVAILABLE','CANCELLED')",
            name="valid_comm_attempt_status",
        ),
    )
    op.create_index(
        "ix_case_comm_attempt_msg",
        "case_communication_delivery_attempts",
        ["message_id", "attempt_number"],
    )

    op.create_table(
        "case_audit_entries",
        sa.Column("audit_entry_id", sa.String(length=64), nullable=False),
        sa.Column("grievance_id", sa.String(length=64), nullable=False),
        sa.Column("sequence_number", sa.Integer(), nullable=False),
        sa.Column("event_type", sa.String(length=64), nullable=False),
        sa.Column("outcome", sa.String(length=24), nullable=False),
        sa.Column("actor_id", sa.String(length=80), nullable=True),
        sa.Column("actor_role", sa.String(length=80), nullable=True),
        sa.Column("target_resource", sa.String(length=160), nullable=False),
        sa.Column(
            "previous_value_json",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.Column(
            "updated_value_json",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("correlation_id", sa.String(length=80), nullable=False),
        sa.Column("relevant_record_version", sa.Integer(), nullable=True),
        sa.Column("source_provenance", sa.String(length=80), nullable=False),
        sa.Column("prev_entry_hash", sa.String(length=64), nullable=False),
        sa.Column("entry_hash", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("audit_entry_id"),
        sa.ForeignKeyConstraint(
            ["grievance_id"], ["grievances.grievance_id"], ondelete="RESTRICT"
        ),
        sa.UniqueConstraint(
            "grievance_id", "sequence_number", name="uq_case_audit_grievance_seq"
        ),
        sa.CheckConstraint("outcome IN ('SUCCESS','DENIED')", name="valid_case_audit_outcome"),
    )
    op.create_index(
        "ix_case_audit_grievance_seq",
        "case_audit_entries",
        ["grievance_id", "sequence_number"],
    )


def downgrade() -> None:
    op.drop_index("ix_case_audit_grievance_seq", table_name="case_audit_entries")
    op.drop_table("case_audit_entries")
    op.drop_index(
        "ix_case_comm_attempt_msg", table_name="case_communication_delivery_attempts"
    )
    op.drop_table("case_communication_delivery_attempts")
    op.drop_index("ix_case_comm_msg_thread", table_name="case_communication_messages")
    op.drop_index(
        "ix_case_comm_msg_grievance_created", table_name="case_communication_messages"
    )
    op.drop_table("case_communication_messages")
    op.drop_table("case_citizen_contact_profiles")
