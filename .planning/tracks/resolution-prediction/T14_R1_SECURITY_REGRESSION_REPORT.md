# T14-R1 Security, Containment & Full-Stack Regression Report

- **Runtime Implementation Version:** `2.1.2-t14-r1`
- **Upstream Security Baseline Preserved:** `T13_SECURITY_REPORT.md` (`feature/case-prediction-integration`)

---

## 1. Containment & Fail-Closed Guardrails Implemented

1. **ML Runtime Engine Containment ([`runtime_engine.py`](file:///Users/siddheshbirewar/Projects/Cipher-Dynamic-Dashboard-integration/ml/resolution_prediction/runtime_engine.py)):**
   - `HybridResolutionEngine.__init__` validates `tf.verify_canonical_feature_contract()` across both `intake` and `checkpoint` transformers and sets `self.feature_contract_verified = True`, exposing explicit distinct identifiers (`runtime_version = "2.1.2-t14-r1"`, `bundle_runtime_version = "2.1.0-t12"`, `transformer_impl_version = "2.1.2-t14-r1"`, `calibrator_version = "2.1.0-t10"`, `applicability_policy_version = "2.1.0-t11"`).
   - `predict_batch(..., include_research_diagnostics=True)` fails closed (`OperationalAuthorizationError`) whenever `feature_contract_verified` is False, `runtime_version != RUNTIME_IMPLEMENTATION_VERSION`, or canonical transformer checks fail.
2. **Backend Service Containment ([`resolution_prediction_service.py`](file:///Users/siddheshbirewar/Projects/Cipher-Dynamic-Dashboard-integration/backend/app/services/resolution_prediction_service.py)):**
   - Rejects unverified runtimes (`transformer_impl_version != "2.1.2-t14-r1"` or `not feature_contract_verified`) at `initialize()` (`RUNTIME_FEATURE_PARITY_UNVERIFIED`) and fails closed cleanly in `evaluate_research_preview()` (`availability_status="UNAVAILABLE"`, `reason_codes=["RUNTIME_FEATURE_PARITY_CONTAINED"]`, `supported_horizons_hours=[]`) without exposing partial/misaligned model scores or blocking the `UNAVAILABLE` operational endpoint.

---

## 2. Artifact Integrity & Non-Tampering Verification

| Protected Artifact | Required Invariant | Status (`sha256`) |
|---|---|---|
| `runtime_bundle_v2_1_t12.json` | Unchanged T12 portable bundle | Preserved (`0308984babf3edaa36b6ecf6476c64012696d422d9b60ea586e8901c22da3cdd`) |
| `t12_runtime_manifest.json` | Unchanged T12 manifest | Preserved (`6bf6b89e682872c7b98002d05524a5ac280904832f9eeaa0c51f056ac1b1e63b`) |
| `trusted_release_v2_1_t13.json` | Unchanged release metadata pin | Preserved (file `5856c036ceabbeba70de8566c4dc955adfd9cc8e5fb667b9f9f707f1ca1f9ad2`, inner `release_metadata_sha256 = 6db2b0f0ce841d3105214cb41fa83226655cc4bcd59aa1b1177475fcef35bf8c`) |
| `T14_FINAL_METRICS.json` & T14 docs | Unchanged sealed TEST evaluation record | Preserved (`T14_FINAL_METRICS.json` `664b40456ad3bdc32043d7b20ceb45f84ae4737b35997b91ef405f9854c9279c`) |

---

## 3. Security, Contract & Live Browser Checks

- **Zero Offline ML Imports in Runtime:** `assert_safe_runtime_imports(('scipy', 'sklearn', 'pyarrow', 'joblib', 'xgboost', 'dill'))` verified cleanly inside `backend/tests/` and `ml/resolution_prediction/tests/test_t13_runtime_security.py`.
- **RBAC / ABAC & Masking:** Restricted safeguarding (`404`), cross-jurisdiction (`403`), operational provenance (`OPERATIONAL_CASE_FORBIDDEN`), auditor/officer denial (`RESEARCH_PREVIEW_FORBIDDEN`), HMAC binding, `Cache-Control: no-store, private`, and strict Pydantic (`extra='forbid'`) all verified green in [`test_resolution_prediction_research_preview.py`](file:///Users/siddheshbirewar/Projects/Cipher-Dynamic-Dashboard-integration/backend/tests/test_resolution_prediction_research_preview.py).
- **Live Stack Browser Verification (`http://127.0.0.1:4175/` backed by `127.0.0.1:8095`):**
  - Authenticated as `DEV_CYBER_ADMIN` on case `CIP-DEMO-2026-0042` (`Prediction & SLA` tab).
  - Confirmed UI + HTTP response display `runtime_version = "2.1.2-t14-r1"` (`model_version = "2.1.2-t14-r1|cal=2.1.0-t10"`), operational status remains explicitly **`UNAVAILABLE`**, **0 console errors**, **0 uncaught page errors**, and **0px horizontal overflow** across desktop (`1440x900`) and mobile (`390x844`).
