# T10 Censor-Aware Uncertainty & Quantile Interval Report (`2.1.0-t10`)

- **Milestone / Status:** `T10` — Censor-Aware Prediction Intervals (`CAL` 5-fold grouped cross-fitting only; operational status remains `UNAVAILABLE`)
- **Partition Used:** `CAL` (`2,789` supported intake rows; `1,883` supported checkpoint rows; `TEST` remained 100% sealed)
- **Quantile Support Ceiling:** Intervals whose predicted quantile exceeds `720h` (max calibrated support) or whose observable substantive CIF $F_1(t \mid X)$ never reaches $q$ are **explicitly returned as `null`/`NaN` (`UNAVAILABLE`)** rather than truncated or extrapolated to `720h+` / `2160h`.

> **Formal Guarantee Statement:** **Finite-sample distribution-free coverage guarantees are NOT established.** Under right-censoring and bounded `<= 720h` horizontal support, reported coverages are **asymptotic IPCW-estimated coverages** over uncensored supported cases (`obs_duration <= 720h`) conditional on domain-stratified independent censoring (`train_only` KM weights $\hat{G}_{\text{TRAIN}}$). Zero ordering violations (`q_low <= q_50 <= q_high`) held across all evaluated predictions.

---

## 1. Out-of-Fold Censor-Aware Prediction Interval Evaluation (`CAL`)

| Mode | Base model | Interval method | Target quantiles | Estimand | Availability rate | IPCW estimated coverage | Nominal coverage | Median interval width (hours) | Formal guarantee established? |
|---|---|---|---|---|---:|---:|---:|---:|---|
| Intake | `lognormal` | `identity_quantile` (Selected; CQR `0.5063` gap `0.0063`) | `p25–p75` | Cause-specific parametric AFT quantile | `0.7003` (`94.16%` of supported) | `0.5137` (raw hit `0.5291`) | `0.50` | `227.98` | `No (Asymptotic IPCW only)` |
| Intake | `lognormal` | `ipcw_cqr_log_scale` (Selected; `margin=-0.0210`) | `p10–p90` | Cause-specific parametric AFT quantile | `0.5323` (`71.57%` of supported) | `0.8019` (raw hit `0.8137`) | `0.80` | `398.93` | `No (Asymptotic IPCW only)` |
| Intake | `cox_ph` | `ipcw_cqr_log_scale` (Selected; `margin=-0.0187`) | `p25–p75` | Cause-specific survival quantile | `0.6803` (`91.47%` of supported) | `0.5004` (raw hit `0.5121`) | `0.50` | `217.45` | `No (Asymptotic IPCW only)` |
| Intake | `quantile_hgb` *(Research-only)* | `identity_quantile` (Selected; CQR `0.4960`) | `p25–p75` | Cause-specific regression quantile (research-only) | `0.7179` (`96.52%` of supported) | `0.4877` (raw hit `0.5151`) | `0.50` | `195.08` | `No (Asymptotic IPCW only)` |
| Checkpoint | `loglogistic` | `ipcw_cqr_log_scale` (Selected; `margin=-0.0341`) | `p25–p75` | Cause-specific parametric AFT quantile | `0.6878` (`93.73%` of supported) | `0.5096` (raw hit `0.5252`) | `0.50` | `235.40` | `No (Asymptotic IPCW only)` |
| Checkpoint | `loglogistic` | `ipcw_cqr_log_scale` (Selected; `margin=-0.0606`) | `p10–p90` | Cause-specific parametric AFT quantile | `0.4801` (`65.43%` of supported) | `0.7793` (raw hit `0.7812`) | `0.80` | `432.52` | `No (Asymptotic IPCW only)` |
| Checkpoint | `weibull` | `ipcw_cqr_log_scale` (Selected; `margin=-0.0426`) | `p25–p75` | Cause-specific parametric AFT quantile | `0.6952` (`94.74%` of supported) | `0.5023` (raw hit `0.5169`) | `0.50` | `235.66` | `No (Asymptotic IPCW only)` |
| Checkpoint | `quantile_hgb` *(Research-only)* | `identity_quantile` (Selected; CQR `0.5007`) | `p25–p75` | Cause-specific regression quantile (research-only) | `0.7175` (`97.77%` of supported) | `0.5036` (raw hit `0.5348`) | `0.50` | `212.27` | `No (Asymptotic IPCW only)` |
| Intake | `competing_cox` (`F_1` CIF) | Unadjusted CIF inversion *(Diagnostic)* | `p25–p75` | Observable substantive CIF quantile | `0.6035` (`81.14%` of supported) | `0.5594` (raw hit `0.5528`) | `0.50` | `286.59` | `No (Asymptotic IPCW only)` |
| Intake | `competing_cox` (`F_1` CIF) | Unadjusted CIF inversion *(Diagnostic)* | `p10–p90` | Observable substantive CIF quantile | `0.0837` (`11.26%` of supported) | `0.8061` (raw hit `0.7938`) | `0.80` | `407.27` | `No (Asymptotic IPCW only)` |
| Checkpoint | `competing_cox` (`F_1` CIF) | Unadjusted CIF inversion *(Diagnostic)* | `p25–p75` | Observable substantive CIF quantile | `0.6302` (`85.87%` of supported) | `0.5600` (raw hit `0.5671`) | `0.50` | `286.59` | `No (Asymptotic IPCW only)` |
| Checkpoint | `competing_cox` (`F_1` CIF) | Unadjusted CIF inversion *(Diagnostic)* | `p10–p90` | Observable substantive CIF quantile | `0.2568` (`35.00%` of supported) | `0.8047` (raw hit `0.8004`) | `0.80` | `462.57` | `No (Asymptotic IPCW only)` |

*(Availability rate is `n_supported_intervals / total_cal_rows`, where `total_cal_rows` includes excluded safeguarding rows (`3,750` intake / `2,566` checkpoint); parenthetical % shows availability within eligible supported rows.)*

---

## 2. Detailed Censoring, Tail-Miss, and Method Comparison Diagnostics

### A. IPCW Conformalized Quantile Adjustment Impact vs Raw Uncalibrated Quantiles
- **Intake `lognormal` (`p10–p90`):** Raw quantiles were slightly conservative (`IPCW coverage = 0.8186`, median width `413.06h`, `1,914` supported); negative log-scale conformal shift (`margin = -0.02096`) tightened intervals cleanly to `0.8019` coverage (error `+0.0019`, median width `398.93h`) and lifted supported `<=720h` availability from `1,914` to `1,996` cases.
- **Checkpoint `loglogistic` (`p25–p75` & `p10–p90`):** Tightened raw conservative coverage (`0.5392 -> 0.5096` for `p25–p75`; `0.8339 -> 0.7793` for `p10–p90`) and reduced median interval widths (`251.82h -> 235.40h` and `477.29h -> 432.52h`).
- **Censoring Accounting (Observed vs Upper-Bound):** Every diagnostic explicitly separates uncensored event hits from censored records whose censoring time occurred beyond `q_high` (confirmed misses, e.g., `27` censored above upper bound vs `557` censored inside/below `q_high` on Intake `lognormal p10–p90`). Notice unweighted raw hit rates differ from IPCW coverage (`0.8137` raw vs `0.8019` IPCW on Intake `lognormal p10–p90`; `0.5151` raw vs `0.4877` IPCW on `QuantileHGB`) because IPCW properly upweights longer-duration cases subject to heavier administrative censoring.

### B. `Quantile HGB` Research-Only Isolation
- Evaluated **strictly for `p25–p75`** as defined in `T07`/`T09`/`T10` protocols (`p10–p90` was never fitted in `T07` and was never fabricated here).
- Because `T07 QuantileHGB` models remain `.joblib` artifacts in `v2_1/t07_models/` and exhibit ~`25 ms` prediction overhead (`~190x` slower than JSON `LogNormal AFT`), `QuantileHGB` remains excluded from the `T12` JSON serving candidate set.

### C. Why Competing-Risk CIF `p90` Is Widely `null`/`UNAVAILABLE`
- Unlike cause-specific latent survival curves (which integrate strictly to `0` if censoring/competing exits were removed), observable substantive resolution cumulative incidence $F_1(t \mid X)$ plateaus strictly below `1.0` wherever competing exits (`DUPLICATE_CLOSURE`, `CITIZEN_WITHDRAWAL`, `JURISDICTION_TRANSFER`) carry non-trivial probability mass.
- Consequently, $F_1(720h \mid X) < 0.90$ for `88.74%` of eligible intake cases (`314 / 2,789` yield a finite `p10–p90` interval) and `65.00%` of eligible checkpoint cases (`659 / 1,883`). When $F_1(720h \mid X) < q$, the corresponding quantile is mathematically non-identifiable inside support and stays `null`/`UNAVAILABLE` rather than guessing.
