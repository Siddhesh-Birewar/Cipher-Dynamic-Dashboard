# CIPHER Resolution Prediction V2 — T09 Reconciled Cross-Phase Metric Comparison (`VAL`)

- **Report Version:** `2.1.0-t09` (Reconciled via [`ml/resolution_prediction/comparison.py`](../../../ml/resolution_prediction/comparison.py))
- **Epistemic Status:** `VAL` was already used during `T06`–`T08` development and is **not** an untouched final test set. Original `T06`–`T08` markdown files remain preserved verbatim; this document provides the authoritative recomputed cross-phase tables over identical populations and shared formulas. **`CAL` and `TEST` remain sealed.**
- **Baseline Boundary:** Operational predictions remain **`UNAVAILABLE`** (synthetic experimental data only; horizon thresholds are closure/residual non-resolution probabilities, **not** statutory SLA breach probabilities).

---

## 1. Resolution of `T08_MODEL_COMPARISON.md` T06 IBS Discrepancy

In `T08_MODEL_COMPARISON.md`, the `T06` intake `IBS` values contradicted each other between the comparison table (`KM = 0.1173`, `Logistic = 0.1059`) and the table footnote (`KM = 0.1463`, `Logistic = 0.1266`). Recomputing all values with the shared trapezoidal normalizer [`compute_integrated_brier_score`](../../../ml/resolution_prediction/nonlinear.py) resolves the discrepancy completely:

| Metric Definition on `T06` Intake `VAL` (`24h=0.013203 / 0.013330`, `72h=0.111910 / 0.102581`, `168h=0.226678 / 0.202017`) | Hierarchical KM | T06 Logistic `full` | Mathematical Explanation |
|---|---:|---:|---|
| **`T08_MODEL_COMPARISON.md` Table (Erroneous)** | `0.1173` | `0.1059` | Unweighted 3-point arithmetic average `(BS_24 + BS_72 + BS_168) / 3 = 0.117264` and `0.105976`, omitting time-interval integration over `[24h, 72h]` (`48h`) and `[72h, 168h]` (`96h`). |
| **`T08_MODEL_COMPARISON.md` Footnote (Erroneous)** | `0.1463` | `0.1266` | Miscomputed manual footnote calculation (`0.1463` / `0.1266`) inconsistent with `np.trapezoid` in `nonlinear.py` / `survival.py`. |
| **Reconciled Trapezoidal `IBS (24–168h)` — Per-Horizon Eligible (`1,783 / 1,623 / 1,464`)** | **`0.133715`** | **`0.120851`** | Exact `np.trapezoid([b24, b72, b168], [24, 72, 168]) / 144.0` matching `T07`/`T08` `ibs_24h_168h` pipeline exactly. |
| **Reconciled Trapezoidal `IBS (24–168h)` — Common Intersection Cohort (`n = 1,464`)** | **`0.138940`** | **`0.125520`** | Identical `n = 1,464` rows eligible at all three `(24, 72, 168)` horizons simultaneously. |
| **Checkpoint Reconciled Trapezoidal `IBS (24–168h)` — Per-Horizon (`1,192 / 1,094 / 1,001`)** | **`0.164401`** | **`0.154304`** | Erroneous 3-pt mean would have been `0.148083` / `0.139286`; common `n=1,001` intersection gives `0.170338` / `0.159281`. |

*Impact:* Once placed on the exact same trapezoidal scale (`24–168h`), **`T06 Logistic` (`0.120851`) and `T08 LogNormal AFT` (`0.120588`) differ by only `-0.000263`** rather than the spurious `-0.015` table gap or `+0.006` footnote gap!

---

## 2. Reconciled Track A — Cause-Specific Duration Point Estimation (`VAL`, `full`)

*Estimand:* Substantive-resolution time (`E[log1p(T)]` or median `q50` hours). Rank concordance (`Uno C`, `Harrell C`) uses monotone risk/time score (`exp(-eta)` for Cox models); hour-scale accuracy (`IPCW MAE`, `MedAE`) evaluates strictly where `q50` is finite (`100%` except `Cox PH` intake `99.84%`, `XGBoost Cox` `100%`). Overall availability scales by `2,500` intake / `1,667` checkpoint total `VAL` rows (safeguarding abstained rows excluded).

### Intake Mode (`1,852 / 2,500 = 74.08%` Supported; `ESS = 1,119.72`)
| Phase & Model | Format Tier | Uno C ($\tau=720\text{h}$) | Uno C ($\tau=168\text{h}$) | Harrell C | IPCW MAE (h) | IPCW MedAE (h) | IPCW `log1p` MAE | Overall Avail |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| **T06 Hier. KM `p50`** | Tier 1 JSON | `0.625393` | `0.628451` | `0.597384` | `157.4165` | `103.7998` | `0.673170` | `74.08%` |
| **T06 Ridge (`log1p`)** | Tier 1 JSON | `0.703409` | `0.713556` | `0.685724` | **`144.1232`** | **`89.3684`** | `0.610973` | `74.08%` |
| **T07 XGBoost (`duration`)** | Tier 2 Native JSON | **`0.705000`** | **`0.714200`** | `0.686507` | `144.1351` | `91.1426` | **`0.610801`** | `74.08%` |
| **T07 Quantile HGB (`p50`)** | Tier 3 `.joblib` | `0.698663` | `0.708570` | `0.682460` | `145.1019` | `94.2658` | `0.614416` | `74.08%` |
| **T08 `LogNormal AFT`** | Tier 1 JSON | `0.700384` | `0.713129` | **`0.687256`** | `144.4991` | `96.6049` | `0.613969` | `74.08%` |
| **T08 `Weibull AFT`** | Tier 1 JSON | `0.701220` | `0.713335` | `0.686369` | `147.7101` | `101.6415` | `0.626617` | `74.08%` |
| **T08 `LogLogistic AFT`** | Tier 1 JSON | `0.700293` | `0.713136` | `0.687022` | `144.5771` | `95.6042` | `0.614197` | `74.08%` |
| **T08 `Cox PH (Efron)`** | Tier 1 JSON | `0.700614` | `0.713480` | `0.686876` | `145.7388` | `97.4170` | `0.620143` | `73.96%` (`99.84%` sup) |
| **T08 `XGBoost Cox`** | Tier 2 Native JSON | `0.698994` | `0.710265` | `0.684366` | `146.3372` | `99.9039` | `0.623819` | `74.08%` |

### Checkpoint Residual Mode (`1,227 / 1,667 = 73.61%` Supported; `ESS = 771.49`)
| Phase & Model | Uno C ($\tau=720\text{h}$) | Harrell C | IPCW MAE (h) | IPCW `log1p` MAE |
|---|---:|---:|---:|---:|
| **T06 Hier. KM `p50`** | `0.607078` | `0.576895` | `161.1238` | `0.828404` |
| **T06 Ridge (`log1p`)** | `0.666571` | `0.647838` | `151.7587` | `0.781295` |
| **T07 XGBoost (`duration`)** | **`0.668497`** | `0.647970` | `150.6372` | `0.778570` |
| **T07 Quantile HGB (`p50`)** | `0.664222` | `0.644093` | **`150.4645`** | **`0.776380`** |
| **T08 `LogNormal AFT`** | `0.660961` | `0.647827` | `152.9404` | `0.784084` |
| **T08 `Weibull AFT`** | `0.666805` | `0.648636` | `152.9601` | `0.786394` |
| **T08 `LogLogistic AFT`** | `0.664882` | **`0.649321`** | `151.9920` | `0.780662` |
| **T08 `Cox PH (Efron)`** | `0.666822` | `0.648983` | `152.6167` | `0.785851` |
| **T08 `XGBoost Cox`** | `0.664994` | `0.647124` | `151.7210` | `0.784032` |

---

## 3. Reconciled Track B — Cause-Specific Non-Resolution Horizon Probability (`VAL`, `full`)

*Estimand:* $S_{\text{cs},1}(h \mid X) = P(T_1 > h \mid \text{no competing exit before } h, X)$ (**NOT statutory SLA breach**). `2160h` is globally unsupported (`0` avail); `720h` excludes `CYBERCRIME` and long checkpoints (`n = 740`, `29.6%` overall intake avail; `n = 566`, `33.95%` overall checkpoint avail). All models verified `0` monotonicity violations.

### Intake Mode (`24h/72h/168h` Common Intersection `n = 1,464`; `4-Horizon` `n = 740`)
| Model | `IBS 24–168h` (Per-H) | `IBS 24–168h` (`n=1464`) | `IBS 24–720h` (`n=740`) | `Cont. 12h IBS` (`168h`/`720h`) | `24h` AUROC (`Brier` / `BSS`) | `72h` AUROC (`Brier`) | `168h` AUROC (`Brier` / `BSS`) | `720h`\* AUROC (`Brier`) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **T06 Hier. KM** | `0.133715` | `0.138940` | `0.167359` | `—` | `0.6830` (`0.0132` / `+0.006`) | `0.6231` (`0.1119`) | `0.6387` (`0.2267` / `+0.070`) | `0.4973` (`0.1297`) |
| **T06 Logistic** | `0.120851` | `0.125520` | **`0.148314`** | `—` | `0.7277` (`0.0133` / `-0.004`) | `0.7619` (`0.1026`) | **`0.7406`** (**`0.2020`** / `+0.171`) | `0.7550` (`0.1177`) |
| **T07 XGBoost** | `0.121403` | `0.126092` | `0.149042` | `—` | `0.7323` (`0.0135` / `-0.013`) | `0.7611` (`0.1027`) | `0.7372` (`0.2034` / `+0.165`) | `0.7574` (`0.1166`) |
| **T08 `LogNormal`** | **`0.120588`** | **`0.125319`** | `0.148352` | **`0.1296` / `0.1584`** | `0.7469` (`0.0132` / `+0.003`) | **`0.7685`** (**`0.1018`**) | `0.7399` (`0.2024` / `+0.170`) | `0.7620` (`0.1167`) |
| **T08 `LogLogistic`** | `0.120714` | `0.125525` | `0.148958` | `0.1298` / `0.1585` | `0.7478` (`0.0132` / `+0.006`) | **`0.7685`** (`0.1020`) | `0.7396` (`0.2025` / `+0.169`) | `0.7610` (`0.1174`) |
| **T08 `Cox PH`** | `0.121679` | `0.126719` | `0.148664` | `0.1307` / `0.1591` | `0.7485` (`0.0132` / `+0.010`) | `0.7676` (`0.1034`) | `0.7403` (`0.2033` / `+0.166`) | `0.7606` (**`0.1154`**) |
| **T08 `Weibull`** | `0.121835` | `0.126544` | `0.150741` | `0.1307` / `0.1597` | **`0.7500`** (`0.0136` / `-0.025`) | `0.7663` (`0.1028`) | `0.7398` (`0.2046` / `+0.161`) | `0.7607` (`0.1162`) |
| **T08 `XGBoost Cox`** | `0.122541` | `0.127621` | `0.150999` | `0.1316` / `0.1612` | `0.7414` (**`0.0131` / `+0.012`**) | `0.7622` (`0.1036`) | `0.7360` (`0.2056` / `+0.157`) | **`0.7627`** (`0.1164`) |

### Checkpoint Residual Mode (`24h/72h/168h` Common `n = 1,001`; `4-Horizon` `n = 566`)
| Model | `IBS 24–168h` (Per-H) | `IBS 24–168h` (`n=1001`) | `IBS 24–720h` (`n=566`) | `Cont. 12h IBS` (`168h`/`720h`) | `24h` AUROC | `72h` AUROC | `168h` AUROC (`Brier`) | `720h`\* AUROC |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **T06 Hier. KM** | `0.164401` | `0.170338` | `0.186900` | `—` | `0.7028` | `0.6426` | `0.6090` (`0.2396`) | `0.4939` |
| **T06 Logistic** | **`0.154304`** | **`0.159281`** | `0.172744` | `—` | **`0.8019`** | **`0.7227`** | `0.6809` (`0.2248`) | `0.7608` |
| **T08 `LogLogistic`** | **`0.155090`** | **`0.160575`** | `0.173276` | **`0.1649`** / `0.1725` | `0.7386` | `0.7103` | `0.6791` (`0.2251`) | `0.7426` |
| **T07 XGBoost** | `0.155358` | `0.160617` | **`0.172089`** | `—` | `0.7747` | `0.7191` | `0.6769` (`0.2263`) | `0.7543` |
| **T08 `Cox PH`** | `0.155841` | `0.161772` | `0.173068` | `0.1655` / `0.1714` | `0.7075` | `0.6984` | **`0.6831`** (**`0.2244`**) | `0.7566` |
| **T08 `LogNormal`** | `0.155873` | `0.160617` | `0.172820` | `0.1658` / `0.1739` | `0.7545` | `0.7162` | `0.6752` (`0.2261`) | `0.7267` |
| **T08 `Weibull`** | `0.155943` | `0.161755` | `0.173934` | `0.1656` / `0.1714` | `0.7056` | `0.6970` | **`0.6831`** (`0.2248`) | `0.7571` |
| **T08 `XGBoost Cox`** | `0.156461` | `0.162458` | `0.173249` | `0.1664` / **`0.1713`** | `0.6979` | `0.6963` | `0.6785` (`0.2256`) | **`0.7634`** |

---

## 4. Reconciled Tracks C & D — Observable Cumulative Incidence & Conservation (`VAL`)

*Estimand:* Unconditional observable CIF $F_k(h \mid X) = P(T \le h, J = k \mid X)$. Evaluates `Wolbers competing-risk truncated C` (distinct from Track A/B cause-specific Uno C) and exact conservation $\hat{S}_{\text{all}} + \sum_{k=1}^4 \hat{F}_k \equiv 1.0$.

| Mode & Model | Wolbers C (`168h` / `720h`) | CIF `IBS (24–168h)` | Conservation Error | Mono/Bounds Viol | `168h` $F_1$ AUROC (`Brier`) | `168h` Mean Pred $F_1$ vs VAL AJ | `168h` Competing ($F_{\text{dup}}+F_{\text{wd}}+F_{\text{tr}}$) vs VAL AJ |
|---|---|---|---|---:|---:|---|---|
| **Intake `Aalen-Johansen`** | `0.617431` / `—` | `0.129529` | `—` | `0` | `0.6207` (`0.2235`) | `0.3810` vs `0.3733` (`0.0078`) | `0.0956` vs `0.0969` (`0.0013`) |
| **Intake `Competing Cox`** | `0.6795` / **`0.653308`** | **`0.119196`** | **`7.772e-15`** | **`0`** | **`0.7222`** (**`0.2037`**) | `0.3901` vs `0.3733` (`0.0169`) | `0.0961` vs `0.0969` (`0.0008`; Dup `0.0522`, Tr `0.0282`, Wd `0.0157`) |
| **Checkpoint `Aalen-Johansen`** | `—` | `0.159+` | `—` | `0` | `—` | `—` | `—` |
| **Checkpoint `Competing Cox`** | `0.660973` / **`0.649075`** | **`0.153079`** | **`5.551e-15`** | **`0`** | **`0.6785`** (**`0.2235`**) | `0.4360` vs `0.4412` (`0.0052`) | `0.0642` vs `0.0681` (`0.0039`; Dup `0.0296`, Tr `0.0233`, Wd `0.0113`) |

---

## 5. Reconciled Track E — Conditional Remaining Survival & Landmark Age (`checkpoint VAL`, `n = 1,227`)

Static intake conditioning $S_{\text{in}}(t_0+u \mid X_{\text{in}})/S_{\text{in}}(t_0 \mid X_{\text{in}})$ achieves **`0.153123`** (`LogLogistic`) and **`0.153312`** (`LogNormal`) per-horizon `IBS (24–168h)` (`168h AUROC 0.6856 / 0.6848`), slightly outperforming dedicated checkpoint residual models (`LogLogistic 0.155090`, `Cox PH 0.155841`) overall, while landmark buckets show steady accuracy through `24–72h` (`Weibull/LogLogistic 168h AUROC ~0.730–0.735`) decaying cleanly by late `336h` (`n = 73`, `AUROC 0.49–0.52`), where dedicated `XGBoost` (`0.5185`) edges linear/parametric curves slightly.

---

## 6. Track F — Uncalibrated Pre-T10 Quantile Support & Consistency (`VAL`)

Parametric AFTs extrapolate `100%` finitely mathematically, yet **`5.99%` (`LogNormal` intake)** and **`9.54%` (`LogNormal` checkpoint)** of `p75` predictions exceed `720h` (beyond empirical horizon support) and are flagged as extrapolated rather than supported. Non-extrapolated survival (`Cox PH`: `91.85%` intake / `93.07%` checkpoint `p75` available) and competing-risk (`Competing Cox` CIF: `82.29%` / `86.72%` `p75` available) abstain honestly where $S(720\text{h}) > 0.25$ or competing exits cap $F_1(720\text{h}) < 0.75$. `Quantile HGB` (Tier-3 `.joblib`) shows **`any_crossing_violation = True`** on `checkpoint VAL` (`48.11%` raw IQR hit rate) vs **`0`** crossings across all parametric/Cox survival models (`50.09%` `LogNormal` intake raw hit; formal calibration deferred to `T10`).
