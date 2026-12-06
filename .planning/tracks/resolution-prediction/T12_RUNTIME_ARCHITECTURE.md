# T12 Hybrid Resolution Engine & Portable Runtime Bundle Architecture (`2.1.0-t12`)

- **Runtime Version:** `2.1.0-t12` (`HybridResolutionEngine` in [`ml/resolution_prediction/runtime_engine.py`](../../../ml/resolution_prediction/runtime_engine.py))
- **Portable Bundle Location:** `ml/artifacts/resolution_prediction/v2_1/t12_runtime_bundle/runtime_bundle_v2_1_t12.json` (`1,568,679` bytes vs `9,035,477` bytes upstream raw JSONs — **`5.76x` size reduction**; `0` pickle/joblib files)
- **Operational Circuit Breaker:** **Strictly `UNAVAILABLE`** (`operational_predictions_enabled = False`, enforced against bypass at both bundle validation and runtime invocation)

---

## 1. Pure-JSON Portable Runtime Bundle Composition

`package_t12_runtime_bundle()` packages strictly the serving parameters needed at inference while verifying upstream SHA-256 digests across `T05`–`T11`:
1. **`T05` Feature Transformers:** `intake` (`72`-dim) and `checkpoint` (`76`-dim + landmark features) serialized metadata & SHA-256 locks.
2. **`T06` Hierarchical Empirical Fallback Strata:** `12` intake + `59` checkpoint Aalen-Johansen/KM strata (`min_stratum_support = 50`).
3. **`T08` Stripped Minimal Survival & Competing-Risk Models:** `intake` (`lognormal`, `loglogistic`, `competing_cox`) and `checkpoint` (`loglogistic`, `competing_cox`), excluding all `T07`/`T08` research/ablation/XGBoost/joblib comparators.
4. **`T10` Calibrator Bundle:** Exact `calibrator_v2_1_t10.json` survival, competing-risk, and `ipcw_cqr_log_scale` interval parameters (`0` `QuantileHGB`).
5. **`T11` Deterministic Applicability Policy:** Frozen `applicability_policy_v2_1_t11.json` + validation requirements.

---

## 2. Thread-Safe Inference Architecture & Ownership Routing

1. **Startup Tamper & Policy Verification:** `HybridResolutionEngine.from_bundle_dir()` validates manifest SHA-256 checksums, internal `bundle_sha256`, `allow_pickle_or_joblib == False`, `operational_predictions_enabled == False`, and precompiles read-only immutable NumPy coefficient & baseline-hazard arrays (`writeable = False`) for concurrent execution.
2. **Causal Gate $\to$ Ownership Pipeline:**
   - Calls `evaluate_applicability()` first on every single/batch record.
   - `UNAVAILABLE` (safeguarding domains `CHILD_PROTECTION`/`WOMEN_SAFETY`/`RESTRICTED_*`, unknown taxonomy, terminal cases, invalid inputs, landmark `> 336h`) $\to$ immediate zero-prediction abstention (`research_diagnostics = None`).
   - Missing police prior fallback (`MISSING` basis / `police_pendency_prior_pct=None`) $\to$ `HISTORICAL_MEDIAN` via `t06_aalen_johansen_stratum_prior`, explicitly tagged `is_synthetic=True, is_demo=False, is_training_eligible_operational=False, fallback_origin="SYNTHETIC_V2_TRAIN_AALEN_JOHANSEN_NOT_OPERATIONAL"`, suppressing `720h` and covariate intervals.
   - Validated survival path:
     - **Intake:** `t08_intake_lognormal_aft` (survival + `p25–p75` `identity` + `p10–p90` `ipcw_cqr_log_scale`) + `t08_intake_competing_cox`.
     - **Checkpoint (`<= 252h`):** `t08_static_conditional_loglogistic` survival + **`t08_checkpoint_dedicated_loglogistic`** intervals (`p25–p75` / `p10–p90`, suppressed if `ESS < 50` or `CYBERCRIME` low-support subcategory) + `t08_checkpoint_competing_cox`.
     - **Checkpoint (`252h < t0 <= 336h`):** Switches survival ownership to `t08_checkpoint_dedicated_loglogistic` with `LATE_LANDMARK_336H_CAUTION`.
3. **Domain + Landmark Horizon Enforcement:**
   - `2160h` $\to$ always `None`.
   - `CYBERCRIME` `720h` probabilities $\to$ always `None`; interval ceiling shrinks dynamically as `min(168h, 720h - elapsed_h)` (`e.g., 384h` ceiling, `<= 168h` domain horizon cap).
   - Non-cyber supported domains cap quantiles at `min(720h, domain_followup_ceiling - elapsed_h)`.

---

## 3. Observed Local Runtime Benchmarks (MacBook Air M4 CPU)

Measured via `cli runtime` over `200` `VAL` rows per mode (`bundle_sha256: 0b5860faa2f9b823e09eaacced0d7a28a016e27f991a042fe41f4e9db3ce5377`):

| Benchmark Metric | Observed Value |
|---|---:|
| Cold Bundle Load + Tamper Check | **`11.832 ms`** |
| Intake Single Mean / p95 Latency | **`0.5036 ms`** / **`0.7100 ms`** |
| Checkpoint Single Mean / p95 Latency | **`0.4191 ms`** / **`0.5996 ms`** |
| Intake Batch (`200` rows) Total / Per-Row | **`86.797 ms`** / **`0.4340 ms/row`** |
| Checkpoint Batch (`200` rows) Total / Per-Row | **`73.040 ms`** / **`0.3652 ms/row`** |
| Single vs Batch Max Abs Survival Diff (`30` rows/mode) | **`0.0`** |
| Competing-Risk Conservation Max Error | **`1e-10`** |
| 4-Thread Concurrent Determinism Match | **`True`** (`Exact Match`) |
