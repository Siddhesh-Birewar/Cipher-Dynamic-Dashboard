# CIPHER Resolution Prediction V2 — T10 Calibration & Censor-Aware Uncertainty Protocol

- **Protocol Version:** `2.1.0-t10`
- **Branch:** `feature/resolution-prediction-v2`
- **Status:** **Frozen prior to accessing `CAL` outcomes** (`TEST` remains 100% sealed until `T14`)
- **Epistemic & Operational Disclosures:**
  - `CAL` is authorized strictly in `T10` for calibration **method selection, grouped out-of-fold assessment, and final calibration-layer fitting**. In-sample `CAL` diagnostics after final fitting **must not** be presented as independent validation, and `CAL` will not be an untouched test set afterward.
  - All datasets and base models remain **synthetic experimental artifacts** (`is_synthetic = true`, `is_training_eligible_operational = false`). Operational predictions remain strictly **`UNAVAILABLE`**.
  - Horizon breach probabilities represent **closure / residual-duration non-resolution thresholds**, **never statutory SLA milestone breach probabilities** (which remain unimplemented and separated from static statutory policy lookup).

---

## 1. Frozen Base Candidate Shortlist (No Base Retraining, No New Families)

| Model Family | Artifact Source & Format | Role in `T10` | Target Estimand |
|---|---|---|---|
| **`LogNormal AFT`** (`T08`) | `t08_survival_models/intake_survival_v2_1_t08.json` (Tier 1 JSON) | Primary intake survival + static conditional comparator | Cause-specific substantive non-resolution $S_{\text{cs},1}(t \mid X)$ & conditional $S_{\text{cs},1}(t_0+u \mid t_0, X_{\text{in}})$ |
| **`LogLogistic AFT`** (`T08`) | `t08_survival_models/{mode}_survival_v2_1_t08.json` (Tier 1 JSON) | Static intake conditional + dedicated checkpoint candidate | Cause-specific residual/conditional $S_{\text{cs},1}$ & `p25–p75`, `p10–p90` |
| **`Weibull AFT`** (`T08`) | `t08_survival_models/checkpoint_survival_v2_1_t08.json` (Tier 1 JSON) | Dedicated checkpoint parametric survival | Cause-specific residual survival $S_{\text{cs},1}(u \mid t_0, X)$ & quantiles |
| **`Cox PH (Efron)`** (`T08`) | `t08_survival_models/{mode}_survival_v2_1_t08.json` (Tier 1 JSON) | Intake PH comparator + dedicated checkpoint candidate | Non-parametric baseline + PH relative risk $S_{\text{cs},1}(t \mid X)$ |
| **`Competing-Risk Cox`** (`T08`) | `t08_survival_models/{mode}_survival_v2_1_t08.json` (Tier 1 JSON) | Primary observable outcome CIF model (4 causes + censoring) | Observable $F_1 \dots F_4(t \mid X)$ & event-free $S_{\text{all}}(t \mid X)$ |
| **`Aalen-Johansen`** (`T06`) | `baselines/{mode}_baselines_v2_1_t06.json` (Tier 1 JSON) | Unadjusted stratum empirical CIF reference | Stratum observable $F_1(h)$ & $F_{\text{comp}}(h)$ |
| **`Ridge` / `XGBoost`** (`T06`/`T07`) | JSON / XGB Native JSON | Duration point benchmarks (preserved untouched for `T14 TEST`) | Cause-specific point duration (hours) |
| **`Quantile HGB`** (`T07`) | `t07_models/{mode}/*_quantile_hgb_*.joblib` (Tier 3 Research Only) | Isolated research-only `p25–p75` interval comparator | Conditional regression quantiles (`p25, p50, p75` ONLY — zero `p10`/`p90` fabrication) |

---

## 2. Separated Prediction Estimands (Strict Non-Conflation)

`T10` enforces strict separation between six mathematical estimands:
1. **Cause-Specific Hazard Survival ($S_{\text{cs},1}(t \mid X)$):** Probability of remaining substantively unresolved past $t$ *in a hypothetical world where competing closures were removed*. **Not** equal to the naive conditional probability of resolution given no competing exit before $t$ except under cause-independence; calibrated/evaluated with IPCW censoring weights treating competing exits as censored at their event time.
2. **Observable Substantive-Resolution CIF ($F_1(t \mid X) = P(T \le t, J = 1 \mid X)$):** Marginal subdistribution probability of substantive resolution in the actual presence of duplicate/withdrawal/transfer closures. Calibrated using administrative IPCW weights where early competing exits carry known $Y_{1}(h) = 0$.
3. **Competing-Event CIFs ($F_k(t \mid X), k \in \{2, 3, 4\}$):** Observable cumulative incidence of `DUPLICATE_CLOSURE` ($k=2$), `CITIZEN_WITHDRAWAL` ($k=3$), and `JURISDICTION_TRANSFER` ($k=4$).
4. **All-Cause Event-Free Survival ($S_{\text{all}}(t \mid X)$):** Probability of neither substantive nor competing closure before $t$, satisfying $\hat{S}_{\text{all}}(t \mid X) + \sum_{k=1}^4 \hat{F}_k(t \mid X) \equiv 1.0$.
5. **Conditional Remaining Survival ($S_{\text{cs},1}(t_0+u \mid T > t_0, X)$):** Residual survival from checkpoint landmark $t_0 > 0$, evaluated with landmark-conditional IPCW weights $G(t_0) / G(t_0 + \cdot)$.
6. **Actual Statutory Milestone Breach:** **Unimplemented** in ML models; statutory SLA rules remain independent.

---

## 3. Candidate Calibration Methods & Selection Rules

All calibration candidates are compared via **grouped `5`-fold `case_group_id` cross-fitting within `CAL`** (`0` case-group leakage between calibration fit folds and OOF evaluation folds). **`identity` (no recalibration) is always a first-class candidate**:

### A. Cause-Specific Survival Calibration (`S_cs1(t | X)`)
1. **`identity`:** Uncalibrated model survival $S(t \mid X)$.
2. **`power_cumulative_hazard`:** Global Weibull-scale cumulative hazard transformation $\tilde{H}(t \mid X) = \exp(\alpha)\,[H(t \mid X)]^\gamma$ ($\gamma > 0$), minimizing pooled IPCW horizon log-loss across supported `{24, 72, 168, 720}h` horizons. Preserves $S(0)=1$, strict monotonicity, and valid static conditional Bayes ratios $S_{\text{cal}}(t_0+u)/S_{\text{cal}}(t_0)$.
3. **`shared_logit_shift_scale`:** Global logistic transformation $\text{logit}(\tilde{S}(t \mid X)) = a + b\,\text{logit}(S(t \mid X))$ ($b \in [0.25, 4.0]$) shared across all $t > 0$. Strictly preserves $S(0)=1$, $[0, 1]$ bounds, and monotonicity across all horizons without independent per-horizon crossing.
4. **`monotone_pav_curve`:** Regularized monotone Pool-Adjacent-Violators (PAV) step/linear map $g: S \mapsto \tilde{S} \in [0, 1]$ pooled across equal-horizon-mass IPCW observations (anchored at $g(0)=0, g(1)=1$, enabled only when pooled `n_eff >= 150`).

*Static vs Dedicated Conditional Protocol:* Compare out-of-fold `CAL` per-horizon & common-grid `IBS (24–168h)` + `IPCW Log Loss` across calibrated **static conditional** (`LogNormal`, `LogLogistic`) vs calibrated **dedicated checkpoint** (`LogLogistic`, `Weibull`, `Cox PH`). Select static conditional iff it beats or matches dedicated models within `< 0.002 IBS` while keeping Tier-1 simplicity cleanly across landmarks; otherwise preserve both clearly if dedicated captures non-PH landmark attenuation cleanly on `CAL`.

### B. Competing-Risk Joint Hazard Calibration ($F_1 \dots F_4, S_{\text{all}}$)
Independent per-horizon simplex normalization across separately adjusted causes can break CIF monotonicity over time; therefore **`T10` uses joint hazard recalibration + exact product-integral reconstruction**:
1. **`identity`:** Raw 4-cause cumulative hazards $dH_k(t \mid X)$ and discrete CIF integration.
2. **`joint_hazard_scale`:** Optimize positive per-cause hazard multipliers $\gamma_1, \dots, \gamma_4 \in [0.25, 4.0]$ on IPCW multi-cause Brier + LogLoss across `{24, 72, 168, 720}h`, then reconstruct $\tilde{S}_{\text{all}}(t \mid X)$ and $\tilde{F}_k(t \mid X)$ exactly via the continuous competing-risk integral.
3. **`power_cause_hazard`:** Per-cause scale+shape adjustment $\tilde{H}_k(t \mid X) = \alpha_k\,[H_k(t \mid X)]^{\beta_k}$ reconstructed identically via interval increments $\Delta \tilde{H}_k$, preserving $S_{\text{all}}(0)=1$, $\tilde{F}_k(0)=0$, monotonicity, and $\hat{S}_{\text{all}} + \sum \hat{F}_k \equiv 1.0$.

### C. Censor-Aware Uncertainty & Quantile Calibration (`p25–p75` = `50%`, `p10–p90` = `80%`)
1. **Theoretical Disclosure:** Ordinary split conformal intervals assume exchangeability of *fully observed* $(X, Y)$ pairs and **break under right censoring**. IPCW-weighted quantile / conformalized residual methods rely on conditional independent censoring given domain ($C \perp T \mid D$), positivity ($G(t \mid d) \ge \epsilon > 0$), and bounded support ($\le 720\text{h}$), delivering **asymptotic IPCW-estimated coverage under stated assumptions — NOT distribution-free finite-sample coverage guarantees**.
2. **Methods Compared (`5`-fold `CAL` OOF):**
   - **`identity_quantile`:** Raw distribution quantiles (strictly gated `null` if $> 720\text{h}$ or unreachable).
   - **`calibrated_surv_quantiles`:** Direct quantile inversion of the selected calibrated survival/CIF curve $\tilde{S}_{\text{cal}}^{-1}(1 - q)$ or $\tilde{F}_{1,\text{cal}}^{-1}(q)$ (automatically guaranteeing quantile ordering and zero survival/interval mismatch).
   - **`ipcw_cqr_log_scale`:** Censor-aware conformalized log-scale margin fit strictly on `TRAIN`-derived IPCW-weighted `CAL` calibration folds (`s_i = max(log1p(q_low) - log1p(y), log1p(y) - log1p(q_high)) / log_width`, scaled via weighted empirical $(1-\alpha)$-quantile and bounded cleanly `<= 720h`; unreachable expanded upper bounds return `null` rather than fabricating truncated horizons).
   - **`Quantile HGB`:** Evaluated strictly on **`p25–p75` ONLY** (isolated research comparator).

---

## 4. Horizon Support, Subgroup Screening & Selection Rules

- **Supported Horizons:** `24h`, `72h`, `168h`, and `720h` (`CYBERCRIME` and long checkpoints excluded at `720h`); `2160h` remains globally `UNSUPPORTED`.
- **Minimum Support & Subgroup Criteria (`Section 10`):**
  - Screening threshold: `n >= 50`, **`ESS >= 50`**, `events >= 10`, and `non_events >= 10` per horizon slice. `ESS >= 50` is strictly an initial screening heuristic, **never proof of statistical power**.
  - Any subgroup failing these bounds is explicitly flagged `INSUFFICIENT_SUPPORT` (never silently dropped).
  - Safeguarding (`CHILD_PROTECTION`, `WOMEN_SAFETY`) remains strictly **`UNAVAILABLE`** (`0` predictions emitted).
- **Method Selection Rule (`Section 6, 7, 11`):**
  1. Reject any calibrator with $> 0$ probability bounds violations, $> 0$ survival/CIF monotonicity violations, conservation error $> 10^{-10}$, or quantile ordering crossings (`> 0`).
  2. Require strict OOF `CAL` improvement: select alternative over **`identity`** only if **OOF `IBS (24–168h)` improves by at least `0.0002`** (or competing-risk mean CIF IBS improves by `>= 0.0002` with **OOF `ECE <= identity ECE`** and no degradation in `IPCW Log Loss`). Otherwise retain **`identity`** cleanly.
  3. Provisional diagnostic flags for `T11` handoff: **`ECE > 0.05` or `BSS <= 0`** trigger subgroup/horizon review notes (not safety proofs).
- **Final `TEST` Evaluation Protocol (`T14`):** `CAL` parameters selected via OOF are refitted once on all eligible `CAL` rows, frozen in `calibrator_v2_1_t10.json` with SHA-256 checksums, and evaluated **exactly once** on sealed `TEST` at `T14`.
