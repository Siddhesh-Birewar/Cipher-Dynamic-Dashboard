import json
import shutil
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.core.conditions import evaluate_condition, parse_condition_rule
from app.core.config import REPO_ROOT
from app.core.config_registry import BackendConfigRegistry, ConfigValidationError


def _login(client: TestClient, persona_id: str) -> str:
    res = client.post("/api/v1/auth/login", json={"persona_id": persona_id})
    assert res.status_code == 200
    return str(res.json()["csrf_token"])


def test_condition_evaluator_supports_safe_ops_and_rejects_malformed() -> None:
    ctx = {
        "case": {"status": "IN_REVIEW", "priority": "P1"},
        "dynamic_fields": {"freeze_requested": True, "amount": 500},
    }
    rule = parse_condition_rule(
        {
            "op": "all",
            "rules": [
                {"op": "eq", "field": "dynamic_fields.freeze_requested", "value": True},
                {"op": "in", "field": "case.priority", "values": ["P1", "P2"]},
                {"op": "exists", "field": "dynamic_fields.amount"},
                {
                    "op": "not",
                    "rule": {"op": "neq", "field": "case.status", "value": "IN_REVIEW"},
                },
            ],
        }
    )
    assert evaluate_condition(rule, ctx) is True
    assert (
        evaluate_condition(
            parse_condition_rule({"op": "exists", "field": "dynamic_fields.missing"}), ctx
        )
        is False
    )

    # Reject unknown operators, dunder paths, and excessive nesting depth (> 5).
    with pytest.raises(ValidationError):
        parse_condition_rule({"op": "eval", "field": "case.status", "value": "x"})
    with pytest.raises(ValidationError):
        parse_condition_rule({"op": "eq", "field": "case.__class__", "value": "x"})

    deep: dict[str, object] = {"op": "eq", "field": "case.status", "value": "IN_REVIEW"}
    for _ in range(6):
        deep = {"op": "not", "rule": deep}
    with pytest.raises(ValidationError):
        parse_condition_rule(deep)


def test_config_registry_validation_and_resolution_precedence(tmp_path: Path) -> None:
    registry = BackendConfigRegistry(REPO_ROOT / "shared" / "configs")
    assert len(registry.case_configs) == 10

    # Precedence 1: Explicit case config.
    cfg_exp, prov_exp, reason_exp = registry.resolve_case_config(
        explicit_config_id="CASE_CYBER_FINANCIAL_FRAUD",
        domain_id="CYBERCRIME",
        category_id="CYBER_FINANCIAL_FRAUD",
        workspace_id="CYBERCRIME_WORKSPACE",
        is_restricted=False,
    )
    assert cfg_exp.config_id == "CASE_CYBER_FINANCIAL_FRAUD"
    assert prov_exp.resolution_strategy == "EXPLICIT_CASE_CONFIG"
    assert reason_exp is None

    # Precedence 3: Domain default for unmapped cyber category.
    cfg_dom, prov_dom, reason_dom = registry.resolve_case_config(
        explicit_config_id=None,
        domain_id="CYBERCRIME",
        category_id="CYBER_UNKNOWN_FUTURE_SUBCAT",
        workspace_id="CYBERCRIME_WORKSPACE",
        is_restricted=False,
    )
    assert cfg_dom.config_id == "CASE_CYBER_OTHER_DEFAULT"
    assert prov_dom.resolution_strategy == "DOMAIN_DEFAULT"
    assert reason_dom is not None

    # Precedence 4: Generic fallback for UNCLASSIFIED.
    cfg_fb, prov_fb, _ = registry.resolve_case_config(
        explicit_config_id=None,
        domain_id="CYBERCRIME",
        category_id="UNCLASSIFIED",
        workspace_id="GENERAL_GRIEVANCES",
        is_restricted=False,
    )
    assert cfg_fb.config_id == "DEFAULT_GENERIC_CASE"
    assert prov_fb.resolution_strategy == "GENERIC_FALLBACK"

    # Reject unknown widget reference cleanly on copied config dir.
    bad_dir = tmp_path / "configs"
    shutil.copytree(REPO_ROOT / "shared" / "configs", bad_dir)
    bad_case = bad_dir / "dashboards" / "cases" / "case_cyber_other.v1_1.json"
    parsed = json.loads(bad_case.read_text(encoding="utf-8"))
    parsed["widgets"].append("WIDGET_ARBITRARY_XSS")
    bad_case.write_text(json.dumps(parsed), encoding="utf-8")
    with pytest.raises(ConfigValidationError, match="Unknown widget reference"):
        BackendConfigRegistry(bad_dir)


def test_dashboard_definitions_and_security_filtering(client: TestClient) -> None:
    _login(client, "DEV_CYBER_ADMIN")

    # Workspace definition resolves authorized cyber workspace metadata.
    ws = client.get("/api/v1/dashboard/workspace-definition")
    assert ws.status_code == 200
    ws_body = ws.json()
    assert ws_body["workspace_id"] == "CYBERCRIME_WORKSPACE"

    # Forbidden workspace request denied cleanly.
    ws_forbidden = client.get(
        "/api/v1/dashboard/workspace-definition",
        params={"workspace_id": "WOMEN_SAFETY"},
    )
    assert ws_forbidden.status_code == 403

    # Financial Fraud definition masks PII transaction_ref without sensitive clearance.
    d_fin = client.get("/api/v1/grievances/CIP-DEMO-2026-0042/dashboard-definition")
    assert d_fin.status_code == 200
    fin_body = d_fin.json()
    assert fin_body["config_id"] == "CASE_CYBER_FINANCIAL_FRAUD"
    assert fin_body["is_fallback"] is False
    tx_field = next(
        f for f in fin_body["sections"][0]["fields"] if f["field_id"] == "transaction_ref"
    )
    assert tx_field["is_masked_for_current_user"] is True

    detail_fin = client.get("/api/v1/grievances/CIP-DEMO-2026-0042")
    assert detail_fin.status_code == 200
    assert detail_fin.json()["dynamic_fields"]["transaction_ref"] == "[REDACTED]"

    # Unauthorized restricted case definition returns 404 masking.
    assert (
        client.get("/api/v1/grievances/CIP-DEMO-2026-0092/dashboard-definition").status_code
        == 404
    )
    # Unauthorized cross-domain case definition returns 403.
    assert (
        client.get("/api/v1/grievances/CIP-DEMO-2026-0110/dashboard-definition").status_code
        == 403
    )


def test_dynamic_field_mutation_security_and_prediction_contract(client: TestClient) -> None:
    # Read-only auditor sees non-editable descriptors and is blocked on PATCH dynamic-fields.
    auditor_csrf = _login(client, "DEV_READONLY_AUDITOR")
    ro_def = client.get("/api/v1/grievances/CIP-DEMO-2026-0042/dashboard-definition")
    assert ro_def.status_code == 200
    assert "EDIT_DYNAMIC_FIELDS" not in ro_def.json()["allowed_actions"]
    for field in ro_def.json()["sections"][0]["fields"]:
        assert field["editable_for_current_user"] is False

    ro_patch = client.patch(
        "/api/v1/grievances/CIP-DEMO-2026-0042/dynamic-fields",
        headers={"X-CSRF-Token": auditor_csrf},
        json={"values": {"reported_loss_inr": 50000}},
    )
    assert ro_patch.status_code == 403

    # Authorized Cyber Admin cannot inject protected/unknown keys or bypass validation.
    csrf = _login(client, "DEV_CYBER_ADMIN")
    mass_assign = client.patch(
        "/api/v1/grievances/CIP-DEMO-2026-0042/dynamic-fields",
        headers={"X-CSRF-Token": csrf},
        json={"values": {"status": "RESOLVED", "assigned_officer_id": "hijacked"}},
    )
    assert mass_assign.status_code == 400
    assert mass_assign.json()["error"]["code"] == "UNPERMITTED_FIELD_MUTATION"

    bad_enum = client.patch(
        "/api/v1/grievances/CIP-DEMO-2026-0042/dynamic-fields",
        headers={"X-CSRF-Token": csrf},
        json={"values": {"fraud_channel": "BOGUS_CHANNEL"}},
    )
    assert bad_enum.status_code == 400
    assert bad_enum.json()["error"]["code"] == "FIELD_VALIDATION_FAILED"

    valid_patch = client.patch(
        "/api/v1/grievances/CIP-DEMO-2026-0042/dynamic-fields",
        headers={"X-CSRF-Token": csrf},
        json={
            "values": {"reported_loss_inr": 44500, "freeze_requested": True},
            "expected_version": 1,
        },
    )
    assert valid_patch.status_code == 200
    assert valid_patch.json()["dynamic_fields"]["reported_loss_inr"] == 44500.0
    assert valid_patch.json()["version"] == 2

    # Generic fallback resolves cleanly on CIP-DEMO-2026-0115.
    _login(client, "DEV_GENERAL_ADMIN")
    fb_def = client.get("/api/v1/grievances/CIP-DEMO-2026-0115/dashboard-definition")
    assert fb_def.status_code == 200
    assert fb_def.json()["config_id"] == "DEFAULT_GENERIC_CASE"
    assert fb_def.json()["is_fallback"] is True

    # Prediction endpoint returns honest UNAVAILABLE contract.
    pred = client.get("/api/v1/grievances/CIP-DEMO-2026-0115/resolution-prediction")
    assert pred.status_code == 200
    pred_body = pred.json()
    assert pred_body["availability_status"] == "UNAVAILABLE"
    assert pred_body["estimated_remaining_duration_hours"] is None
    assert pred_body["is_demo"] is True
