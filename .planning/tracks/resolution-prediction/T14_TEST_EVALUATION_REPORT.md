# CIPHER Resolution Prediction V2.1 — Independent Sealed TEST Evaluation Report (`T14`)

- **Evaluation Version:** `2.1.0-t14`
- **Pre-Registered Protocol:** [`T14_FINAL_EVALUATION_PROTOCOL.md`](./T14_FINAL_EVALUATION_PROTOCOL.md) (frozen at commit `66de04a` prior to opening sealed `TEST`)
- **Complete Metrics Bundle:** [`T14_FINAL_METRICS.json`](./T14_FINAL_METRICS.json) (`sha256 = 664b40456ad3bdc32043d7b20ceb45f84ae4737b35997b91ef405f9854c9279c`)
- **Epistemic Status:** **`SYNTHETIC_BENCHMARK_EVALUATION_NOT_OPERATIONAL`** — `operational_predictions_enabled = False`, `test_refit_performed = False`, `latent_truth_opened = False`.

---

## 1. Executive Decision & Six-Axis Acceptance Gates (`A`–`F`)

Single-shot evaluation across all **`3,750` intake cases** (`3,341` `case_group_id` clusters) and **`2,519` checkpoint snapshots** (`2,335` clusters) yields the following verified Stage A (Synthetic) and Stage B (Operational) gate statuses:

| Acceptance Axis | Status | Primary Evidence & Key Findings |
|---|---|---|
| **A. Engineering Verification** | **`FAIL`** | All frozen SHA-256 locks (`T04`–`T13`), `0` cross-split leaks, `0` prohibited TEST feature cols, `100%` operational `UNAVAILABLE`, `0` safeguarding/`2160h`/`CYBERCRIME 720h` leaks, and single-vs-batch parity (`<= 4.44e-16`) passed. **FAILED on Offline-vs-Runtime Parity:** Track B differed from Track A by up to **`0.532347`** (intake) and **`0.544817`** (checkpoint) due to a bug in frozen `T12`/`T13` `RuntimeFeatureTransformer` iterating sorted JSON `categorical_vocabularies` keys instead of `output_feature_names` order. |
| **B. Synthetic Predictive Performance** | **`PASS`** | Track A primary models passed pre-registered synthetic benchmarks: Intake `LogNormal AFT` `Uno C = 0.695079` (`168h AUROC = 0.732324`, `ECE = 0.019505`, `BSS = 0.161267` vs `TRAIN` prevalence); Checkpoint `Dedicated LogLogistic` `Uno C = 0.678485` (`168h AUROC = 0.723084`, `ECE = 0.032497`, `BSS = 0.15124`) & `Static Conditional LogLogistic` (`168h AUROC = 0.723357`, `ECE = 0.027836`, `BSS = 0.153522`). |
| **C. Mathematical Probability Consistency** | **`PASS`** | Competing-risk conservation error `max |S + sum F_k - 1.0|` = **`8.33e-15`** pre-JSON / **`7.22e-15`** post-JSON (intake) and **`6.22e-15`** pre-JSON / **`6.00e-15`** post-JSON (checkpoint); `0` horizon monotonicity violations, `0` out-of-bounds `[0,1]` violations, `0` quantile ordering crossings. |
| **D. Uncertainty Limitations** | **`PASS`** | `formal_finite_sample_guarantee = False` explicitly preserved. IPCW coverage gaps remained within the `±5 pp` preliminary screen (`intake p25-p75`: `0.500777`, gap `+0.000777`; `intake p10-p90`: `0.791659`, gap `-0.008341`; `checkpoint p25-p75`: `0.501531`, gap `+0.001531`; `checkpoint p10-p90`: `0.763813`, gap `-0.036187`). Parametric intervals abstained honestly past `720h` (`153`/`2,789` for `p25-p75`, `776`/`2,789` for `p10-p90` intake). |
| **E. Subgroup Applicability** | **`PARTIAL`** | Deterministic applicability routing invariants were **100% exact** (`1,874/1,874` checkpoint `252h` landmark switches; `121/121` checkpoint `ESS < 50` category interval suppressions; `961` intake + `645` checkpoint safeguarding exclusions). Carried-forward flagged slices still showed `ECE > 0.05` on `TEST` (`CYBER_HARASSMENT_SOCIAL`, `CYBER_IDENTITY_THEFT`, `CYBER_SECURITY_ATTACKS`, `CYBER_OTHER`, `CRITICAL`, `TIER_AGGREGATE_FALLBACK`, checkpoint `GENERAL_GRIEVANCES` `0.053396`, `t0 = 336h` `0.075533`). |
| **F. Empirical Operational Validation** | **`BLOCKED`** | Permanently blocked until prospective real-world Indian grievance lifecycles (`>= 500` cases per target domain, Stage B in `EMPIRICAL_VALIDATION_REQUIREMENTS.md`) are independently collected and validated. |

---

## 2. Partition Isolation, Anti-Leakage Audit & Population Breakdown

Verified strictly from `baseline_cases.parquet`, `dataset_manifest.json`, `feature_matrix_manifest.json`, and `*_test_features.parquet`:
- **Pairwise `case_group_id` Overlaps:** `0` across all 6 partition pairs (`TRAIN=13,361`, `CAL=3,335`, `VAL=2,238`, `TEST=3,341` unique case groups).
- **Chronological Separation:** `VAL` max registration `2027-02-15T23:54:07.556326+00:00` < `val_ascertainment_utc = 2027-04-15T23:59:59+00:00` < `TEST` min registration `2027-04-16T00:32:46.807484+00:00` (`+1,967.81s` strict buffer; `TEST` registration ends `2027-06-30T23:59:58+00:00`).
- **Schema & Join Purity:** `0` prohibited outcome columns inside `intake_test_features.parquet` (`3,750` rows) or `checkpoint_test_features.parquet` (`2,519` rows); `100%` 1-to-1 `snapshot_id` alignment; `100%` synthetic (`is_training_eligible_operational = False`, `source_id = CIPHER_SYNTHETIC_V2`). `diagnostic_latent_truth.parquet` was **never opened**.
- **Population Coverage (Zero Silent Exclusions):**
  - **Intake (`3,750` total):** `2,789` (`74.37%`) supported non-safeguarding cases (`1,181` `AVAILABLE`, `1,608` `LIMITED`); **`961`** safeguarding exclusions (`413` `CHILD_PROTECTION`, `548` `WOMEN_SAFETY` -> `UNAVAILABLE`); `1,322` `CYBERCRIME` cases strictly capped at `168h` (`720h` `UNSUPPORTED`).
  - **Checkpoint (`2,519` total):** `1,874` (`74.39%`) supported observations (`819` `AVAILABLE`, `1,055` `LIMITED`); **`645`** safeguarding exclusions (`305` `CHILD_PROTECTION`, `340` `WOMEN_SAFETY` -> `UNAVAILABLE`); **`1,778`** (`94.88%` of supported) at landmarks `<= 252h` (`6h..168h`), **`96`** (`5.12%` of supported; `130` total incl. safeguarding) at `336h` (`> 252h`).

---

## 3. Track A — Frozen Statistical Models & Benchmarks

### 3.1 Duration & Ranking (Track A — Supported Subset, `n_intake=2,789`, `n_checkpoint=1,874`)

Point errors in hours and days (`hours / 24`) are reported strictly for models producing hour-scale median `q50` estimates; Cox rank metrics use hazard scores (`curve_inversion_q50_hours_rank_uses_hazard_score`).

| Mode & Model | Defined Point Rate (Supported / All) | Uno C ($\tau=720\text{h}$) | Uno C ($\tau=168\text{h}$) | Harrell C | IPCW MAE Hours (Days) | IPCW MedAE Hours (Days) | IPCW $\log(1+T)$ RMSE |
|---|---|---|---|---|---|---|---|
| **Intake `lognormal` (Primary)** | `100% / 74.37%` | `0.695079` | `0.708539` | `0.681060` | `147.94h` (`6.164d`) | `96.70h` (`4.029d`) | `0.763788` |
| Intake `loglogistic` | `100% / 74.37%` | `0.695458` | `0.708819` | `0.681250` | `148.00h` (`6.167d`) | `96.93h` (`4.039d`) | `0.763869` |
| Intake `weibull` | `100% / 74.37%` | `0.695704` | `0.707771` | `0.679595` | `150.35h` (`6.265d`) | `105.98h` (`4.416d`) | `0.781231` |
| Intake `cox_ph` | `99.71% / 74.16%` | `0.694634` | `0.707145` | `0.679600` | `148.99h` (`6.208d`) | `100.96h` (`4.207d`) | `0.772199` |
| Intake `xgb_cox` | `100% / 74.37%` | `0.694414` | `0.707124` | `0.678901` | `149.09h` (`6.212d`) | `99.24h` (`4.135d`) | `0.772652` |
| Intake `ridge` (benchmark) | `100% / 74.37%` | `0.700107` | `0.710929` | `0.681277` | `148.49h` (`6.187d`) | `92.32h` (`3.847d`) | `0.761009` |
| Intake `xgb` (benchmark) | `100% / 74.37%` | `0.697514` | `0.708170` | `0.677820` | `149.31h` (`6.221d`) | `93.32h` (`3.888d`) | `0.765693` |
| Intake `quantile_hgb` (research) | `100% / 74.37%` | `0.694454` | `0.707719` | `0.678040` | `149.99h` (`6.250d`) | `93.87h` (`3.911d`) | `0.769165` |
| Intake `km` (reference) | `100% / 74.37%` | `0.622418` | `0.616555` | `0.590676` | `160.30h` (`6.679d`) | `105.88h` (`4.412d`) | `0.832945` |
| **Checkpoint `loglogistic` (Primary)** | `100% / 74.39%` | `0.678485` | `0.691956` | `0.664406` | `155.99h` (`6.499d`) | `99.63h` (`4.151d`) | `1.008805` |
| Checkpoint `lognormal` | `100% / 74.39%` | `0.676174` | `0.690805` | `0.663647` | `155.88h` (`6.495d`) | `99.76h` (`4.157d`) | `1.005101` |
| Checkpoint `weibull` | `100% / 74.39%` | `0.677864` | `0.688378` | `0.661362` | `157.10h` (`6.546d`) | `107.67h` (`4.486d`) | `1.031249` |
| Checkpoint `cox_ph` | `99.95% / 74.35%` | `0.677770` | `0.688444` | `0.661478` | `156.89h` (`6.537d`) | `104.04h` (`4.335d`) | `1.030376` |
| Checkpoint `ridge` (benchmark) | `100% / 74.39%` | `0.682316` | `0.693313` | `0.663698` | `157.33h` (`6.556d`) | `95.10h` (`3.962d`) | `0.999401` |
| Checkpoint `xgb` (benchmark) | `100% / 74.39%` | `0.679915` | `0.690653` | `0.660142` | `158.61h` (`6.609d`) | `95.05h` (`3.960d`) | `1.003429` |
| Checkpoint `quantile_hgb` (research) | `100% / 74.39%` | `0.674382` | `0.684743` | `0.655347` | `157.96h` (`6.582d`) | `101.60h` (`4.233d`) | `1.017406` |
| Checkpoint `km` (reference) | `100% / 74.39%` | `0.629083` | `0.626998` | `0.597992` | `166.18h` (`6.924d`) | `111.68h` (`4.653d`) | `1.081267` |

*(Note: Checkpoint `static_conditional_loglogistic` evaluated from `168h` survival probability achieved `Uno C = 0.678758`, matching dedicated `loglogistic` `0.678485`; `static_conditional_lognormal` achieved `0.678466`.)*

### 3.2 Horizon Survival Calibration & Common-Grid IBS (Track B Statistical)

- **Intake `LogNormal AFT` (T10 Calibrator: `identity`):** `IBS_[24, 168] = 0.125977` (`n=2,258`, dense 12h-step `0.129942`), `IBS_[24, 720] = 0.141090` (`n=1,088`, dense `0.137841`), `0` monotonicity violations.
  - `24h` (`n=2,706`, `ESS=2,705.88`): `AUROC = 0.781516`, `Brier = 0.011283`, `BSS = 0.002966`, `ECE = 0.002815` (`slope = 0.718`).
  - `72h` (`n=2,486`, `ESS=2,483.69`): `AUROC = 0.758074`, `Brier = 0.103263`, `BSS = 0.106417`, `ECE = 0.008419` (`slope = 0.959`).
  - `168h` (`n=2,258`, `ESS=2,243.28`): `AUROC = 0.732324`, `Brier = 0.204053`, `BSS = 0.161267`, `ECE = 0.019505` (`intercept = -0.001170`, `slope = 0.997908`).
  - `720h` (`n=1,088`, `ESS=1,046.04`, non-Cybercrime): `AUROC = 0.735013`, `Brier = 0.094204`, `BSS = 0.070847`, `ECE = 0.023436` (`slope = 1.030`).
  - `2160h`: **`GLOBALLY_UNSUPPORTED`** (`n_eval = 0`).
- **Checkpoint Primaries (T10 Calibrator: `identity`):**
  - **Static Conditional `LogLogistic`:** `IBS_[24, 168] = 0.156780` (`n=1,553`), `IBS_[24, 720] = 0.152167` (`n=838`), `0` monotonicity violations; `168h`: `AUROC = 0.723357`, `Brier = 0.210397`, `BSS = 0.153522`, `ECE = 0.027836` (`intercept = 0.009953`, `slope = 1.019392`); `720h`: `AUROC = 0.732766`, `ECE = 0.039201`. *(Static conditional `LogNormal` reference: `IBS_[24, 168] = 0.156471`, `168h ECE = 0.019512`, `AUROC = 0.724506`.)*
  - **Dedicated Checkpoint `LogLogistic`:** `IBS_[24, 168] = 0.157630` (`n=1,553`, dense `0.160196`), `IBS_[24, 720] = 0.153472` (`n=838`, dense `0.144620`), `0` monotonicity violations; `168h`: `AUROC = 0.723084`, `Brier = 0.210964`, `BSS = 0.151240`, `ECE = 0.032497` (`intercept = 0.061246`, `slope = 1.134312`); `720h`: `AUROC = 0.718816`, `ECE = 0.050889`.
  - **Retained Comparators (`168h`):** Intake `Logistic` (`IBS_3 = 0.126302`, `AUROC = 0.732704`, `ECE = 0.018341`), `XGBoost` (`0.126175`, `AUROC = 0.732191`, `ECE = 0.032079`), `KM` (`0.137925`, `AUROC = 0.629420`). Checkpoint `Logistic` (`IBS_3 = 0.157279`, `AUROC = 0.722704`, `ECE = 0.032491`), `XGBoost` (`0.157021`, `AUROC = 0.721121`, `ECE = 0.050960`), `KM` (`0.170217`, `AUROC = 0.649705`).

### 3.3 Observable Competing Risks (Tracks C & D — `competing_cox`, T10 `identity`)

- **Intake (`competing_cox` vs TEST `Aalen-Johansen`):**
  - `Wolbers C` (`\tau=720h`) = **`0.645840`**, `Wolbers C` (`\tau=168h`) = **`0.696280`** (vs `AJ` `0.625310`).
  - Substantive `F_1` `CIF IBS_[24, 168]` = **`0.119633`** (vs `AJ` `0.128993`).
  - `168h` (`n=2,506`, `ESS=2,489.21`): `F_1` predicted `0.391331` vs `TEST AJ 0.373846` (`|err|=0.017485`); `F_comp` `0.096295` vs `AJ 0.092251` (`|err|=0.004044`; per cause: Duplicate `0.052331`, Transfer `0.028310`, Withdrawal `0.015654`); `F_1 AUROC = 0.715272`, `Brier = 0.204283`.
  - `max |S + sum F_k - 1.0|` = **`8.32667e-15`**, `0` monotonicity/bounds violations.
- **Checkpoint (`competing_cox` vs TEST `Aalen-Johansen`):**
  - `Wolbers C` (`\tau=720h`) = **`0.653631`**, `Wolbers C` (`\tau=168h`) = **`0.684003`** (vs `AJ` `0.637615`).
  - Substantive `F_1` `CIF IBS_[24, 168]` = **`0.151928`** (vs `AJ` `0.161447`).
  - `168h` (`n=1,654`, `ESS=1,637.14`): `F_1` predicted `0.444056` vs `TEST AJ 0.427197` (`|err|=0.016859`); `F_comp` `0.064826` vs `AJ 0.056807` (`|err|=0.008019`; Duplicate `0.030125`, Transfer `0.023391`, Withdrawal `0.011309`); `F_1 AUROC = 0.712588`, `Brier = 0.212696`.
  - `max |S + sum F_k - 1.0|` = **`6.21725e-15`**, `0` monotonicity/bounds violations.

### 3.4 Checkpoint Landmark Stratification & `252h` Switch (`Track E`)

| Landmark Stratum | `n_total` / `n_supported` / `n_168h` | `Static Conditional LogLogistic` (`AUROC` / `Brier` / `ECE`) | `Dedicated Checkpoint LogLogistic` (`AUROC` / `Brier` / `ECE`) |
|---|---|---|---|
| `t0 = 6h` | `741` / `564` / `457` | `0.756665` / `0.197579` / `0.056897` | `0.760224` / `0.198346` / `0.053393` |
| `t0 = 24h` | `725` / `544` / `447` | `0.723536` / `0.210538` / `0.036515` | `0.722102` / `0.211843` / `0.034637` |
| `t0 = 72h` | `573` / `405` / `338` | `0.724678` / `0.210920` / `0.054960` | `0.723853` / `0.210863` / `0.041105` |
| `t0 = 168h` | `350` / `265` / `231` | `0.675746` / `0.228212` / `0.076910` | `0.670734` / `0.227714` / `0.055866` |
| **`t0 = 336h` (`>252h`)** | `130` / `96` / `80` | `0.657150` / `0.228043` / `0.061700` | `0.658204` / `0.229059` / `0.075533` |
| **Aggregated `<= 252h`** | `2,389` / `1,778` / `1,473` | **`0.727262` / `0.209397` / `0.041971`** | `0.726344` / `0.209938` / `0.032784` |

**Empirical Landmark Finding:** Across `<= 252h`, static conditional achieved marginally stronger discrimination/Brier (`AUROC 0.7273`, `Brier 0.2094`, `IBS_3 0.156780` vs dedicated `0.157630`), whereas dedicated LogLogistic held slightly tighter `168h ECE` (`0.0328` vs `0.0420`). At `t0 = 336h`, sample size drops to `80` (`ESS = 77.60`) and calibration degrades on both models (`ECE = 0.0617`–`0.0755`, caution preserved).

### 3.5 Censor-Aware Uncertainty Intervals (`Track F` — `formal_finite_sample_guarantee = False`)

| Estimator & Band | Nominal | Availability (Supported / Overall) | Raw Hit Rate | IPCW Coverage (Gap) | Median Width Hours (Days) | Lower / Upper Miss | Suppressed (`>720h`) |
|---|---|---|---|---|---|---|---|
| **Intake `LogNormal` (`p25–p75`, `identity`)** | `50%` | `94.51%` / `70.29%` (`n=2,636`) | `0.520414` | **`0.500777` (`+0.000777`)** | `226.15h` (`9.423d`) | `0.2587 / 0.2405` | `153` |
| **Intake `LogNormal` (`p10–p90`, `CQR`)** | `80%` | `72.18%` / `53.68%` (`n=2,013`) | `0.803233` | **`0.791659` (`-0.008341`)** | `396.78h` (`16.532d`) | `0.1253 / 0.0831` | `776` |
| Intake `Quantile HGB` (`p25–p75`, research) | `50%` | `100%` / `74.37%` (`n=2,789`) | `0.505968` | `0.477781` (`-0.022219`) | `199.27h` (`8.303d`) | `0.2496 / 0.2726` | `0` (`p10-p90 N/A`) |
| **Checkpoint `LogLogistic` (`p25–p75`, `CQR`)** | `50%` | `94.56%` / `70.35%` (`n=1,772`) | `0.513997` | **`0.501531` (`+0.001531`)** | `230.36h` (`9.598d`) | `0.2717 / 0.2267` | `102` |
| **Checkpoint `LogLogistic` (`p10–p90`, `CQR`)** | `80%` | `65.90%` / `49.03%` (`n=1,235`) | `0.766777` | **`0.763813` (`-0.036187`)** | `422.14h` (`17.589d`) | `0.1529 / 0.0833` | `639` |
| Checkpoint `Quantile HGB` (`p25–p75`, research) | `50%` | `100%` / `74.39%` (`n=1,874`) | `0.504444` | `0.476047` (`-0.023953`) | `216.66h` (`9.027d`) | `0.2489 / 0.2751` | `0` (`p10-p90 N/A`) |

*Competing-Risk CIF Quantiles (`competing_cox`):* `F_1` median `q50` was undefined (`F_1(720h) < 0.50`) on **`21` / `2,789`** intake rows and **`5` / `1,874`** checkpoint rows (correctly left `null`, never fabricated).

---

## 4. Case-Group Cluster Bootstrap (`B = 500`, `seed = 202614`, `0` Undefined Replicates)

- **Intake (`2,555` clusters, `2,789` supported rows, `ESS = 1,639.7`):**
  - `LogNormal AFT`: `Uno C` **`0.6948` (`[0.6830, 0.7062]`)**, `IBS_[24,168]` **`0.1257` (`[0.1205, 0.1315]`)**, `168h AUROC` **`0.7324` (`[0.7116, 0.7526]`)**, `168h ECE` **`0.0303` (`[0.0172, 0.0458]`)**.
  - `Competing Cox CIF_1 IBS_[24,168]`: **`0.1194` (`[0.1146, 0.1249]`)**.
  - Paired Deltas: vs `KM`: `+0.1030` AUROC (`[+0.0809, +0.1240]`), `+0.0727` Uno C (`[+0.0610, +0.0843]`), `-0.0119` `IBS_3` (`[-0.0150, -0.0091]`); vs `Logistic` (`dAUROC [-0.0028, +0.0021]`, `dIBS [-0.0007, +0.0001]`) & vs `XGBoost` (`dAUROC [-0.0037, +0.0049]`, `dUnoC [-0.0055, +0.0006]`) span zero.
- **Checkpoint (`1,759` clusters, `1,874` supported rows, `ESS = 1,137.52`):**
  - `Dedicated LogLogistic`: `Uno C` **`0.6790` (`[0.6639, 0.6928]`)**, `IBS_[24,168]` **`0.1575` (`[0.1496, 0.1642]`)**, `168h AUROC` **`0.7235` (`[0.6981, 0.7474]`)**.
  - `Static Conditional LogLogistic`: `Uno C` **`0.6790` (`[0.6636, 0.6926]`)**, `IBS_[24,168]` **`0.1566` (`[0.1487, 0.1638]`)**, `168h AUROC` **`0.7239` (`[0.6994, 0.7478]`)**.
  - `Competing Cox CIF_1 IBS_[24,168]`: **`0.1517` (`[0.1449, 0.1582]`)**.
  - Paired Deltas: `LogLogistic - KM`: `+0.0734` AUROC (`[+0.0479, +0.0975]`), `+0.0497` Uno C (`[+0.0363, +0.0633]`), `-0.0126` `IBS_3` (`[-0.0161, -0.0089]`); `LogLogistic - StaticConditional` (`dAUROC [-0.0057, +0.0053]`, `dIBS [-0.0004, +0.0020]`) spans zero.

*(Statistical Note: Binomial tail quantile SE at `B=500` is ~`0.0070`; confidence intervals spanning `0` reflect statistically indistinguishable discrimination in synthetic data, NOT proof of equivalence.)*

---

## 5. Subgroup Audit & Carried-Forward `T10`/`T11` Screening Flags

- **Domains (`168h ECE`):**
  - Intake: `PROPERTY_THEFT` `0.0320` (`AUROC 0.6995`, `n=794`), `CYBERCRIME` `0.0327` (`0.6773`, `n=1,004`), `GENERAL_GRIEVANCES` `0.0445` (`0.6995`, `n=460`); `CHILD_PROTECTION` (`n=413`) & `WOMEN_SAFETY` (`n=548`) **100% `UNAVAILABLE`**.
  - Checkpoint: `PROPERTY_THEFT` `0.0271` (`0.6902`, `n=582`), `CYBERCRIME` `0.0407` (`0.6871`, `n=612`), `GENERAL_GRIEVANCES` **`0.0534` (> `0.05`, `0.6489`, `n=359`)**; safeguarding (`n=305` + `340`) **`UNAVAILABLE`**.
- **Jurisdiction Tiers (`168h`):** `METRO_CITY` intake `ECE 0.0308` (`AUROC 0.7640`), checkpoint `0.0484` (`0.7638`); `STATE_UT` intake `0.0250` (`0.7031`), checkpoint `0.0269` (`0.6932`).
- **Carried-Forward Flagged Slices (Under Preliminary `T10/T11` Screen, Not Tuned on `TEST`):**
  - `CYBER_HARASSMENT_SOCIAL`: Intake `ECE = 0.0885` (`ESS 68.5`), Checkpoint `ECE = 0.0845`, **`ESS = 42.35 < 50`** (`LOW_SUPPORT` -> interval suppressed!).
  - `CYBER_SECURITY_ATTACKS`: Intake `ECE = 0.0829` (`ESS 82.48`), Checkpoint `ECE = 0.1356`, **`ESS = 47.41 < 50`** (`LOW_SUPPORT` -> interval suppressed!).
  - `CYBER_IDENTITY_THEFT`: Intake `ECE = 0.0755` (`AUROC 0.6048`), Checkpoint `ECE = 0.0746`.
  - `CYBER_OTHER`: Intake `ECE = 0.0699`, Checkpoint `ECE = 0.1060`.
  - `CRITICAL` severity: Intake `ECE = 0.0795` (`n=258`), Checkpoint `ECE = 0.0761` (`n=152`). Also `HIGH` severity showed `ECE = 0.0680` (intake) / `0.0557` (checkpoint).
  - `TIER_AGGREGATE_FALLBACK` prior: Intake `ECE = 0.0508`, Checkpoint `ECE = 0.1098` (checkpoint intervals suppressed).
  - Checkpoint `SENIOR_CITIZENS`: `ECE = 0.1013` (`AUROC 0.6525`); `t0 = 336h`: `ECE = 0.0755`.
