# CIPHER — T13 Verification & Pending Cross-Branch Integration Checklist

**Verification Scope:** ML Runtime Security, Zero-Offline-Import Isolation & Benchmark Verification on `feature/resolution-prediction-v2`.  
**Deferred Scope (Blocked on Cross-Branch Coordination):** Backend Alembic `0007+`, FastAPI routes, OpenAPI `types.generated.ts`, React `CaseTabPanels.tsx`, and live Playwright browser checks.

---

## 1. Verified ML Runtime Metrics (`v2_1/t12_runtime_bundle/t12_benchmark_report.json`)

- **Runtime Security Version:** `2.1.1-t13-sec` (`bundle_runtime_version = "2.1.0-t12"`)
- **Bundle Size & Compaction:** `1,568,679` B (`9,035,477` B raw upstream -> `5.76x` reduction)
- **Cold Load Time (`from_bundle_dir` + SHA-256 verification):** `12.086 ms`
- **External Release Metadata SHA-256:** `6db2b0f0ce841d3105214cb41fa83226655cc4bcd59aa1b1177475fcef35bf8c`
- **Operational Status:** `UNAVAILABLE` (`test_remained_sealed = true`, `preserved_untouched_splits = ["TEST"]`)
- **Parity & Numerical Conservation (`30` rows/mode):**
  - `single_vs_batch_max_abs_diff`: `0.0`
  - `max_competing_conservation_error`: `1e-10`
  - `concurrency_4_workers_exact_match`: `true`
- **Latency Breakdown (`macOS`, `200` rows/mode batch):**
  - **Operational Early Abstention:** intake `p50 = 0.143 ms`, `p95 = 0.1592 ms`; checkpoint `p50 = 0.1433 ms`, `p95 = 0.1533 ms`
  - **Authorized Synthetic Full Inference (Single):** intake `p50 = 0.569 ms`, `p95 = 0.6303 ms` (`mean = 0.4422 ms`); checkpoint `p50 = 0.563 ms`, `p95 = 0.6108 ms` (`mean = 0.4304 ms`)
  - **Authorized Synthetic Batch (`n = 200`):** intake `89.164 ms` (`0.4458 ms/row`); checkpoint `73.406 ms` (`0.367 ms/row`)
  - **Subcomponent `p50`:** feature transform `0.0676 ms`, competing risks `0.3047 ms`, serialization `0.0094 ms`

---

## 2. Clean Subprocess Import Isolation Check (`test_t13_runtime_security.py`)

Verified in an isolated clean Python subprocess loading `HybridResolutionEngine.from_bundle_dir` + external release verification + executing `predict_single`:
- `assert_safe_runtime_imports(('scipy', 'sklearn', 'pyarrow', 'joblib', 'xgboost', 'dill'))` -> **PASSED** (`0` offline heavy dependencies imported).
- `RuntimeFeatureTransformer` vs `LifecycleFeatureTransformer` bit-for-bit array and diagnostic parity across all `5` ablations -> **PASSED**.

---

## 3. Mandatory Post-Merge Full-Stack Verification Checklist (Currently Blocked)

Execute after merging `origin/feature/case-dashboard` (`bf4be17`) + approving shared contracts:
1. Run `backend` pytest suite (`authz`, causal `t0` evidence snapshot invariance, restricted safeguarding `UNAVAILABLE`/`404` checks, `/research-preview` HMAC/environment gate tests).
2. Regenerate & diff `shared/openapi/openapi.json` and `frontend/src/shared/api/types.generated.ts`.
3. Run `frontend` Vitest (`npm test`), TypeScript (`tsc --noEmit`), and Vite production build (`npm run build`).
4. Run headless browser / Playwright verification on `Prediction & SLA` tab (`UNAVAILABLE` operational state, safeguarding scrubbing, and synthetic-only research preview separation).
