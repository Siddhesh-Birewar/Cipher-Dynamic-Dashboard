# T10 Out-of-Sample Probability Calibration Report (`2.1.0-t10`)

- **Milestone / Status:** `T10` — Calibration & Uncertainty (`CAL` split only; operational predictions remain `UNAVAILABLE`)
- **Evaluated Partition:** `CAL` (`3,750` intake rows / `2,789` supported + `961` excluded safeguarding across `3,335` unique `case_group_id` clusters; `2,566` checkpoint rows / `1,883` supported + `683` excluded safeguarding across `2,367` clusters)
- **Untouched Sealed Partition:** `TEST` remained **100% untouched** (`test_remained_sealed = true`)
- **Cross-Fitting Protocol:** Pre-registered `CALIBRATION_PROTOCOL.md`, `5`-fold grouped CV partitioned by `case_group_id` with verified zero group leakage across folds (and cross-mode group exclusion when deriving conditional checkpoint predictions from intake calibrators).
- **Tolerance Gate for Selecting Recalibration Over `identity`:** Require strict zero monotonicity/bound violations and at least `0.0002` improvement in OOF `IBS (24h–168h)` without worsening mean IPCW Log Loss (`T10_IMPROVEMENT_TOL_IBS = 0.0002`).

> **Epistemic Selection Notice:** On `CAL`, both overall survival models and the 4-cause Competing-Risk Cox models are already well calibrated raw; every parametric or isotonic recalibrator failed to improve OOF `IBS (24h–168h)` by `>= 0.0002` (or degraded OOF Log Loss), so the `identity` calibrator was selected across all 7 survival models and both competing-risk bundles. Full-`CAL` refit diagnostics therefore match raw `CAL` identically, are **in-sample selection diagnostics only**, and **must not** be reported as independent validation (`TEST` stays sealed until `T14`).

---

## 1. Per-Horizon Survival & Competing-Risk Calibration Metrics (`CAL` OOF)

All metrics below use `TRAIN`-only censoring weights ($\hat{G}_{\text{TRAIN}}(t^- \mid d_i)$ / landmark conditional weights) over supported `CAL` cases meeting `n >= 50`, `ESS >= 50`, and `events/non_events >= 10`. `2160h` everywhere and `720h` in `CYBERCRIME` remain **UNSUPPORTED** (`0` evaluation rows).

| Mode | Model | Estimand | Horizon | Support status | Raw ECE | OOF Calibrated ECE | Raw IPCW Brier | OOF Calibrated IPCW Brier | Raw IPCW Log Loss | OOF Calibrated IPCW Log Loss | Calibration Intercept | Calibration Slope | Availability rate |
|---|---|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Intake | `lognormal` (Primary) | Cause-specific `P(T > t \| X)` | `24h` | `SUPPORTED` (`n=2,713`, `ESS=2712.88`) | `0.000917` | `0.000917` (`identity`) | `0.010900` | `0.010900` | `0.051938` | `0.051938` | `-0.138165` | `1.014581` | `0.7235` |
| Intake | `lognormal` (Primary) | Cause-specific `P(T > t \| X)` | `72h` | `SUPPORTED` (`n=2,492`, `ESS=2489.68`) | `0.010657` | `0.010657` (`identity`) | `0.099422` | `0.099422` | `0.328563` | `0.328563` | `-0.067953` | `1.044365` | `0.6645` |
| Intake | `lognormal` (Primary) | Cause-specific `P(T > t \| X)` | `168h` | `SUPPORTED` (`n=2,257`, `ESS=2242.29`) | `0.016977` | `0.016977` (`identity`) | `0.201195` | `0.201195` | `0.586959` | `0.586959` | `-0.029836` | `1.034333` | `0.6019` |
| Intake | `lognormal` (Primary) | Cause-specific `P(T > t \| X)` | `720h` | `SUPPORTED_NON_CYBER` (`n=1,078`, `ESS=1032.42`) | `0.010433` | `0.010433` (`identity`) | `0.105450` | `0.105450` | `0.354524` | `0.354524` | `+0.027006` | `0.989020` | `0.2875` |
| Intake | `cox_ph` | Cause-specific `P(T > t \| X)` | `24h` | `SUPPORTED` (`n=2,713`, `ESS=2712.88`) | `0.000707` | `0.000707` (`identity`) | `0.011071` | `0.011071` | `0.055436` | `0.055436` | `-2.689361` | `1.682550` | `0.7235` |
| Intake | `cox_ph` | Cause-specific `P(T > t \| X)` | `72h` | `SUPPORTED` (`n=2,492`, `ESS=2489.68`) | `0.027598` | `0.027598` (`identity`) | `0.101321` | `0.101321` | `0.338558` | `0.338558` | `-0.987274` | `1.617959` | `0.6645` |
| Intake | `cox_ph` | Cause-specific `P(T > t \| X)` | `168h` | `SUPPORTED` (`n=2,257`, `ESS=2242.29`) | `0.026898` | `0.026898` (`identity`) | `0.202215` | `0.202215` | `0.589621` | `0.589621` | `-0.036782` | `1.199999` | `0.6019` |
| Intake | `cox_ph` | Cause-specific `P(T > t \| X)` | `720h` | `SUPPORTED_NON_CYBER` (`n=1,078`, `ESS=1032.42`) | `0.014085` | `0.014085` (`identity`) | `0.105654` | `0.105654` | `0.358611` | `0.358611` | `-0.425844` | `0.749330` | `0.2875` |
| Checkpoint | `static_conditional_loglogistic` (Primary) | Conditional cause-specific `S(t_0 + d \| T > t_0, X_0)` | `24h` | `SUPPORTED` (`n=1,810`, `ESS=1809.66`) | `0.003630` | `0.003630` (`identity`) | `0.048371` | `0.048371` | `0.186138` | `0.186138` | `-0.199859` | `1.097151` | `0.7054` |
| Checkpoint | `static_conditional_loglogistic` (Primary) | Conditional cause-specific `S(t_0 + d \| T > t_0, X_0)` | `72h` | `SUPPORTED` (`n=1,676`, `ESS=1673.34`) | `0.024578` | `0.024578` (`identity`) | `0.135527` | `0.135527` | `0.426364` | `0.426364` | `+0.008593` | `1.060911` | `0.6532` |
| Checkpoint | `static_conditional_loglogistic` (Primary) | Conditional cause-specific `S(t_0 + d \| T > t_0, X_0)` | `168h` | `SUPPORTED` (`n=1,532`, `ESS=1516.42`) | `0.021218` | `0.021218` (`identity`) | `0.215488` | `0.215488` | `0.617664` | `0.617664` | `+0.015505` | `0.956060` | `0.5970` |
| Checkpoint | `static_conditional_loglogistic` (Primary) | Conditional cause-specific `S(t_0 + d \| T > t_0, X_0)` | `720h` | `SUPPORTED_NON_CYBER` (`n=829`, `ESS=785.30`) | `0.026009` | `0.026009` (`identity`) | `0.113861` | `0.113861` | `0.375642` | `0.375642` | `+0.424808` | `1.120463` | `0.3231` |
| Checkpoint | `loglogistic` (Dedicated) | Landmark residual `S_r(d \| X_{t0})` | `168h` | `SUPPORTED` (`n=1,532`, `ESS=1516.42`) | `0.037963` | `0.037963` (`identity`) | `0.214723` | `0.214723` | `0.617026` | `0.617026` | `+0.059796` | `1.088162` | `0.5970` |
| Checkpoint | `weibull` (Dedicated) | Landmark residual `S_r(d \| X_{t0})` | `168h` | `SUPPORTED` (`n=1,532`, `ESS=1516.42`) | `0.028458` | `0.028458` (`identity`) | `0.215338` | `0.215338` | `0.618615` | `0.618615` | `-0.063421` | `1.159992` | `0.5970` |
| Checkpoint | `cox_ph` (Dedicated) | Landmark residual `S_r(d \| X_{t0})` | `168h` | `SUPPORTED` (`n=1,532`, `ESS=1516.42`) | `0.032418` | `0.032418` (`identity`) | `0.215436` | `0.215436` | `0.619087` | `0.619087` | `-0.021469` | `1.201454` | `0.5970` |
| Intake | `competing_cox` (`F_1` Substantive) | Observable substantive CIF `F_1(t \| X)` | `24h` | `SUPPORTED` (`n=2,772`, `ESS=2771.88`) | `0.000821` | `0.000821` (`identity`) | `0.010845` | `0.010845` | `—` (`mean 0.167600`) | `—` (`mean 0.167600`) | `—` | `1.663695` | `0.7392` |
| Intake | `competing_cox` (`F_1` Substantive) | Observable substantive CIF `F_1(t \| X)` | `72h` | `SUPPORTED` (`n=2,646`, `ESS=2643.45`) | `0.026036` | `0.026036` (`identity`) | `0.097437` | `0.097437` | `—` | `—` | `—` | `1.588541` | `0.7056` |
| Intake | `competing_cox` (`F_1` Substantive) | Observable substantive CIF `F_1(t \| X)` | `168h` | `SUPPORTED` (`n=2,496`, `ESS=2479.34`) | `0.022446` | `0.022446` (`identity`) | `0.201893` | `0.201893` | `—` | `—` | `—` | `1.191134` | `0.6656` |
| Intake | `competing_cox` (`F_1` Substantive) | Observable substantive CIF `F_1(t \| X)` | `720h` | `SUPPORTED_NON_CYBER` (`n=1,220`, `ESS=1170.50`) | `0.011081` | `0.011081` (`identity`) | `0.161948` | `0.161948` | `—` | `—` | `—` | `0.967523` | `0.3253` |
| Checkpoint | `competing_cox` (`F_1` Substantive) | Observable conditional CIF `F_1(t_0+d \| T>t_0)` | `168h` | `SUPPORTED` (`n=1,657`, `ESS=1640.28`) | `0.031487` | `0.031487` (`identity`) | `0.215364` | `0.215364` | `—` (`mean 0.170375`) | `—` (`mean 0.170375`) | `—` | `1.186154` | `0.6458` |

---

## 2. Method Comparison Summary (`IBS 24h–168h` & Method Selection Justification)

| Candidate | `identity` (Raw) `IBS_3` | `power_cumulative_hazard` `IBS_3` | `shared_logit_shift_scale` `IBS_3` | `monotone_pav_curve` `IBS_3` | Winning Method (`CAL` OOF) | Reason |
|---|---:|---:|---:|---:|---|---|
| `intake__lognormal` | `0.118593` | `0.118605` | `0.118600` | `0.119009` | `identity` | Raw ECE `0.009746`, LogLoss `0.330496` beats all alternatives |
| `intake__cox_ph` | `0.119911` | `0.119935` | `0.119848` | `0.119942` | `identity` | `-0.000063` gain `< 0.0002` threshold (`ECE` worsens `0.0173 -> 0.0190`) |
| `checkpoint__static_conditional_loglogistic` | `0.147655` | `0.147651` | `0.147679` | `0.149039` | `identity` | `-0.000004` gain `< 0.0002` threshold; raw ECE `0.018859` is cleaner |
| `checkpoint__static_conditional_lognormal` | `0.147398` | `0.147406` | `0.147407` | `0.148703` | `identity` | Best `identity` `IBS_3` and `LogLoss` (`0.401140`) |
| `checkpoint__loglogistic` (Dedicated) | `0.148273` | `0.148338` | `0.148343` | `0.148163` | `identity` | PAV increases OOF LogLoss `0.405367 -> 0.408787` & gains `< 0.0002` |
| `checkpoint__weibull` (Dedicated) | `0.149376` | `0.149909` | `0.149776` | `0.149189` | `identity` | PAV increases OOF LogLoss `0.410058 -> 0.412583` & gains `< 0.0002` |
| `checkpoint__cox_ph` (Dedicated) | `0.149475` | `0.149820` | `0.149736` | `0.149426` | `identity` | PAV increases OOF LogLoss `0.409304 -> 0.412930` & gains `< 0.0002` |

### Static Conditional vs Dedicated Checkpoint Resolution (`T10` Protocol Check)

- Selected `static_conditional_loglogistic` (coherent intake `LogLogistic` survival curve conditioned on landmark $t_0$): `IBS (24h–168h) = 0.147655`, `Mean ECE = 0.018859`, `Mean LogLoss = 0.401452`.
- Best dedicated checkpoint model `loglogistic`: `IBS (24h–168h) = 0.148273` (wider by `+0.000618`), `Mean LogLoss = 0.405367`; dedicated `cox_ph` is `0.149475`.
- Because `static_conditional_loglogistic` beats dedicated `loglogistic` on OOF `CAL` `IBS`, LogLoss, and ECE while maintaining mathematical survival coherence from $t=0$ forward (`S(t_0 + \Delta \mid t_0) = S(t_0 + \Delta)/S(t_0)`), it remains frozen as the `T10` checkpoint conditional primary candidate. (`checkpoint__static_conditional_lognormal` achieved `0.147398` `IBS_3` on `CAL` as well and is retained in diagnostics, while `T09`-selected `static_conditional_loglogistic` stays the frozen primary architecture.)

---

## 3. Coherent Competing-Risk Probability Conservation & Accuracy

- **Intake `competing_cox` (`identity` selected):** `max |S_all + sum F_k - 1| = 8.216e-15`, `0` survival monotonicity violations, `0` CIF monotonicity violations, `0` out-of-bounds values (`F_1 IBS = 0.117824`, mean cause `IBS = 0.044342`, `ECE = 0.005148`, log-loss `0.167600`). Alternative hazard-scaling calibrators slightly degraded `mean_cause_ibs` (`joint_hazard_scale: 0.044349`, `power_cause_hazard: 0.044354`), so `identity` won cleanly.
- **Checkpoint `competing_cox` (`identity` selected):** `max |S_all + sum F_k - 1| = 6.439e-15`, `0` violations across conservation, bounds, and monotonicity (`F_1 IBS = 0.147386`, mean cause `IBS = 0.048795`, `ECE = 0.006834`, log-loss `0.170375`).
- **Aalen-Johansen Agreement Check (`CAL` non-parametric reference):** At `168h`, intake mean predicted substantive `F_1 = 0.390475` vs non-parametric `CAL` AJ `0.380258`; checkpoint `F_1 = 0.436952` vs `CAL` AJ `0.424188`. Notice mathematical conservation (`|S + sum F_k - 1| < 1e-10`) certifies internal probability-simplex consistency only, whereas the weighted IPCW ECE/Brier/AJ columns verify empirical calibration.

---

## 4. Calibrated Subgroup Screening (`168h` Evaluation, `ESS >= 50` Gate)

All `961` intake safeguarding rows (`CHILD_PROTECTION`, `WOMEN_SAFETY`, missing priors `233`) and `683` checkpoint safeguarding rows were gated to `UNAVAILABLE` with zero leakage. Across supported strata:

- **Intake `lognormal` (`168h`):** Strong calibration on `PROPERTY_THEFT` (`n=778`, `ECE=0.02418`), `GENERAL_GRIEVANCES` (`n=478`, `ECE=0.02228`), `CYBERCRIME` domain aggregate (`n=1,001`, `ECE=0.03017`), `STATE_UT` (`n=1,409`, `ECE=0.01375`), `METRO_CITY` (`n=848`, `ECE=0.03512`), `ANY_KEY_MISSING` (`n=511`, `ECE=0.02281`), `COMPLETE_KEY_FEATURES` (`n=1,746`, `ECE=0.02282`). Flagged `ECE > 0.05` strata: `CYBER_HARASSMENT_SOCIAL` (`n=86`, `ECE=0.1180`, `slope=0.523`), `CYBER_IDENTITY_THEFT` (`n=125`, `ECE=0.0888`), `CYBER_OTHER` (`n=114`, `ECE=0.0850`), `CYBER_SECURITY_ATTACKS` (`n=75`, `ECE=0.0671`), and `severity_tier=CRITICAL` (`n=279`, `ECE=0.0572`).
- **Checkpoint `static_conditional_loglogistic` (`168h`):** `CYBER_HARASSMENT_SOCIAL` (`n=43`, `ESS=42.53`) and `CYBER_SECURITY_ATTACKS` (`n=42`, `ESS=41.40`) fell below `ESS >= 50` (`UNSTABLE_OR_INSUFFICIENT_SUPPORT`). Supported landmark slice `336h` (`n=77`, `ESS=75.13`) exhibited localized miscalibration (`ECE=0.1937`) compared to dedicated `loglogistic` (`ECE=0.1189`) and `weibull` (`ECE=0.1304`) — flagged for `T11` conditional applicability review alongside `METRO_CITY` (`ECE=0.0621`) and `TIER_AGGREGATE_FALLBACK` (`n=115`, `ECE=0.1245`).

---

## 5. Saved Reliability Plots (`CAL` OOF Visual Audit)

- [`intake__lognormal_168h_reliability.svg`](file:///Users/siddheshbirewar/Projects/Cipher-Dynamic-Dashboard-respred-v2/ml/artifacts/resolution_prediction/v2_1/t10_calibration/reliability_plots/intake__lognormal_168h_reliability.svg)
- [`intake__cox_ph_168h_reliability.svg`](file:///Users/siddheshbirewar/Projects/Cipher-Dynamic-Dashboard-respred-v2/ml/artifacts/resolution_prediction/v2_1/t10_calibration/reliability_plots/intake__cox_ph_168h_reliability.svg)
- [`checkpoint__static_conditional_loglogistic_168h_reliability.svg`](file:///Users/siddheshbirewar/Projects/Cipher-Dynamic-Dashboard-respred-v2/ml/artifacts/resolution_prediction/v2_1/t10_calibration/reliability_plots/checkpoint__static_conditional_loglogistic_168h_reliability.svg)
- [`intake_competing_f1_168h_reliability.svg`](file:///Users/siddheshbirewar/Projects/Cipher-Dynamic-Dashboard-respred-v2/ml/artifacts/resolution_prediction/v2_1/t10_calibration/reliability_plots/intake_competing_f1_168h_reliability.svg)
- [`checkpoint_competing_f1_168h_reliability.svg`](file:///Users/siddheshbirewar/Projects/Cipher-Dynamic-Dashboard-respred-v2/ml/artifacts/resolution_prediction/v2_1/t10_calibration/reliability_plots/checkpoint_competing_f1_168h_reliability.svg)
