# T06 Plan — Empirical & Statistical Baseline Models

- **Prerequisite:** T05 accepted (`2.1.0-t05` JSON transformers and `v2_1/features/` split Parquet matrices).
- **Goal:** Establish transparent, leak-free empirical and linear statistical baselines in both `intake` and `checkpoint` modes before training gradient-boosted (`T07`) or full parametric/semi-parametric survival models (`T08`).

## Scope & Tasks

1. **Dependencies & Environment:**
   - Evaluate whether pure `numpy`/`scipy`/closed-form solvers or `scikit-learn` inside `ml/resolution_prediction/pyproject.toml` are needed; lock dependencies cleanly in `uv.lock` without touching global/dashboard environments.
2. **Empirical Non-Parametric Baselines (Fitted Strictly on `TRAIN`):**
   - Hierarchical Kaplan-Meier & Aalen-Johansen medians / quantiles (`p25`, `p50`, `p75`) and discrete horizon probabilities (`24h`, `72h`, `168h`, `720h` where `horizon_supported=True`), stratified by `(domain_id, category_id)` with deterministic fallback to `domain_id` and global `TRAIN` when cell support `< N_min`.
   - Separate `checkpoint` conditional residual estimators conditioned on `(domain_id, category_id)` and landmark time $t_0$.
3. **Linear / Penalized IPCW Statistical Baselines (`TRAIN` Only; `VAL`/`CAL` Untouched):**
   - Weighted Ridge regression (and/or IPCW-weighted Logistic Regression per supported horizon `closure_{h}h` and `residual_{h}h`), trained strictly on `TRAIN` matrices using `ipcw_substantive_event_weight` / `landmark_cond_ipcw_event_weight` and evaluating across feature ablation masks (`full`, `no_geography`, `no_severity`, `no_pendency_priors`, `minimal_taxonomy_only`).
   - Strictly exclude unsupported safeguarding (`CHILD_PROTECTION`) rows from supported metric claims and evaluate honest unsupported handling separately.
4. **Validation & Exit Gates:**
   - Evaluate strictly on `VAL` (keep `CAL` reserved for `T10` conformal/probability calibration and `TEST` locked until `T09`/`T14`), computing Uno-style/IPCW C-index, horizon Brier score, and AUROC with deterministic CI tests.
   - Produce `T06_BASELINE_REPORT.md` and `T06-SUMMARY.md` without skipping straight to `T07`/`T08`.
