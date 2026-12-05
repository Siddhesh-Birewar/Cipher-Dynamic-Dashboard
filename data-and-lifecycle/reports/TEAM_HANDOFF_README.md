# CIPHER V1 Data Pipeline — Team Handoff Guide

This workspace (`CIPHER_DATA_PIPELINE`) provides three strictly isolated, leakage-audited learning views built from `datasets/unified/cipher_master_v1.parquet` (108,996 rows) and locked to `taxonomy_version: "1.0.0"`.

---

## 1. For Teammate 1 (Classification API — `v1.0.0`)

**Owned Paths:**
- `configs/taxonomy/FINAL_TAXONOMY.json` (locked V1 hierarchy: 4 supervised `CYBERCRIME` groups + `OTHER_CYBERCRIME`)
- `configs/taxonomy/source_label_mapping.csv` (raw-to-V1 mapping audit table)
- `datasets/training/classification/v1_train.parquet` — **67,644 rows**
- `datasets/training/classification/v1_val.parquet` — **8,325 rows**
- `datasets/training/classification/v1_test.parquet` — **8,149 rows**
- `datasets/training/classification/other_cybercrime_rejection.parquet` — **15,112 rows** (`train`: 12,099, `val`: 1,506, `test`: 1,507)

**Schema (all 4 Parquets):**
`record_id`, `complaint_text`, `language`, `domain_id`, `group_id`, `subgroup_id`, `near_dup_group_id`, `split`, `v1_supervised_eligible`

**Integration Guardrails:**
- Train/tune ONLY on `v1_train.parquet` and `v1_val.parquet`; evaluate final metrics ONCE on `v1_test.parquet`.
- Use `other_cybercrime_rejection.parquet` (`OTHER_CYBERCRIME`) for out-of-scope rejection / human-review thresholding—never merge it into the 4 supervised classes.
- Never pull rows from `datasets/training/case_memory/` or auxiliary datasets (`safecity_multilabel`, `indian_cyber_scam_hinglish`) into V1 classifier training.
- Note: raw sub-categories without a clean 1:1 V1 subgroup match have `subgroup_id = null` (None) while preserving their `group_id`.

---

## 2. For Teammate 2 (RAG Case Memory & OPA/Rego)

**Owned Paths:**
- `datasets/training/case_memory/case_memory_corpus.parquet` — **99,214 rows**
  - `cipher_phase01_cybercrime` (`train` + `val` only): **89,574 rows**
  - `safecity_multilabel` (`is_short_text == False`): **8,897 rows** (`workspace_id = "WOMEN_SAFETY"`)
  - `indian_cyber_scam_hinglish` (`is_short_text == False`): **743 rows** (`domain_id = "CYBERCRIME"`)
- `datasets/training/case_memory/sop_policy_index.json` — **12 policy PDFs** under `docs/sops/` (`intended_use = "RAG_POLICY_AND_OPA_GROUNDING"`)
- `docs/sops/{cybercrime,women_safety,property_crime,senior_citizens,child_protection}/*.pdf`
- `configs/taxonomy/FINAL_TAXONOMY.json`

**`case_memory_corpus.parquet` Schema:**
`record_id`, `source_dataset`, `source_type`, `complaint_text`, `language`, `domain_id`, `group_id`, `subgroup_id`, `workspace_id`, `context_tags`, `sensitivity_flags`, `domain_attributes`, `split`

**`sop_policy_index.json` Schema:**
`doc_id`, `domain`, `filename`, `relative_path`, `file_size_kb`, `intended_use`

**Integration Guardrails:**
- Zero `test` rows from `cipher_phase01_cybercrime` are present (`0` `record_id` and `0` `near_dup_group_id` overlap with `v1_test.parquet` and `other_cybercrime_rejection` test rows). Never index `v1_test.parquet` into the vector store.
- Enforce OPA/Rego workspace isolation using `workspace_id` and `sensitivity_flags` (e.g., `WOMEN_SAFETY_CONFIDENTIAL` for Safecity records).
- Do not feed `case_memory_corpus.parquet` back into View A classifier training.

---

## 3. For Lifecycle & SLA Engine (You)

**Owned Paths:**
- `datasets/training/lifecycle_prediction/lifecycle_calibrated_v1.parquet` — **25,000 rows** (`5,000` per domain; `train`: 17,500, `val`: 3,750, `test`: 3,750)
- `configs/calibration/domain_sla_benchmarks.json` — NCRB pendency/recovery priors + statutory SLA benchmarks across all 5 domains (`CYBERCRIME`, `WOMEN_SAFETY`, `PROPERTY_CRIME`, `SENIOR_CITIZENS`, `CHILD_PROTECTION`)

**`lifecycle_calibrated_v1.parquet` Schema:**
`case_id`, `domain_id`, `workspace_id`, `jurisdiction_tier`, `state_or_city`, `severity_tier`, `statutory_sla_hours`, `pendency_rate_prior`, `recovery_rate_prior`, `elapsed_hours`, `resolution_hours`, `is_right_censored`, `sla_breached`, `split`, `source_type`

**Integration Guardrails:**
- Every row is tagged `source_type = "SYNTHETIC_CALIBRATED"` (calibrated from NCRB 2024 disposal/recovery priors and statutory SLAs with fixed seed `42`). Do NOT present this dataset as real individual complaint timestamps.
- `resolution_hours` is `null` if and only if `is_right_censored == True` (**12,269** open/pending cases)—use survival analysis / right-censoring-aware loss functions rather than dropping or zero-imputing censored rows.
- `WOMEN_SAFETY` uses verified NCRB 2024 Police Disposal priors (`29.8%` All-India State/UT police pendency from Table 3A.6; `44.9%` Metro Cities police pendency from Table 3B.4), with `94.7%` metro court pendency retained as secondary metadata; misfiled children tables were excluded.
