# Phase 2: Taxonomy Lock & Label Mapping Report

## 1. 100% Row Accountability Verification
- `cipher_cybercrime_clean_all.csv`: **99,230 / 99,230** rows accounted for (100%)
- `Indian_Cyber_Scam_Hinglish_Dataset.csv`: **10,000 / 10,000** rows accounted for (100%, `v1_supervised_eligible = False`)
- `safecity/{train,dev,test}.csv`: **9,892 / 9,892** rows accounted for (100%, `v1_supervised_eligible = False`, `workspace_id = WOMEN_SAFETY`)

## 2. Unmapped / Combined Raw Labels (`subgroup_id = null` or Combined)
- **Unmapped to `subgroup_id = null` (7 raw label groups, 4,210 rows):**
  - `SQL Injection` (CYBERSECURITY_ACCOUNT_ATTACKS): 675 rows — Unmapped in V1 subgroups; flagged for review
  - `Damage to computer computer systems etc` (CYBERSECURITY_ACCOUNT_ATTACKS): 137 rows — Unmapped in V1 subgroups; flagged for review
  - `Email Hacking` (CYBERSECURITY_ACCOUNT_ATTACKS): 464 rows — Unmapped in V1 subgroups; flagged for review
  - `Unauthorised AccessData Breach` (CYBERSECURITY_ACCOUNT_ATTACKS): 1,438 rows — Combined raw label (UNAUTHORIZED_ACCESS + DATA_BREACH); mapped to null for review
  - `EMail Phishing` (IDENTITY_THEFT_IMPERSONATION): 205 rows — Unmapped in V1 subgroups; flagged for review
  - `Business Email CompromiseEmail Takeover` (ONLINE_FINANCIAL_FRAUD): 369 rows — Unmapped in V1 subgroups; flagged for review
  - `DematDepository Fraud` (ONLINE_FINANCIAL_FRAUD): 922 rows — Unmapped in V1 subgroups; flagged for review
- **Preserved as combined (`CYBER_HARASSMENT_COMBINED`):** 5,203 rows

## 3. Full Source Label Mapping Summary
See [source_label_mapping.csv](file:///C:/Users/LOQ/OneDrive/Desktop/Research/configs/taxonomy/source_label_mapping.csv) (46 rows).