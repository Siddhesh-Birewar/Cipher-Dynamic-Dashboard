# View C Step 3: Right-Censored Time-to-Resolution (Survival Model) Report

## 1. Setup & Guardrails
- **Dataset:** `lifecycle_calibrated_v1.parquet` (`train=17,500`, `val=3,750`, `test=3,750`)
- **Covariates (8 legal intake features):** `domain_id, workspace_id, jurisdiction_tier, state_or_city, severity_tier, statutory_sla_hours, pendency_rate_prior, recovery_rate_prior`
- **Targets:** `duration = clip(elapsed_hours, 1e-3, None)`, `event_observed = ~is_right_censored`
- **Duration Cap (`max(train_T) * 2`):** `84614.76` hours

## 2. Validation Model Comparison (`penalizer=0.05`)

| Model | Val C-Index | Val Resolved MAE (hrs) | Log-Likelihood | AIC / Partial AIC | Capped `inf` Medians |
|---|---:|---:|---:|---:|---:|
| `LogNormalAFTFitter` | 0.8578 | 586.58 | -65195.46 | 130534.93 | 0 |
| `LogLogisticAFTFitter` | 0.8576 | 585.47 | -65297.44 | 130738.88 | 0 |
| `WeibullAFTFitter` | 0.8546 | 682.21 | -65743.16 | 131630.31 | 0 |
| `CoxPHFitter` | 0.8530 | 3113.38 | -74136.75 | 148413.51 | 420 |

**Selected Winning Model:** `LogNormalAFTFitter`

## 3. Final Test Set Evaluation (`test`, n=3,750)
- **Test Concordance Index (C-index):** 0.8573
- **Test Resolved-Cases MAE (hours):** 607.85
- **Capped `inf` predictions on `test`:** median=0, p75=0
- **Sanity Cross-Check (`corr(S(statutory_sla_hours), Step2_pred_prob)`):** `0.8591`

### Per-Domain Test Summary

| Domain | N | Resolved % | Test C-Index | Actual Median Resolution (hrs) | Pred Median `p=0.5` (hrs) | Pred 75th-Pct `p=0.25` (hrs) |
|---|---:|---:|---:|---:|---:|---:|
| `CYBERCRIME` | 750 | 33.07% | 0.7171 | 38.94 | 179.05 | 387.57 |
| `WOMEN_SAFETY` | 750 | 66.27% | 0.8002 | 477.50 | 577.40 | 1249.81 |
| `PROPERTY_CRIME` | 750 | 65.60% | 0.7910 | 237.88 | 406.12 | 879.06 |
| `SENIOR_CITIZENS` | 750 | 58.13% | 0.8483 | 689.92 | 1916.73 | 4148.84 |
| `CHILD_PROTECTION` | 750 | 31.60% | 0.8884 | 488.02 | 1707.08 | 3695.04 |