# CIPHER Resolution Prediction V2 — Pre-Registered T14 Independent Sealed TEST Evaluation Protocol

- **Protocol Version:** `2.1.0-t14`
- **Status:** **FROZEN PRIOR TO ACCESSING SEALED `TEST` OUTCOMES**
- **Baseline Branch & Runtime Implementation Commit:** `feature/case-prediction-integration` at `3662fd7431322e0c8673f8d76491183fd1d0f22f`
- **Baseline Verified CI:** `47697564639` (`CIPHER CI — SUCCESS`), `47697564697` (`CIPHER ML Resolution Prediction V2 — SUCCESS`)
- **Non-Operational Epistemic Boundary:** All `T00`–`T14` cohorts (`TRAIN`/`CAL`/`VAL`/`TEST`) are **synthetic simulated datasets** (`source_id = CIPHER_SYNTHETIC_V2`, `is_synthetic = true`, `is_training_eligible_operational = false`). Passing `T14` synthetic checks **never** unlocks operational grievance prediction or statutory SLA breach serving (`operational_predictions_enabled = False`, `availability_status = "UNAVAILABLE"`).

---

## 1. Frozen Artifact Digests & Hash Locks (Verified Prior to Opening `TEST`)

Zero models, transformers, censoring estimators, calibrators, or applicability policies will be retrained, tuned, or modified during `T14`. Load-time verification requires exact match against these pre-TEST digests:

| Artifact Component | Relative Artifact Path (`ml/artifacts/resolution_prediction/v2_1/`) | Exact Size (Bytes) | Exact File SHA-256 (or Internal Lock) | Origin Phase |
|---|---|---:|---|---|
| **V2.1 Dataset Manifest** | `baseline/dataset_manifest.json` | `7,862` | `0cbe9ddf729adda7f4872fd084a6dd2e308008be5fbe575650528da3cedf6d64` *(config `a23e0f2e...`)* | `T04` (`2.1.0-t04`) |
| **Feature Matrix Manifest** | `features/feature_matrix_manifest.json` | `5,139` | `fc643b615ec9dfb9ba1768b819d2cd28bf6108b5cd47e2b80d8720faaf460b23` | `T05` (`2.1.0-t05`) |
| **Intake Feature Transformer** | `features/intake_transformer.json` | `6,166` | File `f87c704e6619e9a97668cdf5ff7261b3c12c90200787336f9beef38d33cc8a01` *(Meta `e2e42bae...`)* | `T05` (`2.1.0-t05`) |
| **Checkpoint Feature Transformer** | `features/checkpoint_transformer.json` | `6,627` | File `2aa3d4915b214c206fc32e5ec1a4b4075ef0c142e52238ea9a62a7a2369af846` *(Meta `476d3fc0...`)* | `T05` (`2.1.0-t05`) |
| **Intake Statistical Baselines** | `baselines/intake_baselines_v2_1_t06.json` | `136,381` | `3c9a5043b757dbb72a381679e12df56fc5b1f42ab8df977616c8f624fda2c2ee` | `T06` (`2.1.0-t06`) |
| **Checkpoint Statistical Baselines** | `baselines/checkpoint_baselines_v2_1_t06.json` | `187,390` | `e6fe711f52ddf9ebc9c0bdf61d65897d278fa9cadcb61dff3841839b6edfb8c3` | `T06` (`2.1.0-t06`) |
| **T07 Non-Linear Benchmark Manifest** | `t07_models/t07_model_manifest.json` | `340,471` | `f27a36effa06cddb8fa769ceca3f568860b8e4b88140062d97401e8b1251c046` | `T07` (`2.1.0-t07`) |
| **Intake Survival & Competing-Risk** | `t08_survival_models/intake_survival_v2_1_t08.json` | `5,143,233` | `5e809a0a8dc7ad140cc0fb82b7819db90da5c380769fdbcb13d3ba21652c5b03` | `T08` (`2.1.0-t08`) |
| **Checkpoint Survival & Competing-Risk** | `t08_survival_models/checkpoint_survival_v2_1_t08.json` | `3,546,135` | `f436553fade728b2caa4735b3da83c067465d168190f70b87f3d833f315b0eca` | `T08` (`2.1.0-t08`) |
| **T08 Manifest** | `t08_survival_models/t08_model_manifest.json` | `2,365` | File `38a9cbf6...` *(Meta `cfd594b6...`)* | `T08` (`2.1.0-t08`) |
| **Frozen T10 Calibrator Bundle** | `t10_calibration/calibrator_v2_1_t10.json` | `4,764` | File `1963460a...` *(Meta `b4289de67f0851e06cb403e432dcb23794421fb47ca6107ffda54d47d2d94298`)* | `T10` (`2.1.0-t10`) |
| **Frozen T11 Applicability Policy** | `t11_applicability/applicability_policy_v2_1_t11.json` | `4,781` | File `c9a83cd1...` *(Meta `86cdb6ca3f29357fe2587e71d8d3b635b1e64520361949c262ba7b90eb4a62bf`)* | `T11` (`2.1.0-t11`) |
| **Portable JSON Runtime Bundle** | `t12_runtime_bundle/runtime_bundle_v2_1_t12.json` | `1,568,679` | File `0308984babf3edaa36b6ecf6476c64012696d422d9b60ea586e8901c22da3cdd` *(Inner `0b5860faa2f9b823e09eaacced0d7a28a016e27f991a042fe41f4e9db3ce5377`)* | `T12` (`2.1.0-t12`) |
| **T12 Runtime Manifest** | `t12_runtime_bundle/t12_runtime_manifest.json` | `1,518` | File `6bf6b89e...` *(Manifest `feae86585065eb547372df3acad214a9d87d0dd92fc48b73a278322a7e070995`)* | `T12` (`2.1.0-t12`) |
| **Trusted Release Verification Pin** | `t13_release/trusted_release_v2_1_t13.json` & committed `scripts/resolution_prediction_release_pin.json` | `565` | File `5856c036...` *(Release Metadata `6db2b0f0ce841d3105214cb41fa83226655cc4bcd59aa1b1177475fcef35bf8c`)* | `T13` (`2.1.1-t13-sec`) |

---

## 2. Sealed `TEST` Partition Identity & Anti-Leakage Rules

- **Partition Source (Verified via `dataset_manifest.json` & `feature_matrix_manifest.json`):**
  - **Intake `TEST`:** `3,750` cases (`intake_test_features.parquet` SHA-256 `c794ab58d5cbd5db987c4672e4e7332746d00827b34232257cc5d0b3ea58207f`; `intake_test_targets.parquet` SHA-256 `fc5f7bb50e38cc3f43b552cbd4510016b714d2921a67130d15908aa2036329ca`).
  - **Checkpoint `TEST`:** `2,519` landmark observations (`checkpoint_test_features.parquet` SHA-256 `27805ffe5660795e983da27e82b46ba086aa1d80283adb71dc0f24629e04a8b9`; `checkpoint_test_targets.parquet` SHA-256 `f4a6da618fd8abcc6be825be8fbab8af3e064cbe52b94406a983d40bffdc8714`), matching `snapshot_splits["TEST"] = 6,269 = 3,750 + 2,519`.
- **Chronological & Case-Group Isolation:**
  - `val_ascertainment_utc = 2027-04-15T23:59:59+00:00` precedes `TEST` registrations ending at `test_end_utc = 2027-06-30T23:59:58+00:00` with final censoring cutoff `test_ascertainment_utc = 2027-09-15T23:59:59+00:00`.
  - All evaluations must verify `TRAIN`, `CAL`, `VAL`, and `TEST` share `0` overlapping `case_group_id` values and exact 1-to-1 join alignment (`grievance_id` + `mode` + `scheduled_landmark_hours`).
- **Latent Truth Rule:** `diagnostic_latent_truth.parquet` is **excluded** and will **NOT** be loaded, used to optimize predictions, or cited as predictive performance.
- **No TEST Refit Rule:** All feature scaling/encoding, survival/hazard models, censoring weights $\hat{G}_{\text{TRAIN}}(t^- \mid d_i)$, calibration layers, and applicability cutoffs come strictly from frozen `TRAIN`/`CAL`/`T11` artifacts.

---

## 3. Dual Evaluation Tracks & Frozen Candidate Inventory

1. **Track A — Frozen Statistical Model Evaluation:** Evaluates every frozen primary model and retained benchmark directly on `TEST` under common estimands and `TRAIN`-derived IPCW estimators:
   - **Selected Primaries:** Intake `LogNormal AFT`, Checkpoint `Static Conditional LogLogistic`, Checkpoint `Dedicated LogLogistic`, Intake & Checkpoint `Competing-Risk Cox (4 causes)`, Frozen `T10` calibrators (`identity` survival/CIF, `identity_quantile` + `ipcw_cqr_log_scale` intervals), and `T06 Aalen-Johansen` stratum empirical reference.
   - **Retained Benchmarks (Where Frozen Artifacts Exist, Zero Retraining):** `Kaplan-Meier`, `Ridge` (`log1p(T)` IPCW), `Logistic Regression` (per-horizon `{24, 72, 168, 720}h`), `XGBoost` (native JSON duration & horizon models), `Weibull AFT`, `Cox PH (Efron)`, and research-only `Quantile HGB` (`p25–p75` strictly, no `p10–p90` fabrication, excluded from Track B serving).
2. **Track B — Integrated Runtime Evaluation (`HybridResolutionEngine`):** Evaluates actual end-to-end production-safe runtime orchestration (`runtime_engine.py`, `2.1.1-t13-sec`) fed structured `ApplicabilityInput` records derived from `TEST`:
   - Uses frozen `RuntimeFeatureTransformer`, `evaluate_applicability()`, `252h` static-conditional vs dedicated checkpoint routing, domain/landmark horizon ceilings, Aalen-Johansen missing-prior fallback, short-lived `ResearchPreviewAuthorization` token verification, strict `ResearchPreviewContract`-compatible finite float64 outputs, JSON round-trip serialization, and `OperationalContractOutput` enforcement (`UNAVAILABLE` across 100% of operational calls).
   - **Offline-vs-Runtime Parity Rule:** Track B will never substitute offline model outputs; any numerical discrepancy `> 1e-12` or routing mismatch between Track A and Track B must be explicitly explained and logged.

---

## 4. Separated Estimands, Horizon Support, Censoring & Metric Definitions

All estimands remain strictly separated per `MODEL_SELECTION_PROTOCOL.md` & `CALIBRATION_PROTOCOL.md`:
1. **Duration & Ranking (`SUBSTANTIVE_VERIFIED_RESOLUTION`, Cause `1`):**
   - `Uno IPCW C-index` ($\tau = 720\text{h}$), `Harrell C-index` (uncensored pair comparator). Evaluated strictly on native survival/risk scores; **`IPCW MAE` and `IPCW MedAE` in hours (plus days `h / 24`) computed strictly on models yielding defined finite hour-scale `q50` predictions**, always accompanied by defined-estimate availability rate (`%`). Dimensionless Cox risk scores are never mislabeled as hour errors.
2. **Horizon Probabilities & Calibration (`S_cs1(h | X)`):**
   - Supported horizons: `24h`, `72h`, `168h` for all non-safeguarding domains; `720h` supported **strictly** for `PROPERTY_THEFT` and `GENERAL_GRIEVANCES` when landmark-adjusted follow-up remains inside domain ceiling ($t_0 + h \le \text{ceiling}$). **`2160h` globally `UNSUPPORTED`**, **`CYBERCRIME 720h` strictly `UNSUPPORTED`**.
   - Metrics: `IPCW Brier Score`, common-grid trapezoidal `IBS_[24, 168]` (all eligible observations) & `IBS_[24, 720]` (strictly 4-horizon eligible subset), `IPCW AUROC`, `Brier Skill Score (BSS)` relative to frozen `TRAIN`-weighted domain baseline event rate (not arithmetic averages), `IPCW Log Loss`, logistic calibration intercept & slope, censor-aware quantile-binned `ECE`, 10-bin reliability data, `n_eval`, and `ESS = (sum w)^2 / sum w^2`.
3. **Observable Competing Risks (`F_k(t | X)` & `S_all(t | X)`):**
   - Evaluates `SUBSTANTIVE_VERIFIED_RESOLUTION` ($k=1$), `DUPLICATE_CLOSURE` ($k=2$), `CITIZEN_WITHDRAWAL` ($k=3$), `JURISDICTION_TRANSFER` ($k=4$), and event-free survival $S_{\text{all}}(t \mid X)$.
   - Metrics: Wolbers competing-risk truncated `C-index` ($\tau = 720\text{h}$), competing-risk `Brier Score` & `CIF IBS_[24, 168]`/`[24, 720]`, calibration against `TEST` `Aalen-Johansen` stratum/global estimates, probability `[0, 1]` bounds, monotonicity across horizons, and identity conservation error $\max |S_{\text{all}}(t) + \sum_{k=1}^4 F_k(t) - 1.0|$ before and after JSON serialization (**tolerance $\le 10^{-10}$** preserving float64 precision).
4. **Checkpoint Remaining-Duration & Landmark Stratification ($t_0 \in \{6, 24, 72, 168, 336\}\text{h}$):**
   - Evaluates residual survival & ranking separately at each landmark, compares `static_conditional_loglogistic` vs `dedicated_checkpoint_loglogistic` on identical observations, and audits the frozen `252h` routing switch in `HybridResolutionEngine` without tuning it.
5. **Uncertainty Intervals (`p25–p75` = `50%`, `p10–p90` = `80%`):**
   - Preserves model-specific ownership (Intake `LogNormal AFT`; Checkpoint dedicated `LogLogistic` with subgroup `ESS < 50` & missing/fallback-prior suppression; `competing_cox` CIF intervals null whenever $F_1(720\text{h} \mid X) < q$; `Quantile HGB` `p25–p75` research comparator only). Reports nominal target, raw observed hit rate, IPCW-estimated coverage, median interval width (hours & days), availability rate, confirmed upper-tail misses, and unsupported/suppressed counts. **Formal finite-sample coverage guarantees remain `UNESTABLISHED` (`formal_finite_sample_guarantee = False`).**
6. **Censoring Weight Assumptions:**
   - Administrative + competing-exit IPCW assumes conditional independent censoring given domain ($C \perp T \mid D$), positivity ($G(t \mid d) > 0$ on supported horizons via left-limit `TRAIN`-only KM $\hat{G}_{\text{TRAIN}}(t^- \mid d)$), and landmark residual ratios $\hat{G}_{\text{TRAIN}}(t_0 \mid d) / \hat{G}_{\text{TRAIN}}(t_0 + u \mid d)$.

---

## 5. Subgroups, Case-Group Bootstrap & Acceptance Gates

- **Subgroup Audit Dimensions:** Domain, Category, Severity tier, Jurisdiction tier, Prior resolution basis, Landmark age ($6..336\text{h}$), Missingness pattern, and Mode (`intake`/`checkpoint`), highlighting carried-forward `T10`/`T11` slices (`CYBER_HARASSMENT_SOCIAL`, `CYBER_IDENTITY_THEFT`, `CYBER_SECURITY_ATTACKS`, `CYBER_OTHER`, `CRITICAL` severity, `TIER_AGGREGATE_FALLBACK`, `336h` checkpoint). Support screening (`n >= 50`, `ESS >= 50`, `events >= 10`, `non_events >= 10`) is explicitly labeled as a **preliminary screening rule carried from `T10`/`T11`**, never adapted on `TEST`.
- **Cluster Bootstrap (`B = 500`, Fixed Seed `202614`):** Case-group-level resampling (`case_group_id` clusters) over key headline metrics (`Uno C`, `IBS_[24, 168]`, `168h AUROC`, `168h ECE`, `Substantive CIF IBS`, and paired primary-vs-benchmark deltas), reporting cluster count, 2.5th–97.5th percentile CIs, `ESS`, undefined replicate counts (`0` when clean), and statistical caveat (`0` in CI does not prove equivalence).
- **Missing / Undefined Handling:** Undefined metrics or intervals (`S(720h) > 1 - q`, `F_1(720h) < q`, suppressed `ESS < 50`, `2160h`, `CYBERCRIME 720h`) must emit JSON `null` (`None`) and explicit non-fabrication counts; zero silent filtering or dropping of difficult rows.
- **Six-Axis Acceptance Gate Taxonomy (`A`–`F`):**
  - **A. Engineering Verification (`PASS`/`FAIL`):** Exact frozen SHA-256 locks, zero TEST refit, single/batch parity `<= 1e-12`, runtime readiness, operational `UNAVAILABLE` 100%, `0` safeguarding leaks, `0` unsupported horizon outputs, `0` non-finite serialized numbers, `ResearchPreviewAuthorization` enforced, all test suites & CI green. *(Originated from `T11`/`T12`/`T13` + `EMPIRICAL_VALIDATION_REQUIREMENTS.md`.)*
  - **B. Synthetic Predictive Performance (`PASS`/`PARTIAL`/`FAIL`):** Supported eligible primary `168h ECE <= 0.05`, `168h BSS > 0` vs `TRAIN` prevalence (`T10`/`EMPIRICAL_VALIDATION_REQUIREMENTS.md` criteria carried cleanly before opening TEST), plus Uno C `>= 0.65` provisional research floor (`T09` benchmark check). Checkpoint `336h` and flagged low-ESS slices audited honestly via subgroup criteria.
  - **C. Mathematical Probability Consistency (`PASS`/`FAIL`):** Competing-risk conservation error $\le 10^{-10}$ before & after JSON serialization (`T08`/`T13`), `0` `[0,1]` bounds violations, `0` horizon survival/CIF monotonicity violations, `0` quantile ordering crossings (`T09`/`T10` hard gate).
  - **D. Uncertainty Limitations (`PASS`/`PARTIAL`/`FAIL`):** Explicit `formal_finite_sample_guarantee = False` preservation, honest null abstention above support ceilings / unattained CIFs, model-specific ownership isolation, and IPCW-estimated empirical coverage reported transparently (`T10` provisional +/-`5 pp` nominal screen documented cleanly without tuning).
  - **E. Subgroup Applicability (`PASS`/`PARTIAL`/`FAIL`):** `100%` accurate routing of safeguarding blocks, missing/fallback priors, `CYBER_HARASSMENT_SOCIAL` / `CYBER_SECURITY_ATTACKS` low-ESS interval suppression, `252h` landmark switching, and transparent reporting of any carried-forward `ECE > 0.05` slices (`T11`).
  - **F. Empirical Operational Validation (`BLOCKED`):** Permanently **`BLOCKED`** regardless of `A`–`E` outcomes until genuine Indian operational grievance lifecycles (`>= 500` cases per target domain, Stage B of `EMPIRICAL_VALIDATION_REQUIREMENTS.md`) are independently validated under separate authorization.
