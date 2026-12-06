# CIPHER View C V2 (`2.1.0-t04`) — Stratified Survival & IPCW Exploratory Report

**Cohort Analyzed:** `ml/artifacts/resolution_prediction/v2_1/` (`seed=20261206`, `config_hash=a23e0f2e...68de7`)  
**Protocol:** Exploratory Kaplan-Meier, Nelson-Aalen, Aalen-Johansen, and censoring KM fitted on **`TRAIN` (`n = 15,000`)**; descriptive stratifications on `TRAIN+CAL+VAL` (`n = 21,250`). **`TEST` (`n = 3,750`) kept sealed from tuning decisions.**  
**Visualizations (gitignored SVG):** `aalen_johansen_cif.svg`, `censoring_km_by_domain.svg`, `domain_median_durations.svg`, `km_survival_by_domain.svg`, `stress_scenario_comparison.svg`.

---

## 1. Kaplan-Meier Survival & Nelson-Aalen Cumulative Hazard (`TRAIN`, `n = 15,000`)

| Domain | `TRAIN` `n` | KM Median (`h`) | `S(72h)` [95% CI] | `S(168h)` [95% CI] | `S(720h)` [95% CI] | `H_NA(720h)` | Risk Set @ `720h` |
|---|---|---|---|---|---|---|---|
| `CYBERCRIME` | `5,300` | `152.73` | `0.7913` `[0.780, 0.803]` | `0.4555` `[0.440, 0.471]` | `0.0399` `[0.025, 0.054]` | `3.2050` | `9` |
| `WOMEN_SAFETY` | `2,193` | `184.73` | `0.8787` `[0.865, 0.893]` | `0.5414` `[0.519, 0.564]` | `0.0466` `[0.034, 0.059]` | `3.0569` | `39` |
| `CHILD_PROTECTION` | `1,497` | `254.44` | `0.9030` `[0.888, 0.918]` | `0.6780` `[0.653, 0.703]` | `0.1381` `[0.115, 0.161]` | `1.9762` | `86` |
| `GENERAL_GRIEVANCES` | `2,334` | `256.92` | `0.9374` `[0.927, 0.947]` | `0.6992` `[0.680, 0.719]` | `0.1161` `[0.101, 0.131]` | `2.1511` | `175` |
| `PROPERTY_THEFT` | `3,676` | `271.39` | `0.9321` `[0.924, 0.940]` | `0.6941` `[0.678, 0.710]` | `0.1341` `[0.119, 0.149]` | `2.0073` | `215` |

*Tail Support Observation:* In `CYBERCRIME`, only `9` cases remain at risk at `720h` because the configured observation window stops at `censor_max_hours = 720h`. Extrapolating substantive survival beyond `720h` in `CYBERCRIME` has zero empirical support.

---

## 2. Competing-Risk Analysis: Aalen-Johansen CIF vs Naive `1 - KM` (`TRAIN`)

| Horizon | Overall `S_all(t)` | Aalen-Johansen `CIF_substantive` | Aalen-Johansen `CIF_competing` | Naive `1 - KM(cs)` | **Naive Overestimation Bias** |
|---|---|---|---|---|---|
| `72h` | `0.8211` | `0.1203` | `0.0586` | `0.1254` | **`+0.51 pp`** |
| `168h` | `0.5315` | `0.3785` | `0.0900` | `0.4077` | **`+2.91 pp`** |
| `720h` | `0.0777` | `0.8183` | `0.1040` | `0.9097` | **`+9.14 pp`** |
| `1440h` | `0.0150` | `0.8810` | `0.1040` | `0.9826` | **`+10.16 pp`** |

*Conclusion:* Treating `DUPLICATE_CLOSURE`, `CITIZEN_WITHDRAWAL`, and `JURISDICTION_TRANSFER` as ordinary non-informative censoring overstates long-horizon substantive resolution probabilities by **`+9.14 pp` to `+10.16 pp`**. Downstream survival models (`T08+`) must model cause-specific hazards or competing-risk CIF explicitly.

---

## 3. IPCW Weighting & Censoring Floor Audit (`TRAIN`-Only Left-Limit KM)

- **Why Domain-Conditional $\hat{G}_{\text{TRAIN}}(t \mid d)$ is Mandatory:** Maximum TRAIN follow-up differs across domains (`CYBERCRIME = 717.56h`, `WOMEN_SAFETY = 1,322.88h`, `CHILD_PROTECTION = 1,410.05h`, `PROPERTY_THEFT = 1,437.58h`, `GENERAL_GRIEVANCES = 2,288.54h`).
- **Unsupported Horizons Explicit Flag (`closure_{h}h_horizon_supported`):**
  - `24h`, `72h`, `168h`: supported across all 5 domains (`max_weight = 1.0132`, `1.0936`, `1.2864`; Kish ESS `20,684.3`, `19,043.2`, `17,203.3`).
  - `720h`: **unsupported for `CYBERCRIME`** (`max_weight = 2.3639`, `supported_count = 10,239`, Kish `ESS = 9,781.2`).
  - `2160h`: **unsupported across all 5 domains** (`supported_weight_count = 0`; insufficient `n_risk` and `raw_g_hat < 0.05`). Zero weights are assigned rather than validating `20.0x` floored weights.
- **Clipping Floor Sensitivity on Observed Events (`floor_0.02` -> `0.05` -> `0.10`):**
  - Max weight drops `22.6525 -> 20.0000 -> 10.0000` (`pct_clipped_events = 0.0% -> 0.007% -> 0.047%`), while Kish ESS remains stable at `12,692.5 -> 12,742.2 -> 13,032.5` (`86.1% -> 86.44% -> 88.41%` of eligible events).

---

## 4. Stratified Descriptive Statistics (`TRAIN+CAL+VAL`, `n = 21,250`)

- **By Domain (`observed_median_h`):** `CYBERCRIME: 107.13h` (`cens=24.78%`), `WOMEN_SAFETY: 147.90h` (`cens=19.86%`), `CHILD_PROTECTION: 191.03h` (`cens=24.06%`), `PROPERTY_THEFT: 199.91h` (`cens=23.70%`), `GENERAL_GRIEVANCES: 211.27h` (`cens=11.22%`).
- **By Severity:** Monotonic gradient verified on isolated diagnostic latent medians (`LOW = 296.60h`, `MEDIUM = 226.58h`, `HIGH = 175.14h`, `CRITICAL = 149.17h`).
- **By Non-Circularity Audit:** Smooth density near policy deadlines (`24h: 0.00358`, `72h: 0.00353`, `168h: 0.00231`, `504h: 0.00028` per `±0.5h` bin) and low single-feature `log(Y)` $R^2$ (`domain_id: 0.1023`, `severity_tier: 0.0297`, `has_initial_evidence: 0.0129`, `jurisdiction_tier: 0.0068`).

---

## 5. Stress Scenarios Comparison (`500` Cases Each, `v2_1`)

| Scenario (`hazard_family`) | Substantive | Admin Censored | Competing | Missing Police Prior | Observed Median (`h`) | Observed `p95` (`h`) | `G(720h)` Global |
|---|---|---|---|---|---|---|---|
| `BASELINE_NON_INFORMATIVE` (`LOGNORMAL`) | `65.6%` | `22.4%` | `12.0%` | `6.8%` | `147.87` | `604.58` | `0.3196` |
| `HEAVY_TAIL_MIXTURE` (`MIXTURE_LOGNORMAL`) | `61.4%` | `27.2%` | `11.4%` | `6.8%` | `175.39` | `865.65` | `0.3752` |
| `MISSING_PRIORS_STRESS` (`WEIBULL`) | `70.6%` | `18.0%` | `11.4%` | `24.8%` | `136.89` | `662.55` | `0.5105` |
| `SURGE_CENSORING_SHIFT` (`PIECEWISE_EXP`) | `55.8%` | `34.2%` | `10.0%` | `6.8%` | `93.46` | `525.47` | `0.1146` |

*Scientific Caveat:* All subgroup rates and timing statistics describe the **simulated V2 benchmark synthetic process (`is_training_eligible_operational = False`)** — they must never be cited as empirical Indian criminal-justice or grievance durations.
