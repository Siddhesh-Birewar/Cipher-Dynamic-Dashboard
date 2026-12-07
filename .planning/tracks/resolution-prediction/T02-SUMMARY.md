# CIPHER View C V2 — T02 Completion Summary

**Milestone:** `T02 — Dataset Provenance, Licensing, Schema and Configuration Validation`  
**Branch:** `feature/resolution-prediction-v2`  
**Base Reference:** `d9dd8c3d863684de288de4100dd2f9318179f84f` (`T01` accepted)  
**Status:** **Complete** (zero V2 datasets generated and zero models trained in T02)

---

## 1. Scope Executed & Strict Boundaries Preserved

- Created isolated `uv` development package at [`ml/resolution_prediction/`](../../../ml/resolution_prediction/pyproject.toml) using Python `3.12` (`pydantic>=2.10,<3.0`, dev: `pytest>=8.3,<10.0`, `ruff>=0.11,<1.0`) with reproducible [`uv.lock`](../../../ml/resolution_prediction/uv.lock) (`13` resolved packages). No heavy training libraries installed and no global/Conda or backend environments altered.
- Preserved [`data-and-lifecycle/`](../../../data-and-lifecycle/README.md), [`shared/configs/taxonomy/v1/CIPHER_V1_TAXONOMY.json`](../../../shared/configs/taxonomy/v1/CIPHER_V1_TAXONOMY.json), [`ci.yml`](../../../.github/workflows/ci.yml), `main`, `feature/case-dashboard`, `feature/admin-dashboard`, `feature/resolution-prediction`, and `cipher-data-and-lifecycle` untouched.
- Added branch-scoped & path-scoped ML validation CI workflow [`.github/workflows/ml-resolution-prediction.yml`](../../../.github/workflows/ml-resolution-prediction.yml) running `uv lock --check`, `uv run ruff check .`, `uv run ruff format --check .`, and `uv run pytest`.

---

## 2. Key Technical Outcomes

1. **Authoritative Legal & Prior Reconciliation (`benchmarks.py`):**
   - Verified and versioned `14` [`BenchmarkEntry`](../../../ml/resolution_prediction/benchmarks.py#L23-L65) items and separated `DomainPriorTables` across all 5 canonical domains (`CYBERCRIME`, `WOMEN_SAFETY`, `PROPERTY_THEFT`, `CHILD_PROTECTION`, `GENERAL_GRIEVANCES`).
   - Verified statutory anchors via authoritative public records: **POCSO Sec. 19(6)** (`24h`), **IT Intermediary Rules 2021 Rule 3(2)(b)** (`24h`), **MWPSC Act 2007 Sec. 5(4)** (`90d`), **RBI Circular `DBR.No.Leg.BC.78/09.07.005/2017-18`** (`3 working days`), and **BNSS Sec. 193(3)(ii)** (`90d` progress intimation, correcting V1's mis-citation of Sec. 193(3)(i)).
   - Strictly isolated unverified local SOP/V1 numbers (`24h` CFCFRMS freeze, `72h` e-FIR, `24h` scene video, `720h` property disposal, `168h` Maha SO 03/2019 pending PDF OCR) with `UNVERIFIED_SIMULATION_ASSUMPTION` / `NEEDS_DOCUMENT_OCR_VERIFICATION`.
   - Preserved `CHILD_PROTECTION.police_pendency_all_india_pct = None` instead of substituting Table 4A.61 judicial court disposal (`91.1%`).

2. **Frozen Taxonomy & Disambiguated Geography (`taxonomy.py`):**
   - Validated `map_canonical_taxonomy()` against `CIPHER_V1_TAXONOMY.json` (`1.0.0-frozen`), mapping `PROPERTY_CRIME` -> `PROPERTY_THEFT`, `CYBERCRIME_CORE` -> `CYBERCRIME_WORKSPACE`, and `SENIOR_CITIZENS` -> `GENERAL_GRIEVANCES` (`sub_cohort_tag="SENIOR_CITIZENS"`), while rejecting cross-domain mismatches.
   - Resolved canonical metro aliases (`"Mumbai"` -> `"Mumbai (Maharashtra)"`, `83.9%`) and cleaned footnote keys (`"Manipur *"` -> `"Manipur"`).
   - Enforced `AmbiguousGeographyError` for multi-state Indian cities (`Aurangabad`, `Bilaspur`, `Hamirpur`, `Pratapgarh`, `Raipur`) without `state_hint`, and `MissingGeographyError` for unmapped locations unless explicit aggregate fallback is requested.

3. **Dataset Provenance & Licensing Governance (`data_registry.py`):**
   - Documented `7` data sources (`CIPHER_OPERATIONAL`, `CIPHER_SYNTHETIC_V1`, `CIPHER_SYNTHETIC_V2`, `NYC_311`, `CFPB_COMPLAINTS`, `NCRB_AGGREGATES`, `CPGRAMS_AGGREGATES`).
   - Explicitly recorded: *No suitable open case-level Indian lifecycle dataset has been identified and validated during the completed search.*
   - Enforced runtime isolation blocking `is_demo=True`, synthetic V1/V2 rows, and external U.S. benchmarks from operational training or evaluation.

4. **Leakage-Safe Lifecycle Contracts, SLA Semantics & Simulator Config (`schemas.py`, `sla_targets.py`, `leakage.py`, `simulator_config.py`):**
   - Implemented all 12 lifecycle structures and `EstimandSpecification` inside [`LifecycleSnapshotRecord`](../../../ml/resolution_prediction/schemas.py#L313-L373), enforcing UTC causality (`registered_at <= observation_at`, `feature_available_at <= observation_at`, blocking post-observation `event_at` / `occurred_at`), and requiring `is_informative_competing_risk=True` + `censoring_mechanism="INFORMATIVE_COMPETING_RISK"` for non-substantive closures (`DUPLICATE_CLOSURE`, `CITIZEN_WITHDRAWAL`, `JURISDICTION_TRANSFER`, `ADMINISTRATIVE_DISPOSAL`).
   - Implemented [`evaluate_sla_status`](../../../ml/resolution_prediction/sla_targets.py#L21-L128) returning `UNKNOWN` (`None`) on early right-censored cases (`observation_elapsed_hours <= sla_hours`) and `MET` on exact `<=` boundary equality.
   - Defined `FORBIDDEN_TRAINING_FEATURE_NAMES`, `TemporalSplitBoundaries`, `CensorAwareUncertaintyPlan` (`ordinary_conformal_valid_under_censoring = False`), and `validate_snapshot_partition_isolation()` (blocking cross-split `case_id` / `case_group_id` reuse).
   - Specified reproducible [`V2SimulatorConfig`](../../../ml/resolution_prediction/simulator_config.py#L117-L160) (`config_version="2.0.0-t02"`, `reproducible_seed=20261206`, `total_rows_planned=25000`, `prohibit_sla_derived_duration=True`, 4 named stress scenarios).

---

## 3. Verification Results

Executed inside `ml/resolution_prediction/`:
- `uv lock --check` -> **PASS** (`Resolved 13 packages in 3ms`)
- `uv run ruff check .` -> **PASS** (`All checks passed!`, 0 errors)
- `uv run ruff format --check .` -> **PASS** (`9 files already formatted`)
- `uv run pytest -v` -> **PASS** (`5 passed in 0.08s`, all test functions in [`tests/test_t02_validation.py`](../../../ml/resolution_prediction/tests/test_t02_validation.py) passed without skips)

---

## 4. Planning Deliverables Added / Updated

- [`V2_DATASET_SCHEMA.md`](./V2_DATASET_SCHEMA.md)
- [`BENCHMARK_SOURCE_REGISTRY.md`](./BENCHMARK_SOURCE_REGISTRY.md)
- [`DATASET_ELIGIBILITY.md`](./DATASET_ELIGIBILITY.md)
- [`T02-SUMMARY.md`](./T02-SUMMARY.md)
- [`T03-PLAN.md`](./T03-PLAN.md)
- [`STATE.md`](./STATE.md) & [`ROADMAP_T00_T14.md`](./ROADMAP_T00_T14.md)
