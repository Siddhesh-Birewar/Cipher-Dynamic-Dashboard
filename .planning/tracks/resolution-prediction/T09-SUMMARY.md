# T09 Summary — Unified Model Comparison, Sensitivity Analysis & Candidate Selection

- **Version & Scope:** `2.1.0-t09` ([`comparison.py`](../../../ml/resolution_prediction/comparison.py), `compare` CLI, `.github/workflows/ml-resolution-prediction.yml`).
- **Zero-Retraining & Seal Verification:** Reloaded all `12` retained candidate families from SHA-256-verified `T06`/`T07`/`T08` artifacts (`splits_loaded = ["VAL"]`; `CAL` and `TEST` sealed, `cal_and_test_untouched = true`; operational serving strictly `UNAVAILABLE`).

## Delivered Documents & Reconciled Findings

1. **Cross-Phase IBS Resolution ([`T09_CORRECTED_METRIC_COMPARISON.md`](./T09_CORRECTED_METRIC_COMPARISON.md)):**
   - Proved that `T08_MODEL_COMPARISON.md` mixed unweighted 3-pt means (`KM 0.1173`, `Logit 0.1059`) with miscomputed footnote numbers (`0.1463` / `0.1266`). Recomputing with shared trapezoidal `compute_integrated_brier_score` (`24–168h`) yields **`KM = 0.133715`** and **`T06 Logistic = 0.120851`** (`0.138940` / `0.125520` on common `n = 1,464` intersection), virtually matching `T08 LogNormal AFT` (`0.120588`).
2. **Pre-Registered Protocol & Separate Estimand Tracks ([`MODEL_SELECTION_PROTOCOL.md`](./MODEL_SELECTION_PROTOCOL.md)):**
   - Separated **6 distinct evaluation tracks** (`Track A` point duration, `Track B` cause-specific survival/horizon probabilities, `Track C/D` observable competing-risk CIFs + conservation `<= 7.77e-15`, `Track E` conditional remaining survival vs static intake ratio, `Track F` pre-calibration quantile availability/extrapolation audit). Clearly documented that horizon breach probabilities are closure/residual thresholds, **not statutory SLA breaches**.
3. **Sensitivity, `B = 500` Bootstrap, Subgroups & Latency ([`T09_COMPARISON_AND_SENSITIVITY_REPORT.md`](./T09_COMPARISON_AND_SENSITIVITY_REPORT.md)):**
   - Verified `B = 500` paired cluster bootstrap across `1,709` intake and `1,158` checkpoint clusters; `missing_priors_stress` caused the sharpest degradation (`-0.092` to `-0.097` Uno C); dropping state OHE (`no_geography`) slightly improved `IBS` (`0.1204` `LogNormal`, `0.1214` `Cox PH`) because macro priors absorb regional variance.
   - Measured consistent MacBook Air M4 latencies (`0.102 ms` feature transform single case, **`0.133 ms` E2E single `LogNormal AFT`** vs `25.7 ms` `.joblib` `Quantile HGB`).
   - Verified `0` leakage across `648` intake and `440` checkpoint `VAL` safeguarding rows (`CHILD_PROTECTION`, `WOMEN_SAFETY` = `UNAVAILABLE`).
4. **Frozen `T10` Calibration Decision ([`T09_MODEL_SELECTION_DECISION.md`](./T09_MODEL_SELECTION_DECISION.md), [`T10-PLAN.md`](./T10-PLAN.md)):**
   - **Intake Cause-Specific Survival:** **`LogNormal AFT`** (Tier-1 pure JSON, `0.1206 IBS`, `0` violations) + `Cox PH` non-PH comparator.
   - **Conditional Checkpoint Survival:** Evaluate static intake conditional `LogLogistic`/`LogNormal` vs dedicated Tier-1 `LogLogistic`/`Weibull`/`Cox PH` on `CAL`.
   - **Observable Competing-Risk Exit CIF:** **`Competing-Risk Cox`** (Tier-1 JSON, `7.77e-15` conservation, `sub-2pp VAL AJ` error) + `Aalen-Johansen` fallback.
   - **Point / Research Benchmarks:** `Ridge` (Tier-1), `XGBoost` (Tier-2 native JSON), `Quantile HGB` (`p25/p50/p75` `.joblib` research comparator only; **rejected for serving**).
   - **Verification Suite ([`test_t09_unified_comparison.py`](../../../ml/resolution_prediction/tests/test_t09_unified_comparison.py)):** Added targeted common-grid IBS, matrix-bootstrap parity, Pareto determinism, quantile support, tamper rejection, and `CAL`/`TEST` seal tests.

**Stop Status:** T09 complete; **`T10` calibration awaits authorization.**
