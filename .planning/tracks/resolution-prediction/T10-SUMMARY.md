# T10 Execution Summary — Out-of-Sample Calibration & Censor-Aware Uncertainty

- **Branch & Baseline:** `feature/resolution-prediction-v2` from verified T09 commit `c9fab1126c5a8dc9659737ebeabbd866aec8e647` (CI Run `47663653675 — SUCCESS`)
- **Status:** **Complete** (`CAL` calibration & uncertainty evaluation done; `TEST` remained 100% sealed; operational predictions remain `UNAVAILABLE`)
- **Environment:** Preserved `22`-package `uv.lock` (`ml/resolution_prediction/`, zero new dependencies added).

---

## 1. Key Actions & Implementation

1. **Pre-Registered Calibration Protocol (`CALIBRATION_PROTOCOL.md`):**
   - Froze estimand separation rules, grouped `5`-fold `case_group_id` cross-fitting design, candidate recalibrators (`identity`, `power_cumulative_hazard`, `shared_logit_shift_scale`, `monotone_pav_curve`, `joint_hazard_scale`, `power_cause_hazard`, `ipcw_cqr_log_scale`), minimum support rules (`n >= 50`, `ESS >= 50`, `events/non_events >= 10`), and `T14` `TEST` evaluation rules strictly before reading `CAL` outcomes.
2. **Coherent Calibration & Uncertainty Pipeline (`ml/resolution_prediction/calibration.py`, CLI `calibrate`):**
   - Implemented [`verify_and_load_cal_split`](file:///Users/siddheshbirewar/Projects/Cipher-Dynamic-Dashboard-respred-v2/ml/resolution_prediction/calibration.py#L92-L202) rejecting non-`CAL` splits and blocking `*_test_*.parquet` access.
   - Executed grouped `5`-fold `CAL` OOF cross-fitting (`3,750` intake / `2,566` checkpoint rows across `3,335` / `2,367` clusters; `0` cross-fold `case_group_id` leaks) using `TRAIN`-only censoring weights ($\hat{G}_{\text{TRAIN}}$).
   - Verified coherent static conditional checkpoint calibration derived directly from intake curve calibration while excluding matching `case_group_id` across modes.
   - Coarsened competing-risk baseline integration into horizon-preserving sub-bins during optimization and evaluated full exact union-grid cumulative incidence (`max |S_all + sum F_k - 1| <= 8.216e-15`, `0` monotonicity/bound violations).
   - Generated strict no-`NaN` JSON serving calibrator (`calibrator_v2_1_t10.json`, `4,764` bytes), full `CAL` report (`t10_cal_evaluation_report.json`), signed manifest (`t10_calibration_manifest.json`), and `5` SVG reliability plots under `ml/artifacts/resolution_prediction/v2_1/t10_calibration/`.
3. **CI & Automated Tests (`test_t10_calibration_and_uncertainty.py`, `.github/workflows/ml-resolution-prediction.yml`):**
   - Wired `ml.resolution_prediction.cli calibrate --quick` into GitHub Actions CI.
   - Added comprehensive T10 tests verifying `TEST` blocking, `CAL`-only enforcement, SHA-256 tamper rejection, curve/CIF conservation invariants, interval monotonicity & `<= 720h` unavailability gating, `formal_finite_sample_guarantee == False`, and full mini-pipeline execution.

---

## 2. Observed Technical Findings

- **Raw Models Already Calibrated (`identity` Won All 9 Probability Tracks):** Across all 7 survival models (`intake__lognormal` OOF `IBS_3 = 0.118593`, `ECE = 0.009746`; `checkpoint__static_conditional_loglogistic` OOF `IBS_3 = 0.147655`, `ECE = 0.018859`) and both `competing_cox` models (`mean_cause_ibs = 0.044342` intake / `0.048795` checkpoint), `identity` outperformed or tied parametric/PAV recalibrators within tolerance (`>= 0.0002` `IBS` gain).
- **Static Conditional vs Dedicated Checkpoint Retained:** `static_conditional_loglogistic` (`IBS_3 = 0.147655`, LogLoss `0.401452`) outperformed dedicated checkpoint `loglogistic` (`0.148273`, `0.405367`) and `cox_ph` (`0.149475`, `0.409304`) on OOF `CAL` metrics.
- **`ipcw_cqr_log_scale` Improved Interval Coverage Proximity:** Selected on `intake__lognormal__p10_p90` (`0.8186 -> 0.8019`), `intake__cox_ph__p25_p75` (`0.5200 -> 0.5004`), `checkpoint__loglogistic__p25_p75` (`0.5392 -> 0.5096`), `checkpoint__loglogistic__p10_p90` (`0.8339 -> 0.7793`), and `checkpoint__weibull__p25_p75` (`0.5478 -> 0.5023`). Formal finite-sample coverage guarantees remain explicitly **not established**.
- **Explicit Subgroup & Horizon Unavailability:** `2160h` (`0` supported rows) and `CYBERCRIME 720h` (`0` supported rows) remain unsupported; `961` intake + `683` checkpoint safeguarding rows returned `UNAVAILABLE`; `p75`/`p90` CIF quantiles legitimately stay `null` when competing risks cap $F_1(720h \mid X) < q$.

---

## 3. Artifacts & Deliverables Produced

- Code & Tests: [`ml/resolution_prediction/calibration.py`](file:///Users/siddheshbirewar/Projects/Cipher-Dynamic-Dashboard-respred-v2/ml/resolution_prediction/calibration.py), [`ml/resolution_prediction/cli.py`](file:///Users/siddheshbirewar/Projects/Cipher-Dynamic-Dashboard-respred-v2/ml/resolution_prediction/cli.py), [`ml/resolution_prediction/tests/test_t10_calibration_and_uncertainty.py`](file:///Users/siddheshbirewar/Projects/Cipher-Dynamic-Dashboard-respred-v2/ml/resolution_prediction/tests/test_t10_calibration_and_uncertainty.py), [`.github/workflows/ml-resolution-prediction.yml`](file:///Users/siddheshbirewar/Projects/Cipher-Dynamic-Dashboard-respred-v2/.github/workflows/ml-resolution-prediction.yml)
- Planning & Reports: `CALIBRATION_PROTOCOL.md`, `T10_CALIBRATION_REPORT.md`, `T10_UNCERTAINTY_REPORT.md`, `T10_MODEL_FREEZE.md`, `T10-SUMMARY.md`, `T11-PLAN.md`, updated `STATE.md` & `ROADMAP_T00_T14.md`
- Gitignored Versioned Artifacts (`v2_1/t10_calibration/`): `calibrator_v2_1_t10.json`, `t10_cal_evaluation_report.json`, `t10_calibration_manifest.json`, `reliability_plots/*.svg` (`570,850` B total)
