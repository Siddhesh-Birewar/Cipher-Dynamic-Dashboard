# T01 Plan — Dataset Discovery, Benchmark Reconciliation & Telemetry Specification

**Branch:** `feature/resolution-prediction-v2`
**Prerequisite:** `T00` Audit Approved (`STATE.md`, `T00_EXISTING_MODEL_AUDIT.md`, `V2_DATASET_DESIGN_PROPOSAL.md`).
**Guardrails:** Do **not** download the full 108,996-row master dataset, do **not** label synthetic or civic 311 records as Indian policing durations, and do **not** modify `data-and-lifecycle/` V1 baseline artifacts.

---

## Objectives for T01
1. **Clean & Reconcile V2 Prior Benchmarks (`ml/resolution_prediction/benchmarks_v2.json`):**
   - Separate police investigation pendency (`table3a`, `table3b`, `table4b_4`) from court disposal pendency (`table4a61`, `police_disposal_city_wise` court table) into distinct typed fields.
   - Normalize jurisdiction lookup keys (`"Manipur *"` -> `"Manipur"`, canonical `(state_name, city_name)` index so `"Mumbai"` matches `"Mumbai (Maharashtra)"`).
   - Reconcile `domain_id` & `workspace_id` names cleanly with platform frozen taxonomy (`CYBERCRIME_WORKSPACE`, `PROPERTY_THEFT`, `WOMEN_SAFETY`, `CHILD_PROTECTION`, `GENERAL_GRIEVANCES`).
2. **Audit Candidate Empirical & Benchmark Datasets (Metadata & License Only):**
   - Document internal CIPHER PostgreSQL telemetry schema readiness (`grievance_lifecycle_events` `T00`–`T14` columns in `backend/app/models/grievance.py`) and sample size requirements per `(domain_id, milestone_id)` for Stage `T11`.
   - Catalog candidate open right-censored public grievance / service-request datasets solely for **non-domain** survival pipeline & conformal stress-testing (strictly prohibited from cross-domain claims under `docs/resolution-prediction-strategy.md` Guardrail #2).
   - Optionally inspect standalone `lifecycle_calibrated_v1.parquet` checksum/row-null verification **only** if explicitly authorized to fetch View C standalone parquet (zero View A/master download).
3. **Define V2 Synthetic Simulator Config Specification:**
   - Specify independent censoring generator ($T_i \perp C_i \mid X_i$), milestone vs closure time parameterization, population-weighted location sampling option vs stratified sensitivity sets, and non-circular feature covariance.

## Deliverables Planned for T01
- `.planning/tracks/resolution-prediction/T01_DATASET_DISCOVERY.md`
- `.planning/tracks/resolution-prediction/T01-SUMMARY.md`
- Reconciled read-only V2 benchmark & SLA milestone registry proposal (`configs/benchmarks_v2_spec.json` or under `ml/resolution_prediction/` — keeping `data-and-lifecycle/` unchanged).
- Updated `STATE.md` and `ROADMAP_T00_T14.md`.

## Exit Gate Before Starting T02
- Team confirmation on: (a) whether View C standalone `lifecycle_calibrated_v1.parquet` should be fetched solely for checksum parity, and (b) approved V2 target milestone taxonomy mapping across `CYBERCRIME`, `WOMEN_SAFETY`, `CHILD_PROTECTION`, `PROPERTY_THEFT`, and `GENERAL_GRIEVANCES`.
