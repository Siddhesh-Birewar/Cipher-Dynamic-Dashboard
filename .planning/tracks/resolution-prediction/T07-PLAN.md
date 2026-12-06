# T07 Plan — Gradient Boosted & Censored Regression Experiments

- **Prerequisite:** T06 accepted (`2.1.0-t06` baseline JSON bundles & `VAL` report; `CAL` and `TEST` untouched).
- **Goal:** Evaluate non-linear gradient-boosted regression and horizon breach classifiers trained strictly on `TRAIN` with IPCW sample weights, comparing directly against T06 statistical baselines on `VAL`.

## Scope & Tasks

1. **Isolated Dependency Management:**
   - Add `scikit-learn` (for `HistGradientBoostingRegressor` / `HistGradientBoostingClassifier` supporting native `sample_weight`, NaNs/categoricals, and pinned versions) and/or `lightgbm` inside `ml/resolution_prediction/pyproject.toml` and lock `uv.lock` cleanly without affecting dashboard or global environments.
2. **Non-Linear IPCW Duration & Horizon Models (`TRAIN` Only; `VAL` Holdout):**
   - Fit IPCW-weighted GBDT `log1p(duration)` regressors and quantile GBDT regressors (`p25`, `p50`, `p75`) plus IPCW-weighted GBDT classifiers across supported horizons (`24h`, `72h`, `168h`, `720h`) in both `intake` and `checkpoint` modes.
   - Tune hyperparameters strictly via `5`-fold `case_group_id`-grouped CV inside `TRAIN` (`CAL` and `TEST` remain sealed).
3. **Evaluation & Ablation Comparison on `VAL`:**
   - Evaluate strictly on `VAL` using the exact T06 metric harness (Uno's IPCW C-index, IPCW `log1p`-MAE, IPCW Brier/BSS, IPCW AUROC, and subgroup error breakdown across domains/severities).
   - Compare non-linear GBDT lift vs T06 KM/Ridge/Logistic across feature ablations (`full`, `no_geography`, `no_severity`, `no_pendency_priors`).
4. **Gates & Documentation:**
   - Preserve explicit `UNSUPPORTED` `2160h` and safeguarding `UNAVAILABLE` abstention gates.
   - Commit verified tests, ML CI updates, `T07_GBDT_REPORT.md`, and `T07-SUMMARY.md`; do not skip into `T08` or touch `CAL`/`TEST` before authorization.
