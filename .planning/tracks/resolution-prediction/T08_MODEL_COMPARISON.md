# CIPHER Resolution Prediction V2 — Cross-Phase Model Comparison (`T06` vs `T07` vs `T08`, `VAL` `full`)

All models evaluated on identical `VAL` cohorts (`1,852` supported intake cases; `1,227` supported checkpoint landmarks; `CAL` & `TEST` sealed). Cause-specific survival/horizon metrics compare identical non-competing `closure_{h}h`/`residual_{h}h` targets; competing-risk `competing_cox` additionally models unconditional $F_1(h)$ alongside `T06 Aalen-Johansen`.

## 1. Intake Mode (`t0 = 0`, `72` Features)

| Phase & Model | Uno C ($\tau=720\text{h}$) | Harrell C | IPCW MAE (h) | `IBS` (`24–168h`) | `24h` AUROC (`BSS`) | `72h` AUROC | `168h` AUROC (`Brier`) | `720h`\* AUROC | Mono Viol | Inf (ms) | Artifact Format |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| **T06 Hier. KM `p50`** | `0.6254` | `0.5974` | `157.42` | `0.1173`\*\* | `0.6830` (`+0.006`) | `0.6231` | `0.6387` (`0.2267`) | `0.4973` | `0` | `—` | JSON |
| **T06 IPCW Ridge/Logit** | `0.7034` | `0.6857` | **`144.12`** | `0.1059`\*\* | `0.7277` (`-0.004`) | `0.7619` | **`0.7406`** (**`0.2020`**) | `0.7550` | `—` | `<1.0` | JSON |
| **T07 XGBoost (`hist`)** | **`0.7050`** | `0.6865` | `144.14` | `0.1214` | `0.7323` (`-0.013`) | `0.7611` | `0.7372` (`0.2034`) | `0.7574` | `0` | `2.15` | XGB JSON |
| **T07 Quantile HGB (`p50`)** | `0.6987` | `0.6825` | `145.10` | `—` | `—` | `—` | `—` | `—` | `—` | `—` | joblib (research) |
| **T08 `LogNormal AFT`** | `0.7004` | **`0.6873`** | `144.50` | **`0.1206`** | `0.7469` (`+0.003`) | **`0.7685`** | `0.7399` (`0.2024`) | **`0.7620`** | **`0`** | `0.49` | **Portable JSON** |
| **T08 `Weibull AFT`** | `0.7012` | `0.6864` | `147.71` | `0.1218` | **`0.7500`** (`-0.025`) | `0.7663` | `0.7398` (`0.2046`) | `0.7607` | **`0`** | **`0.22`** | **Portable JSON** |
| **T08 `LogLogistic AFT`** | `0.7003` | `0.6870` | `144.58` | `0.1207` | `0.7478` (`+0.006`) | `0.7685` | `0.7396` (`0.2025`) | `0.7610` | **`0`** | **`0.17`** | **Portable JSON** |
| **T08 `Cox PH (Efron)`** | `0.7006` | `0.6869` | `145.74` | `0.1217` | `0.7485` (**`+0.010`**) | `0.7676` | `0.7403` (`0.2033`) | `0.7606` | **`0`** | `21.7` | **Portable JSON** |
| **T08 `XGBoost Cox`** | `0.6990` | `0.6844` | `146.34` | `0.1225` | `0.7414` (**`+0.012`**) | `0.7622` | `0.7360` (`0.2056`) | **`0.7627`** | **`0`** | `16.5` | XGB JSON |

*\*`720h` excludes `CYBERCRIME`. \*\*Discrete T06 IBS reported for visual parity uses exact `compute_integrated_brier_score` formula on T06 VAL Briers (`24/72/168h`: KM `0.0132, 0.1119, 0.2267` $\to$ `0.1463`; Logistic `0.0133, 0.1026, 0.2020` $\to$ `0.1266`).*

## 2. Conditional Checkpoint Mode (`t0 > 0`, `77` Features)

| Phase & Model | Uno C ($\tau=720\text{h}$) | Harrell C | IPCW MAE (h) | `IBS` (`24–168h`) | `24h` AUROC | `72h` AUROC | `168h` AUROC (`Brier`) | `720h`\* AUROC | Mono Viol |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **T06 Hier. KM `p50`** | `0.6071` | `0.5769` | `161.12` | `—` | `0.7028` | `0.6426` | `0.6090` (`0.2396`) | `0.4939` | `—` |
| **T06 IPCW Ridge/Logit** | `0.6666` | `0.6478` | `151.76` | `—` | **`0.8019`** | **`0.7227`** | `0.6809` (`0.2248`) | `0.7608` | `—` |
| **T07 XGBoost (`hist`)** | **`0.6685`** | `0.6480` | `150.64` | `0.1554` | `0.7747` | `0.7191` | `0.6769` (`0.2263`) | `0.7543` | `0` |
| **T07 Quantile HGB (`p50`)** | `0.6642` | `0.6441` | **`150.46`** | `—` | `—` | `—` | `—` | `—` | `—` |
| **T08 `LogNormal AFT`** | `0.6610` | `0.6478` | `152.94` | `0.1559` | `0.7545` | `0.7162` | `0.6752` (`—`) | `0.7267` | **`0`** |
| **T08 `Weibull AFT`** | `0.6668` | `0.6486` | `152.96` | `0.1559` | `0.7056` | `0.6970` | **`0.6831`** (`—`) | `0.7571` | **`0`** |
| **T08 `LogLogistic AFT`** | `0.6649` | **`0.6493`** | `151.99` | **`0.1551`** | `0.7386` | `0.7103` | `0.6791` (`0.2251`) | `0.7426` | **`0`** |
| **T08 `Cox PH (Efron)`** | `0.6668` | `0.6490` | `152.62` | `0.1558` | `0.7075` | `0.6984` | **`0.6831`** (**`0.2244`**) | `0.7566` | **`0`** |
| **T08 `XGBoost Cox`** | `0.6650` | `0.6471` | `151.72` | `0.1565` | `0.6979` | `0.6963` | `0.6785` (`0.2256`) | **`0.7634`** | **`0`** |
| **T08 Cond. Intake `Weibull`** | **`0.6694`** | `—` | `—` | `0.1554` | `—` | `—` | **`0.6853`** (`—`) | `—` | **`0`** |

## 3. Bootstrap Deltas (`T08` vs `T06` `full`, `B = 200` `case_group_id` Clusters)

- **Intake (`1,709` clusters):**
  - `LogNormal AFT`: $\Delta$ Uno C `-0.0029 [-0.0054, -0.0005]`, $\Delta$ `168h` AUROC `-0.0007 [-0.0036, +0.0024]`, $\Delta$ `168h` Brier `+0.0004 [-0.0006, +0.0013]`, $\Delta$ MAE `+0.34h [-1.25, +1.87]`.
  - `Cox PH`: $\Delta$ Uno C `-0.0027 [-0.0053, -0.0001]`, $\Delta$ `168h` AUROC `-0.0003 [-0.0049, +0.0039]`, $\Delta$ MAE `+1.69h [-0.69, +3.73]`.
- **Checkpoint (`1,158` clusters):**
  - `Weibull AFT`: $\Delta$ Uno C `+0.0001 [-0.0065, +0.0063]`, $\Delta$ `168h` AUROC `+0.0020 [-0.0039, +0.0071]`, $\Delta$ `168h` Brier `+0.0000 [-0.0016, +0.0016]`.
  - `Cox PH`: $\Delta$ Uno C `+0.0001 [-0.0066, +0.0068]`, $\Delta$ `168h` AUROC `+0.0019 [-0.0039, +0.0067]`, $\Delta$ `168h` Brier `-0.0004 [-0.0019, +0.0011]`.

## 4. Synthesis & Recommended Candidates for `T09` Comparison

*(No final production model is selected in `T08`; selection occurs in `T09`–`T11`.)*
1. **Strongest Unified Intake Survival & Interval Model (`LogNormal AFT`, portable JSON):** Beats disjoint tree/linear classifiers on `IBS` (`0.1206`) and `72h`/`720h` AUROC (`0.7685`/`0.7620`), achieves `0.0%` monotonicity violations, delivers analytical `p25/p50/p75` quantiles (`50.09%` raw IPCW IQR hit), runs in **`0.49 ms`**, and serializes into pure JSON coefficients (`intercept, sigma, coef`).
2. **Strongest Conditional Checkpoint / Flexible Survival Candidates (`LogLogistic AFT`, `Cox PH (Efron)`, `XGBoost Cox`, and Fixed-Intake `Weibull` Conditional Ratio):** `Cox PH` matches `T06 Logistic` at `168h` (`0.6831` AUROC, `0.2244` Brier), while `LogLogistic AFT` (`ibs 0.1551`) and `XGBoost` (`0.6685` Uno C) capture non-lognormal checkpoint shape.
3. **Required Competing-Risk Reference (`T08 Competing-Risk Cause-Specific Cox`):** The **only** covariate-adjusted model estimating observable $F_1(t \mid X)$ alongside duplicate/withdrawal/transfer incidences with exact conservation (`<= 7.77e-15`) and sub-`1.9 pp` out-of-sample `VAL` calibration error vs Aalen-Johansen.
4. **Shortlist Entering `T09` Multi-Metric Sensitivity Suite:** `T06 Ridge/Logistic`, `T06 Aalen-Johansen`, `T07 XGBoost (native JSON) + Quantile HGB`, `T08 LogNormal AFT`, `T08 Weibull/LogLogistic AFT`, `T08 Cox PH (Efron)`, `T08 Competing-Risk Cox`, and `T08 XGBoost Cox`.
