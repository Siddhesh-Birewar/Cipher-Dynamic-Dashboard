# Phase 5: Three Isolated Learning Views & Calibration Report

## 1. View A — Supervised Classification (`datasets/training/classification/`)
- `v1_train.parquet`: **67,644** rows ({'ONLINE_FINANCIAL_FRAUD': 50722, 'IDENTITY_THEFT_IMPERSONATION': 6831, 'CYBERSECURITY_ACCOUNT_ATTACKS': 5487, 'ONLINE_HARASSMENT_SOCIAL_MEDIA': 4604})
- `v1_val.parquet`: **8,325** rows ({'ONLINE_FINANCIAL_FRAUD': 5989, 'CYBERSECURITY_ACCOUNT_ATTACKS': 911, 'IDENTITY_THEFT_IMPERSONATION': 852, 'ONLINE_HARASSMENT_SOCIAL_MEDIA': 573})
- `v1_test.parquet`: **8,149** rows ({'ONLINE_FINANCIAL_FRAUD': 5946, 'IDENTITY_THEFT_IMPERSONATION': 855, 'CYBERSECURITY_ACCOUNT_ATTACKS': 774, 'ONLINE_HARASSMENT_SOCIAL_MEDIA': 574})
- `other_cybercrime_rejection.parquet`: **15,112** rows ({'train': 12099, 'test': 1507, 'val': 1506})

## 2. View B — RAG Case Memory & SOP Index (`datasets/training/case_memory/`)
- `case_memory_corpus.parquet`: **99,214** rows
  - By `source_dataset`: {'cipher_phase01_cybercrime': 89574, 'safecity_multilabel': 8897, 'indian_cyber_scam_hinglish': 743}
  - By `split`: {'train': 79743, 'val': 9831, 'aux_only': 9640}
- **Zero test-set overlap check (`view_a_test ∩ view_b`):** **0** overlapping `record_id`s (PASSED)
- `sop_policy_index.json`: **12** policy PDFs indexed (`RAG_POLICY_AND_OPA_GROUNDING`)

## 3. View C — Lifecycle & SLA Prediction (`datasets/training/lifecycle_prediction/`)
- `lifecycle_calibrated_v1.parquet`: **25,000** rows (`source_type = SYNTHETIC_CALIBRATED`, seed = 42)
  - By `split`: {'train': 17500, 'test': 3750, 'val': 3750}
  - By `domain_id`: {'CYBERCRIME': 5000, 'WOMEN_SAFETY': 5000, 'PROPERTY_CRIME': 5000, 'SENIOR_CITIZENS': 5000, 'CHILD_PROTECTION': 5000}
  - Right-censored open cases (`is_right_censored = True`, `resolution_hours = null`): **12,269** (49.08%)

## 4. `women_safety` NCRB Header Verification
- **Skipped misfiled `crimes_against_children` files:**
  - `women_safety__crime_head_wise_stateut_wise_ipcbns_sll.csv` (43 rows) — Headers belong to crimes_against_children
  - `women_safety__police_disposal_crime_head_wise_metros.csv` (81 rows) — Headers belong to crimes_against_children
  - `women_safety__police_disposal_stateut_wise_women.csv` (43 rows) — Headers belong to crimes_against_children
- **Valid `women_safety` files retained:**
  - `women_safety__crime_head_wise_city_wise_ipcbns_sll.csv` (22 rows)
  - `women_safety__police_disposal_city_wise.csv` (22 rows)
  - `women_safety__police_disposal_crime_head_wise_women.csv` (71 rows)
  - `women_safety__table3a_police_disposal_stateut_2024_xlsx.csv` (43 rows)
  - `women_safety__table3b_police_disposal_city_2024_xlsx.csv` (22 rows)
- **City vs. State disposal alignment check:**
  - `women_safety__police_disposal_city_wise.csv`: 22 rows, col1=`city`
  - `women_safety__police_disposal_stateut_wise_women.csv`: 43 rows, col1=`police_disposal_of_crime_against_children_state_ut_wise_2024_state_ut`

## 5. Extracted NCRB Priors by Domain (`configs/calibration/domain_sla_benchmarks.json`)

| Domain | All-India Police Pendency (%) | Metro Police Pendency (%) | Court Pendency (%) | Recovery / Lien Baseline (%) | Default SLA (hrs) |
|---|---:|---:|---:|---:|---:|
| `CYBERCRIME` | 61.6 | 60.0 | — | 14.4 | 72 |
| `WOMEN_SAFETY` | 29.8 | 44.9 | 94.7 | — | 24 |
| `PROPERTY_CRIME` | 31.2 | 35.1 | — | 35.0 | 720 |
| `SENIOR_CITIZENS` | 44.7 | 73.5 | — | — | 2160 |
| `CHILD_PROTECTION` | — | 50.4 | 91.1 | — | 24 |