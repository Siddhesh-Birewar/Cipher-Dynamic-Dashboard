"""View C Modeling — Step 4: Automated Verification Tests for FastAPI Serving Contract."""

from __future__ import annotations

from fastapi.testclient import TestClient
import pytest

from models.lifecycle.api import app

DOMAINS = [
    ("CYBERCRIME", "STATE_UT", "Maharashtra", "HIGH"),
    ("WOMEN_SAFETY", "METRO_CITY", "Delhi City", "CRITICAL"),
    ("PROPERTY_CRIME", "STATE_UT", "Karnataka", "MEDIUM"),
    ("SENIOR_CITIZENS", "STATE_UT", "Kerala", "LOW"),
    ("CHILD_PROTECTION", "METRO_CITY", "Mumbai", "CRITICAL"),
]

VALID_TIERS = {"LOW", "MEDIUM", "HIGH", "CRITICAL"}


def _assert_prediction_sanity(data: dict) -> None:
    assert 0.0 <= data["breach_probability"] <= 1.0
    assert 0.0 <= data["survival_breach_probability"] <= 1.0
    assert data["expected_resolution_hours_median"] > 0.0
    assert data["expected_resolution_hours_p75"] >= data["expected_resolution_hours_median"]
    assert data["risk_tier"] in VALID_TIERS
    assert len(data["recommended_action"]) > 0


def test_health_endpoint():
    with TestClient(app) as client:
        resp = client.get("/health")
        assert resp.status_code == 200
        body = resp.json()
        assert body["status"] == "ok"
        assert body["models_loaded"] is True
        assert "sla_model" in body and "survival_model" in body


@pytest.mark.parametrize("domain_id,jur_tier,loc,sev", DOMAINS)
def test_predict_minimal_auto_priors_all_domains(domain_id, jur_tier, loc, sev):
    with TestClient(app) as client:
        payload = {
            "domain_id": domain_id,
            "jurisdiction_tier": jur_tier,
            "state_or_city": loc,
            "severity_tier": sev,
        }
        resp = client.post("/api/v1/lifecycle/predict", json=payload)
        assert resp.status_code == 200
        body = resp.json()
        assert body["domain_id"] == domain_id
        _assert_prediction_sanity(body)
        assert body["priors_used"]["statutory_sla_hours"] > 0
        assert body["priors_used"]["pendency_rate_prior"] >= 0.0


def test_predict_full_override_payload():
    with TestClient(app) as client:
        payload = {
            "domain_id": "CYBERCRIME",
            "jurisdiction_tier": "METRO_CITY",
            "state_or_city": "Bengaluru",
            "severity_tier": "CRITICAL",
            "workspace_id": "CYBERCRIME_CORE",
            "statutory_sla_hours": 24,
            "pendency_rate_prior": 68.5,
            "recovery_rate_prior": 14.4,
        }
        resp = client.post("/api/v1/lifecycle/predict", json=payload)
        assert resp.status_code == 200
        body = resp.json()
        _assert_prediction_sanity(body)
        assert body["priors_used"]["statutory_sla_hours"] == 24
        assert body["priors_used"]["pendency_rate_prior"] == 68.5
        assert body["priors_used"]["recovery_rate_prior"] == 14.4


def test_invalid_domain_returns_422():
    with TestClient(app) as client:
        payload = {
            "domain_id": "INVALID_DOMAIN",
            "jurisdiction_tier": "STATE_UT",
            "state_or_city": "Maharashtra",
            "severity_tier": "HIGH",
        }
        resp = client.post("/api/v1/lifecycle/predict", json=payload)
        assert resp.status_code == 422


def test_batch_predict_5_domains():
    with TestClient(app) as client:
        cases = [
            {
                "domain_id": d,
                "jurisdiction_tier": j,
                "state_or_city": loc,
                "severity_tier": sev,
            }
            for d, j, loc, sev in DOMAINS
        ]
        resp = client.post("/api/v1/lifecycle/predict/batch", json={"cases": cases})
        assert resp.status_code == 200
        body = resp.json()
        assert body["count"] == 5
        assert len(body["predictions"]) == 5
        for pred in body["predictions"]:
            _assert_prediction_sanity(pred)
