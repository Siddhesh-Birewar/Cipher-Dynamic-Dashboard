# CIPHER View C V2 — Synthetic Lifecycle Dataset Card (`CIPHER_SYNTHETIC_V2`)

**Current Baseline Version:** `2.1.0-t04` (`ml/artifacts/resolution_prediction/v2_1/`, preserving `2.0.0-t03` in `v2/` for comparison)  
**Seed:** `20261206`  
**Config Hash (`SHA-256`):** `a23e0f2e78c2115c18f4abf4b7bbdd1270ace54e33205ab57cd9187106668de7`  
**Generator:** `ml.resolution_prediction.generator` (`GENERATOR_VERSION = "2.1.0-t04"`)  
**Eligibility Status:** `source_type = "SYNTHETIC_CALIBRATED_V2"`, `is_synthetic = True`, `is_training_eligible_operational = False`, `is_training_eligible_experimental = True`

---

## 1. Purpose & Strict Scope Limitations

- **Intended Use:** Pipeline, survival-censoring, competing-risk, IPCW calibration, and robustness testing prior to real operational data availability (`T03–T12`).
- **Prohibited Use:** Production operational training (`OPERATIONAL_TRAINING`), operational evaluation (`OPERATIONAL_EVALUATION`), or presenting simulated V2 timelines as empirical Indian policing/judicial closure statistics.
- **No Open Indian Case-Level Data Exists:** No suitable open case-level Indian lifecycle dataset has been identified and validated during the completed search; public Indian sources (`NCRB 2024`, `CPGRAMS/DARPG`) supply aggregate statistics only. All individual-case event hazards, severity mixes, and territorial weights in this dataset are explicitly documented synthetic assumptions anchored to statutory/macro benchmarks.

---

## 2. Cohort Composition & Counts (25,000 Unique Baseline Cases)

| Partition | Cases | Share | Total Snapshots (Intake + Landmark) | Registration Upper Bound | Non-Overlapping Ascertainment Cutoff (UTC) |
|---|---|---|---|---|---|
| `TRAIN` | `15,000` | `60.0%` | `25,197` | `2026-06-30T23:57:50.119918+00:00` | `2026-08-31T23:59:59+00:00` |
| `CAL` | `3,750` | `15.0%` | `6,316` | `2026-10-31T23:33:43.037453+00:00` | `2026-12-31T23:59:59+00:00` |
| `VAL` | `2,500` | `10.0%` | `4,167` | `2027-02-15T23:54:07.556326+00:00` | `2027-04-15T23:59:59+00:00` |
| `TEST` | `3,750` | `15.0%` | `6,269` | `2027-06-30T23:59:58+00:00` | `2027-09-15T23:59:59+00:00` |
| **Total** | **`25,000`** | **`100%`** | **`41,949`** (`25,000` intake + `16,949` prospective checkpoints) | Zero overlap | `0` post-cutoff outcome leaks |

### Domain Breakdown (`25,000` cases)
- `CYBERCRIME`: `8,784` (`35.14%`)
- `PROPERTY_THEFT`: `6,168` (`24.67%`)
- `GENERAL_GRIEVANCES`: `3,788` (`15.15%`)
- `WOMEN_SAFETY`: `3,715` (`14.86%`)
- `CHILD_PROTECTION`: `2,545` (`10.18%`)

---

## 3. Outcomes, Right-Censoring & Competing Risks

| Outcome (`outcome_type`) | Mechanism | Count | Share |
|---|---|---|---|
| `SUBSTANTIVE_VERIFIED_RESOLUTION` | `NOT_CENSORED_EVENT_OBSERVED` | `17,370` | `69.48%` |
| `UNRESOLVED_OBSERVATION` | `NON_INFORMATIVE_ADMINISTRATIVE_CUTOFF` | `5,196` | `20.78%` |
| `DUPLICATE_CLOSURE` | `INFORMATIVE_COMPETING_RISK` | `1,289` | `5.16%` |
| `JURISDICTION_TRANSFER` | `INFORMATIVE_COMPETING_RISK` | `728` | `2.91%` |
| `CITIZEN_WITHDRAWAL` | `INFORMATIVE_COMPETING_RISK` | `417` | `1.67%` |

- **Milestone Targets (`50,000` across 2 milestones/case):** `MET = 25,629`, `BREACHED = 4,266`, `UNKNOWN = 16,551` (`binary_breach_label = None`, **zero false negatives**), `NOT_APPLICABLE = 3,554`.
- **Lifecycle Events (`lifecycle_events.parquet`):** `113,622` chronological progression events bounded strictly before each partition's ascertainment cutoff.
- **Horizon IPCW Support:** `24h`, `72h`, `168h` supported in all 5 domains; `720h` unsupported in `CYBERCRIME`; `2160h` unsupported across all 5 domains (`closure_{h}h_horizon_supported = False`).

---

## 4. Scientific Design Guarantees & Residual Limitations

1. **SLA Intervention Invariance:** Latent duration streams (`SeedSequence` children) never reference SLA deadlines (`prohibit_sla_derived_duration = True`). Intervening on SLA thresholds preserves identical latent closure/milestone draws.
2. **Leakage Isolation:** Latent `t_sub`, `t_comp`, `t_cens`, and linear predictor $\eta_i$ live exclusively in `diagnostic_latent_truth.parquet`. Censoring estimator $\hat{G}_{\text{TRAIN}}(t)$ fits strictly on `TRAIN` rows.
3. **Key Remaining Limitation:** Structural covariate slopes (`covariate_effects`), domain medians (`closure_median_hours`), competing exit rates, and synthetic territorial sampling weights are **simulation assumptions** pending operational telemetry (`T11`).
