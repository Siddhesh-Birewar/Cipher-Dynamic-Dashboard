# T06 Summary — Empirical & Statistical Baseline Models

- **Branch & Environment:** `feature/resolution-prediction-v2` in `~/Projects/Cipher-Dynamic-Dashboard-respred-v2` (`ml/resolution_prediction/`, isolated `uv`, Python `3.12`, pure `numpy`/`pyarrow`/`pydantic`, `15` locked packages, zero `pickle`, zero changes to V1/`data-and-lifecycle/`, frozen taxonomy, `ci.yml`, or dashboard branches).
- **Split Integrity Enforced:** Loaded strictly `["TRAIN", "VAL"]`; `CAL` and `TEST` remained **100% untouched** (`_load_split_data` blocks `"CAL"` and `"TEST"` via `BaselineArtifactError`).

## Delivered Code, CLI, CI & Tests

1. **Baselines Module ([`ml/resolution_prediction/baselines.py`](../../../ml/resolution_prediction/baselines.py), `2.1.0-t06`):**
   - `verify_and_load_feature_artifacts()`: validates `TRAIN`/`VAL` Parquet & transformer SHA-256 digests and parity flags before training.
   - `fit_hierarchical_nonparametric_baselines()` & `lookup_stratum_curve()`: reuses `eda.compute_kaplan_meier_and_nelson_aalen()` and `eda.compute_aalen_johansen_cif()` strictly on supported `TRAIN` rows (`12` intake strata; `59` checkpoint landmark strata with `MIN_STRATUM_SUPPORT = 50` hierarchical fallback).
   - Exact closed-form weighted Ridge (`log1p(duration)`) and damped Newton-IRLS L2 Logistic Regression (`max_abs_grad <= 8e-10`) across all `5` feature ablations (`full`, `no_geography`, `no_severity`, `no_pendency_priors`, `minimal_taxonomy_only`), with `alpha` tuned strictly via `5`-fold `case_group_id`-grouped CV inside `TRAIN`.
   - Separate `intake` and conditional `checkpoint` evaluation on `VAL` computing Uno's IPCW C-index, Harrell's C-index, IPCW MAE/`log1p`-MAE, per-horizon IPCW Brier/BSS/Log-Loss/AUROC, Aalen-Johansen out-of-sample CIF calibration, explicit horizon support gating (`intake` `2160h` unsupported), and safeguarding abstention audit (`UNAVAILABLE`).
2. **CLI & CI Integration:**
   - Added `baselines` subcommand in [`ml/resolution_prediction/cli.py`](../../../ml/resolution_prediction/cli.py).
   - Extended [`.github/workflows/ml-resolution-prediction.yml`](../../../.github/workflows/ml-resolution-prediction.yml) to exercise `cli baselines` on `/tmp/cipher_v2_1_ci_cohort`.
3. **Verification Suite ([`ml/resolution_prediction/tests/test_t06_baselines.py`](../../../ml/resolution_prediction/tests/test_t06_baselines.py)):**
   - Added `4` tests verifying exact IPCW C-index & weighted tie-aware AUROC math, weighted Ridge KKT & Logistic IRLS convergence (`<= 1e-7`), hierarchical fallback + `CAL`/`TEST` load rejection, and end-to-end pipeline + JSON SHA-256 tamper protection + safeguarding `UNAVAILABLE` enforcement (`33 passed` total).

## Key `VAL` Evaluation Highlights

- **Intake (`1,852` supported; `648` safeguarding abstained):** KM `p50` Uno C `0.6241` $\to$ Ridge `full` **`0.7030`** (`no_geography`: **`0.7031`**); `168h` KM AUROC `0.6387` $\to$ Logistic `full` **`0.7406`** (`BSS +0.1712`).
- **Checkpoint (`1,227` supported; `440` safeguarding abstained):** KM `p50` Uno C `0.6059` $\to$ Ridge `full` **`0.6659`** (`no_geography`: **`0.6670`**); `24h` / `72h` / `168h` / `720h` Logistic `full` AUROC **`0.8019`** / **`0.7227`** / **`0.6809`** / **`0.7608`**.
- **Documentation Written:** [`T06_BASELINE_REPORT.md`](./T06_BASELINE_REPORT.md), [`T07-PLAN.md`](./T07-PLAN.md), and updated `STATE.md` / `ROADMAP_T00_T14.md`.

**Stop Status:** T06 complete; `T07` awaits authorization.
