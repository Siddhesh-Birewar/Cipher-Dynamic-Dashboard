# View C Step 1: Sanity & Distribution Check (`lifecycle_calibrated_v1.parquet`)

## 1. Shape & Schema
- **Shape:** 25,000 rows x 15 cols

| Column | Dtype |
|---|---|
| `case_id` | `str` |
| `domain_id` | `str` |
| `workspace_id` | `str` |
| `jurisdiction_tier` | `str` |
| `state_or_city` | `str` |
| `severity_tier` | `str` |
| `statutory_sla_hours` | `int64` |
| `pendency_rate_prior` | `float64` |
| `recovery_rate_prior` | `float64` |
| `elapsed_hours` | `float64` |
| `resolution_hours` | `float64` |
| `is_right_censored` | `bool` |
| `sla_breached` | `bool` |
| `split` | `str` |
| `source_type` | `str` |

## 2. Sample Rows (1 per Domain)

| case_id | domain_id | workspace_id | jurisdiction_tier | state_or_city | severity_tier | statutory_sla_hours | pendency_rate_prior | recovery_rate_prior | elapsed_hours | resolution_hours | is_right_censored | sla_breached | split | source_type |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| LC_000001 | CYBERCRIME | CYBERCRIME_CORE | STATE_UT | Meghalaya | HIGH | 72 | 74.5 | 14.4 | 25.11 | null | True | False | test | SYNTHETIC_CALIBRATED |
| LC_005001 | WOMEN_SAFETY | WOMEN_SAFETY | STATE_UT | D&N Haveli and Daman & Diu | LOW | 1440 | 25.0 | null | 1647.37 | 1647.37 | False | True | train | SYNTHETIC_CALIBRATED |
| LC_010001 | PROPERTY_CRIME | GENERAL_GRIEVANCES | STATE_UT | Maharashtra | HIGH | 168 | 39.1 | 31.2 | 152.0 | null | True | False | train | SYNTHETIC_CALIBRATED |
| LC_015001 | SENIOR_CITIZENS | GENERAL_GRIEVANCES | STATE_UT | Kerala | MEDIUM | 2160 | 31.6 | null | 558.5 | 558.5 | False | False | train | SYNTHETIC_CALIBRATED |
| LC_020001 | CHILD_PROTECTION | CHILD_PROTECTION | STATE_UT | A&N Islands | MEDIUM | 1440 | 89.4 | null | 785.81 | 785.81 | False | False | test | SYNTHETIC_CALIBRATED |

## 3. Per-Domain Summary

| Domain | Rows | `is_right_censored` (%) | `sla_breached` (%) | Median `elapsed_hours` | Median `resolution_hours` (non-censored) | `statutory_sla_hours` |
|---|---:|---:|---:|---:|---:|---|
| `CYBERCRIME` | 5,000 | 66.94% | 56.62% | 60.53 | 37.46 | [24, 72] |
| `WOMEN_SAFETY` | 5,000 | 33.74% | 30.74% | 540.17 | 457.73 | [24, 1440] |
| `PROPERTY_CRIME` | 5,000 | 34.42% | 31.10% | 303.98 | 239.13 | [24, 168, 720] |
| `SENIOR_CITIZENS` | 5,000 | 41.86% | 36.76% | 882.00 | 672.52 | [24, 168, 2160] |
| `CHILD_PROTECTION` | 5,000 | 68.42% | 55.30% | 825.30 | 484.27 | [24, 1440] |

## 4. Categorical Cardinality & Counts
- **`jurisdiction_tier`:** {'STATE_UT': 18091, 'METRO_CITY': 6909}
- **`severity_tier`:** {'MEDIUM': 11218, 'HIGH': 6328, 'LOW': 5001, 'CRITICAL': 2453}
- **Unique `state_or_city` values:** 56

## 5. Step 2 Leakage Check (`elapsed_hours` vs `statutory_sla_hours` vs `sla_breached`)
- **`sla_breached == (elapsed_hours > statutory_sla_hours)`:** **25,000 / 25,000** rows (**100.0%**)
- **Modeling Implication:**
  - `elapsed_hours` and `resolution_hours` **MUST NOT** be used as input features for intake-time ($t = 0$) SLA breach prediction, because `sla_breached` is deterministically defined by `elapsed_hours > statutory_sla_hours` (100% target leakage).
  - **Legal intake-time ($t = 0$) features:** `domain_id`, `workspace_id`, `jurisdiction_tier`, `state_or_city`, `severity_tier`, `statutory_sla_hours`, `pendency_rate_prior`, `recovery_rate_prior`.
  - **Mid-lifecycle ($t > 0$) / survival modeling:** `elapsed_hours` is the observed censoring/event time ($T$) and `is_right_censored` is the censoring indicator ($\delta = 1 - \text{is\_right\_censored}$).