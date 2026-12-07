# T14-R1 Remediation Plan — Critical Runtime Feature Transformation Defect

- **Milestone:** `T14-R1` (`fix(ml): restore canonical runtime feature ordering and verify offline parity`)
- **Branch:** `feature/case-prediction-integration` (baseline `4f9dda93cca462c0364953eb30fd7e8c29e34e9f`)
- **Authorizing Evidence:** T14 Track B validation ([`T14_RUNTIME_VALIDATION_REPORT.md`](./T14_RUNTIME_VALIDATION_REPORT.md)) identified `Gate A = FAIL` due to `RuntimeFeatureTransformer` index misalignment (`0.532347` intake / `0.544817` checkpoint survival delta).

---

## 1. Strict Governance & Scope Boundaries

1. **Zero `TEST` Re-Access:** Sealed `*_test_*.parquet` files are strictly off-limits throughout `T14-R1`; all verification uses `TRAIN`, `CAL`, `VAL`, packaged bundle integrity checks, and synthetic runtime unit/E2E fixtures.
2. **Historical T14 Record Immutable:** Original T14 evaluation artifacts (`T14_FINAL_EVALUATION_PROTOCOL.md`, `T14_FINAL_METRICS.json`, `T14_RUNTIME_VALIDATION_REPORT.md`, `T14_TEST_EVALUATION_REPORT.md`, `T14-SUMMARY.md`) remain byte-identical with `Gate A = FAIL` permanently preserved.
3. **Zero Model or Parameter Changes:** Do not retrain models or alter `T04` partitions, `T05` statistics, `T06–T08` model weights, `T10` calibrators, `T11` thresholds, checkpoint `252h` ownership routing, or `runtime_bundle_v2_1_t12.json` (`2.1.0-t12`).
4. **Distinct Runtime Implementation Version:** Introduce runtime implementation version `"2.1.2-t14-r1"` (`T14_R1_RUNTIME_VERSION` & `RUNTIME_TRANSFORMER_IMPL_VERSION`) while keeping `bundle_runtime_version = "2.1.0-t12"`, `calibrator_version = "2.1.0-t10"`, and `applicability_policy_version = "2.1.0-t11"` explicitly distinguishable.
5. **Operational & Safeguarding Invariants:** Keep `operational_predictions_enabled = False`, `ResolutionPredictionContract` strictly `UNAVAILABLE` (`sla_breach_probability = null`), and `CHILD_PROTECTION` / `WOMEN_SAFETY` / `RESTRICTED_*` hard-blocked (`404` / `UNAVAILABLE`).

---

## 2. Workstreams Executed

1. **Containment Gate:** Enforce `feature_contract_verified == True` and `transformer_impl_version == "2.1.2-t14-r1"` checks at both `HybridResolutionEngine.predict_batch(..., include_research_diagnostics=True)` and `ResolutionPredictionService` startup + inference, failing closed without affecting the `UNAVAILABLE` operational endpoint.
2. **Canonical Feature Indexing Fix:** Refactor `RuntimeFeatureTransformer` (`ml/resolution_prediction/runtime_transforms.py`) so every categorical one-hot feature (`{col}__{cat}`) and numeric/indicator feature resolves strictly from `output_feature_names` (`name_to_idx`), invariant to dictionary key ordering (`sort_keys=True` / arbitrary shuffles), with strict uniqueness, completeness, sentinel, positive finite std, and non-finite output guards.
3. **Multi-Stage Parity Verification (`TRAIN`, `CAL`, `VAL` Only):** Verify `0.0` exact float64 equality against `LifecycleFeatureTransformer` and frozen feature parquets across all ablations, plus `<= 1e-12` offline-to-runtime survival, competing-risk, Aalen-Johansen fallback, single-vs-batch, and uncertainty interval parity.
4. **Full-Stack Regression, Browser Verification & Documentation:** Add targeted ML/backend regression suites, verify ML/backend/frontend CI suites, verify live `research-preview` rendering at desktop (`1440x900`) and mobile (`390x844`), and publish T14-R1 reports cleanly.
