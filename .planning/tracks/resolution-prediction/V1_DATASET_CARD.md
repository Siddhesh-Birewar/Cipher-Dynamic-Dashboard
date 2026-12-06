# V1 Dataset Card — `lifecycle_calibrated_v1.parquet` (View C Audit)

**Status:** Frozen V1 Baseline (Preserved Unchanged under `data-and-lifecycle/`)
**Local File Availability:** **Not Present Locally** (`data-and-lifecycle/datasets/` gitignored; handoff bundle hosted on Google Drive folder `1NX-uI_fzvH3tH4_z0T7gMwGTIoMetSkp`). Schema, counts, and distributions below are verified via [`scripts/05c_export_view_c_lifecycle.py`](../../../data-and-lifecycle/scripts/05c_export_view_c_lifecycle.py), [`scripts/06_final_qa_and_leakage_audit.py`](../../../data-and-lifecycle/scripts/06_final_qa_and_leakage_audit.py), and [`configs/calibration/domain_sla_benchmarks.json`](../../../data-and-lifecycle/configs/calibration/domain_sla_benchmarks.json); empirical row statistics without local parquet execution are labeled `[Author-Reported in V1]`.

---

## 1. Dataset Summary & Provenance
- **File Name:** `datasets/training/lifecycle_prediction/lifecycle_calibrated_v1.parquet` (`data-and-lifecycle/` workspace).
- **Provenance (`source_type`):** `SYNTHETIC_CALIBRATED` (all `25,000` rows generated with NumPy PCG64 seed `42` in `05c_export_view_c_lifecycle.py`; **zero genuine individual citizen/officer timestamps**).
- **Calibration Source:** Aggregate NCRB 2024 pendency/recovery percentages + statutory milestone hours (`configs/calibration/domain_sla_benchmarks.json`).
- **Row Count & Splits (`[Code Inspection]` + `[Author-Reported in V1]`):** `25,000` rows (`5,000` per domain) stratified by `(domain_id, is_right_censored)`: `train` = `17,500` (70%), `val` = `3,750` (15%), `test` = `3,750` (15%).

## 2. Schema (`15` Columns verified in `05c_export_view_c_lifecycle.py` & `view_c_step1_eda.md`)

| Column | Type | Null Policy (`[Code Inspection]`) | Role & Known Audit Notes |
|---|---|---|---|
| `case_id` | `str` | 0 nulls (`LC_000001`..`LC_025000`) | Synthetic ID (excluded from training) |
| `domain_id` | `str` | 0 nulls (`5` values x `5,000`) | Uses `PROPERTY_CRIME` & `SENIOR_CITIZENS` (differs from platform `PROPERTY_THEFT`) |
| `workspace_id` | `str` | 0 nulls | Uses `CYBERCRIME_CORE` (platform uses `CYBERCRIME_WORKSPACE`) |
| `jurisdiction_tier` | `str` | 0 nulls (`STATE_UT` \| `METRO_CITY`) | `SENIOR_CITIZENS` generates 100% `STATE_UT` (`city_pendency_priors` empty) |
| `state_or_city` | `str` | 0 nulls (`56` unique values `[Author-Reported]`) | Uniform sampling over states/cities; contains `"Manipur *"`; `"City (State)"` keys mismatch API tests (`"Mumbai"`) |
| `severity_tier` | `str` | 0 nulls (`LOW` 0.20, `MEDIUM` 0.45, `HIGH` 0.25, `CRITICAL` 0.10) | Same distribution across all 5 domains; only affects `sla_map` |
| `statutory_sla_hours` | `int64` | 0 nulls | Mixes intermediate milestones (`24h` freeze/takedown/CWC) with full disposal (`1440h`/`2160h`) |
| `pendency_rate_prior` | `float64` | 0 nulls | Mixes police pendency with court pendency (`CHILD_PROTECTION` `STATE_UT`) |
| `recovery_rate_prior` | `float64` | Non-null only for `CYBERCRIME` (`14.4`) & `PROPERTY_CRIME` | Null (`NaN`) for Women Safety, Senior Citizens, Child Protection |
| `elapsed_hours` | `float64` | 0 nulls | Lognormal draw conditioned directly on `is_right_censored` (`1.82x` larger if censored) |
| `resolution_hours` | `float64` | Null iff `is_right_censored == True` (`12,269` `[Author-Reported]`) | Equals `elapsed_hours` when uncensored |
| `is_right_censored` | `bool` | 0 nulls (`12,269` / `49.08%` `[Author-Reported]`) | Bernoulli draw from `pendency_rate_prior`, violating administrative $T > C$ mechanics |
| `sla_breached` | `bool` | 0 nulls | `elapsed_hours > statutory_sla_hours` (`100%` `[Author-Reported]`); **wrongly sets open cases `<= SLA` to `False`** |
| `split` | `str` | 0 nulls (`train` / `val` / `test`) | Random stratified split across synthetic rows (no temporal cutoff) |
| `source_type` | `str` | 0 nulls (`"SYNTHETIC_CALIBRATED"`) | Must never train production real-time predictors (`T00–T14` isolation) |

## 3. Author-Reported Domain Breakdown (`view_c_step1_eda.md`)

| Domain | Rows | `is_right_censored` | `sla_breached` (Biased) | Median `elapsed_hours` | Median `resolution_hours` (`E=1`) | Training `statutory_sla_hours` |
|---|---:|---:|---:|---:|---:|---|
| `CYBERCRIME` | 5,000 | 66.94% | 56.62% | 60.53 | 37.46 | `[24, 72]` |
| `WOMEN_SAFETY` | 5,000 | 33.74% | 30.74% | 540.17 | 457.73 | `[24, 1440]` |
| `PROPERTY_CRIME` | 5,000 | 34.42% | 31.10% | 303.98 | 239.13 | `[24, 168, 720]` |
| `SENIOR_CITIZENS` | 5,000 | 41.86% | 36.76% | 882.00 | 672.52 | `[24, 168, 2160]` |
| `CHILD_PROTECTION` | 5,000 | 68.42% | 55.30% | 825.30 | 484.27 | `[24, 1440]` |

## 4. Checksum & Integrity Gaps
- **Local Verification Blocked:** Parquet file SHA-256 checksum, exact column null counts, and row-level distribution assertions could not be locally executed because `lifecycle_calibrated_v1.parquet` is gitignored and absent locally. Do **not** download the full 108,996-row master dataset; fetch only View C if required for future archival parity, or supersede directly with V2 design.
