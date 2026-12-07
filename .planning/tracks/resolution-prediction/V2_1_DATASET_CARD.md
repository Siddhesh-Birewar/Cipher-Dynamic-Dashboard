# CIPHER Resolution Prediction V2.1 — Dataset Card (`V2_1_DATASET_CARD`)

- **Dataset ID:** `CIPHER-SYNTHETIC-V2.1` (`2.1.0-t04`)
- **Dataset Manifest SHA-256:** `0cbe9ddf729adda7f4872fd084a6dd2e308008be5fbe575650528da3cedf6d64`
- **Configuration Hash:** `a23e0f2e78c2115c18f4abf4b7bbdd1270ace54e33205ab57cd9187106668de7`
- **Provenance & Epistemic Boundary:** `source_id = CIPHER_SYNTHETIC_V2`, `source_type = SYNTHETIC_CALIBRATED_V2`, `is_synthetic = true`, `is_demo = false`, `is_training_eligible_experimental = true`, `is_training_eligible_operational = false`. **Contains zero real citizen or officer records.**

---

## 1. Purpose, Provenance & V2 -> V2.1 Leakage Corrections

`V2.1` is a **prospective, right-censored, competing-risk synthetic grievance lifecycle simulator** built to evaluate survival, competing-risk, calibration, applicability, and engineering invariants for the CIPHER resolution-prediction track without exposing real operational PII. Compared to `V1` (`5,000` uncensored cases) and `T03` `V2` (where `T04` detected outcome-bounded checkpoint sampling with `corr(t0, Y) = 0.772` and cross-split ascertainment overlaps across `3,646` cases), `V2.1` fixes all causal and temporal leakage defects:
- **Zero-Overlap Prospective Landmark Checkpoints (`{6, 24, 72, 168, 336}h`):** Checkpoint snapshots (`16,949` total) are scheduled strictly among cases still active (`T > t0`) at `t0`, using only events with `event_at <= observation_at`.
- **Chronological Partition Separation (`0` Overlap Across `case_group_id`):**
  - `TRAIN`: `15,000` cases (`13,361` groups), registered `2026-01-01` to `2026-06-30`, ascertainment cutoff `2026-08-31T23:59:59Z`.
  - `CAL`: `3,750` cases (`3,335` groups), registered `2026-09-01` to `2026-10-31`, ascertainment cutoff `2026-12-31T23:59:59Z`.
  - `VAL`: `2,500` cases (`2,238` groups), registered `2027-01-01` to `2027-02-15`, ascertainment cutoff `2027-04-15T23:59:59Z`.
  - `TEST`: `3,750` cases (`3,341` groups), registered `2027-04-16` (`+1,967.81s` strictly after `val_ascertainment_utc`) to `2027-06-30`, ascertainment cutoff `2027-09-15T23:59:59Z`.
- **Snapshot Split Counts:** `intake` = `25,000` (`TRAIN=15,000`, `CAL=3,750`, `VAL=2,500`, `TEST=3,750`); `checkpoint` = `16,949` (`TRAIN=10,197`, `CAL=2,566`, `VAL=1,667`, `TEST=2,519`).
- **Four Stress Scenarios (`T03/stress/`):** Separate domain shift cohorts (`500` cases each, unmixed with baseline evaluation) testing severe police backlog, missing state priors, cyber spike shifts, and early-censoring truncation.
- **Latent Truth Isolation:** `diagnostic_latent_truth.parquet` (`25,000` rows) is strictly isolated and **never loaded** during training, calibration, comparison, or `T14` evaluation.

---

## 2. Domain Taxonomy, Competing Outcomes & Feature Representation

- **Domain Distribution (`25,000` baseline cases):** `CYBERCRIME` (`8,784`), `PROPERTY_THEFT` (`6,168`), `GENERAL_GRIEVANCES` (`3,788`), plus safeguarding domains **`CHILD_PROTECTION` (`2,545`)** and **`WOMEN_SAFETY` (`3,715`)** (`TEST`: `413` + `548` intake = `961`; `305` + `340` checkpoint = `645`).
- **Observable Outcomes:** Primary event = `SUBSTANTIVE_VERIFIED_RESOLUTION` ($k=1$); competing exits = `DUPLICATE_CLOSURE` ($k=2$), `CITIZEN_WITHDRAWAL` ($k=3$), `JURISDICTION_TRANSFER` ($k=4$); right-censored = `UNRESOLVED_OBSERVATION` ($0$). On `TRAIN`, naive `1 - KM` overestimates substantive closure probability by `+9.14 pp` (`720h`) and `+10.16 pp` (`1440h`) relative to Aalen-Johansen `CIF_1`.
- **Feature Matrices (`2.1.0-t05`):** Strict `TRAIN`-only z-scores, top-12 `resolved_state` capping + `__OTHER_STATE__` / `__MISSING__` / `__UNKNOWN__`, explicit missingness indicators (`police_pendency_prior_is_missing`, `recovery_rate_prior_is_missing`, `resolved_state_is_missing`), yielding `72` (`intake`) and `77` (`checkpoint`) features (`0` prohibited outcome columns).

---

## 3. Macro Priors, Censoring Horizon Caps & External Limitations

- **Indian Macro Priors:** Synthetic priors calibrated around NCRB 2024 state/city police disposal and property/cyber recovery statistics; `court_pendency_prior_pct` excluded per Stage A scoping (`police`-only macro signals + domain/intake telemetry). On non-safeguarding rows, `police_pendency_prior_pct` is present via `EXACT_CITY`, `EXACT_STATE`, or `TIER_AGGREGATE_FALLBACK`; `recovery_rate_prior_pct` is null outside `CYBERCRIME`/`PROPERTY_THEFT`.
- **Follow-Up Ceilings & Horizon Support:**
  - `CYBERCRIME` administrative follow-up cap = `720h` -> `720h` breach predictions **strictly `UNSUPPORTED`** (capped at `168h`).
  - `PROPERTY_THEFT` (`1,440h` cap) & `GENERAL_GRIEVANCES` (`2,160h` cap) support `720h` only when `t0 + 720 <= ceiling`.
  - **`2160h` is globally `UNSUPPORTED`** across all domains and splits.
- **External NYC 311 Benchmark Check Limitation:** Attempted bounded external check under strict TLS verification failed cleanly with `CERTIFICATE_VERIFY_FAILED` (documented as local environment CA limitation; **no SSL verification bypass attempted**).
- **Synthetic vs Real-World Gap:** Simulated structural equations (`LogNormal`/`Weibull`/piecewise/mixture), macro NCRB priors, and prospective schedules cannot substitute for genuine Indian police station, IO transfer, and citizen withdrawal dynamics. Stage B (`>= 500` real cases/domain) remains mandatory prior to any operational pilot.
