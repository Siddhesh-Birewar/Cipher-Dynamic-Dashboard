"""Initialize Alembic migration tracking baseline for CIPHER foundation.

Revision ID: 0001_baseline_foundation
Revises:
Create Date: 2026-12-04

This baseline revision intentionally creates no domain tables (which are deferred to D05)
and establishes standard PostgreSQL Alembic version tracking (`alembic_version`) without
pgvector or PostGIS extensions.
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0001_baseline_foundation"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Verify PostgreSQL connection during baseline migration without mutating domain schemas.
    op.execute("SELECT 1")


def downgrade() -> None:
    op.execute("SELECT 1")
