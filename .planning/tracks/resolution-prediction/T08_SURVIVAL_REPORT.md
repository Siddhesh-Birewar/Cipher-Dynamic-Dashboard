# CIPHER Resolution Prediction V2 — T08 Survival & Competing-Risk Report (`2.1.0-t08`)

- **Branch & Environment:** `feature/resolution-prediction-v2` (`ml/resolution_prediction/`, isolated `uv`, Python `3.12`, pinned `numpy==2.5.5`, `scipy==1.18.1`, `xgboost==3.0.5`, `pyarrow==20.0.0`, `pydantic==2.14.4`; `22` locked packages). `lifelines` and `scikit-survival` were audited via `uv pip install --dry-run` and rejected to preserve `scikit-learn==1.7.2` pinning and avoid `pandas`/`matplotlib` dependency bloat; exact analytical SciPy/NumPy likelihoods (`check_grad < 1e-4`) and XGBoost `survival:cox` were used instead.
- **Serialization Policy:** **100% portable JSON** (`intake_survival_v2_1_t08.json`, `checkpoint_survival_v2_1_t08.json`, and native XGBoost JSONs `*.json`); **zero `pickle` or `joblib` files emitted** (`6` artifacts totaling `9,294,602` B).
- **Split & Eligibility Boundaries:** Fitted strictly on `TRAIN` (`11,310` supported intake cases with `7,727` substantive resolutions and `1,163` competing exits; `7,593` supported checkpoint landmarks with `5,386` substantive resolutions and `526` competing exits). Evaluated strictly on `VAL` (`CAL` and `TEST` sealed, `cal_and_test_untouched = true`). All findings apply strictly to **synthetic experimental data** (`is_synthetic = true`, `is_training_eligible_operational = false`).

## 1. Estimand Separation & Competing-Risk Architecture

- **Framework A — Cause-Specific Substantive Survival (`LogNormal`, `Weibull`, `LogLogistic` AFT, `Cox PH (Efron)`, `XGBoost survival:cox`):**
  - Competing closures (`DUPLICATE_CLOSURE`, `CITIZEN_WITHDRAWAL`, `JURISDICTION_TRANSFER`) are treated as right-censoring in the cause-1 hazard. Resulting $S_{\text{cs},1}(t \mid X)$ represents cause-specific non-resolution *assuming competing risks were hypothetically removed* (`1 - S_cs1` matches T06/T07 `closure_{h}h` / `residual_{h}h` cause-specific labels on non-competing rows).
- **Framework B — Competing-Risk Multi-Cause Cox PH (`competing_cox`):**
  - Explicitly fits `4` regularized Efron Cox PH cause hazards (`SUBSTANTIVE_VERIFIED_RESOLUTION`, `DUPLICATE_CLOSURE`, `CITIZEN_WITHDRAWAL`, `JURISDICTION_TRANSFER`) + administrative censoring (`0`) and integrates continuous-interval probabilities:
    $$\Delta \hat{F}_k(t_m \mid X) = \hat{S}_{\text{all}}(t_{m-1} \mid X) \frac{d\hat{H}_k(t_m \mid X)}{d\hat{H}_\bullet(t_m \mid X)} \left(1 - \exp(-d\hat{H}_\bullet(t_m \mid X))\right)$$
    guaranteeing exact conservation $S_{\text{all}}(t \mid X) + \sum_{k=1}^4 F_k(t \mid X) \equiv 1.0$.

## 2. Hyperparameters, Convergence & Proportional Hazards Audit (`full`)

| Mode | Model | Selected Hyperparameters (`TRAIN` 5-Fold Group CV) | Train Time (s) | Converged / `max_abs_grad` | Scale $\sigma$ / Details |
|---|---|---|---:|---|---|
| **Intake** | `LogNormal AFT` | `l2_alpha = 100.0` | `0.0307` | `True` (`8.78e-06`, `70` iters) | `sigma = 0.80143` |
| **Intake** | `Weibull AFT` | `l2_alpha = 100.0` | `0.0122` | `True` (`3.61e-06`, `66` iters) | `sigma = 0.69698` |
| **Intake** | `LogLogistic AFT` | `l2_alpha = 100.0` | `0.0268` | `True` (`1.82e-06`, `72` iters) | `sigma = 0.46088` |
| **Intake** | `Cox PH (Efron)` | `l2_alpha = 100.0` | `1.2205` | `True` (`2.20e-05`, `23` iters) | `17/72` PH violations |
| **Intake** | `XGBoost Cox` | `n_est=80, lr=0.06, depth=3, mcw=15, l2=5` | `0.0797` | Native `survival:cox` | `96,777` B JSON |
| **Intake** | `Competing Cox` (4-cause) | `l2_alpha = 100.0` | `1.6561` | All `4` causes `True` (`<= 2.20e-05`) | `7727/594/206/363` events |
| **Checkpoint** | `LogNormal AFT` | `l2_alpha = 100.0` | `0.0392` | `True` (`8.31e-06`, `59` iters) | `sigma = 1.13243` |
| **Checkpoint** | `Weibull AFT` | `l2_alpha = 100.0` | `0.0202` | `True` (`3.31e-06`, `73` iters) | `sigma = 0.85941` |
| **Checkpoint** | `LogLogistic AFT` | `l2_alpha = 100.0` | `0.0249` | `True` (`3.36e-06`, `58` iters) | `sigma = 0.61306` |
| **Checkpoint** | `Cox PH (Efron)` | `l2_alpha = 100.0` | `1.1314` | `True` (`7.89e-06`, `27` iters) | `4/77` PH violations |
| **Checkpoint** | `XGBoost Cox` | `n_est=140, lr=0.05, depth=3, mcw=20, l2=10` | `0.0993` | Native `survival:cox` | `169,445` B JSON |
| **Checkpoint** | `Competing Cox` (4-cause) | `l2_alpha = 100.0` | `1.0123` | All `4` causes `True` (`<= 7.89e-06`) | `5386/229/107/190` events |

- **Schoenfeld PH Assumption Violations (`VAL` Context):**
  - `intake` (`7,727` residuals, Bonferroni $p < 1.389 \times 10^{-4}$): `17` covariates flagged (`max_abs_rho = 0.0964`), led by `CYBERCRIME` ($\rho = -0.0964$, $p = 2.08 \times 10^{-17}$), `severity_tier__CRITICAL` ($\rho = -0.0863$), and `GENERAL_GRIEVANCES` ($\rho = +0.0847$), indicating non-proportional domain hazard ratios over follow-up.
  - `checkpoint` (`5,386` residuals, $p < 1.299 \times 10^{-4}$): `elapsed_log1p_z` ($\rho = -0.1671$, $p = 4.81 \times 10^{-35}$) and `stage_count_z` ($\rho = -0.1332$, $p = 9.38 \times 10^{-23}$) show time-dependent attenuation in residual time.

## 3. Competing-Risk Performance, Conservation & CIF Quantiles (`VAL`)

| Mode | Wolbers C ($\tau=720\text{h}$) | CIF `IBS` (`24-168h`) | Conservation Error | Surv/CIF Mono Violations | Out-of-Bounds | `24h` / `72h` / `168h` AJ $F_1$ Abs Err | `168h` AJ $F_{\text{comp}}$ Abs Err | `CIF` $p_{25}$/$p_{50}$/$p_{75}$ Availability |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| **Intake `competing_cox`** | `0.662452` | `0.119196` | `7.772e-15` | `0` / `0` | `0` | `0.0011` / `0.0049` / `0.0169` | `0.0008` | `100%` / `99.24%` / **`82.29%`** |
| **Checkpoint `competing_cox`** | `0.655228` | `0.153079` | `5.551e-15` | `0` / `0` | `0` | `0.0037` / `0.0187` / `0.0052` | `0.0039` | `100%` / `99.76%` / **`86.72%`** |
| **Static Intake Cond. on `checkpoint_val`** | `0.656155` | `0.151624` | `8.460e-14` | `0` / `0` | `0` | `—` | `—` | `—` |

- **Quantile Availability (`Section 8`, Uncalibrated Pending `T10`):**
  - Parametric AFT models force 100% finite extrapolation of cause-specific quantiles (`p50` IPCW IQR hit rate: `50.09%` `LogNormal`, `50.89%` `Weibull`, `47.24%` `LogLogistic` in intake; `51.71%` `Weibull` in checkpoint).
  - Non/semi-parametric `Cox PH` marks `0.16%` (`p50`) and `8.15%` (`p75`) of intake cases as **undefined** within `[0, 720h]` (`91.85%` `p75` available; `93.07%` in checkpoint) without artificial capping.
  - Competing-risk `competing_cox` CIF quantiles return **unavailable** for `17.71%` (`intake`) and `13.28%` (`checkpoint`) at `p75` because competing exits (`DUPLICATE_CLOSURE`, `CITIZEN_WITHDRAWAL`, `JURISDICTION_TRANSFER`) prevent $F_1(720\text{h} \mid X)$ from reaching `0.75`.

## 4. Fixed-Covariate Conditional Survival vs Dedicated Checkpoint Landmarks (`VAL`, `n = 1,227`)

| Model Family | Static Intake Conditional $S(t_0+u \mid X_{\text{in}})/S(t_0 \mid X_{\text{in}})$ (Uno C / `IBS 24-168h` / `168h` AUROC) | Dedicated Checkpoint Residual Model (Uno C / `IBS 24-168h` / `168h` AUROC) |
|---|---|---|
| **`LogNormal AFT`** | `0.6681` / `0.1533` / `0.6848` | `0.6610` / `0.1559` / `0.6752` |
| **`Weibull AFT`** | **`0.6694`** / `0.1554` / **`0.6853`** | `0.6668` / `0.1559` / `0.6831` |
| **`LogLogistic AFT`** | `0.6678` / **`0.1531`** / **`0.6856`** | `0.6649` / **`0.1551`** / `0.6791` |
| **`Cox PH (Efron)`** | `0.6684` / `0.1544` / `0.6827` | `0.6668` / `0.1558` / `0.6831` |
| **`XGBoost Cox`** | `0.6688` / `0.1549` / `0.6814` | `0.6650` / `0.1565` / `0.6785` |
| **`Competing Cox` (CIF)** | `Wolbers 0.6562` / `CIF IBS 0.1516` | `Wolbers 0.6552` / `CIF IBS 0.1531` |

*Insight:* Under the current V2.1 simulator where mid-lifecycle features carry modest causal hazard shifts compared to `domain_id`/`severity_tier`/priors, **fixed-covariate conditional conditioning (`S(t0+u|X_in)/S(t0|X_in)`) slightly edges dedicated residual fitting on global `VAL` checkpoints** (`Weibull` `0.6694` vs `0.6668`), though dedicated models retain non-PH flexibility for late landmarks (`stage_count_z` & `elapsed_log1p_z`).

## 5. Ablations, Temporal Sensitivity, Subgroups & Stress Scenarios

- **Targeted Ablations (`VAL` `Cox PH` / `Weibull`, Intake):**
  - `full`: Uno C `0.7006` / `0.7012` (`IBS 0.1217` / `0.1218`).
  - `no_geography`: `0.7005` / `0.7015` (`IBS 0.1214` / `0.1218`) — macro priors retain geographic signal.
  - `no_severity`: `0.6791` / `0.6800` (`IBS 0.1280` / `0.1285`).
  - `no_pendency_priors`: `0.6835` / `0.6845` (`IBS 0.1245` / `0.1249`).
  - `minimal_taxonomy_only`: `0.6201` / `0.6204` (`IBS 0.1339` / `0.1345`).
  *(Pendency priors & severity both contribute materially — roughly `+0.02` C-index each — without either single assumption monopolizing predictions.)*
- **Forward-Chaining Temporal Sensitivity (`TRAIN` cutoff `2026-04-20`, `6,787` $\to$ `4,523`):** `weibull_uno_c_tau_720h = 0.703324`, `cox_ph_uno_c_tau_720h = 0.702097` (consistent with `VAL` `0.7012` / `0.7006`).
- **Subgroups & Safeguarding Abstention (`VAL`):** `GENERAL_GRIEVANCES` (`Cox` `0.6951` Uno C / `0.7982` `168h` AUROC) leads `PROPERTY_THEFT` (`0.6405` / `0.6695`) and `CYBERCRIME` (`0.6275` / `0.6714`). `CHILD_PROTECTION` (`257`/`186`) and `WOMEN_SAFETY` (`391`/`254`) remain strictly **`UNAVAILABLE`** operationally (`648` intake / `440` checkpoint abstained; isolated synthetic `Cox PH` MAE `213.2h` / `127.9h` intake).
- **Stress Scenarios (`375` non-safeguarding cases each):** `Cox PH` / `LogNormal` retain `0.7401` / `0.7390` Uno C on `baseline_non_informative`, degrading to `~0.653–0.656` (`Weibull` `0.6565`) on `heavy_tail_mixture`, `~0.647` on `missing_priors_stress` (`MAE ~198h`), and `~0.642–0.646` (`LogNormal` `0.6458`) on `surge_censoring_shift`.
