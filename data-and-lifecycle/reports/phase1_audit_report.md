# Phase 1: Raw Data Audit & Source Registry Report

## 1. File Integrity Summary
- **Total files audited:** 48 (`datasets/raw/`: 36, `docs/sops/`: 12)
- **Passed (`OK`):** 48
- **Corrupted / Unreadable:** 0

## 2. Text CSV Inspections
### `datasets/raw/cybercrime/cipher_cybercrime_clean_all.csv`
- **Rows:** 99,230
- **Columns (13):** `record_uid`, `original_split`, `new_split`, `category`, `sub_category`, `normalized_category`, `primary_domain`, `secondary_domains`, `sensitivity_flags`, `v1_classifier_eligible`, `near_dup_group_id`, `norm_hash`, `anonymized_text`
- **Null counts:** `record_uid`: 0, `original_split`: 0, `new_split`: 0, `category`: 0, `sub_category`: 0, `normalized_category`: 0, `primary_domain`: 0, `secondary_domains`: 94026, `sensitivity_flags`: 0, `v1_classifier_eligible`: 0, `near_dup_group_id`: 0, `norm_hash`: 0, `anonymized_text`: 0

### `datasets/raw/cybercrime/Indian_Cyber_Scam_Hinglish_Dataset.csv`
- **Rows:** 10,000
- **Columns (8):** `text`, `label`, `scam_category`, `caller_type`, `audio_duration`, `urgency_level`, `contains_blackmail`, `language_style`
- **Null counts:** `text`: 0, `label`: 0, `scam_category`: 0, `caller_type`: 0, `audio_duration`: 0, `urgency_level`: 0, `contains_blackmail`: 0, `language_style`: 0

### `datasets/raw/women_safety/safecity/train.csv`
- **Rows:** 7,201
- **Columns (4):** `Description`, `Commenting`, `Ogling/Facial Expressions/Staring`, `Touching /Groping`
- **Null counts:** `Description`: 0, `Commenting`: 0, `Ogling/Facial Expressions/Staring`: 0, `Touching /Groping`: 0

### `datasets/raw/women_safety/safecity/dev.csv`
- **Rows:** 990
- **Columns (4):** `Description`, `Commenting`, `Ogling/Facial Expressions/Staring`, `Touching /Groping`
- **Null counts:** `Description`: 0, `Commenting`: 0, `Ogling/Facial Expressions/Staring`: 0, `Touching /Groping`: 0

### `datasets/raw/women_safety/safecity/test.csv`
- **Rows:** 1,701
- **Columns (4):** `Description`, `Commenting`, `Ogling/Facial Expressions/Staring`, `Touching /Groping`
- **Null counts:** `Description`: 0, `Commenting`: 0, `Ogling/Facial Expressions/Staring`: 0, `Touching /Groping`: 0

## 3. CIPHER V1 Split & Leakage Audit (`cipher_cybercrime_clean_all.csv`)
Grouped by `normalized_category` x `new_split`:

```text
new_split                                 test  train   val    All
normalized_category                                               
Cybersecurity and Account Attacks          774   5487   911   7172
Identity Theft and Impersonation           855   6831   852   8538
Online Financial Fraud                    5946  50722  5989  62657
Online Harassment and Social Media Crime   574   4604   573   5751
Other Cybercrime                          1507  12099  1506  15112
All                                       9656  79743  9831  99230
```

### `near_dup_group` Cross-Split Overlap
- **Unique per split:** {'train': 71781, 'val': 8972, 'test': 8972}
- **Cross-split overlaps:** {'test & train': 0, 'test & val': 0, 'train & val': 0}
