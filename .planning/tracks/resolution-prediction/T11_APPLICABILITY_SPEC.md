# T11 Domain Applicability, Subgroup Support & Honest Abstention Specification (`2.1.0-t11`)

- **Policy Version:** `2.1.0-t11` (`applicability_policy_v2_1_t11.json`, `policy_sha256: 86cdb6ca3f29357fe2587e71d8d3b635b1e64520361949c262ba7b90eb4a62bf`)
- **Upstream Hash Locks:** Frozen `T05` transformers, `T06`/`T08` base models, and `T10` calibrated bundle (`calibrator_sha256: b4289de67f0851e06cb403e432dcb23794421fb47ca6107ffda54d47d2d94298`)
- **Operational Circuit Breaker:** `operational_predictions_enabled = False` (all operational outputs remain strictly **`UNAVAILABLE`** until `T12` serving packaging, `T13` backend wiring, and `T14` sealed `TEST` verification complete).

---

## 1. Two-Layer Availability Architecture (`effective_availability_status`)

[`evaluate_applicability`](file:///Users/siddheshbirewar/Projects/Cipher-Dynamic-Dashboard-respred-v2/ml/resolution_prediction/applicability.py#L314-L684) separates empirical rule evaluation from the operational release circuit breaker:

1. **`gate_decision_status`** (`"AVAILABLE" | "LIMITED" | "UNAVAILABLE"`): Deterministic outcome of the domain, category, horizon, landmark, prior-support, and subgroup calibration checks.
2. **`effective_availability_status`**: Strictly `"UNAVAILABLE"` while `operational_predictions_enabled=False` (reason prefix `OPERATIONAL_PREDICTIONS_DISABLED_PENDING_T12_T14`); transitions cleanly to `gate_decision_status` only upon `T12`–`T14` authorization.

---

## 2. Deterministic Rules & Reason Codes

| Gate Layer | Condition | Gate Decision | Horizon / Interval Effect | Reason Code(s) |
|---|---|---|---|---|
| **Terminal Case** | `is_terminal=True` or `case_status` in `{RESOLVED, CLOSED, WITHDRAWN, TRANSFERRED, ...}` | `UNAVAILABLE` | All horizons & intervals `UNSUPPORTED` | `TERMINAL_CASE_NO_REMAINING_DURATION` |
| **Input Integrity** | Negative/non-finite numeric, pct outside `[0, 100]`, checkpoint `elapsed <= 0` or `stages < 1`, or checkpoint fields injected into `intake` | `UNAVAILABLE` | All horizons `UNSUPPORTED` | `INVALID_NUMERIC_RANGE:*`, `INVALID_CHECKPOINT_*`, `FEATURE_CONTRACT_REJECTED:*` |
| **Taxonomy / Channel** | Unrecognized domain/category/workspace pair, invalid combination, or `intake_channel == __UNKNOWN__` | `UNAVAILABLE` | All horizons `UNSUPPORTED` | `INVALID_OR_UNKNOWN_TAXONOMY`, `UNKNOWN_INTAKE_CHANNEL_UNSUPPORTED` |
| **Safeguarding Hard Block** | `domain_id` in `{CHILD_PROTECTION, WOMEN_SAFETY}` or `RESTRICTED_*` category | `UNAVAILABLE` (`safeguarding_blocked=True`) | Zero predictions; always `NONE` | `SAFEGUARDING_DOMAIN_EXCLUDED:{domain}` |
| **Global Horizon Ceiling** | `2160h` (`90d`) requested in either mode | Preserves row status | `2160h -> UNSUPPORTED` | `UNSUPPORTED_HORIZON_2160H_INSUFFICIENT_FOLLOWUP` |
| **Cybercrime `720h` Ceiling** | `domain_id == CYBERCRIME` | `LIMITED` | `720h -> UNSUPPORTED`; `24h–168h` active | `PARTIAL_HORIZON_CYBERCRIME_CAPPED_AT_168H` |
| **Missing Statutory Prior** | `prior_resolution_basis == MISSING` or `police_pendency_prior_pct is None` (non-safeguarding) | `LIMITED` | Downgrade to `t06_aalen_johansen_stratum_prior` (`HISTORICAL_MEDIAN`); `720h` & covariate intervals suppressed | `MISSING_POLICE_PRIOR_EMPIRICAL_FALLBACK`, `COVARIATE_INTERVALS_SUPPRESSED_MISSING_PRIOR` |
| **Tier Fallback Prior** | `prior_resolution_basis == TIER_AGGREGATE_FALLBACK` | `LIMITED` | In checkpoint (`CAL ECE = 0.1245`), suppress covariate interval flag | `PRIOR_TIER_AGGREGATE_FALLBACK_CAUTION`, `CHECKPOINT_TIER_FALLBACK_HIGH_ECE` |
| **Subgroup Low-ESS (`checkpoint`)** | `CYBER_HARASSMENT_SOCIAL` (`ESS=42.53`) or `CYBER_SECURITY_ATTACKS` (`ESS=41.40`) | `LIMITED` | Suppress intervals (`interval_owner=None`) | `SUBGROUP_CYBER_HARASSMENT_LOW_SUPPORT`, `SUBGROUP_CYBER_SECURITY_LOW_SUPPORT`, `SUBGROUP_CHECKPOINT_ESS_LT_50_SUPPRESSED` |
| **Subgroup Caution (`ECE > 0.05`)** | `CYBER_IDENTITY_THEFT` (`0.0888`), `CYBER_OTHER` (`0.0850`), `severity_tier == CRITICAL` (`0.0572`) | `LIMITED` | Flag explicit caution (`LIMITED_CAUTION`) | `SUBGROUP_CYBER_IDENTITY_ECE_CAUTION`, `SUBGROUP_CYBER_OTHER_ECE_CAUTION`, `SUBGROUP_CRITICAL_SEVERITY_ECE_CAUTION` |
| **Checkpoint Late Landmark** | `252h < elapsed_at_observation_hours <= 336h` | `LIMITED` | Switch survival owner from `static_conditional_loglogistic` (`ECE 0.1937` at `336h`) to `t08_checkpoint_dedicated_loglogistic` (`ECE 0.1189`) | `LATE_LANDMARK_336H_CAUTION`, `LATE_LANDMARK_336H_INTERVAL_CAUTION` |
| **Landmark Extrapolation Block** | `elapsed_at_observation_hours > 336.0` | `UNAVAILABLE` | All horizons `UNSUPPORTED` | `LANDMARK_OUTSIDE_VALIDATED_RANGE_GT_336H` |

---

## 3. Static Conditional vs Dedicated Checkpoint Ownership Resolution

1. **Checkpoint Remaining-Survival Curve ($t_0 \le 252h$, covering `{6, 24, 72, 168}h`):** Owned by **`t08_static_conditional_loglogistic`** (`CAL OOF IBS = 0.147655` vs dedicated `0.148273`, `identity` calibrator).
2. **Checkpoint Remaining-Survival Curve ($252h < t_0 \le 336h$):** Owned by **`t08_checkpoint_dedicated_loglogistic`** with explicit `LATE_LANDMARK_336H_CAUTION` (`LIMITED`).
3. **Checkpoint Residual Quantile Intervals (`p25–p75`, `p10–p90`):** Owned unconditionally by **`t08_checkpoint_dedicated_loglogistic` + `ipcw_cqr_log_scale`** (`<= 720h` ceiling; `null`/`NaN` beyond `720h`), suppressed cleanly when subgroup `ESS < 50`, `missing` police priors, or `TIER_AGGREGATE_FALLBACK` in checkpoint mode apply.
4. **Observable Competing-Risk CIFs ($F_1$..$F_4$):** Owned exclusively by **`t08_{mode}_competing_cox`** (`conservation < 1e-10`; CIF quantiles return `null` when $F_1(720h \mid X) < q$).
5. **Statutory SLA Breach Milestone Prediction:** **`UNIMPLEMENTED`** (`sla_breach_probability = None`).

---

## 4. Empirical Validation Requirements (`T14` & Operational Prerequisites)

- **Support Minimums:** `n >= 50`, `ESS >= 50.0`, `>= 10` events & non-events per evaluated cell.
- **Accuracy & Calibration Gates:** Target primary `168h ECE <= 0.05`, `BSS > 0`, competing conservation error `< 1e-10`, `0` curve/CIF/quantile monotonicity violations, explicit asymptotic IPCW non-guarantee disclosure (`formal_finite_sample_guarantee = False`).
- **Real-World Operational Rollout Gate:** Requires passing `T14` sealed `TEST` **plus** shadow-mode prospective validation on `>= 500` real operational cases per target domain (zero synthetic training leakage) and independent safeguarding board approval before enabling `CHILD_PROTECTION` or `WOMEN_SAFETY`.

---

## 5. Runtime Integration Contract for `T12` (`T12RuntimeContractPreview`)

`ApplicabilityDecision.runtime_contract_preview` maps directly 1-to-1 onto [`ResolutionPredictionContract`](../../../backend/app/schemas/config_engine.py#L267-L282): `grievance_id`, `availability_status`, `prediction_source`, `supported_domain`, `estimated_remaining_duration_hours`, `prediction_range_hours`, `model_version`, `prediction_timestamp`, `uncertainty_info`, `sla_breach_probability=None`, `unavailable_reason`, and `is_demo=True`.
