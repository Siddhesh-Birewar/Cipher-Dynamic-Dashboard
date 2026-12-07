from __future__ import annotations

import json
import math
from datetime import timedelta
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.core.config import REPO_ROOT, Settings
from app.main import create_app
from app.schemas.config_engine import ResearchPreviewContract
from app.services.grievance_repo import _build_seed_grievances


def _login(client: TestClient, persona_id: str) -> None:
    res = client.post("/api/v1/auth/login", json={"persona_id": persona_id})
    assert res.status_code == 200, res.text


def _has_local_bundle() -> bool:
    root = REPO_ROOT / "ml" / "artifacts" / "resolution_prediction" / "v2_1"
    return (root / "t12_runtime_bundle" / "runtime_bundle_v2_1_t12.json").is_file() and (
        root / "t13_release" / "trusted_release_v2_1_t13.json"
    ).is_file()


def _preview_app(*, enabled: bool = True, env: str = "test") -> TestClient:
    settings = Settings(
        env=env,  # type: ignore[arg-type]
        auth_mode="development",
        persistence_mode="memory",
        shared_configs_dir=REPO_ROOT / "shared" / "configs",
        research_preview_enabled=enabled,
    )
    app = create_app(settings=settings)
    return TestClient(app, raise_server_exceptions=False)


def _assert_all_floats_finite(obj: Any) -> None:
    if isinstance(obj, float):
        assert math.isfinite(obj), f"Non-finite float detected: {obj}"
    elif isinstance(obj, dict):
        for v in obj.values():
            _assert_all_floats_finite(v)
    elif isinstance(obj, list):
        for v in obj:
            _assert_all_floats_finite(v)


def test_research_preview_disabled_by_default_and_forbidden_in_prod() -> None:
    # Default Settings keep research_preview_enabled=False -> strict 404
    with _preview_app(enabled=False) as tc:
        _login(tc, "DEV_CYBER_ADMIN")
        resp = tc.get(
            "/api/v1/grievances/CIP-DEMO-2026-0042/resolution-prediction/research-preview"
        )
        assert resp.status_code == 404
        last_evt = tc.app.state.audit_log.list_events()[-1]
        assert last_evt.event_type == "RESEARCH_PREVIEW_ACCESSED"
        assert last_evt.outcome == "DENIED"

    # Staging / production config strictly prohibits enabling research preview
    for bad_env in ("staging", "production"):
        with pytest.raises(ValueError, match="strictly prohibited"):
            Settings(
                env=bad_env,
                auth_mode="production",
                persistence_mode="memory",
                research_preview_enabled=True,
            )


def test_research_preview_rbac_auditor_and_officer_denied() -> None:
    with _preview_app(enabled=True) as tc:
        # Unauthenticated rejected
        anon = tc.get(
            "/api/v1/grievances/CIP-DEMO-2026-0042/resolution-prediction/research-preview"
        )
        assert anon.status_code == 401

        # DEV_READONLY_AUDITOR has can_view_cases but NOT can_view_research_preview
        _login(tc, "DEV_READONLY_AUDITOR")
        op_ok = tc.get("/api/v1/grievances/CIP-DEMO-2026-0042/resolution-prediction")
        assert op_ok.status_code == 200
        denied_aud = tc.get(
            "/api/v1/grievances/CIP-DEMO-2026-0042/resolution-prediction/research-preview"
        )
        assert denied_aud.status_code == 403
        assert denied_aud.json()["error"]["code"] == "RESEARCH_PREVIEW_FORBIDDEN"

        # DEV_FIN_FRAUD_OFFICER can read CIP-DEMO-2026-0042 operationally, but NOT research
        _login(tc, "DEV_FIN_FRAUD_OFFICER")
        op_off = tc.get("/api/v1/grievances/CIP-DEMO-2026-0042/resolution-prediction")
        assert op_off.status_code == 200
        denied_off = tc.get(
            "/api/v1/grievances/CIP-DEMO-2026-0042/resolution-prediction/research-preview"
        )
        assert denied_off.status_code == 403
        assert denied_off.json()["error"]["code"] == "RESEARCH_PREVIEW_FORBIDDEN"


def test_research_preview_case_isolation_provenance_and_tamper_guards() -> None:
    with _preview_app(enabled=True) as tc:
        _login(tc, "DEV_CYBER_ADMIN")

        # 1. Restricted safeguarding cases preserve 404 masking
        r_ws = tc.get(
            "/api/v1/grievances/CIP-DEMO-2026-0084/resolution-prediction/research-preview"
        )
        assert r_ws.status_code == 404
        r_cp = tc.get(
            "/api/v1/grievances/CIP-DEMO-2026-0092/resolution-prediction/research-preview"
        )
        assert r_cp.status_code == 404

        # 2. Cross-jurisdiction read protection stays enforced (DIST-02 case)
        repo = tc.app.state.grievance_repo
        dist2_case = _build_seed_grievances()[0]
        dist2_case.grievance_id = "CIP-DEMO-2026-9099"
        dist2_case.case_reference = "CIP-DEMO-2026-9099"
        dist2_case.jurisdiction_id = "DIST-02"
        repo._items[dist2_case.grievance_id] = dist2_case  # type: ignore[attr-defined]
        r_jur = tc.get(
            "/api/v1/grievances/CIP-DEMO-2026-9099/resolution-prediction/research-preview"
        )
        assert r_jur.status_code == 403

        # 3. Operational case (is_demo=False) strictly rejected even with forged query params
        op_case = repo.get_by_id("CIP-DEMO-2026-0042")
        assert op_case is not None
        op_case.is_demo = False
        r_op = tc.get(
            "/api/v1/grievances/CIP-DEMO-2026-0042/resolution-prediction/research-preview"
            "?is_demo=true&record_provenance=SYNTHETIC_DEMO"
        )
        assert r_op.status_code == 403
        assert r_op.json()["error"]["code"] == "OPERATIONAL_CASE_FORBIDDEN"

        # 4. Untrusted demo provenance rejected
        op_case.is_demo = True
        op_case.demo_provenance = "EXTERNAL_UNTRUSTED_UPLOAD"
        r_prov = tc.get(
            "/api/v1/grievances/CIP-DEMO-2026-0042/resolution-prediction/research-preview"
        )
        assert r_prov.status_code == 403
        assert r_prov.json()["error"]["code"] == "OPERATIONAL_CASE_FORBIDDEN"


def test_research_preview_schema_strictness_terminal_and_cache_headers() -> None:
    with _preview_app(enabled=True) as tc:
        _login(tc, "DEV_CYBER_ADMIN")
        # Terminal resolved case returns UNAVAILABLE contract cleanly
        resp = tc.get(
            "/api/v1/grievances/CIP-DEMO-2026-0071/resolution-prediction/research-preview"
        )
        assert resp.status_code == 200
        assert "no-store" in resp.headers.get("Cache-Control", "")
        assert resp.headers.get("Pragma") == "no-cache"
        parsed = ResearchPreviewContract.model_validate(resp.json())
        assert parsed.availability_status == "UNAVAILABLE"
        assert parsed.authorized_for_operational_use is False
        assert parsed.sla_breach_probability is None
        assert parsed.statutory_sla_breach_prediction == "UNIMPLEMENTED"

        # Schema rejects extra fields & NaN/Inf strictly
        bad = resp.json()
        bad["unexpected_field"] = 1
        with pytest.raises(ValidationError):
            ResearchPreviewContract.model_validate(bad)


def test_research_preview_end_to_end_statistical_parity_and_operational_invariant() -> None:
    if not _has_local_bundle():
        pytest.skip("Local T12/T13 bundle not present in workspace")

    with _preview_app(enabled=True) as tc:
        _login(tc, "DEV_CYBER_ADMIN")

        # 1. Raw CIP-DEMO-2026-0042 (missing police prior) -> LIMITED + AJ fallback
        r_fb = tc.get(
            "/api/v1/grievances/CIP-DEMO-2026-0042/resolution-prediction/research-preview"
        )
        assert r_fb.status_code == 200
        d_fb = json.loads(r_fb.text)
        _assert_all_floats_finite(d_fb)
        assert d_fb["availability_status"] == "LIMITED"
        assert d_fb["authorized_for_operational_use"] is False
        assert d_fb["sla_breach_probability"] is None
        assert d_fb["synthetic_aalen_johansen_cif"] is not None
        assert d_fb["uncertainty_intervals"]["p25-p75"]["available"] is False

        # 2. Eligible Metro prior on CRITICAL Cybercrime -> LIMITED caution, full survival+CIF
        repo = tc.app.state.grievance_repo
        loc = repo.get_location_record("CIP-DEMO-2026-0042")
        assert loc is not None
        loc.city_or_tehsil = "Mumbai"
        loc.jurisdiction_type = "METRO_CITY"
        r_ok = tc.get(
            "/api/v1/grievances/CIP-DEMO-2026-0042/resolution-prediction/research-preview"
        )
        assert r_ok.status_code == 200
        d_ok = json.loads(r_ok.text)
        _assert_all_floats_finite(d_ok)
        assert d_ok["availability_status"] == "LIMITED"
        assert d_ok["model_ownership"]["use_empirical_fallback_only"] is False
        assert "SUBGROUP_CRITICAL_SEVERITY_ECE_CAUTION" in d_ok["caution_codes"]
        assert d_ok["supported_horizons_hours"] == [24, 72, 168]
        assert d_ok["unsupported_horizons_hours"] == [720, 2160]
        assert d_ok["max_supported_horizon_hours"] <= 720.0

        # PROPERTY_THEFT with valid intake_channel + Metro prior -> AVAILABLE across [24..720]
        avail_case = repo.get_by_id("CIP-DEMO-2026-0110")
        if avail_case is not None:
            avail_case.intake_channel = "Web Portal"
            avail_loc = repo.get_location_record(avail_case.grievance_id)
            if avail_loc is not None:
                avail_loc.city_or_tehsil = "Mumbai"
                avail_loc.jurisdiction_type = "METRO_CITY"
            _login(tc, "DEV_DISTRICT_ADMIN")
            r_avail = tc.get(
                f"/api/v1/grievances/{avail_case.grievance_id}/"
                "resolution-prediction/research-preview"
            )
            assert r_avail.status_code == 200
            d_avail = json.loads(r_avail.text)
            assert d_avail["availability_status"] == "AVAILABLE"
            assert d_avail["supported_horizons_hours"] == [24, 72, 168, 720]
            assert d_avail["unsupported_horizons_hours"] == [2160]
            assert d_avail["cause_specific_quantiles"]["available"] is True
            assert d_avail["uncertainty_intervals"]["p25-p75"]["available"] is True
            assert (
                d_avail["uncertainty_intervals"]["p25-p75"]["formal_finite_sample_guarantee"]
                is False
            )
            _login(tc, "DEV_CYBER_ADMIN")

        # Exact competing-risk conservation AFTER JSON HTTP serialization (<= 1e-10)
        for hk in ("24", "72", "168"):
            s_all = d_ok["overall_event_free_survival"][hk]
            sub = d_ok["substantive_resolution_cif"][hk]
            dup = d_ok["duplicate_closure_cif"][hk]
            wit = d_ok["withdrawal_cif"][hk]
            trf = d_ok["transfer_cif"][hk]
            assert abs(s_all + sub + dup + wit + trf - 1.0) <= 1e-10
        for unsup in ("720", "2160"):
            assert d_ok["overall_event_free_survival"][unsup] is None
            assert d_ok["substantive_resolution_cif"][unsup] is None

        # Observable CIF quantiles remain explicitly non-conflated; 0042 capped at 168h
        assert d_ok["observable_cif_quantiles"]["available"] is False
        iv_iqr = d_ok["uncertainty_intervals"]["p25-p75"]
        assert iv_iqr["formal_finite_sample_guarantee"] is False
        assert iv_iqr["unavailable_reason"] == "QUANTILE_EXCEEDS_SUPPORTED_HORIZON_168H"

        # 3. Operational endpoint remains STRICTLY UNAVAILABLE simultaneously
        r_op = tc.get("/api/v1/grievances/CIP-DEMO-2026-0042/resolution-prediction")
        assert r_op.status_code == 200
        d_op = r_op.json()
        assert d_op["availability_status"] == "UNAVAILABLE"
        assert d_op["prediction_source"] == "NONE"
        assert d_op["sla_breach_probability"] is None

        # 4. Checkpoint > 252h vs <= 252h interval ownership & low-ESS suppression
        item = repo.get_by_id("CIP-DEMO-2026-0042")
        assert item is not None
        item.updated_at = item.submitted_at + timedelta(hours=300)
        r_late = tc.get(
            "/api/v1/grievances/CIP-DEMO-2026-0042/resolution-prediction/research-preview"
            "?requested_mode=checkpoint"
        )
        assert r_late.status_code == 200
        d_late = r_late.json()
        assert (
            d_late["model_ownership"]["interval_owner"]
            == "t08_checkpoint_dedicated_loglogistic"
        )

        # Low-ESS category (CYBER_HARASSMENT_SOCIAL checkpoint ESS=42.53 < 50)
        item.category_id = "CYBER_HARASSMENT_SOCIAL"
        r_ess = tc.get(
            "/api/v1/grievances/CIP-DEMO-2026-0042/resolution-prediction/research-preview"
            "?requested_mode=checkpoint"
        )
        assert r_ess.status_code == 200
        d_ess = r_ess.json()
        supp_reasons = d_ess["model_ownership"]["interval_suppression_reasons"]
        assert "SUBGROUP_CHECKPOINT_ESS_LT_50_SUPPRESSED" in supp_reasons
        assert d_ess["uncertainty_intervals"]["p25-p75"]["available"] is False

        # 5. Blocked TEST path check stays intact
        from ml.resolution_prediction.runtime_engine import (
            RuntimeBundleError,
            _validate_safe_bundle_dir,
        )

        with pytest.raises(RuntimeBundleError):
            _validate_safe_bundle_dir(
                Path("/tmp/test_leak_split.parquet"),
                allowed_root=Path("/tmp"),
            )


def test_t14_r1_research_preview_containment_and_runtime_version(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    if not _has_local_bundle():
        pytest.skip("Local T12/T13 bundle not present in workspace")

    with _preview_app(enabled=True) as tc:
        _login(tc, "DEV_CYBER_ADMIN")
        r_ok = tc.get(
            "/api/v1/grievances/CIP-DEMO-2026-0042/resolution-prediction/research-preview"
        )
        assert r_ok.status_code == 200
        d_ok = r_ok.json()
        assert "2.1.2-t14-r1" in d_ok["model_version"]

        svc = tc.app.state.resolution_prediction_service
        engine = svc._engine
        assert engine is not None
        monkeypatch.setattr(engine, "feature_contract_verified", False)
        r_blocked = tc.get(
            "/api/v1/grievances/CIP-DEMO-2026-0042/resolution-prediction/research-preview"
        )
        assert r_blocked.status_code == 200
        d_blk = r_blocked.json()
        assert d_blk["availability_status"] == "UNAVAILABLE"
        assert "RUNTIME_FEATURE_PARITY_CONTAINED" in d_blk["reason_codes"]
        assert d_blk["supported_horizons_hours"] == []
        assert d_blk["overall_event_free_survival"]["24"] is None

        # Operational endpoint remains unaffected and strictly UNAVAILABLE
        r_op = tc.get("/api/v1/grievances/CIP-DEMO-2026-0042/resolution-prediction")
        assert r_op.status_code == 200
        assert r_op.json()["availability_status"] == "UNAVAILABLE"
