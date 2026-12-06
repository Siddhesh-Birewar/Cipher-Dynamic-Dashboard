# T09 Plan — Multi-Metric & Sensitivity Model Comparison

- **Prerequisite:** T08 accepted (`2.1.0-t08` manifest, `T08_MODEL_COMPARISON.md`, `CAL` and `TEST` sealed).
- **Goal:** Conduct systematic, pre-registered multi-metric & generator-sensitivity comparison across the retained shortlist (`T06` Ridge/Logistic/AJ, `T07` XGBoost/QuantileHGB, `T08` LogNormal/Weibull/LogLogistic AFT, Cox PH, XGB Cox, and Competing-Risk Cox) strictly on `VAL` + stress scenarios, producing an objective complexity-vs-accuracy Pareto selection rationale prior to `T10` `CAL` calibration.

## Scope & Tasks

1. **Unified Cross-Phase Evaluation Harness (`VAL` Only; `CAL` & `TEST` Sealed):**
   - Load identical `VAL` cohorts (`intake` `1,852`, `checkpoint` `1,227`) across T06, T07, and T08 portable model artifacts without retraining or tuning hyperparameters on `VAL`.
   - Enforce strict estimand alignment: separate **cause-specific duration/horizon benchmarks** from **observable competing-risk CIF benchmarks**.
2. **Multi-Metric Tradeoff & Sensitivity Matrix:**
   - Compare discrimination (Uno IPCW C at `168h` / `720h`, time-dependent AUROC), calibration-free & probability accuracy (`IBS`, horizon Brier/BSS/LogLoss), quantile reliability/availability, inference latency (`ms`), artifact footprint (`KB`), and paired cluster-bootstrap differences across all candidate models.
   - Perform generator-sensitivity sweeps across the `4` stress scenarios (`baseline_non_informative`, `heavy_tail_mixture`, `missing_priors_stress`, `surge_censoring_shift`) + landmark age buckets (`6..336h`) + missing-prior robustness.
3. **Candidate Shortlist Freeze for `T10` Calibration:**
   - Rank candidates explicitly along accuracy, calibration readiness, competing-risk fidelity, deployment footprint (zero-pickle portable JSON), and interpretability without leaking into `CAL` or `TEST`!
   - Produce `T09_COMPARISON_AND_SENSITIVITY_REPORT.md` and `T09-SUMMARY.md` stopping cleanly before `T10`.
