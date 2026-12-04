# CIPHER — Resolution-Time Prediction Strategy (`T00`–`T14`)

> [!IMPORTANT]
> **Independent Research Track**: Resolution-time prediction is developed on branch `feature/resolution-prediction` (`ml/resolution_prediction/`) across milestones `T00`–`T14`. Do **not** download datasets or train ML models during `D01`.

## 1. Core Scientific Guardrails

1. **No Fabricated Labels**: Crime classification datasets (such as `DS_A_CRIME_REPORTS` from the reference CIPHER repo) do **not** contain verified grievance resolution timestamps. Labels must never be synthesized or fabricated.
2. **No Cross-Domain Misrepresentation**: Never claim that a model trained on civic 311/municipal service requests is validated for Indian criminal/cybercrime investigations (`T11` enforces strict domain applicability checks).
3. **No LLM Primary Numerical Prediction**: LLMs must not be used as the primary numerical duration predictor.
4. **Strict Separation from SLA Deadlines**: Policy-defined SLA deadlines (`M12`, deterministic rules) are completely separate from empirical ML resolution-time estimates (`M11`).
5. **Honest Unavailable State**: Unsupported domains or uncalibrated models must explicitly return `availability_status: "UNAVAILABLE"` with a clear `unavailable_reason` rather than guessing.

## 2. Lifecycle Data Requirements (`FOUND-12` Alignment)

To train and evaluate honest resolution-time predictors, the platform collects real lifecycle timestamps from `D03`/`D05` onward:
- `registered_at` (UTC registration timestamp)
- `verified_resolved_at` (UTC verified resolution timestamp, nullable for open cases)
- `is_open` / `status` (censoring indicator for survival analysis)
- `observation_at` (cutoff timestamp for point-in-time evaluation — prevents future data leakage)
- `domain_id`, `category_id`, `department_id`, `jurisdiction_id`
- Strictly **prediction-time** features (priority, channel, initial completeness, stage transitions up to `observation_at` — never post-resolution features)

## 3. Planned Modeling Progression (7 Approaches)

| Stage | Approach | Purpose |
|---|---|---|
| 1 | **Historical Median Baseline** (`T06`) | Category/department empirical median + IQR benchmark. |
| 2 | **Conventional Tabular Regression** (`T06`) | Ridge / ElasticNet / GLM baselines with strict temporal splits. |
| 3 | **Random Forest** (`T07`) | Non-linear tabular baseline with feature-importance interpretability. |
| 4 | **XGBoost or CatBoost** (`T07`) | Gradient-boosted tabular models + quantile regression intervals (`T10`). |
| 5 | **Survival Analysis** (`T08`) | Right-censored modeling (CoxPH / Gradient Boosted Survival) for unresolved open cases (`estimated_remaining_duration`). |
| 6 | **Verified Historical Case-Based Estimates** (`T12`) | Empirical distribution from verified similar resolved cases within the same validated domain (`M11-05`). |
| 7 | **Honest Unavailable State** (`T12`, `T13`) | Mandatory fallback whenever domain support, sample threshold, or calibration validation fails. |

## 4. Proposed Prediction API Contract (`GET /api/v1/grievances/{grievance_id}/resolution-prediction`)

```json
{
  "availability_status": "UNAVAILABLE",
  "prediction_source": "NONE",
  "supported_domain": false,
  "estimated_remaining_duration": null,
  "prediction_range": null,
  "model_version": null,
  "prediction_timestamp": "2026-12-04T14:30:00Z",
  "uncertainty_info": null,
  "sla_breach_probability": null,
  "unavailable_reason": "No validated resolution-time dataset or calibrated model exists yet for domain CYBERCRIME.",
  "is_demo": false
}
```

- **`availability_status`**: `"AVAILABLE" | "LIMITED" | "UNAVAILABLE"`
- **`prediction_source`**: `"SURVIVAL_MODEL" | "GRADIENT_BOOSTED" | "HISTORICAL_MEDIAN" | "SIMILAR_CASES" | "DEMO_FIXTURE" | "NONE"`
- **`sla_breach_probability`**: Returned **only** after calibration validation (`T10`–`T11`); otherwise `null`.
- **`is_demo`**: Explicitly `true` whenever served by mock/demo fixtures (`D04`/`D08` dev mode), never disguised as live validated inference.

## 5. Independent Milestone Sequence (`T00`–`T14`)

`T00` Research question & target -> `T01` Dataset discovery -> `T02` Licensing & schema audit -> `T03` Preprocessing -> `T04` EDA -> `T05` Feature & target engineering -> `T06` Baseline models -> `T07` Advanced regression -> `T08` Survival analysis -> `T09` Model comparison -> `T10` Uncertainty & calibration -> `T11` Domain applicability validation -> `T12` Hybrid prediction engine -> `T13` API integration -> `T14` Evaluation documentation.

## 6. D05 Persistence & Contract Alignment (`grievance_lifecycle_events`)

- `D05` implements the PostgreSQL `grievance_lifecycle_events` table via `0002_core_grievance_persistence` with timestamped stage transitions, censoring indicators (`is_censored`, `censored_reason`), `data_source`, and `is_training_eligible` defaulted `false` for all synthetic fixtures.
- `GET /api/v1/grievances/{grievance_id}/resolution-prediction` returns the typed `ResolutionPredictionContract` defaulting to `availability_status: "UNAVAILABLE"` and `is_demo: true` until empirical datasets and calibrated `T00`–`T14` models are integrated.
