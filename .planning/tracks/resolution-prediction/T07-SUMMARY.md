# T07 Summary — Nonlinear ML, Gradient Boosting and Censor-Aware Regression Experiments

- **Branch & Environment:** `feature/resolution-prediction-v2` (`ml/resolution_prediction/`, isolated `uv`, Python `3.12`, pinned `scikit-learn==1.7.2`, `xgboost==3.0.5`, `scipy==1.18.1`, `joblib==1.6.0` in `uv.lock`; zero modifications to global/dashboard envs, V1/`data-and-lifecycle/`, `v2_1/baseline/`, `v2_1/features/`, `v2_1/baselines/`, or frozen taxonomy).
- **Partition Integrity:** `splits_loaded = ["TRAIN", "VAL"]`; `CAL` (`3,750`/`2,566`) and `TEST` (`3,750`/`2,519`) remained sealed (`cal_and_test_untouched = true`).

## Delivered Code, CLI, CI & Artifacts

1. **Nonlinear Experiments Module ([`ml/resolution_prediction/nonlinear.py`](../../../ml/resolution_prediction/nonlinear.py), `2.1.0-t07`):**
   - Evaluates **RandomForest**, **HistGradientBoosting** (`early_stopping=False`), **XGBoost** (`tree_method="hist"`, native `.json` serialization), and **Quantile Gradient Boosting** (`p25`, `p50`, `p75`) with IPCW weighting on `TRAIN` (`5`-fold `case_group_id`-grouped CV) and `VAL` evaluation across staged ablations (`full` & `no_geography` for all families; `no_severity`, `no_pendency_priors`, `minimal_taxonomy_only` for `HGB` & `XGB`).
   - Adds causal forward-chaining temporal check inside `TRAIN`, `200`-cluster bootstrap CIs vs T06, trapezoidal IBS, cross-horizon monotonicity audit, uncalibrated quantile crossing/width/censor-aware checks, `VAL` subgroup breakdown + isolated safeguarding research evaluation (`UNAVAILABLE` operationally), and independent evaluation on the `4` stress scenarios.
   - Exported `132` versioned model artifacts (`39,062,735` B total) + `t07_model_manifest.json` + `t07_val_evaluation_report.json` under `ml/artifacts/resolution_prediction/v2_1/t07_models/`.
2. **CLI, CI & Verification ([`cli.py`](../../../ml/resolution_prediction/cli.py), [`ml-resolution-prediction.yml`](../../../.github/workflows/ml-resolution-prediction.yml), [`test_t07_nonlinear_models.py`](../../../ml/resolution_prediction/tests/test_t07_nonlinear_models.py)):**
   - Added `nonlinear` CLI subcommand (`--quick` CI smoke flag) and `3` comprehensive T07 tests (`36 passed` total).

## Key Findings (`VAL` & Stress Audits)

- **Linear Parity vs Tree Ensembles:** `XGBoost` slightly edges `T06 Ridge` in duration ranking (`0.7050` vs `0.7034` intake Uno C; `0.6685` vs `0.6666` checkpoint Uno C), but `200`-cluster bootstrap 95% CIs straddle zero (`[-0.0010, +0.0040]` intake), while `T06 Logistic` stays competitive/ahead on `168h` AUROC (`0.7406` vs `0.7372`). Thus tree complexity alone is **not** justified for replacing linear models on additive covariates, though **`XGBoost` (native JSON, `~2 ms` inference, `0.0%` monotonicity violations) + `Quantile HGB` (`0.0%–0.08%` crossing)** earn retention into `T08/T09` alongside true survival models.
- **Documentation Written:** [`T07_GBDT_REPORT.md`](./T07_GBDT_REPORT.md), [`T07_MODEL_COMPARISON.md`](./T07_MODEL_COMPARISON.md), [`T08-PLAN.md`](./T08-PLAN.md), and updated `STATE.md` / `ROADMAP_T00_T14.md`.

**Stop Status:** T07 complete; `T08` survival modeling awaits authorization.
