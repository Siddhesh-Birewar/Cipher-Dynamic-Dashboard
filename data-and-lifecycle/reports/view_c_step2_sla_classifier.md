# View C Step 2: Intake-Time (t=0) SLA Breach Risk Classifier Report

## 1. Setup & Leakage Guardrails
- **Dataset:** `lifecycle_calibrated_v1.parquet` (`train=17,500`, `val=3,750`, `test=3,750`)
- **Legal Intake Features (8):** `domain_id, workspace_id, jurisdiction_tier, state_or_city, severity_tier, statutory_sla_hours, pendency_rate_prior, recovery_rate_prior`
- **Excluded Leakage Features:** `case_id, elapsed_hours, is_right_censored, resolution_hours, source_type, split`

## 2. Validation Model Comparison

| Model | ROC-AUC | PR-AUC | Brier Score | Log Loss | F1 (0.5) |
|---|---:|---:|---:|---:|---:|
| `LogisticRegression` | 0.7626 | 0.6807 | 0.1949 | 0.5745 | 0.6399 |
| `HistGradientBoostingClassifier` | 0.7591 | 0.6705 | 0.1961 | 0.5776 | 0.6478 |
| `RandomForestClassifier` | 0.7588 | 0.6743 | 0.1969 | 0.5795 | 0.6374 |

## 3. Probability Calibration (`LogisticRegression` on `val`)

| Variant | ROC-AUC | PR-AUC | Brier Score | Log Loss |
|---|---:|---:|---:|---:|
| `isotonic` | 0.7678 | 0.6759 | 0.1919 | 0.5670 |
| `sigmoid` | 0.7626 | 0.6807 | 0.1946 | 0.5740 |
| `uncalibrated` | 0.7626 | 0.6807 | 0.1949 | 0.5745 |

**Selected Final Model:** `LogisticRegression` (`isotonic`)

## 4. Final Test Set Evaluation (`test`, n=3,750)
- **ROC-AUC:** 0.7478
- **PR-AUC:** 0.6445
- **Brier Score:** 0.1999
- **Log Loss:** 0.6044
- **F1 (threshold=0.5):** 0.6337
- **Accuracy:** 0.7016

### Per-Domain Test Breakdown

| Domain | N | Actual Breach Rate | Mean Pred Prob | ROC-AUC | Brier Score |
|---|---:|---:|---:|---:|---:|
| `CYBERCRIME` | 750 | 0.5733 | 0.5966 | 0.6730 | 0.2223 |
| `WOMEN_SAFETY` | 750 | 0.3187 | 0.3070 | 0.7173 | 0.1891 |
| `PROPERTY_CRIME` | 750 | 0.3067 | 0.3212 | 0.6943 | 0.1894 |
| `SENIOR_CITIZENS` | 750 | 0.3693 | 0.3864 | 0.7188 | 0.2036 |
| `CHILD_PROTECTION` | 750 | 0.5533 | 0.5762 | 0.7336 | 0.1951 |

## 5. Feature Importance (Permutation on `val`, `neg_brier_score`)

| Rank | Feature | Mean Importance | Std |
|---:|---|---:|---:|
| 1 | `pendency_rate_prior` | 0.093977 | 0.000958 |
| 2 | `state_or_city` | 0.001435 | 0.000319 |
| 3 | `jurisdiction_tier` | 0.000233 | 0.000070 |
| 4 | `statutory_sla_hours` | 0.000132 | 0.000076 |
| 5 | `workspace_id` | 0.000082 | 0.000086 |
| 6 | `recovery_rate_prior` | 0.000057 | 0.000120 |
| 7 | `domain_id` | 0.000003 | 0.000051 |
| 8 | `severity_tier` | -0.000062 | 0.000011 |

## 6. Operational Risk Tier Distribution (`test`)

| Risk Tier | Threshold | Test Count | Test % |
|---|---|---:|---:|
| `LOW` | `< 0.25` | 904 | 24.11% |
| `MEDIUM` | `0.25 - 0.50` | 1,382 | 36.85% |
| `HIGH` | `0.50 - 0.75` | 1,213 | 32.35% |
| `CRITICAL` | `>= 0.75` | 251 | 6.69% |