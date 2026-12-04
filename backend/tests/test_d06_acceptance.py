import json
import os
import shutil
from datetime import UTC, datetime
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy import text

from app.core.audit import InMemoryAuditLog
from app.core.conditions import evaluate_condition, parse_condition_rule
from app.core.config import REPO_ROOT, Settings
from app.core.config_registry import BackendConfigRegistry, ConfigValidationError
from app.core.database import create_database_manager
from app.core.errors import AppError
from app.core.personas import get_persona_definition
from app.db.seed import seed_development_data
from app.main import create_app
from app.schemas.config_engine import DynamicFieldValuesUpdateRequest
from app.services.grievance_repo import (
    CaseTimelineEvent,
    InMemoryMockGrievanceRepository,
    VersionConflictError,
    build_timeline_event_id,
)
from app.services.grievance_service import GrievanceService
from app.services.postgres_grievance_repo import PostgresGrievanceRepository

PARITY_VECTORS_PATH = REPO_ROOT / "shared" / "test-vectors" / "condition-evaluator-parity.json"


def test_condition_evaluator_matches_shared_parity_vectors() -> None:
    payload = json.loads(PARITY_VECTORS_PATH.read_text(encoding="utf-8"))
    context = payload["context"]

    for vector in payload["vectors"]:
        vector_id = vector["id"]
        if vector["expected_valid"]:
            parsed = parse_condition_rule(vector["rule"])
            assert evaluate_condition(parsed, context) is vector["expected_result"], (
                f"Parity mismatch for valid vector '{vector_id}'"
            )
        else:
            with pytest.raises((ValidationError, ValueError)):
                parse_condition_rule(vector["rule"])


def test_frozen_v1_and_v1_1_configuration_integrity_and_negative_cases(
    tmp_path: Path,
) -> None:
    configs_dir = REPO_ROOT / "shared" / "configs"
    registry = BackendConfigRegistry(configs_dir)

    # Confirm baseline: 11 V1 workspaces, 10 V1.1 case configs, 12 case widgets.
    v1_workspaces = list((configs_dir / "dashboards" / "workspaces").glob("*.json"))
    v1_1_cases = list((configs_dir / "dashboards" / "cases").glob("*.json"))
    assert len(v1_workspaces) == 11
    assert len(v1_1_cases) == 10
    assert (configs_dir / "taxonomy" / "v1" / "CIPHER_V1_TAXONOMY.json").is_file()
    assert (configs_dir / "dashboards" / "schemas" / "engine_schemas.json").is_file()
    assert (configs_dir / "dashboards" / "widget_registry.json").is_file()
    assert (configs_dir / "dashboards" / "form_schemas.json").is_file()

    case_widgets = [wid for wid in registry.widget_catalog if wid.startswith("CASE_WIDGET_")]
    assert len(case_widgets) == 12

    # Restricted grievance on fallback must retain restricted safeguards.
    women_def = get_persona_definition("DEV_WOMEN_SAFETY_OFFICER")
    assert women_def is not None
    women_officer = women_def.to_identity()
    defn = registry.build_authorized_case_definition(
        grievance_id="CIP-TEST-RESTR-UNKNOWN",
        explicit_config_id=None,
        domain_id="WOMEN_SAFETY",
        category_id="UNKNOWN",
        workspace_id="WOMEN_SAFETY",
        is_restricted=True,
        workflow_stage_id="STAGE_INTAKE",
        case_context={"status": "IN_REVIEW", "dynamic_fields": {}},
        actor=women_officer,
    )
    assert defn.config_id == "DEFAULT_GENERIC_CASE"
    assert defn.is_fallback is True
    assert "RESTRICTED_ACCESS" in defn.sensitivity_restrictions
    assert "NO_PUBLIC_EXPORT" in defn.sensitivity_restrictions

    # Non-cleared caller must have zero editable fields on restricted fallback.
    cyber_def = get_persona_definition("DEV_CYBER_ADMIN")
    assert cyber_def is not None
    cyber_admin = cyber_def.to_identity()
    unclear_defn = registry.build_authorized_case_definition(
        grievance_id="CIP-TEST-RESTR-UNKNOWN",
        explicit_config_id=None,
        domain_id="WOMEN_SAFETY",
        category_id="UNKNOWN",
        workspace_id="WOMEN_SAFETY",
        is_restricted=True,
        workflow_stage_id="STAGE_INTAKE",
        case_context={"status": "IN_REVIEW", "dynamic_fields": {}},
        actor=cyber_admin,
    )
    assert "RESTRICTED_ACCESS" in unclear_defn.sensitivity_restrictions
    assert all(
        not field.editable_for_current_user
        for sec in unclear_defn.sections
        for field in sec.fields
    )

    # Reject duplicate config_id in controlled config copy.
    dup_dir = tmp_path / "dup_configs"
    shutil.copytree(configs_dir, dup_dir)
    shutil.copy(
        dup_dir / "dashboards" / "cases" / "case_cyber_other.v1_1.json",
        dup_dir / "dashboards" / "cases" / "case_cyber_other_duplicate.v1_1.json",
    )
    with pytest.raises(ConfigValidationError, match="Duplicate config_id"):
        BackendConfigRegistry(dup_dir)

    # Reject unsupported schema_version.
    bad_ver_dir = tmp_path / "bad_ver_configs"
    shutil.copytree(configs_dir, bad_ver_dir)
    other_path = bad_ver_dir / "dashboards" / "cases" / "case_cyber_other.v1_1.json"
    bad_payload = json.loads(other_path.read_text(encoding="utf-8"))
    bad_payload["schema_version"] = "2.0.0"
    other_path.write_text(json.dumps(bad_payload), encoding="utf-8")
    with pytest.raises(ValidationError):
        BackendConfigRegistry(bad_ver_dir)


def test_scenario_g_config_extension_without_renderer_edits(tmp_path: Path) -> None:
    ext_dir = tmp_path / "extended_configs"
    shutil.copytree(REPO_ROOT / "shared" / "configs", ext_dir)

    target_file = ext_dir / "dashboards" / "cases" / "case_cyber_other.v1_1.json"
    cfg_data = json.loads(target_file.read_text(encoding="utf-8"))
    cfg_data["sections"][0]["fields"].append(
        {
            "field_id": "isp_ticket_reference",
            "label": "ISP / Telecom Escalation Ticket",
            "field_type": "text",
            "required": False,
            "editable": True,
            "is_verified_only": False,
            "pii_sensitive": False,
            "sensitivity_level": "STANDARD",
            "validation": {"max_length": 64},
        }
    )
    target_file.write_text(json.dumps(cfg_data), encoding="utf-8")

    registry = BackendConfigRegistry(ext_dir)
    service = GrievanceService(
        repo=InMemoryMockGrievanceRepository(),
        audit_log=InMemoryAuditLog(),
        registry=registry,
    )
    cyber_def = get_persona_definition("DEV_CYBER_ADMIN")
    readonly_def = get_persona_definition("DEV_READONLY_AUDITOR")
    assert cyber_def is not None and readonly_def is not None
    cyber_admin = cyber_def.to_identity()
    readonly = readonly_def.to_identity()

    # 1. Definition resolves extended field cleanly.
    defn = service.get_case_dashboard_definition(
        actor=cyber_admin,
        grievance_id="CIP-DEMO-2026-0071",
        request_id="req_scen_g_1",
    )
    ext_field = next(
        f for sec in defn.sections for f in sec.fields if f.field_id == "isp_ticket_reference"
    )
    assert ext_field.currently_visible is True
    assert ext_field.editable_for_current_user is True

    # 2. Missing value before update defaults cleanly to None without error.
    detail_before = service.get_grievance_detail(
        actor=cyber_admin, grievance_id="CIP-DEMO-2026-0071", request_id="req_scen_g_2"
    )
    assert detail_before.dynamic_fields.get("isp_ticket_reference") is None

    # 3. Authorized officer saves valid extended field value.
    updated = service.update_dynamic_fields(
        actor=cyber_admin,
        grievance_id="CIP-DEMO-2026-0071",
        payload=DynamicFieldValuesUpdateRequest(
            values={"isp_ticket_reference": "ISP-ESC-9921"},
            expected_version=detail_before.version,
        ),
        request_id="req_scen_g_3",
    )
    assert updated.dynamic_fields["isp_ticket_reference"] == "ISP-ESC-9921"

    # 4. Read-only auditor and protected core key overrides are rejected.
    with pytest.raises(AppError) as ro_err:
        service.update_dynamic_fields(
            actor=readonly,
            grievance_id="CIP-DEMO-2026-0071",
            payload=DynamicFieldValuesUpdateRequest(values={"isp_ticket_reference": "X"}),
            request_id="req_scen_g_4",
        )
    assert ro_err.value.status_code == 403

    with pytest.raises(AppError) as prot_err:
        service.update_dynamic_fields(
            actor=cyber_admin,
            grievance_id="CIP-DEMO-2026-0071",
            payload=DynamicFieldValuesUpdateRequest(values={"status": "CLOSED"}),
            request_id="req_scen_g_5",
        )
    assert prot_err.value.status_code == 400


def test_prediction_safety_and_production_route_boundary() -> None:
    prod_app = create_app(
        Settings(
            env="production",
            auth_mode="production",
            persistence_mode="memory",
            database_url="postgresql+psycopg://cipher_dev:cipher_dev_local_only@127.0.0.1:5433/cipher_dev",
            allowed_origins=["https://cipher.example.gov.in"],
            shared_configs_dir=REPO_ROOT / "shared" / "configs",
        )
    )
    with TestClient(prod_app) as client:
        assert client.get("/api/v1/auth/personas").status_code in {403, 404}
        assert client.post(
            "/api/v1/auth/login", json={"persona_id": "DEV_CYBER_ADMIN"}
        ).status_code in {403, 404}
        assert client.get("/api/v1/grievances").status_code == 401


@pytest.mark.skipif(
    not os.getenv("CIPHER_INTEGRATION_DATABASE_URL"),
    reason="CIPHER_INTEGRATION_DATABASE_URL not set for live PostgreSQL concurrency tests",
)
def test_postgres_atomic_optimistic_concurrency_and_prediction_safety() -> None:
    live_url = os.environ["CIPHER_INTEGRATION_DATABASE_URL"]
    pg_settings = Settings(
        env="test",
        persistence_mode="postgres",
        seed_demo_on_startup=True,
        database_url=live_url,
        shared_configs_dir=REPO_ROOT / "shared" / "configs",
    )
    db_mgr = create_database_manager(pg_settings)
    registry = BackendConfigRegistry(pg_settings.shared_configs_dir)
    try:
        seed_development_data(settings=pg_settings, db_manager=db_mgr, registry=registry)
        repo = PostgresGrievanceRepository(db_mgr)
        current = repo.get_by_id("CIP-DEMO-2026-0042")
        assert current is not None

        with db_mgr.session_factory() as session:
            tables = {
                row[0]
                for row in session.execute(
                    text(
                        "SELECT tablename FROM pg_tables "
                        "WHERE schemaname='public' AND tablename != 'alembic_version'"
                    )
                ).all()
            }
            assert {
                "departments",
                "configuration_references",
                "grievances",
                "case_timeline_events",
                "grievance_lifecycle_events",
                "audit_logs",
            }.issubset(tables)

            ineligible_demo_count = int(
                session.scalar(
                    text(
                        "SELECT count(*) FROM grievance_lifecycle_events "
                        "WHERE is_training_eligible = true"
                    )
                )
                or 0
            )
            assert ineligible_demo_count == 0

        timeline_before = len(repo.get_timeline("CIP-DEMO-2026-0042"))
        # Simulate two competing requests read at the same baseline version.
        stale_version = current.version
        first_event = CaseTimelineEvent(
            event_id=build_timeline_event_id(),
            grievance_id="CIP-DEMO-2026-0042",
            event_type="DYNAMIC_FIELDS_UPDATED",
            title="D06 atomic winner",
            description="Competing update winner",
            actor_id="actor_dev_cyber_admin",
            actor_name="R. Kulkarni",
            actor_role="ROLE_CYBER_SUPERVISOR",
            created_at=datetime.now(UTC),
            metadata={},
        )
        winner = repo.update_dynamic_fields(
            grievance_id="CIP-DEMO-2026-0042",
            dynamic_fields=dict(current.dynamic_fields),
            updated_at=datetime.now(UTC),
            event=first_event,
            expected_version=stale_version,
        )
        assert winner.version == stale_version + 1

        competing_event = CaseTimelineEvent(
            event_id=build_timeline_event_id(),
            grievance_id="CIP-DEMO-2026-0042",
            event_type="DYNAMIC_FIELDS_UPDATED",
            title="D06 stale loser",
            description="Must be rejected atomically",
            actor_id="actor_dev_cyber_admin",
            actor_name="R. Kulkarni",
            actor_role="ROLE_CYBER_SUPERVISOR",
            created_at=datetime.now(UTC),
            metadata={},
        )
        with pytest.raises(VersionConflictError):
            repo.update_dynamic_fields(
                grievance_id="CIP-DEMO-2026-0042",
                dynamic_fields=dict(current.dynamic_fields),
                updated_at=datetime.now(UTC),
                event=competing_event,
                expected_version=stale_version,
            )

        # Confirm failed conflict left zero orphan timeline events.
        assert len(repo.get_timeline("CIP-DEMO-2026-0042")) == timeline_before + 1
    finally:
        db_mgr.dispose()
