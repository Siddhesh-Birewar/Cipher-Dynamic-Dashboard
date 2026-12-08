# CIPHER Case Analytics Specification (`M20`)

**Endpoint:** `GET /api/v1/grievances/{grievance_id}/analytics`
**Headers:** `Cache-Control: no-store, private`, `Pragma: no-cache`, `Vary: Cookie`
**Service:** `backend/app/services/analytics_service.py` (`CaseAnalyticsService`)

## 1. Honest Separation of Concerns
- **ML Prediction Boundary:** `ml_prediction_status` is always `"UNAVAILABLE"` on operational analytics (`CASE-M12-04` remains `BLOCKED`). T13 synthetic research preview outputs are never blended into operational metrics or risk rules.
- **Completeness vs. Investigation Progress:** Completeness evaluates populated applicable data fields across case configuration, intake, location, and operational records. Workflow progress evaluates B07 stages, tasks, checkpoints, and communications. Incomplete data does not falsely depress workflow progress or vice versa.

## 2. Dynamic Completeness Rules
- **Included (`counts_toward_denominator=True`):** Currently visible, authorized fields marked `"POPULATED"` or `"MISSING"`.
- **Excluded (`counts_toward_denominator=False`):**
  - `"NOT_APPLICABLE"`: Conditionally hidden fields, anonymous intake identity fields (no penalty for anonymous reporting), or physical coordinates on online-only cases.
  - `"RESTRICTED"`: Sensitive fields outside caller clearance.
  - `"UNAVAILABLE"`: Missing legacy intake/location/AI records.

## 3. Timezone-Aware Duration & Reopening Analytics
- All timestamps normalize via `_ensure_utc` to UTC before arithmetic.
- Missing milestone timestamps (`first_assigned_at`, `first_resolved_at`, `verified_closed_at`) are listed explicitly in `missing_timestamp_fields` and never fabricated.
- Overlapping intervals within a lifecycle status are merged (`_merge_intervals`) so retries/re-entries do not double-count.
- Negative duration differences clamp to `0.0` hours and set `clock_anomaly_detected=True` with explicit explanatory `clock_anomaly_notes`.
- Reopenings are counted from `REOPENED` lifecycle transitions and `reopened_at`.

## 4. 10 Deterministic Risk / Attention Indicators
All 10 indicators emit `is_statistical_prediction: false` with rule rationale, threshold, and observed value:
1. `RISK_SLA_PRESSURE`
2. `RISK_EMERGENCY_PRIORITY`
3. `RISK_UNASSIGNED_ACTIVE`
4. `RISK_OVERDUE_TASKS`
5. `RISK_REOPENED_CASE`
6. `RISK_ESCALATION_OPEN`
7. `RISK_CITIZEN_RESPONSE_PENDING`
8. `RISK_DUPLICATE_OR_CLUSTER`
9. `RISK_EVIDENCE_QUARANTINE_OR_MISSING`
10. `RISK_LOW_COMPLETENESS_OR_CLOCK_ANOMALY`
