"""Create persistent B04 location records and recurrence review tables.

Revision ID: 0006_case_location_intelligence
Revises: 0005_evidence_media_and_ocr
Create Date: 2026-12-05
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0006_case_location_intelligence"
down_revision: str | Sequence[str] | None = "0005_evidence_media_and_ocr"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "case_location_records",
        sa.Column("grievance_id", sa.String(length=64), nullable=False),
        sa.Column("reported_location_label", sa.String(length=200), nullable=False),
        sa.Column("precise_location_label", sa.String(length=255), nullable=True),
        sa.Column("complainant_location_note", sa.String(length=200), nullable=True),
        sa.Column("is_same_as_incident_location", sa.Boolean(), nullable=True),
        sa.Column("locality_or_ward", sa.String(length=120), nullable=True),
        sa.Column("city_or_tehsil", sa.String(length=120), nullable=True),
        sa.Column("postal_code", sa.String(length=24), nullable=True),
        sa.Column("is_online_only", sa.Boolean(), nullable=False),
        sa.Column("jurisdiction_id", sa.String(length=64), nullable=False),
        sa.Column("jurisdiction_label", sa.String(length=160), nullable=False),
        sa.Column("jurisdiction_type", sa.String(length=64), nullable=True),
        sa.Column("station_or_unit_name", sa.String(length=160), nullable=True),
        sa.Column("jurisdiction_resolution_status", sa.String(length=32), nullable=False),
        sa.Column("cross_jurisdiction_note", sa.Text(), nullable=True),
        sa.Column("latitude", sa.Float(), nullable=True),
        sa.Column("longitude", sa.Float(), nullable=True),
        sa.Column("srid", sa.Integer(), nullable=False),
        sa.Column("coordinate_precision", sa.String(length=32), nullable=False),
        sa.Column("accuracy_radius_meters", sa.Float(), nullable=True),
        sa.Column("location_source", sa.String(length=32), nullable=False),
        sa.Column("coordinate_source", sa.String(length=32), nullable=False),
        sa.Column("verification_status", sa.String(length=32), nullable=False),
        sa.Column("incident_occurred_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("data_provenance", sa.String(length=32), nullable=False),
        sa.Column("is_demo", sa.Boolean(), nullable=False),
        sa.Column("updated_by_actor_id", sa.String(length=80), nullable=True),
        sa.Column("updated_by_name", sa.String(length=160), nullable=True),
        sa.Column("last_change_reason", sa.Text(), nullable=True),
        sa.Column("recorded_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("record_version", sa.Integer(), nullable=False),
        sa.CheckConstraint(
            "(latitude IS NULL AND longitude IS NULL) OR "
            "(latitude IS NOT NULL AND longitude IS NOT NULL AND "
            "latitude >= -90.0 AND latitude <= 90.0 AND "
            "longitude >= -180.0 AND longitude <= 180.0)",
            name=op.f("ck_case_location_records_valid_location_lat_lng_pair"),
        ),
        sa.CheckConstraint(
            "accuracy_radius_meters IS NULL OR accuracy_radius_meters >= 0.0",
            name=op.f("ck_case_location_records_valid_location_accuracy_nonnegative"),
        ),
        sa.CheckConstraint(
            "coordinate_precision IN ('EXACT_POINT','APPROXIMATE_LOCALITY',"
            "'COARSE_GRID','JURISDICTION_CENTROID','UNAVAILABLE')",
            name=op.f("ck_case_location_records_valid_location_coordinate_precision"),
        ),
        sa.CheckConstraint(
            "location_source IN ('CITIZEN_REPORTED','INTAKE_PARSED',"
            "'GEOCODER_VERIFIED','OFFICER_VERIFIED','NONE')",
            name=op.f("ck_case_location_records_valid_location_source"),
        ),
        sa.CheckConstraint(
            "coordinate_source IN ('CITIZEN_REPORTED','INTAKE_PARSED',"
            "'GEOCODER_VERIFIED','OFFICER_VERIFIED','NONE')",
            name=op.f("ck_case_location_records_valid_coordinate_source"),
        ),
        sa.CheckConstraint(
            "verification_status IN ('UNVERIFIED','GEOCODER_SUGGESTED',"
            "'OFFICER_VERIFIED','DISPUTED')",
            name=op.f("ck_case_location_records_valid_location_verification_status"),
        ),
        sa.CheckConstraint(
            "jurisdiction_resolution_status IN ('MATCHED','AMBIGUOUS',"
            "'CROSS_JURISDICTION','UNRESOLVED')",
            name=op.f("ck_case_location_records_valid_location_jurisdiction_status"),
        ),
        sa.CheckConstraint(
            "data_provenance IN ('NONE','DEMONSTRATION','SYNTHETIC','VERIFIED_REAL')",
            name=op.f("ck_case_location_records_valid_location_data_provenance"),
        ),
        sa.ForeignKeyConstraint(
            ["grievance_id"],
            ["grievances.grievance_id"],
            name=op.f("fk_case_location_records_grievance_id_grievances"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("grievance_id", name=op.f("pk_case_location_records")),
    )
    op.create_index(
        "ix_case_location_lat_lng",
        "case_location_records",
        ["latitude", "longitude"],
        unique=False,
    )
    op.create_index(
        "ix_case_location_jurisdiction",
        "case_location_records",
        ["jurisdiction_id", "is_online_only"],
        unique=False,
    )

    op.create_table(
        "location_recurrence_reviews",
        sa.Column("review_id", sa.String(length=64), nullable=False),
        sa.Column("grievance_id", sa.String(length=64), nullable=False),
        sa.Column("assessment_id", sa.String(length=80), nullable=False),
        sa.Column("assessment_fingerprint", sa.String(length=64), nullable=False),
        sa.Column("decision", sa.String(length=32), nullable=False),
        sa.Column("radius_meters", sa.Integer(), nullable=False),
        sa.Column("time_window_days", sa.Integer(), nullable=False),
        sa.Column("time_basis", sa.String(length=32), nullable=False),
        sa.Column("category_filter", sa.String(length=80), nullable=True),
        sa.Column("source_location_version", sa.Integer(), nullable=False),
        sa.Column("matched_incident_count", sa.Integer(), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("actor_id", sa.String(length=80), nullable=False),
        sa.Column("actor_name", sa.String(length=160), nullable=False),
        sa.Column("actor_role", sa.String(length=80), nullable=False),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "decision IN ('CONFIRMED_HOTSPOT','DISMISSED_COINCIDENCE')",
            name=op.f("ck_location_recurrence_reviews_valid_recurrence_review_decision"),
        ),
        sa.CheckConstraint(
            "time_basis IN ('INCIDENT_OCCURRED_AT','REGISTERED_AT')",
            name=op.f("ck_location_recurrence_reviews_valid_recurrence_time_basis"),
        ),
        sa.CheckConstraint(
            "radius_meters > 0",
            name=op.f("ck_location_recurrence_reviews_valid_recurrence_radius_positive"),
        ),
        sa.CheckConstraint(
            "time_window_days > 0",
            name=op.f("ck_location_recurrence_reviews_valid_recurrence_window_positive"),
        ),
        sa.ForeignKeyConstraint(
            ["grievance_id"],
            ["grievances.grievance_id"],
            name=op.f("fk_location_recurrence_reviews_grievance_id_grievances"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("review_id", name=op.f("pk_location_recurrence_reviews")),
    )
    op.create_index(
        "ix_location_recurrence_grievance_reviewed",
        "location_recurrence_reviews",
        ["grievance_id", "reviewed_at"],
        unique=False,
    )
    op.create_index(
        "ix_location_recurrence_assessment_id",
        "location_recurrence_reviews",
        ["grievance_id", "assessment_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        "ix_location_recurrence_assessment_id",
        table_name="location_recurrence_reviews",
    )
    op.drop_index(
        "ix_location_recurrence_grievance_reviewed",
        table_name="location_recurrence_reviews",
    )
    op.drop_table("location_recurrence_reviews")
    op.drop_index("ix_case_location_jurisdiction", table_name="case_location_records")
    op.drop_index("ix_case_location_lat_lng", table_name="case_location_records")
    op.drop_table("case_location_records")
