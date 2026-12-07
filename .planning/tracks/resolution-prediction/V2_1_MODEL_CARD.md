# CIPHER Resolution Prediction V2.1 — Model Card (`V2_1_MODEL_CARD`)

- **Model Family Version:** `T08/T10/T11/T12/T13` (`2.1.1-t13-sec` runtime wrapper over `2.1.0-t12` portable JSON bundle)
- **Operational Serving Status:** **`UNAVAILABLE`** (`sla_breach_probability = null`, `operational_predictions_enabled = False`)
- **Stage A (Synthetic `TEST`) Verdict:** **`Track A PASS` (Predictive/Consistency/Uncertainty), `Track B FAIL` (Gate A Offline-vs-Runtime Parity defect in `RuntimeFeatureTransformer`), `Subgroups PARTIAL`** — see [`T14_TEST_EVALUATION_REPORT.md`](./T14_TEST_EVALUATION_REPORT.md) and [`T14_RUNTIME_VALIDATION_REPORT.md`](./T14_RUNTIME_VALIDATION_REPORT.md).
- **Stage B (Operational Rollout) Verdict:** **`BLOCKED`** (requires prospective real-world validation per [`EMPIRICAL_VALIDATION_REQUIREMENTS.md`](./EMPIRICAL_VALIDATION_REQUIREMENTS.md)).

---

## 1. Architecture & Separated Estimand Ownership

The CIPHER V2.1 hybrid architecture separates causal estimands and rejects single-score conflation:

1. **Intake Cause-Specific Survival ($S_{\text{cs1}}(t \mid X_{\text{in}})$):** `LogNormal AFT` (`t08_intake_lognormal_aft`), `identity` survival calibrator (`T10`).
   - Sealed `TEST` (`n=2,789`): `Uno C = 0.695079` (`tau=720h`), `IBS_[24,168] = 0.125977`, `168h AUROC = 0.732324`, `ECE = 0.019505`, `BSS = 0.161267`.
2. **Checkpoint Residual Cause-Specific Survival ($S_{\text{cs1}}(t_0+u \mid T > t_0, X)$):**
   - **`t0 <= 252h` (`6h..168h` landmarks):** `Static Conditional LogLogistic` (`t08_static_conditional_loglogistic`, `identity` calibrator). Sealed `TEST` (`<=252h`, `n_168=1,473`): `168h AUROC = 0.727262`, `Brier = 0.209397`, `ECE = 0.041971`. Overall `IBS_[24,168] = 0.156780`.
   - **`t0 in (252h, 336h]`:** `Dedicated Checkpoint LogLogistic` (`t08_checkpoint_dedicated_loglogistic`, `identity` calibrator) with `LIMITED` caution (`t0 = 336h` `n_168=80`, `AUROC = 0.658204`, `ECE = 0.075533`). Overall dedicated `Uno C = 0.678485`, `IBS_[24,168] = 0.157630`, `168h AUROC = 0.723084`, `ECE = 0.032497`.
   - **`t0 > 336h`:** Strictly **`UNAVAILABLE`** (outside validated landmark range).
3. **Observable Competing-Risk Cumulative Incidences ($F_k(t \mid X), k \in \{1..4\}$ & $S_{\text{all}}$):**
   - `4`-cause `Competing-Risk Cox` via exact discrete product-integral (`identity` T10 calibrator).
   - Sealed `TEST`: Intake `Wolbers C (720h) = 0.645840`, `CIF_1 IBS_3 = 0.119633`, conservation error `8.33e-15`; Checkpoint `Wolbers C = 0.653631`, `CIF_1 IBS_3 = 0.151928`, conservation error `6.22e-15`.
4. **Censor-Aware Uncertainty Intervals (`p25–p75` = `50%`, `p10–p90` = `80%`):**
   - Owned strictly by AFT parametric quantile models (`intake`: `LogNormal`; `checkpoint`: `Dedicated LogLogistic` + `IPCW CQR` log-scale adjustment from `CAL`).
   - Sealed `TEST`: Intake `p25-p75` coverage `0.500777` (`width 226.15h` / `9.42d`), `p10-p90` `0.791659` (`396.78h` / `16.53d`); Checkpoint `p25-p75` `0.501531` (`230.36h` / `9.60d`), `p10-p90` `0.763813` (`422.14h` / `17.59d`).
   - **Research Comparator Only (`Quantile HGB`):** Evaluated offline (`intake p25-p75 = 0.4778`, `checkpoint = 0.4760`), **excluded** from runtime serving due to `.joblib` ban and missing `p10-p90` intervals.
   - **Formal Coverage Disclaimer:** `formal_finite_sample_guarantee = False`. All guarantees are strictly asymptotic conditional on independent censoring within domain and `<= 720h` horizon support.
5. **Fallback Prior Reference:** When `prior_resolution_basis == MISSING` or `police_pendency_prior_pct is null`, routes strictly to `t06_aalen_johansen_stratum_prior` tagged `SYNTHETIC_V2_TRAIN_AALEN_JOHANSEN_NOT_OPERATIONAL` (`LIMITED`), with parametric intervals suppressed.

---

## 2. Hard Abstention, Safeguarding & Known Failure Modes

- **Mandatorily Excluded Domains (`100% UNAVAILABLE`):** `CHILD_PROTECTION`, `WOMEN_SAFETY`, and all `RESTRICTED_*` safeguarding categories (`961` intake + `645` checkpoint rows blocked with `0` leaks on `TEST`).
- **Unsupported Horizons:** `2160h` everywhere; `CYBERCRIME 720h` everywhere; any checkpoint `t0 + h > domain_ceiling`; `competing_cox` median `q50` when $F_1(720\text{h} \mid X) < 0.50$ (`21` intake / `5` checkpoint `TEST` cases emitted cleanly as `null`).
- **Statutory SLA Breach Risk (`sla_breach_probability`):** **UNIMPLEMENTED.** Never equate `S_cs1(h | X)` (cause-specific substantive survival) or `F_1(h | X)` (observable closure probability) with statutory SLA breach.
- **Subgroups Showing `ECE > 0.05` Under Preliminary `T10/T11` Screen on `TEST`:**
  - `CYBER_HARASSMENT_SOCIAL` (`0.0885` intake / `0.0845` checkpoint, checkpoint `ESS=42.35 < 50` -> suppressed)
  - `CYBER_SECURITY_ATTACKS` (`0.0829` intake / `0.1356` checkpoint, checkpoint `ESS=47.41 < 50` -> suppressed)
  - `CYBER_IDENTITY_THEFT` (`0.0755` / `0.0746`), `CYBER_OTHER` (`0.0699` / `0.1060`)
  - `CRITICAL` severity (`0.0795` / `0.0761`), `HIGH` severity (`0.0680` / `0.0557`)
  - `TIER_AGGREGATE_FALLBACK` (`0.0508` / `0.1098`), checkpoint `SENIOR_CITIZENS` (`0.1013`), checkpoint `GENERAL_GRIEVANCES` (`0.0534`), checkpoint `t0=336h` (`0.0755`).
- **Known Shipped Software Defect (Track B `Gate A = FAIL`):** `RuntimeFeatureTransformer.transform_batch()` (`ml/resolution_prediction/runtime_transforms.py L293–298`) iterates alphabetically sorted `categorical_vocabularies` keys from `runtime_bundle_v2_1_t12.json` rather than `output_feature_names` order, corrupting online one-hot indices (`0.532–0.545` survival shift). Must be fixed cleanly and re-verified against `*_val_features.parquet` before any downstream rollout.

---

## 3. T14-R1 Runtime Feature Transformation Notice (`2.1.2-t14-r1`)

- **Runtime Implementation Version:** `2.1.2-t14-r1` (`T14_R1_RUNTIME_VERSION` / `RUNTIME_TRANSFORMER_IMPL_VERSION`) over unchanged `2.1.0-t12` JSON bundle (`0308984babf3edaa36b6ecf6476c64012696d422d9b60ea586e8901c22da3cdd`) and `trusted_release_v2_1_t13.json`.
- **Remediation Status:** `RuntimeFeatureTransformer` now resolves all categorical and numeric feature coordinates strictly from `output_feature_names` with fail-closed containment gates in `HybridResolutionEngine` and `ResolutionPredictionService`. Verified **`0.0` feature parity** across `TRAIN`, `CAL`, and `VAL` and **`<= 5.551e-16` native survival parity** on `VAL`/`CAL` without modifying or re-evaluating sealed `TEST`. Original `T14` sealed `TEST` records remain permanently preserved with `Gate A = FAIL`; Stage B operational rollout remains **`BLOCKED`** pending prospective real-world validation.
