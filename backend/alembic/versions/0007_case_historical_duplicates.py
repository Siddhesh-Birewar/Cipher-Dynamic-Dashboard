"""B05 historical case memory & duplicate relationship persistence tables.

Revision ID: 0007_case_historical_duplicates
Revises: 0006_case_location_intelligence
Create Date: 2026-12-08 00:05:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0007_case_historical_duplicates"
down_revision: str | None = "0006_case_location_intelligence"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "grievance_relationship_links",
        sa.Column("link_id", sa.String(length=64), nullable=False),
        sa.Column("canonical_low_grievance_id", sa.String(length=64), nullable=False),
        sa.Column("canonical_high_grievance_id", sa.String(length=64), nullable=False),
        sa.Column("relationship_type", sa.String(length=32), nullable=False),
        sa.Column("review_status", sa.String(length=32), nullable=False),
        sa.Column(
            "candidate_provenance",
            sa.String(length=32),
            nullable=False,
            server_default="RULE_BASED_SIGNALS",
        ),
        sa.Column(
            "data_provenance",
            sa.String(length=32),
            nullable=False,
            server_default="NONE",
        ),
        sa.Column(
            "signals_snapshot_json",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.Column("source_grievance_version_snapshot", sa.Integer(), nullable=False),
        sa.Column("target_grievance_version_snapshot", sa.Integer(), nullable=False),
        sa.Column("link_version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("last_reviewed_by_actor_id", sa.String(length=80), nullable=True),
        sa.Column("last_reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_review_reason", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("link_id"),
        sa.ForeignKeyConstraint(
            ["canonical_low_grievance_id"],
            ["grievances.grievance_id"],
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["canonical_high_grievance_id"],
            ["grievances.grievance_id"],
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            "canonical_low_grievance_id < canonical_high_grievance_id",
            name="ck_grievance_rel_no_self_or_swap",
        ),
        sa.CheckConstraint(
            "relationship_type IN ('POTENTIAL_DUPLICATE','CONFIRMED_DUPLICATE',"
            "'RELATED_INCIDENT','DISMISSED','INSUFFICIENT_INFORMATION')",
            name="valid_grievance_rel_type",
        ),
        sa.CheckConstraint(
            "review_status IN ('UNREVIEWED_CANDIDATE','CONFIRMED_DUPLICATE',"
            "'CONFIRMED_RELATED','DISMISSED','REVERSED')",
            name="valid_grievance_rel_review_status",
        ),
        sa.CheckConstraint(
            "candidate_provenance IN ('RULE_BASED_SIGNALS','RAG_SEMANTIC_PROVIDER',"
            "'OFFICER_MANUAL_LINK')",
            name="valid_grievance_rel_candidate_provenance",
        ),
        sa.CheckConstraint(
            "data_provenance IN ('NONE','DEMONSTRATION','SYNTHETIC','VERIFIED_REAL')",
            name="valid_grievance_rel_data_provenance",
        ),
        sa.CheckConstraint("link_version >= 1", name="valid_grievance_rel_link_version"),
        sa.UniqueConstraint(
            "canonical_low_grievance_id",
            "canonical_high_grievance_id",
            name="uq_grievance_rel_pair",
        ),
    )
    op.create_index(
        "ix_grievance_rel_low_type",
        "grievance_relationship_links",
        ["canonical_low_grievance_id", "relationship_type"],
    )
    op.create_index(
        "ix_grievance_rel_high_type",
        "grievance_relationship_links",
        ["canonical_high_grievance_id", "relationship_type"],
    )

    op.create_table(
        "grievance_relationship_reviews",
        sa.Column("review_id", sa.String(length=64), nullable=False),
        sa.Column("link_id", sa.String(length=64), nullable=False),
        sa.Column("initiated_from_grievance_id", sa.String(length=64), nullable=False),
        sa.Column("previous_relationship_type", sa.String(length=32), nullable=True),
        sa.Column("new_relationship_type", sa.String(length=32), nullable=False),
        sa.Column("actor_id", sa.String(length=80), nullable=False),
        sa.Column("actor_role", sa.String(length=80), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("source_version_at_review", sa.Integer(), nullable=False),
        sa.Column("target_version_at_review", sa.Integer(), nullable=False),
        sa.Column("link_version_after", sa.Integer(), nullable=False),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("review_id"),
        sa.ForeignKeyConstraint(
            ["link_id"],
            ["grievance_relationship_links.link_id"],
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["initiated_from_grievance_id"],
            ["grievances.grievance_id"],
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            "previous_relationship_type IS NULL OR previous_relationship_type IN "
            "('POTENTIAL_DUPLICATE','CONFIRMED_DUPLICATE','RELATED_INCIDENT',"
            "'DISMISSED','INSUFFICIENT_INFORMATION')",
            name="valid_grievance_rel_rev_prev_type",
        ),
        sa.CheckConstraint(
            "new_relationship_type IN ('POTENTIAL_DUPLICATE','CONFIRMED_DUPLICATE',"
            "'RELATED_INCIDENT','DISMISSED','INSUFFICIENT_INFORMATION')",
            name="valid_grievance_rel_rev_new_type",
        ),
        sa.CheckConstraint("length(trim(reason)) > 0", name="valid_grievance_rel_rev_reason"),
        sa.CheckConstraint("link_version_after >= 1", name="valid_grievance_rel_rev_version"),
    )
    op.create_index(
        "ix_grievance_rel_rev_link_time",
        "grievance_relationship_reviews",
        ["link_id", "reviewed_at"],
    )
    op.create_index(
        "ix_grievance_rel_rev_initiated_time",
        "grievance_relationship_reviews",
        ["initiated_from_grievance_id", "reviewed_at"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_grievance_rel_rev_initiated_time", table_name="grievance_relationship_reviews"
    )
    op.drop_index(
        "ix_grievance_rel_rev_link_time", table_name="grievance_relationship_reviews"
    )
    op.drop_table("grievance_relationship_reviews")
    op.drop_index("ix_grievance_rel_high_type", table_name="grievance_relationship_links")
    op.drop_index("ix_grievance_rel_low_type", table_name="grievance_relationship_links")
    op.drop_table("grievance_relationship_links")
