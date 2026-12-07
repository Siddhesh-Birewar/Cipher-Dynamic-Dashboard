# Phase 3: Independent Cleaning & Staging Report

## 1. Staged Text Sources (Parquet)

| Output File | Input Rows | Output Rows | Dropped Dups | Columns |
|---|---:|---:|---:|---:|
| `datasets/staging/cybercrime_phase01.parquet` | 99,230 | 99,230 | 0 | 19 |
| `datasets/staging/cybercrime_hinglish.parquet` | 10,000 | 743 | 9,257 | 16 |
| `datasets/staging/women_safety_safecity.parquet` | 9,892 | 9,023 | 869 | 10 |

### `datasets/staging/cybercrime_phase01.parquet`
- **Columns (19):** `record_uid`, `original_split`, `new_split`, `category`, `sub_category`, `normalized_category`, `primary_domain`, `secondary_domains`, `sensitivity_flags`, `v1_classifier_eligible`, `near_dup_group_id`, `norm_hash`, `anonymized_text`, `domain_id`, `group_id`, `subgroup_id`, `workspace_id`, `source_dataset`, `source_type`
- **Split counts:** {'train': 79743, 'val': 9831, 'test': 9656}

### `datasets/staging/cybercrime_hinglish.parquet`
- **Columns (16):** `text`, `label`, `scam_category`, `caller_type`, `audio_duration`, `urgency_level`, `contains_blackmail`, `language_style`, `is_short_text`, `domain_id`, `group_id`, `subgroup_id`, `workspace_id`, `source_dataset`, `source_type`, `v1_supervised_eligible`
- **Short texts (<15 chars):** 0

### `datasets/staging/women_safety_safecity.parquet`
- **Columns (10):** `complaint_text`, `label_commenting`, `label_ogling`, `label_groping`, `original_split`, `is_short_text`, `source_dataset`, `source_type`, `workspace_id`, `v1_supervised_eligible`
- **Short texts (<15 chars):** 126

## 2. Flattened NCRB Tables (`datasets/staging/ncrb_clean/`)

Total tables flattened: **33**

| Output CSV | Domain | Rows | Cols | Warnings |
|---|---|---:|---:|---|
| `datasets/staging/ncrb_clean/child_protection__table4a21.csv` | `child_protection` | 43 | 368 | None |
| `datasets/staging/ncrb_clean/child_protection__table4a51.csv` | `child_protection` | 80 | 28 | None |
| `datasets/staging/ncrb_clean/child_protection__table4a61.csv` | `child_protection` | 43 | 28 | None |
| `datasets/staging/ncrb_clean/child_protection__table4b_21.csv` | `child_protection` | 23 | 280 | None |
| `datasets/staging/ncrb_clean/child_protection__table4b_3.csv` | `child_protection` | 81 | 30 | None |
| `datasets/staging/ncrb_clean/child_protection__table4b_4.csv` | `child_protection` | 22 | 30 | None |
| `datasets/staging/ncrb_clean/cybercrime__crime_head_wise_city_wise.csv` | `cybercrime` | 22 | 78 | None |
| `datasets/staging/ncrb_clean/cybercrime__cyber_crimes_crime_head_wise_stateut_wise_2024.csv` | `cybercrime` | 43 | 80 | None |
| `datasets/staging/ncrb_clean/cybercrime__cyber_crimes_against_children.csv` | `cybercrime` | 42 | 9 | None |
| `datasets/staging/ncrb_clean/cybercrime__cyber_crimes_against_women.csv` | `cybercrime` | 42 | 10 | None |
| `datasets/staging/ncrb_clean/cybercrime__police_disposal_city_wise.csv` | `cybercrime` | 22 | 30 | None |
| `datasets/staging/ncrb_clean/cybercrime__police_disposal_crime_head_wise_city_wise.csv` | `cybercrime` | 65 | 30 | None |
| `datasets/staging/ncrb_clean/cybercrime__police_disposal_crime_head_wise.csv` | `cybercrime` | 65 | 30 | None |
| `datasets/staging/ncrb_clean/cybercrime__police_disposal_stateut_wise.csv` | `cybercrime` | 43 | 30 | None |
| `datasets/staging/ncrb_clean/property_crime__cases_reported_and_property_stolen_by_place_of_occurrence_2024.csv` | `property_crime` | 21 | 16 | None |
| `datasets/staging/ncrb_clean/property_crime__police_disposal_of_ipcbns_crime_cases_city_wise_2024.csv` | `property_crime` | 22 | 30 | None |
| `datasets/staging/ncrb_clean/property_crime__police_disposal_of_ipcbns_crime_cases_crime_head_wise_2024.csv` | `property_crime` | 179 | 30 | None |
| `datasets/staging/ncrb_clean/property_crime__police_disposal_of_ipcbns_crime_cases_stateut_wise_2024.csv` | `property_crime` | 43 | 30 | None |
| `datasets/staging/ncrb_clean/property_crime__property_stolen_recovered_2022_2024.csv` | `property_crime` | 42 | 11 | None |
| `datasets/staging/ncrb_clean/property_crime__type_of_property_stolen_recovered_2024.csv` | `property_crime` | 20 | 10 | None |
| `datasets/staging/ncrb_clean/senior_citizens__table6a22.csv` | `senior_citizens` | 43 | 137 | None |
| `datasets/staging/ncrb_clean/senior_citizens__table6a32.csv` | `senior_citizens` | 24 | 30 | None |
| `datasets/staging/ncrb_clean/senior_citizens__table6a41.csv` | `senior_citizens` | 43 | 30 | None |
| `datasets/staging/ncrb_clean/senior_citizens__table6b25.csv` | `senior_citizens` | 22 | 104 | None |
| `datasets/staging/ncrb_clean/senior_citizens__table6b34.csv` | `senior_citizens` | 23 | 30 | None |
| `datasets/staging/ncrb_clean/women_safety__crime_head_wise_city_wise_ipcbns_sll.csv` | `women_safety` | 43 | 368 | None |
| `datasets/staging/ncrb_clean/women_safety__crime_head_wise_stateut_wise_ipcbns_sll.csv` | `women_safety` | 22 | 341 | None |
| `datasets/staging/ncrb_clean/women_safety__police_disposal_city_wise.csv` | `women_safety` | 43 | 30 | None |
| `datasets/staging/ncrb_clean/women_safety__police_disposal_crime_head_wise_metros.csv` | `women_safety` | 81 | 30 | None |
| `datasets/staging/ncrb_clean/women_safety__police_disposal_crime_head_wise_women.csv` | `women_safety` | 71 | 28 | None |
| `datasets/staging/ncrb_clean/women_safety__police_disposal_stateut_wise_women.csv` | `women_safety` | 22 | 28 | None |
| `datasets/staging/ncrb_clean/women_safety__table3a_police_disposal_stateut_2024_xlsx.csv` | `women_safety` | 43 | 30 | None |
| `datasets/staging/ncrb_clean/women_safety__table3b_police_disposal_city_2024_xlsx.csv` | `women_safety` | 22 | 30 | None |