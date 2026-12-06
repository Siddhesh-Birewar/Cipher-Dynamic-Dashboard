# T13 Summary — Coordinated Runtime Security Hardening & Cross-Branch Coordination Boundary

**Branch:** `feature/resolution-prediction-v2` (from T12 verified baseline `4a061af`)  
**Milestone Outcome:** **`PARTIAL` / `BLOCKED` AT MANDATORY CROSS-BRANCH & SHARED-CONTRACT COORDINATION BOUNDARY**

---

## 1. Why Backend / Frontend / OpenAPI Edits Stopped at the Coordination Boundary

Audit of repository branches and migrations established that modifying `backend/`, `frontend/`, or `shared/` directly inside `feature/resolution-prediction-v2` violates teammate coordination rules:
1. **`origin/feature/case-dashboard` (`bf4be17`) is 10 commits ahead of `02f4cf7`**, owning **B00–B05** (`77` files changed across `backend/`, `frontend/`, `shared/`, Alembic `0003_case_intake_records.py` .. `0006_case_location_intelligence.py`, `15` tables) and stopped cleanly at its **B05 Shared-Contract Checkpoint** (`0007_case_historical_duplicates` pending team approval prior to B06).
2. **`feature/resolution-prediction-v2` (`4a061af`) has `0` commits ahead of `02f4cf7` in `backend/`, `frontend/`, and `shared/`**: it lacks B00–B05 schemas, `CaseLocationRecordModel`, `EvidenceAttachment`, `authz.py`, and `CaseTabPanels.tsx` Tab 5.
3. **`shared/openapi/openapi.json` (`30` paths / `33` ops) & Alembic sequence:** Extending `ResolutionPredictionContract`, adding a dev/research `/research-preview` route, or adding any prediction migration requires first merging `origin/feature/case-dashboard` (`bf4be17`) and approving shared contract updates.

Accordingly, **zero lines** were modified in `backend/`, `frontend/`, `shared/`, `data-and-lifecycle/`, or `.github/workflows/ci.yml`.

---

## 2. Completed Safe ML Runtime Security & Documentation Deliverables

1. **Runtime Security Hardening (`ml/resolution_prediction/runtime_engine.py`, `applicability.py`, `runtime_transforms.py` — `2.1.1-t13-sec`):**
   - `include_research_diagnostics: bool = False` default and `OperationalAuthorizationError` on operational override attempts or `"OPERATIONAL"` `record_provenance`.
   - HMAC-SHA256 server-minted `ResearchPreviewAuthorization` (`mint_server_research_authorization`, `verify_server_research_authorization`) rejecting `prod` and client-forged tokens.
   - Safeguarding scrubbing (`SAFEGUARDING_DOMAIN_EXCLUDED`) in `OperationalContractOutput` and zero-PII/zero-research `sanitize_operational_log_record`.
   - External trusted release verification (`export_trusted_release_metadata`, `t13_release/trusted_release_v2_1_t13.json`) strictly outside `bundle_dir`.
   - Strict JSON parsing (`_strict_json_loads` rejecting duplicate keys & `NaN`/`Infinity`) and path/suffix traversal guards (`_validate_safe_bundle_dir`).
   - Extracted `ml/resolution_prediction/runtime_transforms.py` (`RuntimeFeatureTransformer`, `StratumCurveRecord`, `lookup_stratum_curve`, `CAUSE_CODE_TO_NAME`) and lazy-scoped offline audit imports in `applicability.py` + stdlib `_ndtr_array` / `_norm_ppf_scalar`, eliminating all `scipy`, `sklearn`, `pyarrow`, `joblib`, `xgboost`, and `dill` transitive imports during online inference.
2. **Planning & Coordination Artifacts (`.planning/tracks/resolution-prediction/`):**
   - [`T13_INTEGRATION_AUDIT.md`](./T13_INTEGRATION_AUDIT.md)
   - [`T13_API_CONTRACT.md`](./T13_API_CONTRACT.md)
   - [`T13_SECURITY_REPORT.md`](./T13_SECURITY_REPORT.md)
   - [`T13_DEVELOPER_SETUP.md`](./T13_DEVELOPER_SETUP.md)
   - [`T13_E2E_VERIFICATION.md`](./T13_E2E_VERIFICATION.md)
   - [`T14-PLAN.md`](./T14-PLAN.md) (strictly prerequisite-gated on T13 coordinated merge completion)
3. **Verification Results (`feature/resolution-prediction-v2`):**
   - `uv lock --check`: **22 packages**, valid.
   - `uv run ruff format --check .` & `uv run ruff check .`: **33 files clean, All checks passed.**
   - `PYTHONPATH=../.. uv run pytest -v`: **`56 passed in 40.91s`** (including clean subprocess zero-heavy-import check and bit-for-bit `RuntimeFeatureTransformer` parity across all 5 ablations).
   - Local `v2_1` runtime benchmark (`cli runtime`): `runtime_bundle_v2_1_t12.json` = `1,568,679` B (`5.76x` reduction), cold load `12.086 ms`, operational early-abstention p50 `0.143 ms` (`intake`) / `0.1433 ms` (`checkpoint`), authorized synthetic single p50 `0.569 ms` / `0.563 ms`, `0.0` single/batch survival diff, `1e-10` competing conservation error, and `test_remained_sealed = true`.

---

## 3. Exact Unblocking Action Needed Next

Approve cross-branch merge coordination combining `origin/feature/case-dashboard` (`bf4be17`, B00–B05) with `feature/resolution-prediction-v2` plus [`T13_API_CONTRACT.md`](./T13_API_CONTRACT.md) and Alembic `0007+` ordering before wiring FastAPI routes, OpenAPI schema regeneration, and the React `Prediction & SLA` tab (and **before** beginning `T14`).
