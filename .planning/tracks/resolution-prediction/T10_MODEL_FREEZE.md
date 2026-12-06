# T10 Frozen Calibrator Specification & Candidate Freeze (`2.1.0-t10`)

- **Frozen Calibrator Version:** `2.1.0-t10`
- **Calibrator SHA-256:** `b4289de67f0851e06cb403e432dcb23794421fb47ca6107ffda54d47d2d94298`
- **Bundle Location:** `ml/artifacts/resolution_prediction/v2_1/t10_calibration/calibrator_v2_1_t10.json` (`4,764` bytes, 100% portable JSON; zero pickle/joblib serving files)
- **Operational Serving Status:** **`UNAVAILABLE`** (blocked until `T11` applicability gate, `T12` serving bundle, `T13` API wiring, and `T14` sealed `TEST` verification complete)
- **Sealed & Preserved Boundaries:**
  - `TEST` partition remained **100% untouched** (`25,000` cohort integrity preserved; `calibrator_v2_1_t10.json` only fits on `CAL`).
  - Frozen `T05` transformers (`intake_sha256 = e2e42baec7af3b3183f53f7cad9107c1697a7f1f94d85430e4f4ed4e90fb7bdc`, `checkpoint_sha256 = 476d3fc0c178ce38089537d09ae825d4413d2019a0a8522f61ad7e9bc865de32`) and `T06`–`T09` model weights remained **completely untouched** and are hash-locked at load time via `verify_and_load_calibrator_bundle`.

---

## 1. Frozen Architecture & Estimand Separation

| Role / Track | Frozen Model | Frozen Estimand | Supported Scope | Frozen T10 Calibrator |
|---|---|---|---|---|
| **Primary Intake Survival** | `lognormal` (T08 AFT) | Cause-specific `P(T > t \| X)` | `24h`, `72h`, `168h` (all non-safeguarding); `720h` (`PROPERTY_THEFT`, `GENERAL_GRIEVANCES` only); `2160h` `UNSUPPORTED` | `identity` (OOF `IBS_3 = 0.118593`, `ECE = 0.009746`) |
| **Intake Survival Comparator** | `cox_ph` (T08) | Cause-specific `P(T > t \| X)` | Same as Intake Primary | `identity` (OOF `IBS_3 = 0.119911`, `ECE = 0.017322`) |
| **Primary Checkpoint Conditional Survival** | `static_conditional_loglogistic` | Conditional `S(t_0 + d \| T > t_0, X_0)` | Residual `24h`, `72h`, `168h`; `720h` non-cyber only | `identity` (OOF `IBS_3 = 0.147655` < dedicated `0.148273`) |
| **Dedicated Checkpoint Survival Comparators** | `loglogistic`, `weibull`, `cox_ph` | Landmark residual `S_r(d \| X_{t0})` | Residual `24h–168h` (`720h` non-cyber) | `identity` across all 3 |
| **Observable Outcome CIF (Intake & Checkpoint)** | `competing_cox` (`4`-cause) | Subdistribution CIF $F_k(t \mid X)$ for `SUBSTANTIVE`, `DUPLICATE`, `WITHDRAWAL`, `TRANSFER` | `24h`, `72h`, `168h` (all non-safeguarding); `720h` non-cyber | `identity` (`max \|S + sum F_k - 1\| <= 8.216e-15`) |
| **Empirical Non-Parametric Reference** | `aalen_johansen` | Stratified unadjusted CIF / KM | `< 720h` strata meeting support rules | Reference fallback only (`identity`) |
| **Primary Uncertainty Intervals (Intake `p10–p90`)** | `lognormal` (`p10–p90`) | Cause-specific quantile `[Q_10, Q_90]` | Capped `<= 720h` (`NaN`/`null` if `> 720h`) | `ipcw_cqr_log_scale` (`log_scale_margin = -0.02096138`, OOF IPCW coverage `0.8019`) |
| **Primary Uncertainty Intervals (Intake `p25–p75`)** | `lognormal` (`p25–p75`) | Cause-specific quantile `[Q_25, Q_75]` | Capped `<= 720h` (`NaN`/`null` if `> 720h`) | `identity_quantile` (OOF IPCW coverage `0.5137`) |
| **Primary Uncertainty Intervals (Checkpoint)** | `loglogistic` (`p25–p75`, `p10–p90`) | Cause-specific quantile `[Q_low, Q_high]` | Capped `<= 720h` (`NaN`/`null` if `> 720h`) | `ipcw_cqr_log_scale` (`-0.03410124` for `50%`, `-0.06059254` for `80%`) |
| **Research-Only Comparator** | `quantile_hgb` (`p25–p75` only) | Regression quantile (research comparator) | `p25–p75` only (`.joblib`; excluded from T12 serving) | `identity_quantile` (`0.4877` intake / `0.5036` checkpoint) |
| **Statutory SLA Breach Milestone** | `UNIMPLEMENTED` | Statutory SLA compliance | Explicitly **not predicted** | Blocked (`statutory_sla_milestone_prediction = UNIMPLEMENTED`) |

---

## 2. Explicit Frozen Constraints for Downstream Milestones (`T11`–`T14`)

1. **No Estimand Conflation:** Services and UI contracts MUST never present cause-specific survival $S(t \mid X)$ as observable cumulative closure $F_1(t \mid X)$ or statutory SLA milestone risk.
2. **Honest Quantile Abstention:** Any duration quantile exceeding `720h` (or any competing-risk CIF quantile $q$ where $F_1(720h \mid X) < q$) MUST return `null` (`UNAVAILABLE`), never clipped or synthetic extrapolation.
3. **Subgroup Flags Forwarded to `T11`:** Elevated `168h` OOF `ECE > 0.05` flags observed in `CAL` (`CYBER_HARASSMENT_SOCIAL`, `CYBER_IDENTITY_THEFT`, `CYBER_OTHER`, `CYBER_SECURITY_ATTACKS`, `severity_tier=CRITICAL`, and checkpoint `landmark_hours=336h` / `TIER_AGGREGATE_FALLBACK`) MUST be evaluated in `T11` applicability rules before any conditional release.
4. **Tamper-Lock Enforcement:** [`verify_and_load_calibrator_bundle`](file:///Users/siddheshbirewar/Projects/Cipher-Dynamic-Dashboard-respred-v2/ml/resolution_prediction/calibration.py#L2091-L2122) validates all `7` T10 manifest artifacts (`calibrator_v2_1_t10.json`, `t10_cal_evaluation_report.json`, and `5` reliability SVGs) plus upstream `T05`, `T06`, and `T08` SHA-256 digests before loading.
