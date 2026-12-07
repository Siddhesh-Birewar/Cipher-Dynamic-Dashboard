# CIPHER Resolution Prediction — Research Handover & Engineering Sign-Off (`T00`–`T14`)

- **Handover Branch:** `feature/case-prediction-integration` (derived cleanly from `feature/case-dashboard` + `feature/resolution-prediction-v2` with shared-owner approval for `T13-SHARED-CONTRACT-PROPOSAL.md`)
- **Final Operational Posture:** **`UNAVAILABLE`** (`operational_predictions_enabled = False`, `sla_breach_probability = null`). **Do NOT enable operational predictions.**
- **Artifacts Summary:**
  - [`V2_1_DATASET_CARD.md`](./V2_1_DATASET_CARD.md)
  - [`V2_1_MODEL_CARD.md`](./V2_1_MODEL_CARD.md)
  - [`T14_TEST_EVALUATION_REPORT.md`](./T14_TEST_EVALUATION_REPORT.md)
  - [`T14_RUNTIME_VALIDATION_REPORT.md`](./T14_RUNTIME_VALIDATION_REPORT.md)
  - [`T14_FINAL_METRICS.json`](./T14_FINAL_METRICS.json)

---

## 1. What Was Built & Verified (`T00`–`T14`)

1. **Audited & Corrected V2.1 Simulator & Causal Leakage Architecture (`T00`–`T05`):** Eliminated `V2` outcome-bounded landmark sampling (`corr = 0.772`), fixed cross-split outcome overlaps across `3,646` cases, built `TRAIN`-only feature transformers (`72` intake / `77` checkpoint dims), and isolated `diagnostic_latent_truth.parquet`.
2. **Comprehensive Survival & Competing-Risk Suite (`T06`–`T10`):** Benchmarked linear/nonlinear baselines (`Ridge`, `Logistic`, `XGBoost`, `Quantile HGB`), AFT survival (`LogNormal`, `Weibull`, `LogLogistic`), `Cox PH`, `XGBoost survival:cox`, and `4`-cause discrete `Competing-Risk Cox` against `TRAIN`/`TEST` `Aalen-Johansen` curves under `B = 500` `case_group_id` cluster bootstrap and out-of-sample `CAL` calibration + `IPCW CQR` intervals. Track A statistical evaluation **PASSED** all synthetic accuracy, probability conservation (`~6e-15`–`8e-15`), and interval calibration checks on sealed `TEST`.
3. **Applicability Gate & Portable JSON Runtime (`T11`–`T13`):** Built deterministic applicability gating (`UNAVAILABLE` on safeguarding/out-of-range inputs, `252h` landmark switch, domain+landmark horizon ceilings), pure-JSON `1.57 MB` bundle (`0` pickle/joblib, verified against `scripts/resolution_prediction_release_pin.json`), HMAC-signed context-bound `ResearchPreviewAuthorization`, FastAPI endpoints (`operational` `UNAVAILABLE` + approved `research-preview`), OpenAPI (`31` paths / `34` ops), and `Prediction & SLA` dashboard preview UI.

---

## 2. Open Blockers Before Any Real-World or Pre-Rollout Progression

1. **BLOCKER 1 — Fix Shipped `T12/T13` `RuntimeFeatureTransformer` Column Offset Bug (`RESOLVED IN T14-R1 ON VAL/CAL`):**
   - Original `T14` (`Gate A = FAIL`): `RuntimeFeatureTransformer` iterated alphabetically sorted `categorical_vocabularies` keys from `runtime_bundle_v2_1_t12.json` (`0.532–0.545` survival shift on `TEST`; historical T14 record preserved unchanged).
   - **T14-R1 Remediation (`2.1.2-t14-r1`):** Resolved canonical feature & indicator indices strictly from `output_feature_names` (`0.0` feature matrix error across `TRAIN`/`CAL`/`VAL`, `<= 5.551e-16` native survival parity on `CAL`/`VAL`, `1.333e-03`/`1.359e-03` structural diff vs legacy `calibration.py` `cp_tf`-projected shortcut documented), added fail-closed containment gates in `HybridResolutionEngine` & `ResolutionPredictionService`, and verified live `Prediction & SLA` rendering without re-accessing sealed `TEST`.
2. **BLOCKER 2 — Subgroup Calibration Gaps (`Gate E = PARTIAL`):**
   - Carried-forward slices (`CYBER_*`, `CRITICAL`, `HIGH`, `TIER_AGGREGATE_FALLBACK`, checkpoint `SENIOR_CITIZENS`, `GENERAL_GRIEVANCES`, `t0 = 336h`) retain `168h ECE > 0.05` even in Track A; retain `LIMITED` caution banners and interval suppression for low-ESS slices (`< 50`).
3. **BLOCKER 3 — Genuine Real-World Operational Data Validation (`Gate F = BLOCKED`, Stage B):**
   - Per [`EMPIRICAL_VALIDATION_REQUIREMENTS.md`](./EMPIRICAL_VALIDATION_REQUIREMENTS.md), no model may be enabled for Indian policing operations until **`>= 500` genuine historical/prospective operational grievances per target domain** are evaluated for causal alignment, domain shift, recalibration, and human-in-the-loop officer usability without using `CIPHER_SYNTHETIC_V2`.

---

## 3. Operational Do's and Don'ts for Downstream Maintainers

- **DO NOT** toggle `operational_predictions_enabled` to `True`, merge `feature/case-prediction-integration` to `main` without maintainer review & runtime parity fix, or wire `cause_specific_survival_probs` into statutory SLA alert badges.
- **DO NOT** open or re-use `TEST` (`ml/artifacts/resolution_prediction/v2_1/features/*_test_*.parquet`) for iterative tuning or debugging the `RuntimeFeatureTransformer` bug — **fix & test strictly on `VAL` / unit tests!**
- **DO** preserve `ResolutionPredictionContract` `availability_status == "UNAVAILABLE"`, safeguarding domain exclusion (`CHILD_PROTECTION`, `WOMEN_SAFETY`), `ResearchPreviewAuthorization` HMAC checks, and `scripts/resolution_prediction_release_pin.json` integrity verification in CI (`install_resolution_prediction_bundle.py --verify-only`).
