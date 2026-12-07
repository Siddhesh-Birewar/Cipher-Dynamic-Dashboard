# CIPHER — T13 Shared API Contract & Governance Proposal

**Integration Branch:** `feature/case-prediction-integration`  
**Approval Status:** **APPROVED FOR IMPLEMENTATION (Limited Research-Preview Scope)**  
**Shared-Owner Approval Evidence:**
- **Siddhesh Birewar** — Dashboard B and ML owner *(Explicit approval recorded per `AGENTS.md` / `CONTRIBUTING.md`)*
- **Swaroop Maluskar** — Dashboard A and shared platform owner *(Explicit approval recorded per `AGENTS.md` / `CONTRIBUTING.md`)*
- **Contract Scope Preserved:** Adds strictly `1` non-operational endpoint (`GET /api/v1/grievances/{grievance_id}/resolution-prediction/research-preview`) -> `shared/openapi/openapi.json` (`31` paths / `34` operations) & `frontend/src/shared/api/types.generated.ts`; `0` Alembic migrations (`0006_case_location_intelligence` preserved, `B05` untouched); operational `/resolution-prediction` remains `UNAVAILABLE` and `sla_breach_probability = null`.

---

## 1. What Is Already Integrated Within Approved Boundaries

1. **Existing Operational Endpoint (`GET /api/v1/grievances/{grievance_id}/resolution-prediction`):**
   - Preserves the approved `ResolutionPredictionContract` schema identically (`0` OpenAPI schema breaks).
   - Wired to `ResolutionPredictionService.evaluate_operational(...)` backed by `HybridResolutionEngine` (`2.1.1-t13-sec`) and strict `t0` causal extraction (`backend/app/services/resolution_prediction_service.py`).
   - Enforces `authorize_case_read` before feature extraction, `404` masking on unauthorized restricted cases, scrubbed `SAFEGUARDING_DOMAIN_EXCLUDED` on cleared restricted domains, `Cache-Control: no-store, private`, and `availability_status = "UNAVAILABLE"` / `prediction_source = "NONE"` / `estimated_remaining_duration_hours = null` / `prediction_range_hours = null` / `sla_breach_probability = null`.
2. **Lifecycle & Readiness (`GET /health/ready`):**
   - Adds optional `"resolution_prediction"` key inside `ReadinessResponse.dependencies` (`dict[str, DependencyHealth]`), degrading cleanly without blocking core CIPHER operation when artifacts are absent or invalid.
3. **Frontend Case Dashboard `Prediction & SLA` Tab:**
   - Displays live `ResolutionPredictionContract` fields (`model_version`, `supported_domain`, `prediction_timestamp`, `unavailable_reason`, `uncertainty_info`), loading & retryable error states, and strict `M12` policy SLA vs `M11` statistical prediction separation (`sla_breach_probability = null` / `UNIMPLEMENTED`).

---

## 2. Proposed Additive Shared API Extension (Blocked Until Coordinated Approval)

To surface non-operational synthetic survival, competing-risk CIF curves, and model-specific uncertainty intervals (`Section 10` & `Section 11`) in the UI **without** polluting `ResolutionPredictionContract`, this proposal requests shared review for **one additive research-only endpoint** on `dev`/`test`/`research_sandbox` environments only:

### Proposed Operation (`+1` Path, Disabled & `404` in `staging`/`production`)

- **Method & Path:** `GET /api/v1/grievances/{grievance_id}/resolution-prediction/research-preview`
- **Gating Requirements:**
  1. Returns `404` unless `settings.env in {"development", "test"}` and `settings.research_preview_enabled is True`.
  2. Requires active session + `authorize_case_read`, and rejects any record where `is_demo == False` (`OPERATIONAL` case -> `403 FORBIDDEN`).
  3. Server mints short-lived HMAC-SHA256 `ResearchPreviewAuthorization` internally via `CIPHER_RESEARCH_PREVIEW_HMAC_SECRET` (never exposed to browser, query params, or logs).
  4. Never overrides operational status (`ResolutionPredictionContract` stays `UNAVAILABLE`).
  5. Emits `Cache-Control: no-store, private` and `authorized_for_operational_use: Literal[False] = False`.
- **Proposed Response Fields (`ResearchPreviewContract`, `extra="forbid"`):**
  - `grievance_id`, `mode` (`"intake" | "checkpoint"`), `authorized_for_operational_use: false`, `estimand_notice`
  - `provenance`: `is_synthetic: true`, `is_demo: false`, `is_training_eligible_operational: false`, `source_type: "SYNTHETIC_CALIBRATED_V2"`, `fallback_origin`, `stratum_key`
  - `max_supported_horizon_hours`, `supported_horizon_hours` (`24`, `72`, `168`, `720` subject to domain/landmark gates; `2160` always excluded)
  - `cause_specific_survival_probs`: `S(t | X)` counterfactually separated from CIF
  - `competing_risk_overall_survival` & `competing_risk_cif_by_cause`: `S_all(t) + sum_k F_k(t) = 1.0`
  - `empirical_aj_cif_substantive` (synthetic TRAIN Aalen-Johansen curve, never labeled real-world police history)
  - `uncertainty_intervals`: `p25-p75`, `p10-p90` (`calibrator_method`, `formal_finite_sample_guarantee: false`, explicit suppression reasons when `ESS < 50` or capped)

---

## 3. Typed Internal Service & Orchestrator Boundary (`Section 14`)

Internal callers inside the backend MUST consume `InternalPredictionEvaluation` (`backend/app/services/resolution_prediction_service.py`) rather than invoking `HybridResolutionEngine` directly:
- **Inputs:** `StoredGrievance` (`grievance_id`, `version`), `GrievanceRepository` (causal `StoredIntakeRecord`, `GrievanceLifecycleEventRecord`, `StoredEvidenceRecord`, `StoredCaseLocationRecord`), `requested_mode`, `observation_at`.
- **Outputs:** `contract`, `snapshot_sha256`, `case_version`, `observation_at_utc`, `mode`, `db_retrieval_ms`, `inference_ms`, `prediction_provenance`, `model_version`, `runtime_bundle_sha256`, `calibrator_version`, `applicability_policy_version`, `audit_log_payload`.
- **Non-Automation Invariant:** Advisory/unavailable contract outputs NEVER mutate grievance `priority`, `status`, `assigned_officer_id`, `sla_state`, or deterministic SLA deadlines.
- **No Unapproved Migrations:** Operational & internal prediction integration requires **0 Alembic migrations**; if future `B06` persistence is proposed, it must strictly follow `B05` (`0007_case_historical_duplicates`) -> `0008_*` under separate approval.
