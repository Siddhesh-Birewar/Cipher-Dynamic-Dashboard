# T00 — Comprehensive Audit of View C Lifecycle Dataset & V1 Prediction Models

**Audit Scope:** `data-and-lifecycle/` (`origin/cipher-data-and-lifecycle` commit `8cec4991828104ae927b84d942c6cc86f49671b1`, subtree split `af38ca07ff2dfc94db4717517f314bab463c5304`) vs CIPHER Platform Foundation (`02f4cf7bd2097b56ff6ad4197e7895c1ceb72877`).
**Evidence Tags Used Throughout:**
- `[Code Inspection]` — Directly verified in source files read in this session.
- `[Artifact / Execution]` — Directly observed from `artifacts/`, SHA-256 hashes, or executed Python/Pytest commands in this session.
- `[Limitation: Dataset Absent]` — `lifecycle_calibrated_v1.parquet` is gitignored and absent locally; numbers quoted from V1 markdown reports are marked `[Author-Reported in V1]`.

---

## 1. Source Provenance, Artifact Inventory & Environment Constraints

| Item | Verified Value / Checksum | Verification Basis |
|---|---|---|
| Source Branch / Merge Commit | `origin/cipher-data-and-lifecycle` -> `8cec4991828104ae927b84d942c6cc86f49671b1` | `[Artifact / Execution]` (`git log`) |
| Subtree / Upstream Source Commit | `14829bec1817753147ca976c6e06b149d65ca561` (`git-subtree-split: af38ca07ff2dfc94db4717517f314bab463c5304`) | `[Artifact / Execution]` (`git log`) |
| `sla_breach_model.joblib` (`8,680` bytes) | SHA-256 `72520f67a28fc79d41fdb354f16423bb945259879e4463a369fdc39b16b91b19`; trained with `scikit-learn==1.9.1` | `[Artifact / Execution]` (`shasum`, `sla_breach_metadata.json`) |
| `survival_model.joblib` (`1,685,285` bytes) | SHA-256 `e283048a111bc27ca2319f2301961508951bfc6feb66549e2dca91782cbec99a`; trained with `lifelines==0.30.3` | `[Artifact / Execution]` (`shasum`, `survival_metadata.json`) |
| `sla_breach_metadata.json` (`1,133` bytes) | SHA-256 `52ca9995e427de3dfffa7c2d2ed6eae2370b47b0ad787ff872eb0fdf6f7651d5` | `[Artifact / Execution]` |
| `survival_metadata.json` (`1,353` bytes) | SHA-256 `cd125690fbab1f1ab7262c88ec607e5f0522ce903d26613d3eb414d749a6a17f` | `[Artifact / Execution]` |
| `lifecycle_calibrated_v1.parquet` | **Absent locally** (excluded by `data-and-lifecycle/.gitignore`, absent from `~/Downloads/CIPHER/datasets/`; remote handoff hosted on Google Drive folder `1NX-uI_fzvH3tH4_z0T7gMwGTIoMetSkp`) | `[Artifact / Execution]` (`find`, `.gitignore`, `README.md`) |

---

## 2. Reproducibility Execution Results (Task 4)

- **Pytest Serving Contract (`pytest models/lifecycle/test_api.py -v` on host Python `3.13.9`):**
  - Result: **`8 failed, 1 passed`** (`test_invalid_domain_returns_422` passed; `test_health_endpoint`, all 5 `test_predict_minimal_auto_priors_all_domains` cases, `test_predict_full_override_payload`, and `test_batch_predict_5_domains` failed with HTTP `503 Service Unavailable`).
  - Exact Observed Failure Detail (`GET /health`): `{"detail": "Models not loaded: No module named 'lifelines'"}`.
- **Direct Classifier Loading (`joblib.load("models/lifecycle/artifacts/sla_breach_model.joblib")` under `sklearn 1.7.2`):**
  - Emits `InconsistentVersionWarning` (`1.9.1` vs `1.7.2` across `OneHotEncoder`, `SimpleImputer`, `StandardScaler`, `LogisticRegression`, `FrozenEstimator`, `IsotonicRegression`, `CalibratedClassifierCV`).
  - Calling `.predict_proba(row_df)` fails at `SimpleImputer` transform:
    `The dtype of the filling value (i.e. dtype('O')) cannot be cast to the input data that is dtype('float64').`
- **Priors Resolver Execution (`LifecyclePredictor._resolve_priors` across all 5 domains):**
  - Observed exact resolved runtime inputs confirming systemic training-vs-inference drift (details in Finding 9 below):
    - `CYBERCRIME / LOW / Maharashtra` resolved `statutory_sla_hours = 72` (trained with `24`).
    - `WOMEN_SAFETY / LOW / Delhi City` resolved `statutory_sla_hours = 24` (trained with `1440` — **60x mismatch**).
    - `CHILD_PROTECTION / LOW / Mumbai` resolved `statutory_sla_hours = 24` (trained with `1440`) AND missed `"Mumbai (Maharashtra)"`, falling back to city aggregate `50.4` instead of Mumbai's `80.6`.
    - `CYBERCRIME / HIGH / Mumbai` fell back to `60.0` vs `"Mumbai (Maharashtra)"` `83.9`.
- **Reproduced Test Metrics Status:** Cannot independently re-evaluate `test_metrics` (`ROC-AUC 0.7478`, `C-index 0.8573`, etc.) because both `lifecycle_calibrated_v1.parquet` is unavailable locally and `lifelines==0.30.3` / `scikit-learn==1.9.1` cannot run/unpickle cleanly on host Python. Reported metrics are therefore documented strictly as `[Author-Reported in V1]`.

---

## 3. Fourteen-Point Scientific & Engineering Audit

### Finding 1 — Aggregate NCRB Pendency Misused as Individual Censoring Probability `[Code Inspection]`
- **Evidence:** `05c_export_view_c_lifecycle.py` L301–302 sets `p_open = clip(pendency_prior / 100.0, 0.05, 0.95); is_censored = rng.random() < p_open`.
- **Critique:** NCRB `pendency_percentage` is an aggregate year-end inventory ratio (`Pending Cases at Year-End / Total Cases for Investigation During Year`), not a survival censoring probability $P(T_i > C_i \mid X_i)$ over a standardized follow-up horizon. Sampling censoring by Bernoulli coin flip *before* time generation decouples censoring from real calendar follow-up mechanics.

### Finding 2 — Police Disposal vs. Court Disposal Semantics Mixed `[Code Inspection]`
- **Evidence:** `05c` L122–128, L161–167, L272–273 and `domain_sla_benchmarks.json` L396–459.
- **Critique:** For `CYBERCRIME`, `WOMEN_SAFETY`, `PROPERTY_CRIME`, and `SENIOR_CITIZENS`, `state_pendency_priors` reflect **police investigation** pendency (`table3a`, etc.). For `CHILD_PROTECTION`, `ncrb_police_pendency_pct_all_india` is absent and `state_pendency_priors` comes from `child_protection__table4a61.csv` (**court trial pendency**: `91.1%` All-India, `83%–99%` by state), while metro priors use `table4b_4.csv` (**police pendency**: `50.4%`, e.g., Bengaluru `12.0%`, Delhi `51.3%`). Mixing `50%` police investigation rates (`METRO_CITY`) with `91%` court trial pendency (`STATE_UT`) inside one `pendency_rate_prior` column invalidates tier comparisons.

### Finding 3 — Intermediate SLA Milestones Conflated with Final Case Resolution `[Code Inspection]`
- **Evidence:** `05c` L251–257 and `domain_sla_benchmarks.json` (`statutory_slas`).
- **Critique:** `CYBERCRIME` mixes `24h` CFCFRMS bank-lien golden hour and `72h` e-FIR registration; `WOMEN_SAFETY` mixes `24h` MeitY NCII takedown and `1440h` (60-day) BNSS investigation completion; `CHILD_PROTECTION` mixes `24h` CWC production (POCSO/JJ Act) with `1440h` BNSS investigation; `PROPERTY_CRIME` mixes `24h` BPRD scene videography with `720h` disposal; `SENIOR_CITIZENS` adds an undocumented `24h` CRITICAL SLA alongside `168h` beat check and `2160h` MWPSC tribunal disposal. Intermediate compliance milestones are legally distinct from full case closure ($T_{\text{close}}$) and require separate milestone targets.

### Finding 4 — Circular & Over-Simplified Lognormal Data Generation `[Code Inspection]`
- **Evidence:** `05c` L304–312: `scale_factor = 0.65 + (pendency_prior / 100.0) * 1.15`; durations are `lognormal(mean=log(max(sla_hours, 12) * factor), sigma=0.75|0.65)`.
- **Critique:** (a) Mean duration scales linearly with `statutory_sla_hours` (circularly tying empirical resolution speed to arbitrary policy threshold assignment); (b) `jurisdiction_tier`, `domain_id`, `workspace_id`, `severity_tier` (other than its `sla_map` side effect), and `recovery_rate_prior` exert zero direct influence in the generator; (c) constant $\sigma \in \{0.65, 0.75\}$ ignores empirical heavy tails and zero-inflated fast administrative closures.

### Finding 5 — Informative / Dependent Censoring Violating AFT Assumptions `[Code Inspection + Author-Reported V1]`
- **Evidence:** `05c` L305–312 draws censored `elapsed` with scale `1.0 * scale_factor` (`sigma=0.75`), whereas resolved `resolution` uses `0.55 * scale_factor` (`sigma=0.65`).
- **Critique:** Conditioned on $(X)$, censored cases are simulated with `~1.82x` longer scale and higher variance than resolved cases, directly violating standard survival models' non-informative censoring assumption ($T \perp C \mid X$). `LogNormalAFTFitter` interprets censored `elapsed` as $T > \text{elapsed}$ and inflates predicted medians far above observed resolved medians — confirmed in `view_c_step3_survival_model.md` (`CHILD_PROTECTION` pred median **`1707.08h`** vs resolved **`488.02h`** (`3.50x`), `CYBERCRIME` **`179.05h`** vs **`38.94h`** (`4.60x`), `SENIOR_CITIZENS` **`1916.73h`** vs **`689.92h`** (`2.78x`)).

### Finding 6 — Open Censored Cases Incorrectly Labeled as Future Non-Breaches `[Code Inspection]`
- **Evidence:** `05c` L308:
  `if is_censored: ... breached = bool(elapsed > sla_hours)`
- **Critique (Severe Scientific Defect):** Any still-open case observed *before* its SLA deadline (`is_right_censored=True` and `elapsed_hours <= statutory_sla_hours`, e.g., `LC_000001`: `25.11h` vs `72h` SLA) is hard-labeled `sla_breached = False` (`0`). In reality, its SLA breach outcome $\mathbb{I}(T_i > \text{SLA}_i)$ is **unobserved (right-censored)** and can still breach in `(25.11h, 72h]`. Training binary `LogisticRegression` on this corrupted label biases predicted breach probabilities systematically downward wherever censoring occurs prior to SLA (precisely explaining why `CHILD_PROTECTION` has `68.42%` censoring yet only `55.30%` labeled breach in `view_c_step1_eda.md`).

### Finding 7 — Uncalibrated Identical Severity Sampling `[Code Inspection + Author-Reported V1]`
- **Evidence:** `05c` L248–249 assigns `[0.20, 0.45, 0.25, 0.10]` uniformly across all 5 domains.
- **Critique:** Child CSAM / POCSO and Women Safety NCII complaints do not follow the same severity distribution as general property/senior grievances, and `severity_tier` has no severity-weighted duration hazard in `05c` outside `sla_map`, producing negative validation permutation importance (`-0.000062` in `view_c_step2_sla_classifier.md`).

### Finding 8 — Uniform Domain & Location Sampling Distortion `[Code Inspection + Author-Reported V1]`
- **Evidence:** `05c` L246 (`5,000` per domain), L276–291 (`rng.choice` uniform across states/cities, `35%` metro rule).
- **Critique:** Small territories (Lakshadweep, Mizoram, Ladakh) are weighted identically to high-volume states (Maharashtra, Uttar Pradesh, Delhi). Because `SENIOR_CITIZENS` has `city_pendency_priors = {}` (`domain_sla_benchmarks.json` L383), `05c` L284 skips the metro branch completely, generating **`0% METRO_CITY` (`100% STATE_UT`)** rows for `SENIOR_CITIZENS` (`6909 METRO_CITY / 25000 = 27.6%`, zero in Senior Citizens!).

### Finding 9 — Training vs. Inference SLA Mapping & City Lookup Mismatch `[Code Inspection + Execution]`
- **Evidence:** `05c` L251–257 vs `inference.py` L75–103 vs `test_api.py` L15.
- **Critique:** During training, `sla_map` varies strongly by `severity_tier` (`[1440, 1440, 24, 24]` for Women Safety & Child Protection). During API inference (`inference.py` L76–77), omitting `statutory_sla_hours` falls back to `default_sla_hours` (`24` for Women Safety/Child Protection, `72` Cybercrime, `720` Property, `2160` Senior Citizens), feeding out-of-distribution `LOW`/`MEDIUM` + `24h` pairs to the trained model (a **60x SLA discrepancy** on Women Safety & Child Protection `LOW`/`MEDIUM` requests!). Similarly, `test_api.py` passes `"Mumbai"` and `"Bengaluru"`, whereas `domain_sla_benchmarks.json` stores `"Mumbai (Maharashtra)"` and `"Bengaluru (Karnataka)"`, causing silent fallback to national metro averages (`50.4%` / `60.0%`).

### Finding 10 — Missing Lifecycle Timestamps & Conditional Mid-Case Survival `[Code Inspection]`
- **Evidence:** `05c` schema (`15` columns) & `api.py`.
- **Critique:** Lacks `registered_at`, `observation_at`, censoring window `censor_time_hours`, intermediate milestone timestamps, and real covariates (channel, intake completeness, dynamic evidence/escalation events), and provides no conditional prediction $P(T > t_0 + \Delta \mid T > t_0)$ for active open cases (`M11-04`).

### Finding 11 — Platform Taxonomy, Workspace & API Contract Mismatch `[Code Inspection]`
- **Evidence:** `05c` L266 (`"CYBERCRIME_CORE"`, `"PROPERTY_CRIME"`, `"SENIOR_CITIZENS"`) vs platform [`shared/configs/taxonomy/v1/CIPHER_V1_TAXONOMY.json`](../../../shared/configs/taxonomy/v1/CIPHER_V1_TAXONOMY.json) & [`shared/configs/dashboards/cases/*.v1_1.json`](../../../shared/configs/dashboards/cases/) (`"CYBERCRIME_WORKSPACE"`, `"PROPERTY_THEFT"`, `"GENERAL_GRIEVANCES"`) and [`ResolutionPredictionContract`](../../../backend/app/schemas/config_engine.py#L267-L281).
- **Critique:** V1 `LifecyclePredictResponse` omits `availability_status`, `prediction_source`, `supported_domain`, `is_demo`, `model_version` provenance separation, and `uncertainty_info`, and returns unverified synthetic estimates unconditionally without domain applicability abstention (`T11`).

### Finding 12 — Subgroup Bias & Dirty Prior Keys `[Code Inspection]`
- **Evidence:** `domain_sla_benchmarks.json` L250 (`"Manipur *": 95.4`), missing city priors for Senior Citizens, police-vs-court mixing in Child Protection, small-population UT equal weighting, and `OneHotEncoder(drop="first")` with unseen city fallback in Step 3.

### Finding 13 — Generator-Induced Shortcut & Same-Split Isotonic Overfitting `[Code Inspection + Author-Reported V1]`
- **Evidence:**
  1. `view_c_step2_sla_classifier.md` L48: Permutation importance of `pendency_rate_prior` is `0.093977` vs `0.001435` (`65x` larger than every other feature combined) because Step 2 & Step 3 merely invert the algebraic `05c` formula mapping `pendency_rate_prior` -> `scale_factor` -> `lognormal`.
  2. `02_train_sla_breach_classifier.py` L138–149 fits `CalibratedClassifierCV(..., method="isotonic")` on `X_val, y_val` and then picks the best calibrator by evaluating on the exact same `X_val, y_val` — overfitting isotonic steps to `val` and degrading `test` LogLoss (`0.5670` val -> `0.6044` test) and ROC-AUC (`0.7678` -> `0.7478`).

### Finding 14 — Target / Metric Misalignment `[Code Inspection + Author-Reported V1]`
- **Evidence:**
  1. Step 2 metrics evaluate against censored-biased `sla_breached` rather than IPCW-weighted true breach status at horizon $\tau$.
  2. Step 3 `MAE` (`607.85` hrs) evaluates solely on uncensored fast closures (`E == 1`), dropping `49.08%` of cases.
  3. Step 2 and Step 3 produce materially different SLA breach probabilities for the same case (`0.7244` vs `0.7809` in `view_c_step4_api_contract.md` L33–37) because one predicts a biased observed breach label while the other integrates $S(\text{SLA})$ from an AFT model trained under informative censoring.
  4. Missing proper survival calibration metrics (`Integrated Brier Score`, IPCW `AUROC(t)`, Uno's IPCW C-index, quantile coverage).
