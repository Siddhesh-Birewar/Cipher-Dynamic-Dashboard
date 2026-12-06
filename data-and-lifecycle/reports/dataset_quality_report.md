# CIPHER V1 Dataset Quality Report

## 1. Task 1 Check: `WOMEN_SAFETY` Police Disposal Prior
- Valid police-investigation pendency column found in `women_safety` Table 3A.6 & 3B.4 CSVs: **True**
- `WOMEN_SAFETY` All-India Police Pendency (`women_safety__table3a_police_disposal_stateut_2024_xlsx.csv`): **29.8%**
- `WOMEN_SAFETY` Metro Police Pendency (`women_safety__table3b_police_disposal_city_2024_xlsx.csv`): **44.9%**
- Court disposal metro pendency (`women_safety__police_disposal_city_wise.csv`, retained as secondary reference): **94.7%**

## 2. Exported Learning Views Summary
- **View A (`classification/`):** `v1_train`=67,644, `v1_val`=8,325, `v1_test`=8,149, `other_cybercrime_rejection`=15,112
- **View B (`case_memory/`):** `case_memory_corpus`=99,214, `sop_policy_index`=12 PDFs
- **View C (`lifecycle_prediction/`):** `lifecycle_calibrated_v1`=25,000 rows (`SYNTHETIC_CALIBRATED`, right-censored=12,269)

## 3. Compliance & QA Checks
- Total automated assertions passed: **11 / 11**