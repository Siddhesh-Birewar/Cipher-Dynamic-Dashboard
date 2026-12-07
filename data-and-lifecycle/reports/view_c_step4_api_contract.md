# View C Step 4: FastAPI Serving Contract & Verification Report

## 1. Endpoints
- **`GET /health`**
  - Returns `200 OK` with `{"status": "ok", "models_loaded": true, "sla_model": "LogisticRegression (isotonic)", "survival_model": "LogNormalAFTFitter"}` (or `503` if artifacts failed to load).
- **`POST /api/v1/lifecycle/predict`**
  - Single-case intake-time ($t=0$) SLA breach risk and survival resolution-time prediction.
  - Auto-fills `workspace_id`, `statutory_sla_hours`, `pendency_rate_prior`, and `recovery_rate_prior` from `configs/calibration/domain_sla_benchmarks.json` when omitted; supports explicit overrides.
- **`POST /api/v1/lifecycle/predict/batch`**
  - Batch scoring for up to `100` cases (`{"cases": [...]}`).

## 2. Run Command (`uvicorn`)
```bash
uvicorn models.lifecycle.api:app --host 0.0.0.0 --port 8000
```

## 3. Sample Request & Response (`POST /api/v1/lifecycle/predict`)

### Request
```json
{
  "domain_id": "CYBERCRIME",
  "jurisdiction_tier": "STATE_UT",
  "state_or_city": "Maharashtra",
  "severity_tier": "HIGH"
}
```

### Response
```json
{
  "domain_id": "CYBERCRIME",
  "breach_probability": 0.7244,
  "risk_tier": "HIGH",
  "expected_resolution_hours_median": 174.92,
  "expected_resolution_hours_p75": 378.61,
  "survival_breach_probability": 0.7809,
  "recommended_action": "Assign priority queue monitoring and schedule 48h SLA checkpoint.",
  "priors_used": {
    "workspace_id": "CYBERCRIME_CORE",
    "statutory_sla_hours": 72,
    "pendency_rate_prior": 79.3,
    "recovery_rate_prior": 14.4
  },
  "model_versions": {
    "sla_model": "LogisticRegression (isotonic)",
    "survival_model": "LogNormalAFTFitter"
  }
}
```

## 4. Automated Verification (`pytest models/lifecycle/test_api.py -v`)
- **Result:** **9 passed** in `5.98s`
- **Tests covered:**
  - `test_health_endpoint` — `PASSED`
  - `test_predict_minimal_auto_priors_all_domains` (all 5 domains: `CYBERCRIME`, `WOMEN_SAFETY`, `PROPERTY_CRIME`, `SENIOR_CITIZENS`, `CHILD_PROTECTION`) — `5/5 PASSED`
  - `test_predict_full_override_payload` — `PASSED`
  - `test_invalid_domain_returns_422` — `PASSED`
  - `test_batch_predict_5_domains` — `PASSED`
