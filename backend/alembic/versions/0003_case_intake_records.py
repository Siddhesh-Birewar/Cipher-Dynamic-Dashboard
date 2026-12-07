"""Create normalized 1:1 grievance_intake_records table for B01 intake isolation.

Revision ID: 0003_case_intake_records
Revises: 0002_core_grievance_persistence
Create Date: 2026-12-05
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0003_case_intake_records"
down_revision: str | Sequence[str] | None = "0002_core_grievance_persistence"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "grievance_intake_records",
        sa.Column("grievance_id", sa.String(length=64), nullable=False),
        sa.Column("complainant_reference", sa.String(length=120), nullable=False),
        sa.Column(
            "complainant_display_name_fictional",
            sa.String(length=160),
            nullable=True,
        ),
        sa.Column("authorized_contact_fictional", sa.String(length=160), nullable=True),
        sa.Column("precise_location_fictional", sa.String(length=200), nullable=True),
        sa.Column("preferred_language", sa.String(length=64), nullable=True),
        sa.Column("original_complaint_text", sa.Text(), nullable=False),
        sa.Column("original_complaint_masked_text", sa.Text(), nullable=True),
        sa.Column("narrative_has_sensitive_pii", sa.Boolean(), nullable=False),
        sa.Column("original_language", sa.String(length=64), nullable=True),
        sa.Column("translated_complaint_text", sa.Text(), nullable=True),
        sa.Column("translated_complaint_masked_text", sa.Text(), nullable=True),
        sa.Column("translation_target_language", sa.String(length=64), nullable=True),
        sa.Column("translation_method", sa.String(length=64), nullable=True),
        sa.Column("voice_recording_available", sa.Boolean(), nullable=False),
        sa.Column("voice_recording_duration_seconds", sa.Integer(), nullable=True),
        sa.Column("voice_transcript_text", sa.Text(), nullable=True),
        sa.Column("transcript_has_sensitive_pii", sa.Boolean(), nullable=False),
        sa.Column("voice_transcript_language", sa.String(length=64), nullable=True),
        sa.Column("data_provenance", sa.String(length=64), nullable=False),
        sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["grievance_id"],
            ["grievances.grievance_id"],
            name=op.f("fk_grievance_intake_records_grievance_id_grievances"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("grievance_id", name=op.f("pk_grievance_intake_records")),
    )


def downgrade() -> None:
    op.drop_table("grievance_intake_records")
