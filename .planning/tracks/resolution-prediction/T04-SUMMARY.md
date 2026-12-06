# CIPHER View C V2 — T04 Completion Summary

**Milestone:** `T04 — Statistical EDA, Bias Audit and Dataset Integrity Verification`  
**Branch:** `feature/resolution-prediction-v2`  
**Base Reference:** `a274784327009d98055ca1677e34c64ab2a8e5fc` (`T03` CI Run `47634887835 — SUCCESS`)  
**Status:** **Complete** (`0` prediction models trained; original T03 `v2` preserved for comparison alongside versioned T04-corrected `v2_1` cohort)

---

## 1. Critical Defects Uncovered in T03 (`v2`) & Eliminated in T04 (`v2_1`)

1. **Future-Dependent Checkpoint Selection Bias & Clamped Assignment Times:**
   - Auditing `v2` (`18,707` checkpoints) showed `corr(t0, Y) = 0.77199` caused by `Uniform(1.0, 0.85 * Y_i)` checkpoint sampling, alongside `OFFICER_ASSIGNED` clamping `min(0.4 * Y_i, Uniform(0.25, 6.0))`.
   - Fixed in `generator.py` (`2.1.0-t04`): scheduled checkpoints prospectively at independent landmark horizons (`{6, 24, 72, 168, 336}h`), retained solely while `obs_duration > landmark_h` (`16,949` checkpoints, survivor `corr = 0.37344`), and sampled `OFFICER_ASSIGNED` independently (`corr = -0.00749` on `Y > 6h`).
2. **Chronological Split Outcome Overlap:**
   - Auditing `v2` revealed **`3,646` cases (`1,285` TRAIN, `1,227` CAL, `1,134` VAL)** whose closure/observation timestamps extended past the next partition's registration start.
   - Fixed in `generator.py` & `leakage.py`: introduced explicit non-overlapping ascertainment cutoffs (`TRAIN <= 2026-08-31` < `CAL >= 2026-09-01`, `CAL <= 2026-12-31` < `VAL >= 2027-01-01`, `VAL <= 2027-04-15` < `TEST >= 2027-04-16`), reducing outcome & lifecycle-event overlap to **`0 / 25,000`** (`0%`).
3. **IPCW Left-Limit Ties & Silent Unsupported-Horizon Flooring:**
   - Fixed `TrainOnlyCensoringCurve` & `build_censor_aware_targets()` in `preprocessing.py` (`2.1.0-t04`) to evaluate true tie-aware left-limits $\hat{G}_{\text{TRAIN}}(t^- \mid d_i)$ (`eval_left_limit`) and mark unsupported horizons explicitly (`closure_{h}h_horizon_supported = False`, zeroing weights rather than masquerading `0.05` floored weights as valid).

---

## 2. Exploratory Survival, Competing-Risk & Non-Circularity Key Results (`v2_1`)

- **Competing-Risk Bias (`TRAIN`, `n = 15,000`):** Naive `1 - KM` overestimates substantive closure cumulative incidence by **`+9.14 pp` at `720h`** (`0.9097` vs `0.8183`) and **`+10.16 pp` at `1440h`** (`0.9826` vs `0.8810`).
- **IPCW Support:** `24h`, `72h`, `168h` supported across all 5 domains (`ESS/N >= 0.99`); `720h` unsupported for `CYBERCRIME` (`max follow-up = 717.56h`, supported across other 4 domains with `ESS = 9,781.2`); `2160h` unsupported across all 5 domains (`0` weighted rows).
- **Artifact Integrity (`v2_1/baseline`):** Config hash `a23e0f2e78c2115c18f4abf4b7bbdd1270ace54e33205ab57cd9187106668de7`, `25,000` cases, `41,949` snapshots (`25,000` intake + `16,949` checkpoint), `50,000` milestone targets, `113,622` lifecycle events, and `5` SVG charts generated in gitignored `v2_1/eda_plots/`.
- **Automated Verification:** Added [`test_t04_eda_and_integrity.py`](../../../ml/resolution_prediction/tests/test_t04_eda_and_integrity.py); `uv lock --check`, `ruff check .`, `ruff format --check .`, and **`pytest -v` (`24 passed in 1.24s`, 0 skipped)** all pass.
