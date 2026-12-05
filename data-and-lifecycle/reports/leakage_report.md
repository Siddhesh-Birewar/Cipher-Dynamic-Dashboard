# CIPHER V1 Leakage & Privacy Audit Report

## Audit Summary (All Checks Passed)

| Check | Status | Details |
|---|---|---|
| View A record_id cross-split overlap | **PASS** | train∩val=0, train∩test=0, val∩test=0 |
| View A near_dup_group_id cross-split overlap | **PASS** | train∩val=0, train∩test=0, val∩test=0 |
| View B vs All Test record_id overlap | **PASS** | overlap=0 (checked against 9,656 test records) |
| View B vs All Test near_dup_group_id overlap | **PASS** | overlap=0 (checked against 8,972 test near_dup_groups) |
| Taxonomy v1.0.0 contract validation | **PASS** | 100% of domain_id, group_id, subgroup_id, workspace_id valid |
| PII sweep View A | **PASS** | hits={'email': 0, 'pan': 0, 'aadhaar_like': 0, 'indian_mobile': 0} |
| PII sweep View B | **PASS** | hits={'email': 0, 'pan': 0, 'aadhaar_like': 0, 'indian_mobile': 0} |
| Quarantined sensitive rows excluded from View A & B | **PASS** | View A=0, View B=0 |
| View C source_type == SYNTHETIC_CALIBRATED | **PASS** | rows=25,000 |
| View C resolution_hours null iff is_right_censored | **PASS** | censored=12,269 |
| View C required feature columns non-null | **PASS** | nulls={} |