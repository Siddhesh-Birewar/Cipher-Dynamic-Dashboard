# CIPHER Resolution Prediction V2 — T09 Model Selection & Unified Comparison Protocol

- **Protocol Version:** `2.1.0-t09`
- **Branch:** `feature/resolution-prediction-v2`
- **Status:** Frozen prior to executing `T09` unified `VAL` comparisons (`CAL` and `TEST` sealed and never loaded)
- **Epistemic & Preregistration Notice:**
  - `VAL` (`2,500` intake cases / `1,852` supported; `1,667` checkpoint snapshots / `1,227` supported) has **already been inspected during `T06`, `T07`, and `T08` development**; therefore `VAL` is **not** an untouched final test set, and we **do not claim preregistration of earlier completed experiments (`T06`–`T08`)**.
  - This document establishes a **fixed, deterministic T09 comparison, sensitivity, and Pareto candidate-selection rule prior to running `ml/resolution_prediction/comparison.py`**, preventing post-hoc metric shopping while freezing candidates strictly before `CAL` (`T10`) and final `TEST` (`T14`).
  - All evaluated cohorts remain **synthetic experimental artifacts** (`is_synthetic = true`, `is_training_eligible_operational = false`). Operational dashboard serving remains `UNAVAILABLE` pending empirical Indian grievance validation.

---

## 1. Candidate Model Families (Zero Retraining, Trusted Artifacts Only)

All `12` retained model families are loaded strictly from verified `T05`–`T08` artifacts without retraining:

| Phase | Candidate Model | Artifact Source & Format | Portability Tier |
|---|---|---|---|
| **T06 (`2.1.0-t06`)** | `Kaplan-Meier` (Hierarchical Stratum) | `baselines/{mode}_baselines_v2_1_t06.json` (`portable_json`) | Tier 1 (Pure JSON) |
| **T06 (`2.1.0-t06`)** | `Aalen-Johansen` (Hierarchical Stratum CIF) | `baselines/{mode}_baselines_v2_1_t06.json` (`portable_json`) | Tier 1 (Pure JSON) |
| **T06 (`2.1.0-t06`)** | `Ridge` (`log1p(T)` IPCW L2) | `baselines/{mode}_baselines_v2_1_t06.json` (`portable_json`) | Tier 1 (Pure JSON) |
| **T06 (`2.1.0-t06`)** | `Logistic Regression` (Per-Horizon IPCW L2) | `baselines/{mode}_baselines_v2_1_t06.json` (`portable_json`) | Tier 1 (Pure JSON) |
| **T07 (`2.1.0-t07`)** | `XGBoost` (`hist`, Duration + Per-Horizon) | `t07_models/{mode}/{mode}_*_xgb_*.json` (`xgboost_native_json`) | Tier 2 (XGB Native JSON) |
| **T07 (`2.1.0-t07`)** | `Quantile HGB` (`q25/q50/q75`, Research Only) | `t07_models/{mode}/{mode}_*_quantile_hgb_*.joblib` (`sklearn_joblib_research_only`) | Tier 3 (Isolated Research Only) |
| **T08 (`2.1.0-t08`)** | `LogNormal AFT` (Censored MLE) | `t08_survival_models/{mode}_survival_v2_1_t08.json` (`portable_json`) | Tier 1 (Pure JSON) |
| **T08 (`2.1.0-t08`)** | `Weibull AFT` (Censored MLE) | `t08_survival_models/{mode}_survival_v2_1_t08.json` (`portable_json`) | Tier 1 (Pure JSON) |
| **T08 (`2.1.0-t08`)** | `LogLogistic AFT` (Censored MLE) | `t08_survival_models/{mode}_survival_v2_1_t08.json` (`portable_json`) | Tier 1 (Pure JSON) |
| **T08 (`2.1.0-t08`)** | `Cox PH` (Efron Ties + Baseline Hazard) | `t08_survival_models/{mode}_survival_v2_1_t08.json` (`portable_json`) | Tier 1 (Pure JSON) |
| **T08 (`2.1.0-t08`)** | `XGBoost Cox` (`survival:cox` + Breslow Hazard) | `t08_survival_models/{mode}_*_xgb_cox.json` + bundle JSON | Tier 2 (XGB Native JSON) |
| **T08 (`2.1.0-t08`)** | `Competing-Risk Cox` (4-Cause Cox PH + Censoring) | `t08_survival_models/{mode}_survival_v2_1_t08.json` (`portable_json`) | Tier 1 (Pure JSON) |

*Note:* Artifact SHA-256 checksums, `source_config_hash`, `source_feature_manifest_sha256`, transformer SHA-256, feature index ordering, `CAL`/`TEST` non-access invariants, and dependency pins are verified prior to evaluation. `.joblib` (`Quantile HGB`) is loaded strictly inside the isolated `T09` research benchmark and **disqualified from direct Tier-1/Tier-2 portable app deployment** unless replaced by a portable representation.

---

## 2. Separated Evaluation Tracks & Target Estimands

Inconsistent estimands **must never** share a single undifferentiated ranking table:

1. **Track A — Duration Point Estimation (`SUBSTANTIVE_VERIFIED_RESOLUTION`):**
   - *Estimand:* Cause-specific time-to-substantive-resolution point estimate in hours — $E[\log(1+T_1) \mid X]$ (`Ridge`, `XGBoost duration`) or distribution median $q_{50}(X)$ (`KM`, `Quantile HGB`, `LogNormal`/`Weibull`/`LogLogistic AFT`, `Cox PH`, `XGBoost Cox`).
   - *Rule:* Discrimination rank (`C-index`) uses native monotone risk/time score (`exp(-eta)` for Cox/XGB-Cox), whereas hour-scale point accuracy (`IPCW MAE`, `MedAE`) is evaluated strictly on **finite predicted hours (`q50`)** alongside explicit **definition/availability rate**.

2. **Track B — Cause-Specific Survival & Non-Resolution Horizon Probability:**
   - *Estimand:* $S_{\text{cs},1}(h \mid X) = P(T_1 > h \mid \text{no competing exit before } h, X)$ at intake horizons $h \in \{24, 72, 168, 720\}\text{h}$ and checkpoint residual horizons $u \in \{24, 72, 168, 720\}\text{h}$.
   - *Critical Boundary:* This represents **cause-specific closure/residual threshold non-resolution probability**, **NOT statutory SLA breach probability**. Actual milestone-specific statutory SLA lookup remains separate (`milestone_targets.parquet` per-milestone prediction is documented as an outstanding feature and never relabeled).

3. **Track C — Observable Substantive-Resolution Cumulative Incidence ($F_1$):**
   - *Estimand:* Unconditional subdistribution probability $F_1(h \mid X) = P(T \le h, J = 1 \mid X)$ in the presence of competing closures (`Aalen-Johansen`, `Competing-Risk Cox`). Never directly mixed into Track B cause-specific C-index leaderboards.

4. **Track D — Competing-Event Cumulative Incidence & Conservation:**
   - *Estimand:* Cause-specific subdistribution CIFs $F_k(h \mid X)$ for $k \in \{\text{DUPLICATE\_CLOSURE}=2, \text{CITIZEN\_WITHDRAWAL}=3, \text{JURISDICTION\_TRANSFER}=4\}$, composite competing incidence $\sum_{k \ge 2} F_k$, and identity conservation $\hat{S}_{\text{all}}(t \mid X) + \sum_{k=1}^4 \hat{F}_k(t \mid X) \equiv 1.0$.

5. **Track E — Conditional Remaining-Duration Prediction ($t_0 > 0$):**
   - *Estimand:* Remaining residual survival $S(t_0 + u \mid T > t_0, X)$ comparing **dedicated checkpoint residual models** ($t_0 > 0, 77$ features) against **static intake conditional Bayes-rule conditioning** $S_{\text{in}}(t_0 + u \mid X_{\text{in}}) / S_{\text{in}}(t_0 \mid X_{\text{in}})$ on identical `checkpoint VAL` rows (`n = 1,227`), stratified by scheduled landmark age ($t_0 \in \{6, 24, 72, 168, 336\}\text{h}$).

6. **Track F — Prediction Uncertainty & Quantile Availability (Pre-Calibration Audit):**
   - *Estimand & Differentiation:*
     - **Cause-specific parametric AFT quantiles** (`LogNormal`, `Weibull`, `LogLogistic`): analytic inversion; flag when extrapolated beyond empirical support (`> 720h` or unsupported domains) so extrapolated tail quantiles are never labeled supported.
     - **Cause-specific semi-parametric quantiles** (`Cox PH`, `XGBoost Cox`): derived from $\hat{S}_{\text{cs},1}(t \mid X)$; marked **unavailable (`NaN`)** whenever $\hat{S}(720\text{h} \mid X) > 1 - q$.
     - **Observable CIF quantiles** (`Competing-Risk Cox`): derived from $\hat{F}_1(t \mid X)$; marked **unavailable (`NaN`)** whenever competing exits cap $\hat{F}_1(720\text{h} \mid X) < q$.
     - **Direct quantile regression** (`Quantile HGB q25/q50/q75`): conditional quantiles on substantive UNCENSORED+IPCW durations (`T10` formal censor-aware calibration pending).

---

## 3. Supported Evaluation Populations & Horizon Gating

- **Safeguarding Gate (`CHILD_PROTECTION`, `WOMEN_SAFETY`):** Excluded from all primary supervised comparisons (`UNAVAILABLE` with `0` leaked predictions). Evaluated separately in an isolated synthetic subgroup diagnostic check strictly flagged as `NON_OPERATIONAL`.
- **Horizon Support Rules:**
  - `2160h` intake: **globally `UNSUPPORTED`** (`0` non-censored training observations beyond censoring support).
  - `720h` intake & checkpoint: **`CYBERCRIME` gated `UNSUPPORTED`** (`CYBERCRIME_720H_UNSUPPORTED`), and checkpoint rows where $t_0 + 720\text{h}$ exceeds cohort follow-up cutoff (`horizon_supported[720.0] == False`) excluded cleanly.
  - Every metric table reports **both** supported-population metrics (`n_eval`, `n_events`, `ESS = (\sum w)^2 / \sum w^2`) and **overall cohort prediction availability rate**.

---

## 4. Shared Metric Definitions (Resolving `T08_MODEL_COMPARISON.md` IBS Inconsistency)

1. **Common-Grid Trapezoidal Integrated Brier Score (`IBS`):**
   $$\text{IBS}_{[h_{\min}, h_{\max}]} = \frac{1}{h_{\max} - h_{\min}} \sum_{m=1}^{M-1} (h_{m+1} - h_m)\,\frac{\text{BS}(h_m) + \text{BS}(h_{m+1})}{2}$$
   - **Common Discrete Grid A (`24h, 72h, 168h`):** Supported on **all** eligible predictions (`CYBERCRIME`, `GENERAL_GRIEVANCES`, `PROPERTY_THEFT`; `intake` and `checkpoint`) across **every** model family (`KM`, `Logistic`, `XGBoost`, `AFT`, `Cox PH`, `XGBoost Cox`).
   - **Common Discrete Grid B (`24h, 72h, 168h, 720h`):** Evaluated strictly on rows supporting all 4 horizons (`horizon_supported[720] == True`).
   - **Continuous Survival Grid (`24h..168h` and `24h..720h` step-grid, survival curves only):** Evaluated cleanly alongside discrete IBS and never compared directly against 3-point classifier IBS without labeling the grid.
2. **Primary Metrics per Track:**
   - Track A: `Uno IPCW C-index (tau = 720h)` + `IPCW MAE (h)` (reported with defined-quantile availability rate).
   - Track B: Common-grid `IBS (24–168h)` + `168h / 72h / 720h` IPCW Brier Score, `Brier Skill Score (BSS)` vs `TRAIN` weighted prevalence, `IPCW AUROC` (tie-aware), `IPCW Log Loss`, and horizon monotonicity violations.
   - Track C/D: `Wolbers truncated C-index (tau = 720h)`, `CIF IBS (24–168h)`, `|Model CIF - VAL AJ CIF|` across `{24, 72, 168, 720}h`, `max_conservation_error`.
   - Track E: Conditional Uno C (`tau = 720h`), `IBS (24–168h)`, `168h AUROC/Brier` on identical `checkpoint VAL` population (`n = 1,227`).
   - Track F: Pre-calibration `p25–p75` IPCW hit rate on substantive uncensored events (annotated `UNCALIBRATED_PENDING_T10`), crossing rate, availability rate, IQR width.
3. **Secondary Metrics:** `Harrell C-index`, `Uno C (tau = 168h)`, `Uno C (untruncated)`, `IPCW MedAE (h)`, `IPCW log1p MAE`, `ESS`, Schoenfeld PH test $p$-values.

---

## 5. Statistical Uncertainty, Robustness & Deployment Benchmarking

- **Paired Cluster Bootstrap (`B = 500` repetitions, grouped by `case_group_id`):**
  - Compare top candidates against references on identical `VAL` clusters (`1,709` intake clusters; `1,158` checkpoint clusters) with fixed deterministic seed.
  - Report point difference, percentile 95% CI, $B = 500$, cluster count, and Monte Carlo limitation ($1 / \sqrt{B} \approx 4.5\%$ quantile boundary noise; VAL already inspected earlier). **Zero in a 95% CI does NOT prove equivalence.**
- **Robustness & Structure Sensitivity:**
  - Evaluate frozen models (without retuning) on all `4` stress cohorts (`baseline_non_informative`, `heavy_tail_mixture`, `missing_priors_stress`, `surge_censoring_shift`), reporting absolute metrics and degradation $\Delta$ vs baseline stress.
  - Compare staged ablations (`full`, `no_geography`, `no_severity`, `no_pendency_priors`, `minimal_taxonomy_only`), separating **explicit state OHE** from **indirect geography via macro pendency/recovery priors**, and evaluating **log-additive dependence** (`LogNormal`/`Ridge` vs flexible non-PH/non-linear `LogLogistic`/`Cox PH`/`XGBoost`).
- **MacBook Air M4 Deployment Benchmark:**
  - Consistent hardware timer measurement (`time.perf_counter()` after `10` warm-up calls): single-request latency (`500` draws median & `p95` ms), full `VAL` batch latency (`30` draws median & `p95` ms), feature transform latency, end-to-end pipeline latency, model load time (`ms`), `tracemalloc` peak heap (`MB`), artifact size (`bytes`), and dependency/portability tier.

---

## 6. Pre-Registered Pareto Model Selection & Tie-Breaking Rules

A candidate family advances into the frozen **`T10` Calibration Shortlist** under strict minimum-justified-set rules:

1. **Hard Gates (Mandatory):**
   - `0` safeguarding abstention leaks; `0` probability `[0,1]` bounds errors; `0` competing-risk conservation errors $> 10^{-10}$; `<= 0` horizon survival monotonicity violations (`> 0` requires post-hoc isotonic repair in `T10` or demotion to fallback); verified `CAL`/`TEST` isolation.
2. **Minimum Justified Primary Set (One Best-Fit Model per Required Output Contract):**
   - **Intake Substantive Survival & Non-Resolution Curves (Track B/A):** Prefer Tier-1 Portable JSON unified survival model optimizing common-grid `IBS (24–168h)` + `72h/168h/720h` AUROC & Uno C parity unless a Tier-2 tree model demonstrates a practically meaningful improvement (`>= +0.005` Uno C or `<= -0.003` IBS with bootstrap 95% CI excluding zero AND stress advantage).
   - **Conditional Checkpoint Survival ($t_0 > 0$, Track E):** Compare Tier-1 static intake conditional ratio vs dedicated checkpoint (`LogNormal`, `Weibull`, `LogLogistic`, `Cox PH`) vs Tier-2 `XGBoost` on `VAL` + landmark age + heavy-tail stress robustness. Prefer unified survival formulation (`0` monotonicity violations, $S(t)$ curve across any $u$) over disjoint per-horizon classifiers unless clearly dominated.
   - **Observable Competing-Risk Exit Probabilities (`F_k(t | X)`, Track C/D):** Require explicit competing-risk CIF coherence (`S + sum F_k == 1.0`, AJ `VAL` error `< 2.5 pp`), distinguishing observable exit risk from hypothetical cause-specific survival.
   - **Point-Duration & Quantile Interval Experimental Reference (Track A/F):** Retain best Tier-1/Tier-2 fast point estimator (`Ridge` / `XGBoost`) + interval mechanism (`LogNormal` parametric vs `XGBoost`/conformal residual or `Quantile HGB` research baseline) for `T10` censor-aware interval calibration.
3. **Tie-Breaking Hierarchy:** When primary validation metrics are statistically indistinguishable (point differences $< 0.003$ C-index / $< 0.002$ IBS with 95% CIs crossing zero across `B = 500` clusters):
   1. Higher **cross-stress worst-case robustness** (`heavy_tail_mixture`, `missing_priors_stress`, `surge_censoring_shift`).
   2. Stronger **probability & monotonicity coherence** (`0` crossing/monotonicity defects natively).
   3. Higher **artifact portability & operational simplicity** (`Tier 1 Pure JSON` > `Tier 2 XGBoost Native JSON` > `Tier 3 joblib [research-only, rejected for serving]`).
   4. Lower **latency (`p95`), memory footprint, and artifact size**, plus lower hyperparameter/maintenance count (`1` unified survival artifact vs `5+` separate horizon models).
