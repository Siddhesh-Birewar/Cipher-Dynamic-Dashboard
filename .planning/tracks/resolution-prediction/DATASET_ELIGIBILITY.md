# CIPHER View C V2 — Dataset Eligibility, Licensing & Isolation Policy

**Version:** `2.0.0-t02`  
**Enforcement Code:** [`ml/resolution_prediction/data_registry.py`](../../../ml/resolution_prediction/data_registry.py) (`build_dataset_source_registry`, `assert_dataset_eligible`) & [`ml/resolution_prediction/schemas.py`](../../../ml/resolution_prediction/schemas.py) (`DataProvenanceDescriptor`)

---

## 1. Authoritative Finding on Indian Case-Level Data Availability

> No suitable open case-level Indian lifecycle dataset has been identified and validated during the completed search; public Indian sources inspected (NCRB 2024 disposal tables and CPGRAMS/DARPG on `data.gov.in`) provide aggregate statistics rather than individual timestamped grievance trajectories.

Consequently:
- **Synthetic V2 simulation** and **external public benchmarks** serve distinct, strictly isolated roles and **must never** be presented as verified empirical Indian resolution performance.
- Production prediction endpoints must wait for genuine operational lifecycle data accumulation (`CIPHER_OPERATIONAL`) and passing `T11` subgroup gates.

---

## 2. Registered Data Sources & Permitted Scopes (`7` Sources)

| `source_id` | Publisher / Origin | Terms / Verification | Granularity | Timestamped Closures? | Permitted Scopes | Prohibited Uses |
|---|---|---|---|---|---|---|
| `CIPHER_OPERATIONAL` | CIPHER Internal PostgreSQL | `INTERNAL_PLATFORM` (`is_training_eligible=True`, `is_demo=False`) | `CASE_LEVEL_EVENTS` | Yes (`registered_at`, `verified_resolved_at`, stage logs) | `OPERATIONAL_TRAINING`, `OPERATIONAL_EVALUATION` | Public repo commits; mixing `is_demo=True` rows |
| `CIPHER_SYNTHETIC_V1` | V1 Pipeline (`seed=42`) | `SYNTHETIC_INTERNAL` | `SYNTHETIC_CASE_ROWS` | No | **None (`[]`)** — archived deprecated baseline only | Operational training/eval, V2 experimental training, accuracy claims |
| `CIPHER_SYNTHETIC_V2` | V2 Simulator Spec | `SYNTHETIC_INTERNAL` (`is_training_eligible=False`) | `SYNTHETIC_CASE_ROWS` | No (simulated only) | `SYNTHETIC_EXPERIMENTAL_TRAINING` | `OPERATIONAL_TRAINING`, `OPERATIONAL_EVALUATION`, empirical claims |
| `NYC_311` | City of New York (NYC Open Data) | `VERIFIED_PUBLIC_TERMS` (NYC.gov Terms / Public Domain) | `CASE_LEVEL_EVENTS` | Yes | `EXTERNAL_STRUCTURAL_BENCHMARKING` | `OPERATIONAL_TRAINING`, `OPERATIONAL_EVALUATION`, transfer to Indian criminal/safeguarding domains |
| `CFPB_COMPLAINTS` | U.S. Consumer Financial Protection Bureau | `VERIFIED_PUBLIC_TERMS` (U.S. Gov Public Domain) | `CASE_LEVEL_EVENTS` | No (15-day timely response milestone only) | `EXTERNAL_STRUCTURAL_BENCHMARKING` | `OPERATIONAL_TRAINING`, `OPERATIONAL_EVALUATION`, transfer to Indian CFCFRMS/NCRP |
| `NCRB_AGGREGATES` | NCRB, Ministry of Home Affairs, India | `VERIFIED_PUBLIC_TERMS` | `AGGREGATE_TABLES_ONLY` | No | `SYNTHETIC_EXPERIMENTAL_TRAINING` (macro priors only) | `OPERATIONAL_TRAINING`, `OPERATIONAL_EVALUATION`, treating ratios as individual probabilities |
| `CPGRAMS_AGGREGATES` | DARPG via OGD India (`data.gov.in`) | `VERIFIED_PUBLIC_TERMS` (GODL, attribution required) | `AGGREGATE_TABLES_ONLY` | No | `SYNTHETIC_EXPERIMENTAL_TRAINING` (macro priors only) | `OPERATIONAL_TRAINING`, `OPERATIONAL_EVALUATION` |

---

## 3. Hard Programmatic Guards (`assert_dataset_eligible` & `DataProvenanceDescriptor`)

1. **Operational Isolation:** Any row with `is_demo=True` or `source_type != "OPERATIONAL"` cannot set `is_training_eligible_operational=True`, and `assert_dataset_eligible(..., is_demo_or_synthetic_row=True)` raises `DatasetEligibilityError` if requested for `OPERATIONAL_TRAINING` or `OPERATIONAL_EVALUATION`.
2. **External Scope Lock:** `NYC_311` and `CFPB_COMPLAINTS` are permitted solely under `EXTERNAL_STRUCTURAL_BENCHMARKING` to validate survival/censoring math and conformal tooling—never for Indian grievance prediction weights.
3. **V1 Quarantine:** `CIPHER_SYNTHETIC_V1` carries `permitted_scopes=[]`, preventing accidental ingestion into V2 experiments.
