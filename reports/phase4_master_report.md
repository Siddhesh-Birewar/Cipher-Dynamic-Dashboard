# Phase 4: Canonical Master Integration & Privacy Gate Report

## 1. Staged `women_safety` NCRB Filename Check/Fix
- **Swapped:** `women_safety__crime_head_wise_city_wise_ipcbns_sll.csv` <-> `women_safety__crime_head_wise_stateut_wise_ipcbns_sll.csv` (women_safety__crime_head_wise_city_wise_ipcbns_sll.csv had 43 rows (['ipc_bns_crimes_against_children_crime_head_wise_state_ut_wise_2024_sl', 'ipc_bns_crimes_against_children_crime_head_wise_state_ut_wise_2024_state_ut']); women_safety__crime_head_wise_stateut_wise_ipcbns_sll.csv had 508 rows (['ipc_bns_crimes_against_women_crime_head_wise_city_wise_2024_sl', 'ipc_bns_crimes_against_women_crime_head_wise_city_wise_2024_city']))

## 2. Master Dataset Summary (`datasets/unified/cipher_master_v1.parquet`)
- **Total rows:** 108,996 (verified `99,230 + 743 + 9,023 = 108,996`)
- **By `source_dataset`:** {'cipher_phase01_cybercrime': 99230, 'safecity_multilabel': 9023, 'indian_cyber_scam_hinglish': 743}
- **By `domain_id`:** {'CYBERCRIME': 99973, 'NONE': 9023}
- **By `workspace_id`:** {'NONE': 99973, 'WOMEN_SAFETY': 9023}
- **By `split`:** {'train': 79743, 'val': 9831, 'aux_only': 9766, 'test': 9656}
- **Quarantined (`quarantined_sensitive = True`):** 0
- **Short texts (`is_short_text = True`, <15 chars):** 207

## 3. Privacy Gate (PII Redaction Summary)
- **Total PII hits masked:** 8
- **Breakdown by `source_dataset` and pattern:** {'safecity_multilabel': {'indian_mobile': 6, 'aadhaar_like': 2}}