# T10 Plan — Out-of-Sample Calibration & Censor-Aware Uncertainty Intervals

- **Prerequisite:** `T09` accepted (`MODEL_SELECTION_PROTOCOL.md`, `T09_MODEL_SELECTION_DECISION.md`, frozen shortlist; `CAL` and `TEST` untouched prior to `T10`).
- **Frozen Candidate Shortlist Entering `T10`:**
  - **Primary Portable Survival & CIF Models (Tier 1 JSON):** `LogNormal AFT` (intake), `Weibull AFT` / `LogLogistic AFT` / `Cox PH` (conditional checkpoint & static conditional baseline), `Competing-Risk Cox` (4-cause observable CIF + censoring).
  - **Benchmarks & Fallback:** `Ridge` (Tier 1 JSON), `XGBoost` (Tier 2 Native JSON), `Aalen-Johansen` (stratum fallback), and `Quantile HGB` (`joblib`, isolated research-only interval benchmark).
- **Strict Split Boundaries:** Open **`CAL` split strictly inside `T10`** (cross-validated out-of-fold inside `CAL` for hyperparameter/method selection before fitting final frozen `T10` calibrators); **`TEST` remains 100% sealed until `T14`**. All operational predictions remain `UNAVAILABLE`.

## Scope & Tasks

1. **Horizon Probability Calibration (`CAL`):**
   - Fit monotone Platt/logit scaling and regularized isotonic calibration across eligible horizons (`24h, 72h, 168h, 720h` respecting `CYBERCRIME` and long-landmark gates) using `TRAIN`-derived IPCW horizon weights (`VAL`/`TRAIN` models frozen).
   - Enforce survival monotonicity $S(h_1 \mid X) \ge S(h_2 \mid X)$ across horizons without post-hoc crossings.
2. **Competing-Risk CIF Coherence Calibration:**
   - Calibrate `Competing-Risk Cox` cumulative incidences while guaranteeing $\hat{S}_{\text{all}}(t \mid X) + \sum_{k=1}^4 \hat{F}_k(t \mid X) \equiv 1.0$ and non-decreasing $F_k(t)$.
3. **IPCW-Weighted Censor-Aware Interval & Quantile Calibration:**
   - Implement **IPCW-weighted conformalized survival / quantile interval calibration** (explicitly avoiding invalid ordinary split conformal under right censoring) over `LogNormal AFT` vs `Quantile HGB` (`p25–p75`, `p10–p90`), gating extrapolated tails (`> 720h`) and unreachable CIF quantiles honestly as `UNAVAILABLE`.
4. **CAL Subgroup Audit & Abstention Threshold Prep (`T11` Bridge):**
   - Check subgroup ECE, Brier Skill Score, and weighted interval coverage across domains, severity tiers, jurisdiction tiers, landmark buckets, and prior availability (`ESS >= 50` required); preserve `CHILD_PROTECTION`/`WOMEN_SAFETY` = `UNAVAILABLE`.
5. **Artifacts & Deliverables:**
   - Serialized Tier-1 JSON calibration layers (`calibrator_v2_1_t10.json`, zero `.pkl`/`.joblib` for serving), `T10_CALIBRATION_REPORT.md`, `T10-SUMMARY.md`, `T11-PLAN.md`, and targeted T10 tests. Stop cleanly before `T11` & sealed `TEST`.
