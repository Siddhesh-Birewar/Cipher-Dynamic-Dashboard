# CIPHER Resolution Prediction V2 — T07 Nonlinear & Gradient-Boosted Experiments (`2.1.0-t07`)

- **Branch & Environment:** `feature/resolution-prediction-v2` (`ml/resolution_prediction/`, `uv`, Python `3.12`, `scikit-learn==1.7.2`, `xgboost==3.0.5`, `scipy==1.18.1`, `joblib==1.6.0`, `numpy==2.5.5`, `pyarrow==20.0.0`, `pydantic==2.14.4`; `22` locked packages in `uv.lock`; zero global/dashboard changes; `T07_TRAINING_SEED = 202607`, `n_jobs = 4` on Apple Silicon M4 24 GB).
- **Split & Eligibility Discipline:** Trained strictly on `TRAIN` (`15,000` intake / `10,197` checkpoint snapshots; `7,727` / `5,386` supported substantive resolutions), evaluated strictly on `VAL` (`CAL` and `TEST` remained **100% sealed**, `cal_and_test_untouched = true`). All evaluation results apply strictly to **synthetic experimental data** (`is_synthetic = true`, `is_training_eligible_operational = false`).

## 1. Pre-Training Statistical Audit & Estimand Boundaries

- **IPCW Weighting Verified:**
  - Intake regression fits strictly on `event_observed == True` (`SUBSTANTIVE_VERIFIED_RESOLUTION`) weighted by $1/\hat{G}_{\text{TRAIN}}(\tilde{T}_i^- \mid d_i)$, estimating $E[\log(1+T) \mid X, J=\text{substantive}]$ rather than an unconditional population mean/median across competing exits.
  - Checkpoint regression fits strictly on residual durations $(T - t_0)$ with landmark-conditional censoring ratio weights $1/\hat{G}_{\text{TRAIN}}(Y^- \mid C > t_0, d_i)$.
  - Fixed-horizon classifiers (`24h`, `72h`, `168h`, `720h`) weight valid `(MET, BREACHED)` rows by $1/\hat{G}(\min(\tilde{T}_i, h)^-)$, estimating **cause-specific non-resolution probability** $P(\text{not substantively closed by } h \mid \text{no competing exit before } h, X)$ without SMOTE/oversampling distortion. Intake `2160h` remains **UNSUPPORTED** (`0` valid TRAIN rows).
- **No Early-Stopping Leakage:** `HistGradientBoosting` sets `early_stopping=False`; complexity (`max_iter`, `max_leaf_nodes`, `min_samples_leaf`, `l2_regularization`) is tuned solely via `5`-fold `case_group_id`-grouped CV inside `TRAIN`.

## 2. Candidate Families, Hyperparameters & Timings (`full` Feature Set)

### Duration Regressors (`log1p(hours)`)

| Mode | Family | Selected Hyperparameters (`TRAIN` 5-Fold Group CV) | Train Time (s) | Inf Time (ms / `ms/1k`) | Artifact Format & Size |
|---|---|---|---:|---:|---|
| **Intake** | `RandomForest` (`rf`) | `n_estimators=160, max_depth=12, min_samples_leaf=8, max_features='sqrt'` | `0.1467` | `27.17` (`14.67`) | `joblib` (`1,950,029` B) |
| **Intake** | `HistGradientBoosting` (`hgb`) | `max_iter=100, lr=0.05, max_leaf_nodes=15, min_samples_leaf=30, l2=1.0` | `0.7817` | `7.44` (`4.02`) | `joblib` (`66,330` B) |
| **Intake** | `XGBoost` (`xgb`) | `n_estimators=120, lr=0.05, max_depth=3, min_child_weight=15, reg_lambda=5, ss=0.85, cs=0.85` | `0.1270` | **`2.15` (`1.16`)** | **Native JSON** (`144,384` B) |
| **Intake** | `QuantileHGB` (`p25,p50,p75`) | `max_iter=120, lr=0.05, max_leaf_nodes=15, min_samples_leaf=30, l2=1.0` | `3.15–7.44` | `—` | `joblib` (`~150 KB` total) |
| **Checkpoint** | `RandomForest` (`rf`) | `n_estimators=160, max_depth=12, min_samples_leaf=8, max_features='sqrt'` | `0.1279` | `26.27` (`21.41`) | `joblib` |
| **Checkpoint** | `HistGradientBoosting` (`hgb`) | `max_iter=100, lr=0.05, max_leaf_nodes=15, min_samples_leaf=30, l2=1.0` | `0.7366` | `9.25` (`7.54`) | `joblib` |
| **Checkpoint** | `XGBoost` (`xgb`) | `n_estimators=120, lr=0.05, max_depth=3, min_child_weight=15, reg_lambda=5, ss=0.85, cs=0.85` | **`0.0692`** | **`1.69` (`1.38`)** | **Native JSON** |

*(Total exported across both modes & staged ablations: `132` artifacts totaling `39,062,735` B — `rf`: `28,075,979` B, `xgb`: `7,129,422` B, `hgb`: `2,915,514` B, `quantile_hgb`: `941,820` B.)*

## 3. Fixed-Horizon Diagnostics, Imbalance & Monotonicity (`VAL`, `full`)

| Mode & Horizon | `n_eval` (`+`/`-`) | ESS | `RF` AUROC / BSS | `HGB` AUROC / BSS | `XGB` AUROC / BSS | `XGB` Prob `p50` |
|---|---:|---:|---:|---:|---:|---:|
| `intake` **`24h`** | `1,783` (`1759`/`24`) | `1,782.92` | **`0.7342`** (`+0.0061`) | `0.6890` (`-0.0169`) | `0.7323` (`-0.0126`) | `0.9959` |
| `intake` **`72h`** | `1,623` (`1404`/`219`) | `1,621.52` | `0.7463` (`+0.0987`) | `0.7530` (`+0.1029`) | **`0.7611`** (`+0.1089`) | `0.9127` |
| `intake` **`168h`** | `1,464` (`830`/`634`) | `1,454.59` | `0.7344` (`+0.1585`) | `0.7366` (`+0.1655`) | **`0.7372`** (`+0.1654`) | `0.5965` |
| `intake` **`720h`**\* | `740` (`81`/`659`) | `708.23` | `0.7553` (`+0.0811`) | `0.7407` (`+0.0797`) | **`0.7574`** (`+0.1018`) | `0.0844` |
| `checkpoint` **`24h`** | `1,192` (`1122`/`70`) | `1,191.79` | `0.7605` (`+0.0406`) | `0.7556` (`+0.0393`) | **`0.7747`** (`+0.0494`) | `0.9583` |
| `checkpoint` **`72h`** | `1,094` (`877`/`217`) | `1,092.35` | `0.6906` (`+0.0692`) | `0.7148` (`+0.0888`) | **`0.7191`** (`+0.0922`) | `0.8170` |
| `checkpoint` **`168h`** | `1,001` (`505`/`496`) | `991.34` | `0.6721` (`+0.0856`) | `0.6700` (`+0.0841`) | **`0.6769`** (`+0.0938`) | `0.5519` |
| `checkpoint` **`720h`**\* | `566` (`59`/`507`) | `532.96` | `0.7347` (`+0.0771`) | `0.7387` (`+0.0892`) | **`0.7543`** (`+0.1062`) | `0.0891` |

- **24h Intake Minority Sensitivity:** Under `98.65%` breach prevalence (`24` negative `MET` cases), uncalibrated `HGB` (`BSS -0.0169`) and `XGB` (`BSS -0.0126`) marginally lag the constant prevalence baseline in Brier score despite `0.7323` AUROC; only `T10` calibration (`CAL` split) should surface calibrated `24h` probabilities.
- **Integrated Brier Score (`ibs_24h_168h` / `ibs_all_supported`):**
  - `intake`: `xgb` `0.1214` / `0.1520` vs `hgb` `0.1217` / `0.1532` vs `rf` `0.1225` / `0.1540`.
  - `checkpoint`: `xgb` `0.1554` / `0.1680` vs `hgb` `0.1565` / `0.1701` vs `rf` `0.1579` / `0.1709`.
- **Cross-Horizon Monotonicity Violations:** **`0.0%` (`0` violations)** for `RF` and `XGB` in both `intake` and `checkpoint`; `0.108%` (`2/1852`) for `HGB` in `intake` (`0.0%` in `checkpoint`).

## 4. Quantile Gradient Boosting (`p25`, `p50`, `p75` — Uncalibrated)

> [!CAUTION]
> Status: **`UNCALIBRATED_EXPERIMENTAL_PENDING_T10`**. Estimates apply strictly to conditional quantiles $Q_q(\log(1+T) \mid X, J=\text{substantive})$ and do **not** guarantee unconditional population coverage.

| Mode (`full`) | Raw Crossing Rate | Median IQR Width (h) | Substantive IPCW IQR Hit | Substantive $\le p_{50}$ | Admin Censored $C > p_{75}$ | `p50` Uno C ($\tau=720\text{h}$) | `p50` IPCW MAE (h) |
|---|---:|---:|---:|---:|---:|---:|---:|
| **`intake`** | `0.0000` | `199.64` | `0.4910` | `0.5003` | `0.2304` (`421` censored) | `0.6987` | `145.10` |
| **`checkpoint`** | `0.000815` (`1/1227`) | `221.84` | `0.4811` | `0.5175` | `0.2622` (`286` censored) | `0.6642` | `150.46` |

## 5. Temporal Forward-Chaining Check, Subgroups & Stress Scenarios

- **Forward-Chaining Temporal Sensitivity (`TRAIN`, causal re-censoring at `2026-04-20` $\to$ `4,523` future cases):**
  - `xgb`: `0.6995` Uno C ($\tau=720\text{h}$), `hgb`: `0.6990` (closely tracking full-`TRAIN` `VAL` `0.704–0.705`, confirming absence of time drift).
- **Subgroups (`VAL` Supported):**
  - By domain (`intake`): `GENERAL_GRIEVANCES` achieves highest predictability (`XGB` Uno C `0.6915`, `168h` AUROC `0.7874`) vs `CYBERCRIME` (`0.6309` / `0.6716`) and `PROPERTY_THEFT` (`0.6439` / `0.6668`).
  - By checkpoint landmark: `XGB` improves substantially over linear `Ridge` at long `336h` landmarks (`n=86`: Uno C `0.6023` vs `0.5812`, MAE `213.95h` vs `220.61h`), whereas at `6h` (`0.6611` vs `0.6671`) and `24h` (`0.7005` vs `0.7060`) Ridge remains slightly steadier.
  - **Safeguarding Domains (`CHILD_PROTECTION` `257`/`186`, `WOMEN_SAFETY` `391`/`254`):** Operational status strictly **`UNAVAILABLE`** (`648` intake / `440` checkpoint abstained). In isolated synthetic research evaluation only, non-linear `HGB`/`XGB` cut `CHILD_PROTECTION` MAE (`191.0h`/`192.8h` vs `Ridge` `222.5h` intake) due to heterogeneous subcategories, remaining **unvalidated for live use pending `T11`**.
- **Stress-Scenario Robustness (`375` non-safeguarding cases per cohort, zero retuning):**
  - `baseline_non_informative`: `Ridge` `0.7412` / `XGB` `0.7399` (`168h` AUROC `0.7876` / `0.7819`).
  - `heavy_tail_mixture`: `XGB` `0.6613` vs `Ridge` `0.6572` (mixture tails hurt horizon `168h` AUROC ~11 pp across all models).
  - `missing_priors_stress`: Uno C drops to `~0.645` (`MAE ~199–200h`), confirming sensitivity to stripped regional priors.
  - `surge_censoring_shift`: `XGB` `0.6535` vs `Ridge` `0.6511` under sharp late censoring spikes.
