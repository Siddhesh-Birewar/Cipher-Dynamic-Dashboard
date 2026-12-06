# CIPHER View C V2 — T03 Completion Summary

**Milestone:** `T03 — Decoupled V2 Simulator Generation and Censoring Preprocessing`  
**Branch:** `feature/resolution-prediction-v2`  
**Base Commit:** `8ec139b6973811f5d55953b8835f174c5b1a3828` (`T02` CI Run `47633739230 — SUCCESS`)  
**Status:** **Complete** (`0` prediction models trained; `25,000`-case V2 synthetic dataset + `4` stress cohorts generated and checksum-verified under gitignored `ml/artifacts/resolution_prediction/v2/`)

---

## 1. T02 Validation Gaps Resolved

- **Finite & Non-Negative Numeric Guards:** Added `allow_inf_nan=False` across `schemas.py`, `benchmarks.py`, `simulator_config.py`, and explicit `math.isfinite` / non-negative guards inside `sla_targets.py`, rejecting `NaN`, `+inf`, `-inf`, and negative durations.
- **Strict Cutoff Consistency:** `LifecycleSnapshotRecord` now validates `closure.event_elapsed_hours`, `milestone.occurred_elapsed_hours`, and `censoring.observed_duration_hours` against `window.elapsed_at_observation_hours`, and rejects milestones stamped after `closure.event_at`.
- **Policy Unknown vs Inapplicable & Competing Event Ordering (`sla_targets.py`):**
  - `is_applicable=True` with `sla_hours=None` returns `status="UNKNOWN"`, `policy_status="POLICY_UNKNOWN"` (separate from `is_applicable=False` -> `NOT_APPLICABLE`).
  - Milestones completed (`event_observed=True`) *before* a competing exit timestamp preserve `MET` / `BREACHED`; uncompleted milestones interrupted `<= deadline` yield `NOT_APPLICABLE`, while interruptions `> deadline` preserve `BREACHED`.
  - Added `MISSED_PAST_DEADLINE` to `MilestoneStateLiteral` in `schemas.py` for open cases strictly past deadline without completion timestamp.
- **Simulator Config Hardening (`simulator_config.py`):**
  - Enforced strict `(0, 1)` bounds + required key sets on `domain_proportions`, `split_ratios`, and finite bounded shifts across all 4 severities (`LOW`, `MEDIUM`, `HIGH`, `CRITICAL`).
  - Enforced competing probability sum `<= 0.75`, unique `stress_scenarios` `scenario_id`s, explicit `territory_weighting="SYNTHETIC_WEIGHTED_ASSUMPTION"` labeling, and key-order-invariant canonical `config_hash()`.
- **Taxonomy Fallback Fix (`taxonomy.py`):** Fixed `resolve_location_and_priors()` so `CHILD_PROTECTION` unknown states under explicit aggregate fallback return `police_pendency_prior_pct=None` and `court_pendency_prior_pct` without raising `MissingGeographyError` or substituting court pendency.

---

## 2. Implemented Generation & Censoring Pipelines

- **[`generator.py`](../../../ml/resolution_prediction/generator.py) (`GENERATOR_VERSION = "2.0.0-t03"`):**
  - Uses independent `np.random.SeedSequence(20261206)` streams (`rng_cov`, `rng_sub`, `rng_comp`, `rng_cens`, `rng_mile`, `rng_chk`) completely decoupled from SLA deadlines.
  - Implements exact covariate-accelerated **LOGNORMAL**, **WEIBULL**, **PIECEWISE_EXPONENTIAL**, and **MIXTURE_LOGNORMAL** event-time generators (`sample_event_time_hours`).
  - Emits independent administrative censoring (`UNRESOLVED_OBSERVATION`), competing exits (`DUPLICATE_CLOSURE`, `CITIZEN_WITHDRAWAL`, `JURISDICTION_TRANSFER`), independent milestones, causal intake (`t_0=0`) & conditional checkpoint (`t_0 > 0`) snapshots, observed progression logs, and isolated diagnostic truth.
- **[`preprocessing.py`](../../../ml/resolution_prediction/preprocessing.py) & [`cli.py`](../../../ml/resolution_prediction/cli.py):**
  - Clusters duplicates strictly within chronological `TRAIN` (`60%`), `CAL` (`15%`), `VAL` (`10%`), and `TEST` (`15%`) windows (`case_splits`: `15,000 / 3,750 / 2,500 / 3,750`).
  - Fits `TrainOnlyCensoringCurve` ($\hat{G}_{\text{TRAIN}}(t)$) strictly on `TRAIN` rows and outputs IPCW metadata in `censor_aware_targets.parquet` across horizons `24h, 72h, 168h, 720h, 2160h`.
  - Exports checksummed Parquet artifacts, `schema_and_columns.json`, and `dataset_manifest.json` under gitignored `ml/artifacts/resolution_prediction/v2/`.
  - Attempted bounded NYC 311 API structural sample check (`inspect_bounded_nyc311_structural_sample`), gracefully recording local SSL CA failure (`CERTIFICATE_VERIFY_FAILED`, `0` rows) without affecting pipeline generation.

---

## 3. Baseline (`25,000` cases) & Stress Cohort Verification Metrics

- **Canonical `config_hash`:** `286aa6753115e6a28ee2f29fcc53cb56451edab92ddc513f18f9aa63e0710c8b`
- **Artifacts Exported (`ml/artifacts/resolution_prediction/v2/baseline/`):**
  - `baseline_cases.parquet`: `25,000` rows (`1,178,385` bytes)
  - `intake_snapshots.parquet`: `25,000` rows (`877,765` bytes)
  - `checkpoint_snapshots.parquet`: `18,707` rows (`821,868` bytes)
  - `milestone_targets.parquet`: `50,000` rows (`949,236` bytes)
  - `censor_aware_targets.parquet`: `25,000` rows (`1,173,048` bytes)
  - `lifecycle_events.parquet`: `113,547` rows (`2,562,603` bytes)
  - `diagnostic_latent_truth.parquet`: `25,000` rows (`1,252,402` bytes) — strictly isolated from training features
  - `schema_and_columns.json`: `5,749` bytes
- **Verified Automated Suite:** `uv lock --check`, `uv run ruff check .`, `uv run ruff format --check .`, and **`uv run pytest -v` (`18 passed in 0.74s`)** with `0` skips across T02 + T03 test modules.
