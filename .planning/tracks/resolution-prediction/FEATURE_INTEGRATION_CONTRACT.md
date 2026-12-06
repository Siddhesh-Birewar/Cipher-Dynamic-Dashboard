# CIPHER Resolution Prediction V2 — Train/Inference Feature Integration Contract (`T05` $\to$ `T13`)

This contract defines the exact runtime interface between [`ml/resolution_prediction/features.py`](../../../ml/resolution_prediction/features.py) and the CIPHER backend/dashboard architecture inspected read-only on `origin/feature/case-dashboard`, without modifying dashboard files before `T13`.

## 1. Upstream Module Contracts & Field Origins

| Input Group | Raw Model Field | Upstream CIPHER Source | Causal / Adapter Constraint (`T13`) |
|---|---|---|---|
| **Core Taxonomy** | `domain_id`, `workspace_id`, `category_id` | `GrievanceModel.domain_id`, `.workspace_id`, `.category_id` (classifier / triage output) | Available directly on `GrievanceModel`. Unseen codes route to `__UNKNOWN__` and set `is_supported_for_prediction=False`. |
| **Sub-Cohort Tag** | `sub_cohort_tag` | Classifier / taxonomy rule (`SENIOR_CITIZENS`, `STANDARD`, `null`) | **Adapter required:** `GrievanceModel` has no `sub_cohort_tag` column; `T13` backend adapter derives it from `category_id == "SENIOR_CITIZENS"` / domain rules or passes `None`. |
| **Severity** | `severity_tier` | `GrievanceModel.severity` | Direct string map (`LOW`, `MEDIUM`, `HIGH`, `CRITICAL`, `UNKNOWN`). |
| **Intake Channel** | `intake_channel` | `GrievanceModel.intake_channel` (`String(80)`) | Canonical alias normalization (`"Web Portal"` / `"PORTAL"` $\to$ `"PORTAL"`, `"1930"` $\to$ `"HELPLINE_1930"`, `"112"` $\to$ `"HELPLINE_112"`, etc.) runs identically in training & inference inside `LifecycleFeatureTransformer`. |
| **Location & Tier** | `jurisdiction_tier`, `resolved_state`, `prior_resolution_basis` | `CaseLocationRecordModel` (`state_or_ut`, `city_or_tehsil`, `jurisdiction_type`, `is_online_only`) + `resolve_location_and_priors()` | **Adapter + Server Lookup required:** `T13` adapter maps `CaseLocationRecordModel.jurisdiction_type` to `METRO_CITY` / `STATE_UT` and resolves city/state macro priors strictly server-side using the `T02` canonical alias map (`normalized_location_key` is never sent into the vector). |
| **Macro Priors** | `police_pendency_prior_pct`, `recovery_rate_prior_pct` | Server-side lookup in `VersionedBenchmarkRegistry` (via `resolved_state` / `city_or_tehsil`) | Missing/structurally inapplicable priors (e.g., `CHILD_PROTECTION` POCSO pendency, non-financial `recovery_rate_prior_pct`) must be passed as `None` (never client-supplied or zero-filled). `court_pendency_prior_pct` is **never** included. |
| **Intake Evidence** | `has_initial_evidence` | `EvidenceAttachment` rows | **Causal Query Required (`CRITICAL`):** `GrievanceModel.evidence_count` is mutable across lifecycle updates and **must NOT be used for `t0=0` intake inference**. Query `EXISTS (EvidenceAttachment WHERE grievance_id = :id AND created_at <= submitted_at)`. |
| **Checkpoint State** | `elapsed_at_observation_hours`, `stage_count_at_observation`, `evidence_supplemented_by_t0`, `clarifications_requested_by_t0` | `GrievanceModel.submitted_at`, `GrievanceLifecycleEventModel`, `EvidenceAttachment`, `CaseTimelineEvent` | Computed strictly causal up to `t0 = now_utc`: `elapsed > 0`, `stage_count >= 1` (`occurred_at <= t0`), `evidence_supplemented_by_t0` (`submitted_at < created_at <= t0`), `clarifications_requested_by_t0` (`created_at <= t0`). |
| **Access Control** | `is_restricted` | `GrievanceModel.is_restricted` | Enforced in API RBAC before invoking inference; **strictly dropped** by `LifecycleFeatureTransformer` so model scores never leak access flags. |

## 2. Prediction Availability & Abstention Bridge (`ResolutionPredictionContract`)

Every call to `LifecycleFeatureTransformer.transform_single(payload)` returns `(vector, PredictionFeatureDiagnostics)`:
- If `diagnostics.is_supported_for_prediction` is `False` (including `CHILD_PROTECTION` $\to$ `SAFEGUARDING_UNVALIDATED_PENDING_T11`, unseen `domain_id` / `workspace_id` / `category_id`, or unrecognized `intake_channel`), the `T13` orchestrator **must gate `ResolutionPredictionContract`** cleanly:
  - `availability_status = "UNAVAILABLE"`
  - `supported_domain = False`
  - `prediction_source = "NONE"`
  - `estimated_remaining_duration_hours = None`
- Missing geography or missing macro priors keep `is_supported_for_prediction = True` while setting explicit missingness flags (`resolved_state_is_missing`, `police_pendency_prior_is_missing`, `recovery_rate_prior_is_missing`), enabling graceful fallback without silent errors.
- Target, censoring, latent truth, and future checkpoint fields raise `LeakageViolationError` immediately if injected into live inference payloads (`strict_input_only=True`).
