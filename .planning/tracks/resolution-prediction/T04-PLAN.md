# CIPHER View C V2 — T04 Plan: Stratified & Bias-Audited Exploratory Analysis

**Prerequisite Gate:** `T03` accepted on `feature/resolution-prediction-v2`.  
**Scope Rule:** **T04** performs diagnostic EDA, Kaplan-Meier / Nelson-Aalen checks, censoring/competing balance audits, and leakage/non-circularity verification over `ml/artifacts/resolution_prediction/v2/`. **Do not train prediction models in T04 (`T06+`).**

---

## 1. Planned Verification & Analysis (`ml/resolution_prediction/`)

1. **Kaplan-Meier & Cumulative Incidence Audits (`eda_diagnostics.py`):**
   - Compute empirical Kaplan-Meier curves per `domain_id`, `jurisdiction_tier`, `severity_tier`, and `split` cleanly on `baseline_cases.parquet`.
   - Verify expected monotonic severity ordering without artificial SLA-boundary spikes in continuous exit durations.
2. **Non-Circularity & Subgroup Balance Diagnostics:**
   - Quantify early-censoring `UNKNOWN` counts per domain and milestone to verify zero `False` corruption.
   - Verify missing prior and aggregate-fallback rates in `CHILD_PROTECTION` and `GENERAL_GRIEVANCES` (`SENIOR_CITIZENS`).
3. **Stress-Regime Distributional Comparison:**
   - Compare baseline `LOGNORMAL` vs `HEAVY_TAIL_MIXTURE`, `WEIBULL`, and `SURGE_CENSORING_SHIFT` censoring survival $\hat{G}(t)$ and tail quantiles (`p50`, `p90`, `p95`).

---

## 2. T04 Exit Gates

- Zero leakage across `TRAIN` / `CAL` / `VAL` / `TEST` confirmed over exported Parquet tables.
- Verified subgroup sample sizes across `(domain_id, jurisdiction_tier, split)` documented cleanly before feature transformation (`T05`).
- Report persisted to `.planning/tracks/resolution-prediction/T04-SUMMARY.md`.
