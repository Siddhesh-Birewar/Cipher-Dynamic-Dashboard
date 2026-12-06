# CIPHER Resolution Prediction V2 — T09 Pareto Selection Decision & `T10` Calibration Spec

- **Decision Version:** `2.1.0-t09` | **Machine Output:** `pareto_selection` in `v2_1/t09_comparison/t09_unified_comparison_report.json`
- **Authorization Boundary:** Freezes `T10` candidate shortlist cleanly on `VAL` **without accessing sealed `CAL` or `TEST`**. Operational predictions remain strictly **`UNAVAILABLE`**.

---

## 1. Minimum Justified Model Set (Pareto Selection by Estimand & Output Contract)

Rather than combining incompatible metrics or keeping redundant learners, T09 freezes the **minimum justified shortlist** aligned cleanly to distinct prediction contracts:

| Contract / Estimand Role | Selected Primary (`T10` Target) | Companion / Benchmark Candidate(s) | Exact Quantitative & Architectural Justification |
|---|---|---|---|
| **1. Intake Cause-Specific Survival Curve $S_{\text{cs},1}(t \mid X_{\text{in}})$** | **`T08 LogNormal AFT`** (Tier-1 Pure JSON) | `T08 Cox PH (Efron)` (non-PH / non-parametric hazard check) | Best common-grid `IBS 24–168h` (`0.120588`), best continuous `IBS` (`0.1296` / `0.1584`), tied top `72h`/`720h` AUROC (`0.7685`/`0.7620`), `0` monotonicity errors, analytic quantiles (`50.09%` raw IQR hit), **`0.133 ms` E2E single latency**, and pure JSON portability (no `.joblib`/C++ runtime needed). `XGBoost` gained `+0.0045` Uno C (`95% CI > 0`) yet trailed on `IBS` (`0.1214`) and `168h` AUROC (`0.7372`), so `LogNormal AFT` wins cleanly under protocol rules. |
| **2. Conditional Remaining-Duration Survival ($t_0 > 0$)** | **`Static Intake LogLogistic/LogNormal Cond.`** vs **`Dedicated Weibull / LogLogistic / Cox PH`** (evaluate both in `T10` on `CAL`) | `Dedicated T08 Cox PH` (captures `elapsed_log1p_z` PH decay $\rho=-0.167$) | Static-intake conditioning ($S_{\text{in}}(t_0+u)/S_{\text{in}}(t_0)$) leads overall `checkpoint VAL IBS` (`0.1531` vs `0.1551`), while `Weibull AFT` (`0.1123` heavy-tail stress IBS) and `Cox PH` (`0.6831` `168h AUROC`) provide PH-free / tail robustness (`B=500` CIs all overlap zero vs `T06`). Both enter `T10 CAL` conditional calibration comparison. |
| **3. Observable Competing-Risk Exit CIFs $F_k(t \mid X)$** | **`T08 Competing-Risk Cox PH`** (Tier-1 Pure JSON, 4 causes + censoring) | **`T06 Aalen-Johansen`** (unadjusted fallback prior) | The **only** covariate-adjusted model estimating observable $F_1$ (`SUBSTANTIVE_VERIFIED_RESOLUTION`) alongside `DUPLICATE_CLOSURE`, `CITIZEN_WITHDRAWAL`, and `JURISDICTION_TRANSFER` with exact conservation (`<= 7.77e-15`), `0` monotonicity violations, and sub-`1.9 pp` `VAL` AJ error — preventing `+3.24`–`+9.70 pp` naive `1 - S` overestimation bias. |
| **4. Duration Point-Estimate & Uncertainty Research Benchmarks** | **`T06 Ridge`** (Tier-1 JSON point ref) + **`T07 XGBoost`** (Tier-2 Native JSON point ref) | **`LogNormal AFT` quantiles** + **`Quantile HGB`** (`p25/p50/p75`, Tier-3 research-only benchmark) | Retain `Ridge` (`144.1h` MAE, `0.007ms`) and `XGBoost` (`0.7050` intake / `0.6685` cp Uno C, `~1 ms` native JSON) strictly as cause-specific duration benchmarks; retain `LogNormal` vs `Quantile HGB` strictly to evaluate censor-aware interval calibration in `T10` without shipping `.joblib`. |

### Explicit Rejections for Primary Serving
- **`Quantile HGB` (`T07`):** **Rejected for serving** (`sklearn` `.joblib` Tier-3 binary forbidden in lightweight/safe serving; `any_crossing_violation = True` on checkpoint `VAL`; `25.7 ms` single latency — `~200x` slower than `LogNormal`). Retained strictly as a research comparator inside `T10`.
- **`RandomForest` & `HistGradientBoosting` Horizon/Duration (`T07`):** **Rejected** (~39 MB across 40+ disjoint `.joblib` files, slower inference, outperformed/matched cleanly by native-JSON `XGBoost` and unified `AFT`).
- **`T06 Logistic` Disjoint Horizons:** **Rejected as primary** because `4` independent logistic classifiers cannot produce coherent conditional curves $S(t_0+u \mid t_0)$ or arbitrary continuous horizons, while achieving virtually identical `24–168h` IBS (`0.120851` vs `0.120588` `LogNormal AFT`).
- **`Kaplan-Meier` & `Aalen-Johansen` as Standalone Predictors:** **Rejected as primaries** (`Uno C 0.625` intake vs `0.700+`), retained strictly as fallback empirical priors (`T11`/`T12`).
- **`XGBoost Cox` (`T08`):** **Rejected** (`IBS 0.1225` / `0.1565` trails `Cox PH` & `LogNormal`, slower single latency, adds Booster + Breslow step complexity without benefit).

---

## 2. Explicit Output Ownership Rules (Preventing Output Conflation)

Each retained model may supply **only** its mathematically valid estimand:
- `LogNormal AFT` / `Cox PH` / `LogLogistic` / `Weibull`: cause-specific substantive non-resolution curve $S_{\text{cs},1}(t \mid X)$ & conditional curve $S_{\text{cs},1}(t_0+u \mid t_0, X)$, **explicitly labeled hypothetical cause-specific (given no competing exit)**, with unsupported domain/`720h+` tail quantiles gated `NaN`.
- `Competing-Risk Cox`: observable cumulative exit probabilities $F_1(t \mid X)$ (`substantive`) and $F_k(t \mid X)$ (`duplicate`, `withdrawal`, `transfer`) + overall survival $S_{\text{all}}(t \mid X)$, returning unavailable CIF quantiles whenever competing exits prevent crossing $q$.
- **Outstanding Feature Not Implemented:** Statutory SLA milestone breach prediction (`milestone_targets.parquet`) is **not** produced by any shortlisted model and remains cleanly separated from static statutory policy lookup.

---

## 3. Pre-Registered `T10` Calibration Plan (Strictly Deferred to `T10` on Sealed `CAL`)

1. **Probability Calibration (`CAL` Only):** Fit out-of-sample monotone Platt/logistic scaling and isotonic/beta recalibration (verified cross-validated inside `CAL` before final reporting) for discrete closure/residual horizons (`24h, 72h, 168h, 720h` excluding `CYBERCRIME` and long-landmark censored gates) using `TRAIN`-derived IPCW horizon weights (`CAL` outcomes never touched in `T09`).
2. **Competing-Risk Probability Coherence:** Re-normalize calibrated cause-specific hazards or simplex-project $(F_1, F_2, F_3, F_4, S_{\text{all}})$ at every horizon so $\hat{S}_{\text{all}}(t \mid X) + \sum_{k=1}^4 \hat{F}_k(t \mid X) \equiv 1.0$ and cumulative incidences remain strictly non-decreasing.
3. **Censor-Aware Conformal / Distribution Interval Calibration:** **Ordinary split-conformal quantiles are invalid under right-censoring.** `T10` must apply **IPCW-weighted conformalized quantile regression / IPCW-weighted survival distribution calibration** strictly on `CAL` (accounting for both administrative censoring and informative competing exits, with formal handling of partially observed uncensored intervals `T_obs > t` vs events), never fitting uncensored-only naive conformal bands.
4. **Sample & Subgroup Support Audit on `CAL`:** Audit calibration strata counts (`GENERAL_GRIEVANCES`, `PROPERTY_THEFT`, `CYBERCRIME`, `severity_tier`, `jurisdiction_tier`, `landmark_hours`, prior fallback strata) on `CAL`; require minimum subgroup effective sample size (`ESS >= 50`) before claiming subgroup calibration, and evaluate ECE, Brier decomposition, and IPCW-coverage errors.
5. **Final Sealed `TEST` & Failure / Abstention Gate Criteria:** Freeze exact `T10` calibrators and probability thresholds *before* single-shot `T14 TEST` evaluation. Automatic abstention / rejection triggers in `T10`/`T11`: `CHILD_PROTECTION`/`WOMEN_SAFETY` always `UNAVAILABLE`; `2160h` & `CYBERCRIME 720h` always `UNAVAILABLE`; extrapolated quantiles beyond horizon support flagged `UNAVAILABLE`; poorly calibrated slices (`ECE > 0.05` or `BSS <= 0`) gated or escalated to conservative fallback priors. Operational dashboard status remains **`UNAVAILABLE`**.
