#!/usr/bin/env python3
"""Development-only testing preparation utility for CIPHER manual evaluation.

Capabilities:
  1. backup     - Create recoverable SQL dump (pg_dump) + evidence tarball.
  2. dry-run    - Read-only inspection of disposable demo records and exact delete scope.
  3. reset-demo - Transactional deletion of ONLY is_demo=True case records (explicit opt-in).
  4. template   - Emit a starter JSON payload showing live configured domains/categories/fields.
  5. import-json- Validate & import personally supplied fictional grievances via BackendConfigRegistry.

Safety guarantees:
  - Strictly disabled outside CIPHER_AUTH_MODE=development.
  - Preserves schema, alembic_version, departments, configuration_references, authorized demo
    personas, ML artifacts, source code, and operational audit_logs.
  - Never fabricates predictions or successful investigation outcomes.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tarfile
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = REPO_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import sqlalchemy as sa  # noqa: E402
from sqlalchemy import delete, func, select  # noqa: E402

from app.core.config import get_settings  # noqa: E402
from app.core.config_registry import BackendConfigRegistry  # noqa: E402
from app.core.database import create_database_manager  # noqa: E402
from app.models.grievance import (  # noqa: E402
    CaseLocationRecordModel,
    CaseTimelineEventModel,
    DepartmentModel,
    EvidenceAttachmentModel,
    GrievanceIntakeRecordModel,
    GrievanceLifecycleEventModel,
    GrievanceModel,
)

DEFAULT_DEV_DB_URL = (
    "postgresql+psycopg://cipher_dev:cipher_dev_local_only@127.0.0.1:5433/cipher_dev"
)

# Child tables ordered safely before grievances (RESTRICT FKs first).
GRIEVANCE_CHILD_TABLES_BY_GID: tuple[str, ...] = (
    "case_communication_delivery_attempts",
    "case_communication_messages",
    "case_citizen_contact_profiles",
    "case_audit_entries",
    "case_resolution_proposals",
    "case_coordination_requests",
    "case_recommendation_reviews",
    "case_investigation_notes",
    "case_investigation_tasks",
    "case_workflow_states",
    "case_sla_escalations",
    "case_sla_events",
    "case_sla_records",
    "location_recurrence_reviews",
    "case_location_records",
    "evidence_ocr_records",
    "evidence_attachments",
    "priority_override_logs",
    "priority_assessments",
    "ai_review_events",
    "ai_intelligence_records",
    "grievance_intake_records",
    "grievance_lifecycle_events",
    "case_timeline_events",
)

PRESERVED_REFERENCE_TABLES: tuple[str, ...] = (
    "alembic_version",
    "configuration_references",
    "departments",
    "audit_logs",
)


def _require_dev_environment() -> Any:
    os.environ.setdefault("CIPHER_ENV", "test")
    os.environ.setdefault("CIPHER_AUTH_MODE", "development")
    os.environ.setdefault("CIPHER_PERSISTENCE_MODE", "postgres")
    os.environ.setdefault("CIPHER_DATABASE_URL", DEFAULT_DEV_DB_URL)

    settings = get_settings()
    if not settings.dev_auth_enabled or settings.auth_mode != "development":
        raise RuntimeError(
            "Refusing to run dev testing helper: development auth mode is required."
        )
    if "127.0.0.1" not in settings.database_url and "localhost" not in settings.database_url:
        raise RuntimeError(
            "Refusing to operate on non-local database URL for safety."
        )
    return settings


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def cmd_backup(args: argparse.Namespace) -> int:
    settings = _require_dev_environment()
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    out_dir = Path(args.output_dir or (REPO_ROOT / ".backups" / "manual-testing" / stamp))
    out_dir.mkdir(parents=True, exist_ok=True)

    sql_path = out_dir / "cipher_dev_backup.sql"
    pg_dump_cmd = [
        "docker",
        "exec",
        args.pg_container,
        "pg_dump",
        "-U",
        args.pg_user,
        "-d",
        args.pg_db,
        "--clean",
        "--if-exists",
    ]
    res = subprocess.run(pg_dump_cmd, capture_output=True, text=True, check=False)
    if res.returncode != 0:
        sys.stderr.write(f"pg_dump failed: {res.stderr}\n")
        return 1
    sql_path.write_text(res.stdout, encoding="utf-8")

    evidence_dir = Path(settings.evidence_storage_dir)
    evidence_tar = out_dir / "evidence_backup.tar.gz"
    if evidence_dir.exists():
        with tarfile.open(evidence_tar, "w:gz") as tar:
            tar.add(evidence_dir, arcname="evidence")

    manifest = {
        "created_at_utc": datetime.now(UTC).isoformat(),
        "database_url_redacted": "postgresql+psycopg://***@127.0.0.1:5433/cipher_dev",
        "sql_backup": str(sql_path),
        "sql_sha256": _sha256_file(sql_path),
        "sql_bytes": sql_path.stat().st_size,
        "evidence_backup": str(evidence_tar) if evidence_tar.exists() else None,
        "evidence_sha256": _sha256_file(evidence_tar) if evidence_tar.exists() else None,
        "restore_hint": (
            f"docker exec -i {args.pg_container} psql -U {args.pg_user} -d {args.pg_db} < {sql_path}"
        ),
    }
    manifest_path = out_dir / "backup_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(json.dumps(manifest, indent=2))
    return 0


def _collect_dry_run_report(settings: Any) -> dict[str, Any]:
    db_manager = create_database_manager(settings)
    evidence_dir = Path(settings.evidence_storage_dir)
    try:
        with db_manager.session_factory() as session:
            all_rows = session.execute(
                sa.text(
                    "SELECT grievance_id, case_reference, domain_id, category_id, status, "
                    "is_demo, is_restricted, demo_provenance FROM grievances ORDER BY case_reference"
                )
            ).mappings().all()
            demo_ids = [r["grievance_id"] for r in all_rows if r["is_demo"]]
            non_demo_ids = [r["grievance_id"] for r in all_rows if not r["is_demo"]]

            child_counts: dict[str, int] = {}
            if demo_ids:
                for tbl in GRIEVANCE_CHILD_TABLES_BY_GID:
                    cnt = session.execute(
                        sa.text(
                            f'SELECT COUNT(*) FROM "{tbl}" WHERE grievance_id = ANY(:ids)'
                        ),
                        {"ids": demo_ids},
                    ).scalar()
                    child_counts[tbl] = int(cnt or 0)

                rel_reviews = session.execute(
                    sa.text(
                        "SELECT COUNT(*) FROM grievance_relationship_reviews r "
                        "JOIN grievance_relationship_links l ON r.link_id = l.link_id "
                        "WHERE l.canonical_low_grievance_id = ANY(:ids) "
                        "OR l.canonical_high_grievance_id = ANY(:ids)"
                    ),
                    {"ids": demo_ids},
                ).scalar()
                rel_links = session.execute(
                    sa.text(
                        "SELECT COUNT(*) FROM grievance_relationship_links "
                        "WHERE canonical_low_grievance_id = ANY(:ids) "
                        "OR canonical_high_grievance_id = ANY(:ids)"
                    ),
                    {"ids": demo_ids},
                ).scalar()
                child_counts["grievance_relationship_reviews"] = int(rel_reviews or 0)
                child_counts["grievance_relationship_links"] = int(rel_links or 0)

                ev_rows = session.execute(
                    sa.text(
                        "SELECT evidence_id, grievance_id, opaque_storage_key, availability_status, is_demo "
                        "FROM evidence_attachments WHERE grievance_id = ANY(:ids) ORDER BY evidence_id"
                    ),
                    {"ids": demo_ids},
                ).mappings().all()
            else:
                ev_rows = []

            preserved_counts: dict[str, int] = {}
            for tbl in PRESERVED_REFERENCE_TABLES:
                cnt = session.execute(sa.text(f'SELECT COUNT(*) FROM "{tbl}"')).scalar()
                preserved_counts[tbl] = int(cnt or 0)

        disk_objects: list[dict[str, Any]] = []
        objects_dir = evidence_dir / "objects"
        if objects_dir.exists():
            for p in sorted(objects_dir.iterdir()):
                if p.is_file():
                    disk_objects.append({"path": str(p), "size_bytes": p.stat().st_size})

        return {
            "environment": {
                "cipher_env": settings.env,
                "auth_mode": settings.auth_mode,
                "persistence_mode": settings.persistence_mode,
                "database": "127.0.0.1:5433/cipher_dev",
                "evidence_dir": str(evidence_dir),
            },
            "only_disposable_demo_grievances_present": len(non_demo_ids) == 0,
            "non_demo_grievances_count_preserved": len(non_demo_ids),
            "demo_grievances_count": len(demo_ids),
            "demo_grievances": [dict(r) for r in all_rows if r["is_demo"]],
            "dependent_rows_to_delete": child_counts,
            "dependent_evidence_records": [dict(r) for r in ev_rows],
            "local_evidence_objects_on_disk": disk_objects,
            "preserved_reference_and_audit_tables": preserved_counts,
        }
    finally:
        db_manager.dispose()


def cmd_dry_run(_args: argparse.Namespace) -> int:
    settings = _require_dev_environment()
    report = _collect_dry_run_report(settings)
    print(json.dumps(report, indent=2, default=str))
    return 0


def cmd_reset_demo(args: argparse.Namespace) -> int:
    if not args.confirm_delete_demo:
        sys.stderr.write(
            "Safety guard: pass --confirm-delete-demo AND --backup-manifest <path> to execute reset.\n"
        )
        return 2
    manifest_path = Path(args.backup_manifest or "")
    if not manifest_path.is_file():
        sys.stderr.write(
            "Safety guard: valid --backup-manifest JSON must exist before resetting demo rows.\n"
        )
        return 2

    settings = _require_dev_environment()
    db_manager = create_database_manager(settings)
    try:
        with db_manager.session_factory() as session:
            with session.begin():
                demo_ids = list(
                    session.scalars(
                        select(GrievanceModel.grievance_id).where(
                            GrievanceModel.is_demo.is_(True)
                        )
                    ).all()
                )
                if not demo_ids:
                    print("No is_demo=True grievances found. Nothing deleted.")
                    return 0

                ev_keys = list(
                    session.scalars(
                        select(EvidenceAttachmentModel.opaque_storage_key).where(
                            EvidenceAttachmentModel.grievance_id.in_(demo_ids)
                        )
                    ).all()
                )

                deleted_counts: dict[str, int] = {}
                rel_rev_res = session.execute(
                    sa.text(
                        "DELETE FROM grievance_relationship_reviews r "
                        "USING grievance_relationship_links l "
                        "WHERE r.link_id = l.link_id "
                        "AND (l.canonical_low_grievance_id = ANY(:ids) "
                        "OR l.canonical_high_grievance_id = ANY(:ids))"
                    ),
                    {"ids": demo_ids},
                )
                deleted_counts["grievance_relationship_reviews"] = int(
                    rel_rev_res.rowcount or 0
                )
                rel_link_res = session.execute(
                    sa.text(
                        "DELETE FROM grievance_relationship_links "
                        "WHERE canonical_low_grievance_id = ANY(:ids) "
                        "OR canonical_high_grievance_id = ANY(:ids)"
                    ),
                    {"ids": demo_ids},
                )
                deleted_counts["grievance_relationship_links"] = int(
                    rel_link_res.rowcount or 0
                )

                for tbl in GRIEVANCE_CHILD_TABLES_BY_GID:
                    res = session.execute(
                        sa.text(f'DELETE FROM "{tbl}" WHERE grievance_id = ANY(:ids)'),
                        {"ids": demo_ids},
                    )
                    deleted_counts[tbl] = int(res.rowcount or 0)

                g_res = session.execute(
                    delete(GrievanceModel).where(GrievanceModel.grievance_id.in_(demo_ids))
                )
                deleted_counts["grievances"] = int(g_res.rowcount or 0)

            removed_files: list[str] = []
            objects_dir = Path(settings.evidence_storage_dir) / "objects"
            for key in ev_keys:
                if key:
                    target = objects_dir / key
                    if target.is_file():
                        target.unlink()
                        removed_files.append(str(target))

            print(
                json.dumps(
                    {
                        "reset_completed": True,
                        "deleted_rows": deleted_counts,
                        "removed_demo_evidence_files": removed_files,
                    },
                    indent=2,
                )
            )
            return 0
    finally:
        db_manager.dispose()


def cmd_template(_args: argparse.Namespace) -> int:
    settings = _require_dev_environment()
    registry = BackendConfigRegistry(settings.shared_configs_dir)
    configs_summary = []
    for cfg_id, cfg in sorted(registry.case_configs.items()):
        configs_summary.append(
            {
                "config_id": cfg_id,
                "domain_id": cfg.domain_id,
                "category_ids": cfg.category_ids,
                "fields": [f.field_id for s in cfg.sections for f in s.fields],
            }
        )
    sample = {
        "cases": [
            {
                "title": "Fictional Personal Evaluation Complaint",
                "summary": "Neutral concise operational summary entered for evaluation.",
                "original_complaint_text": "Full fictional complaint statement supplied by Siddhesh.",
                "original_language": "English (en)",
                "translated_complaint_text": None,
                "translation_target_language": None,
                "domain_id": "CYBERCRIME",
                "category_id": "CYBER_FINANCIAL_FRAUD",
                "department_id": "DEPT-CYBER-FIN-FRAUD",
                "jurisdiction_id": "DIST-01",
                "jurisdiction_label": "District-01 Metro North",
                "priority": "P2",
                "severity": "HIGH",
                "is_emergency": False,
                "is_restricted": False,
                "intake_channel": "Web Portal",
                "incident_location_label": "District-01 · Fictional Evaluation Sector",
                "dynamic_fields": {
                    "transaction_reference": "EVAL-TXN-001",
                    "loss_amount_inr": 15000,
                },
            }
        ],
        "available_configs_reference": configs_summary,
    }
    print(json.dumps(sample, indent=2))
    return 0


def cmd_import_json(args: argparse.Namespace) -> int:
    settings = _require_dev_environment()
    payload_path = Path(args.input_file)
    raw = json.loads(payload_path.read_text(encoding="utf-8"))
    cases = raw["cases"] if isinstance(raw, dict) and "cases" in raw else raw
    if not isinstance(cases, list) or not cases:
        raise ValueError("Input JSON must be a non-empty list or {cases: [...]}.")

    registry = BackendConfigRegistry(settings.shared_configs_dir)
    db_manager = create_database_manager(settings)
    now = datetime.now(UTC)
    created: list[dict[str, str]] = []

    try:
        with db_manager.session_factory() as session:
            with session.begin():
                valid_depts = {
                    d.department_id
                    for d in session.scalars(select(DepartmentModel)).all()
                }
                for item in cases:
                    domain_id = str(item["domain_id"]).upper()
                    category_id = str(item["category_id"]).upper()
                    dept_id = str(item.get("department_id") or "DEPT-GENERAL-TRIAGE")
                    if dept_id not in valid_depts:
                        raise ValueError(f"Unknown department_id '{dept_id}'.")

                    cfg = next(
                        (
                            c
                            for c in registry.case_configs.values()
                            if c.domain_id == domain_id and category_id in c.category_ids
                        ),
                        None,
                    )
                    if cfg is None:
                        raise ValueError(
                            f"No validated config for domain={domain_id}, category={category_id}."
                        )

                    short_id = uuid.uuid4().hex[:6].upper()
                    gid = str(item.get("grievance_id") or f"CIP-EVAL-2026-{short_id}")
                    ref = str(item.get("case_reference") or gid)
                    workspace_id = str(
                        item.get("workspace_id")
                        or f"{domain_id}_WORKSPACE"
                    )
                    first_stage = (
                        cfg.workflow.stages[0].stage_id
                        if cfg.workflow and cfg.workflow.stages
                        else "STAGE_INTAKE"
                    )

                    g = GrievanceModel(
                        grievance_id=gid,
                        case_reference=ref,
                        title=str(item["title"]),
                        summary=str(item["summary"]),
                        domain_id=domain_id,
                        domain_label=domain_id.replace("_", " ").title(),
                        category_id=category_id,
                        category_label=category_id.replace("_", " ").title(),
                        workspace_id=workspace_id,
                        status=str(item.get("status") or "SUBMITTED"),
                        priority=str(item.get("priority") or "P2"),
                        severity=str(item.get("severity") or "MEDIUM"),
                        is_emergency=bool(item.get("is_emergency", False)),
                        is_restricted=bool(item.get("is_restricted", False)),
                        jurisdiction_id=str(item.get("jurisdiction_id") or "DIST-01"),
                        jurisdiction_label=str(
                            item.get("jurisdiction_label") or "District-01 Metro North"
                        ),
                        department_id=dept_id,
                        assigned_officer_id=item.get("assigned_officer_id"),
                        assigned_officer_name=item.get("assigned_officer_name"),
                        citizen_contact_masked=str(
                            item.get("citizen_contact_masked")
                            or "Eval-Citizen (+91-XXXX-XX0000)"
                        ),
                        incident_location_label=str(
                            item.get("incident_location_label")
                            or "District-01 (Fictional Input)"
                        ),
                        intake_channel=str(item.get("intake_channel") or "Web Portal"),
                        evidence_count=0,
                        optional_fields_notes=item.get("optional_fields_notes"),
                        classification_confidence_note="Manual evaluation input validated against registry schema.",
                        classification_status="CLASSIFIED",
                        config_id=cfg.config_id,
                        config_version=cfg.schema_version,
                        workflow_stage_id=first_stage,
                        dynamic_fields_json=dict(item.get("dynamic_fields") or {}),
                        sla_state="ON_TRACK",
                        sla_remaining_hours=48.0,
                        submitted_at=now,
                        classified_at=now,
                        updated_at=now,
                        version=1,
                        is_demo=True,
                        demo_provenance="CIPHER_MANUAL_FICTIONAL_EVAL",
                    )
                    session.add(g)
                    session.flush()

                    orig_text = str(
                        item.get("original_complaint_text") or item["summary"]
                    )
                    session.add(
                        GrievanceIntakeRecordModel(
                            grievance_id=gid,
                            complainant_reference=f"CIT-EVAL-{short_id}",
                            complainant_display_name_fictional=str(
                                item.get("complainant_display_name")
                                or f"Eval Complainant {short_id} (Fictional)"
                            ),
                            authorized_contact_fictional=str(
                                item.get("authorized_contact")
                                or "+91-90000-00000 (Fictional Eval)"
                            ),
                            precise_location_fictional=str(
                                item.get("precise_location_label")
                                or item.get("incident_location_label")
                                or "District-01 Fictional Address"
                            ),
                            preferred_language=str(
                                item.get("original_language") or "English (en)"
                            ),
                            original_complaint_text=orig_text,
                            original_complaint_masked_text=orig_text,
                            narrative_has_sensitive_pii=False,
                            original_language=str(
                                item.get("original_language") or "English (en)"
                            ),
                            translated_complaint_text=item.get(
                                "translated_complaint_text"
                            ),
                            translated_complaint_masked_text=item.get(
                                "translated_complaint_text"
                            ),
                            translation_target_language=item.get(
                                "translation_target_language"
                            ),
                            translation_method=(
                                "Manual Eval Translation"
                                if item.get("translated_complaint_text")
                                else None
                            ),
                            voice_recording_available=False,
                            data_provenance="MANUAL_FICTIONAL_EVAL",
                            submitted_at=now,
                            created_at=now,
                        )
                    )
                    session.add(
                        CaseLocationRecordModel(
                            grievance_id=gid,
                            reported_location_label=g.incident_location_label,
                            precise_location_label=item.get("precise_location_label"),
                            is_online_only=bool(item.get("is_online_only", False)),
                            jurisdiction_id=g.jurisdiction_id,
                            jurisdiction_label=g.jurisdiction_label,
                            jurisdiction_type="DISTRICT",
                            jurisdiction_resolution_status="RESOLVED",
                            data_provenance="MANUAL_FICTIONAL_EVAL",
                            is_demo=True,
                            recorded_at=now,
                            updated_at=now,
                            record_version=1,
                        )
                    )
                    session.add(
                        CaseTimelineEventModel(
                            event_id=f"evt_{uuid.uuid4().hex[:12]}",
                            grievance_id=gid,
                            event_type="SUBMITTED",
                            title="Fictional evaluation complaint imported",
                            description=f"Imported via dev fixture harness under {domain_id} / {category_id}.",
                            actor_id="actor_dev_district_admin",
                            actor_name="Manual Evaluation Import",
                            actor_role="ROLE_DISTRICT_ADMIN",
                            metadata_json={"provenance": "CIPHER_MANUAL_FICTIONAL_EVAL"},
                            created_at=now,
                        )
                    )
                    session.add(
                        GrievanceLifecycleEventModel(
                            lifecycle_event_id=f"lce_{uuid.uuid4().hex[:12]}",
                            grievance_id=gid,
                            event_kind="SUBMITTED",
                            case_status_at_observation=g.status,
                            workflow_stage_id=first_stage,
                            occurred_at=now,
                            observed_at=now,
                            actor_id="actor_dev_district_admin",
                            actor_role="ROLE_DISTRICT_ADMIN",
                            provenance="DEMONSTRATION",
                            is_training_eligible=False,
                            notes="Manual fictional evaluation fixture import.",
                        )
                    )
                    created.append(
                        {
                            "grievance_id": gid,
                            "config_id": cfg.config_id,
                            "initial_stage": first_stage,
                        }
                    )

        print(json.dumps({"imported_cases": created}, indent=2))
        return 0
    finally:
        db_manager.dispose()


def main() -> int:
    parser = argparse.ArgumentParser(
        description="CIPHER development-only manual testing preparation helper."
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_bkp = sub.add_parser("backup", help="Create recoverable Postgres + evidence backup.")
    p_bkp.add_argument("--output-dir", default=None)
    p_bkp.add_argument("--pg-container", default="cipher_postgres_dev")
    p_bkp.add_argument("--pg-user", default="cipher_dev")
    p_bkp.add_argument("--pg-db", default="cipher_dev")
    p_bkp.set_defaults(func=cmd_backup)

    p_dry = sub.add_parser("dry-run", help="Inspect demo deletion scope without mutating DB.")
    p_dry.set_defaults(func=cmd_dry_run)

    p_rst = sub.add_parser("reset-demo", help="Delete ONLY is_demo=True case records cleanly.")
    p_rst.add_argument("--confirm-delete-demo", action="store_true")
    p_rst.add_argument("--backup-manifest", required=True)
    p_rst.set_defaults(func=cmd_reset_demo)

    p_tpl = sub.add_parser("template", help="Print sample JSON schema for personal grievances.")
    p_tpl.set_defaults(func=cmd_template)

    p_imp = sub.add_parser("import-json", help="Import fictional test grievances from JSON.")
    p_imp.add_argument("input_file")
    p_imp.set_defaults(func=cmd_import_json)

    args = parser.parse_args()
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
