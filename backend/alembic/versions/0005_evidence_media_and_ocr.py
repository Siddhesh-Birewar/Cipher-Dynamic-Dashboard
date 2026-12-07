"""Create persistent B03 evidence attachments and versioned OCR tables.

Revision ID: 0005_evidence_media_and_ocr
Revises: 0004_case_ai_and_priority
Create Date: 2026-12-05
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0005_evidence_media_and_ocr"
down_revision: str | Sequence[str] | None = "0004_case_ai_and_priority"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "evidence_attachments",
        sa.Column("evidence_id", sa.String(length=64), nullable=False),
        sa.Column("grievance_id", sa.String(length=64), nullable=False),
        sa.Column("original_display_filename", sa.String(length=255), nullable=False),
        sa.Column("declared_mime_type", sa.String(length=120), nullable=False),
        sa.Column("validated_mime_type", sa.String(length=120), nullable=False),
        sa.Column("media_kind", sa.String(length=24), nullable=False),
        sa.Column("size_bytes", sa.BigInteger(), nullable=False),
        sa.Column("sha256_checksum", sa.String(length=64), nullable=False),
        sa.Column("storage_provider_id", sa.String(length=64), nullable=False),
        sa.Column("opaque_quarantine_id", sa.String(length=120), nullable=True),
        sa.Column("opaque_storage_key", sa.String(length=255), nullable=True),
        sa.Column("quarantine_state", sa.String(length=24), nullable=False),
        sa.Column("scan_status", sa.String(length=24), nullable=False),
        sa.Column("scanner_id", sa.String(length=80), nullable=True),
        sa.Column("scanner_version", sa.String(length=80), nullable=True),
        sa.Column("scanner_definitions_info", sa.String(length=160), nullable=True),
        sa.Column("scan_detail", sa.Text(), nullable=True),
        sa.Column("scanned_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("availability_status", sa.String(length=32), nullable=False),
        sa.Column("unavailable_reason", sa.Text(), nullable=True),
        sa.Column("sensitivity_level", sa.String(length=32), nullable=False),
        sa.Column("is_original_citizen_media", sa.Boolean(), nullable=False),
        sa.Column("is_derived_artifact", sa.Boolean(), nullable=False),
        sa.Column("supports_inline_preview", sa.Boolean(), nullable=False),
        sa.Column("supports_media_streaming", sa.Boolean(), nullable=False),
        sa.Column("data_provenance", sa.String(length=32), nullable=False),
        sa.Column("is_demo", sa.Boolean(), nullable=False),
        sa.Column("uploaded_by_actor_id", sa.String(length=80), nullable=False),
        sa.Column("uploaded_by_name", sa.String(length=160), nullable=False),
        sa.Column("uploaded_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("retention_policy_code", sa.String(length=64), nullable=True),
        sa.Column("retention_hold_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column("legal_hold_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "size_bytes > 0",
            name=op.f("ck_evidence_attachments_valid_evidence_size_positive"),
        ),
        sa.CheckConstraint(
            "media_kind IN ('document','image','audio','video')",
            name=op.f("ck_evidence_attachments_valid_evidence_media_kind"),
        ),
        sa.CheckConstraint(
            "quarantine_state IN ('QUARANTINED','RELEASED','REJECTED')",
            name=op.f("ck_evidence_attachments_valid_evidence_quarantine_state"),
        ),
        sa.CheckConstraint(
            "scan_status IN ('PENDING_SCAN','SCAN_UNAVAILABLE','CLEAN','INFECTED','SCAN_FAILED')",
            name=op.f("ck_evidence_attachments_valid_evidence_scan_status"),
        ),
        sa.CheckConstraint(
            "availability_status IN ('AVAILABLE','PENDING_SCAN','SCAN_BLOCKED','UNAVAILABLE','MISSING_STORAGE_OBJECT','RESTRICTED_REDACTION')",
            name=op.f("ck_evidence_attachments_valid_evidence_availability_status"),
        ),
        sa.CheckConstraint(
            "sensitivity_level IN ('STANDARD','SENSITIVE_PII','RESTRICTED_SAFEGUARDING')",
            name=op.f("ck_evidence_attachments_valid_evidence_sensitivity_level"),
        ),
        sa.CheckConstraint(
            "data_provenance IN ('NONE','DEMONSTRATION','SYNTHETIC','VERIFIED_REAL')",
            name=op.f("ck_evidence_attachments_valid_evidence_data_provenance"),
        ),
        sa.CheckConstraint(
            "availability_status != 'AVAILABLE' OR (quarantine_state = 'RELEASED' AND scan_status = 'CLEAN' AND opaque_storage_key IS NOT NULL)",
            name=op.f("ck_evidence_attachments_valid_evidence_release_gate"),
        ),
        sa.ForeignKeyConstraint(
            ["grievance_id"],
            ["grievances.grievance_id"],
            name=op.f("fk_evidence_attachments_grievance_id_grievances"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("evidence_id", name=op.f("pk_evidence_attachments")),
        sa.UniqueConstraint(
            "grievance_id",
            "evidence_id",
            name="uq_evidence_grievance_evidence_id",
        ),
    )
    op.create_index(
        "ix_evidence_attachments_grievance_uploaded",
        "evidence_attachments",
        ["grievance_id", "uploaded_at"],
        unique=False,
    )
    op.create_index(
        "ix_evidence_attachments_grievance_sha256",
        "evidence_attachments",
        ["grievance_id", "sha256_checksum"],
        unique=False,
    )
    op.create_index(
        "ix_evidence_attachments_scan_state",
        "evidence_attachments",
        ["quarantine_state", "scan_status"],
        unique=False,
    )

    op.create_table(
        "evidence_ocr_records",
        sa.Column("ocr_record_id", sa.String(length=64), nullable=False),
        sa.Column("evidence_id", sa.String(length=64), nullable=False),
        sa.Column("grievance_id", sa.String(length=64), nullable=False),
        sa.Column("extraction_version", sa.Integer(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("source_sha256_checksum", sa.String(length=64), nullable=False),
        sa.Column("extraction_mode", sa.String(length=32), nullable=False),
        sa.Column("ocr_status", sa.String(length=24), nullable=False),
        sa.Column("provider_id", sa.String(length=80), nullable=True),
        sa.Column("provider_version", sa.String(length=80), nullable=True),
        sa.Column("model_name", sa.String(length=80), nullable=True),
        sa.Column("extracted_text", sa.Text(), nullable=True),
        sa.Column("pages_processed", sa.Integer(), nullable=True),
        sa.Column("page_limit_applied", sa.Boolean(), nullable=False),
        sa.Column("truncated_output", sa.Boolean(), nullable=False),
        sa.Column("confidence_score", sa.Float(), nullable=True),
        sa.Column("confidence_calibration", sa.String(length=24), nullable=False),
        sa.Column("is_untrusted_text", sa.Boolean(), nullable=False),
        sa.Column("officer_verified_status", sa.String(length=24), nullable=False),
        sa.Column("data_provenance", sa.String(length=32), nullable=False),
        sa.Column("is_demo", sa.Boolean(), nullable=False),
        sa.Column("unavailable_reason", sa.Text(), nullable=True),
        sa.Column("failure_reason", sa.Text(), nullable=True),
        sa.Column("processed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "extraction_mode IN ('NATIVE_PDF_TEXT','SCANNED_DOCUMENT_OCR','IMAGE_OCR','UNSUPPORTED_MEDIA')",
            name=op.f("ck_evidence_ocr_records_valid_ocr_extraction_mode"),
        ),
        sa.CheckConstraint(
            "ocr_status IN ('UNAVAILABLE','PENDING','COMPLETED','FAILED','UNSUPPORTED')",
            name=op.f("ck_evidence_ocr_records_valid_ocr_status"),
        ),
        sa.CheckConstraint(
            "confidence_calibration IN ('CALIBRATED','UNCALIBRATED','UNAVAILABLE')",
            name=op.f("ck_evidence_ocr_records_valid_ocr_confidence_calibration"),
        ),
        sa.CheckConstraint(
            "confidence_score IS NULL OR (confidence_score >= 0.0 AND confidence_score <= 1.0)",
            name=op.f("ck_evidence_ocr_records_valid_ocr_confidence_range"),
        ),
        sa.CheckConstraint(
            "is_untrusted_text IS TRUE",
            name=op.f("ck_evidence_ocr_records_valid_ocr_untrusted_marker"),
        ),
        sa.CheckConstraint(
            "officer_verified_status IN ('UNVERIFIED','OFFICER_VERIFIED')",
            name=op.f("ck_evidence_ocr_records_valid_ocr_officer_verified_status"),
        ),
        sa.CheckConstraint(
            "data_provenance IN ('NONE','DEMONSTRATION','SYNTHETIC','VERIFIED_REAL')",
            name=op.f("ck_evidence_ocr_records_valid_ocr_data_provenance"),
        ),
        sa.ForeignKeyConstraint(
            ["grievance_id", "evidence_id"],
            ["evidence_attachments.grievance_id", "evidence_attachments.evidence_id"],
            name="fk_ocr_attachment_grievance_scope",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("ocr_record_id", name=op.f("pk_evidence_ocr_records")),
        sa.UniqueConstraint(
            "evidence_id",
            "extraction_version",
            name="uq_evidence_ocr_version",
        ),
    )
    op.create_index(
        "ix_evidence_ocr_grievance_created",
        "evidence_ocr_records",
        ["grievance_id", "created_at"],
        unique=False,
    )
    op.create_index(
        "ux_evidence_ocr_active",
        "evidence_ocr_records",
        ["evidence_id"],
        unique=True,
        postgresql_where=sa.text("is_active IS TRUE"),
    )


def downgrade() -> None:
    op.drop_index("ux_evidence_ocr_active", table_name="evidence_ocr_records")
    op.drop_index("ix_evidence_ocr_grievance_created", table_name="evidence_ocr_records")
    op.drop_table("evidence_ocr_records")

    op.drop_index("ix_evidence_attachments_scan_state", table_name="evidence_attachments")
    op.drop_index(
        "ix_evidence_attachments_grievance_sha256", table_name="evidence_attachments"
    )
    op.drop_index(
        "ix_evidence_attachments_grievance_uploaded", table_name="evidence_attachments"
    )
    op.drop_table("evidence_attachments")
