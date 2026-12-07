# CIPHER — T13 Coordinated API, Data, Caching & Orchestrator Contract

**Integration Branch:** `feature/case-prediction-integration`  
**OpenAPI Status:** `31` paths / `34` operations (`+1` shared-owner-approved non-operational research-preview endpoint, zero operational schema changes, zero Alembic migrations). See [T13-SHARED-CONTRACT-PROPOSAL.md](./T13-SHARED-CONTRACT-PROPOSAL.md).

---

## 1. Operational Endpoint (`GET /api/v1/grievances/{grievance_id}/resolution-prediction`)

Implemented in `backend/app/api/v1/shared/grievances.py` -> `GrievanceService.get_resolution_prediction` -> `ResolutionPredictionService.evaluate_operational`:
- **AuthZ:** Enforces session auth + `authorize_case_read` **before** causal feature extraction (`401` unauthenticated, `403` cross-domain/jurisdiction, `404` restricted case masking).
- **Contract (`ResolutionPredictionContract`):**
  - `availability_status = "UNAVAILABLE"`
  - `prediction_source = "NONE"`
  - `estimated_remaining_duration_hours = null`
  - `prediction_range_hours = null`
  - `sla_breach_probability = null` *(statutory SLA breach prediction remains `UNIMPLEMENTED`)*
  - `supported_domain`: derived from `HybridResolutionEngine` applicability gate (`False` on safeguarding/restricted/unsupported domains)
  - `model_version`: live `"2.1.1-t13-sec|cal=2.1.0-t10"` when runtime bundle is loaded, else `None`
  - `unavailable_reason`: safe operational + scrubbed gate reason (`SAFEGUARDING_DOMAIN_EXCLUDED` on restricted/safeguarding domains; never exposes `CHILD_PROTECTION`/`WOMEN_SAFETY`)
  - `is_demo`: matches record (`False` on operational records, `True` on demo fixtures)
- **Cache Headers:** Responds with `Cache-Control: no-store, private`, `Pragma: no-cache`, `Vary: Cookie`. No cross-actor persistent prediction cache is enabled; `snapshot_sha256` binds `(grievance_id, version, mode, observation_at_utc, causal inputs, provenance)`.

---

## 2. Readiness Dependency Probe (`GET /health/ready`)

- `ReadinessResponse.dependencies["resolution_prediction"]` reports sanitized `DependencyHealth(status="ok"|"unavailable", detail=...)` without exposing local filesystem paths or HMAC keys.
- Core CIPHER readiness (`db_ok and cfg_ok`) keeps functioning cleanly even when the optional ML bundle is missing, disabled, or rejected.

---

## 3. Typed Internal Orchestrator Contract (`InternalPredictionEvaluation`)

Internal backend services consume `ResolutionPredictionService` (`backend/app/services/resolution_prediction_service.py`) rather than invoking ML modules directly:
- **Inputs:** `StoredGrievance`, `GrievanceRepository` (`StoredIntakeRecord`, `GrievanceLifecycleEventRecord`, `StoredEvidenceRecord`, `StoredCaseLocationRecord`), optional `requested_mode` (`"intake" | "checkpoint"`), optional `observation_at`.
- **Outputs (`InternalPredictionEvaluation`):** `contract`, `snapshot_sha256`, `case_version`, `observation_at_utc`, `mode`, `db_retrieval_ms`, `inference_ms`, `prediction_provenance`, `model_version`, `runtime_bundle_sha256`, `calibrator_version`, `applicability_policy_version`, `audit_log_payload`.
- **Governance Guarantee:** Never mutates `priority`, `status`, `assigned_officer_id`, `sla_state`, or SLA deadlines.

---

## 4. Approved Non-Operational Research Preview Endpoint (`GET /api/v1/grievances/{grievance_id}/resolution-prediction/research-preview`)

Implemented in `backend/app/api/v1/shared/grievances.py` -> `GrievanceService.get_resolution_prediction_research_preview` -> `ResolutionPredictionService.build_authorized_research_preview_contract`:
- **Environment & Toggle Gate:** Fails closed (`404 RESEARCH_PREVIEW_NOT_FOUND` + `RESEARCH_PREVIEW_ACCESSED` `DENIED` audit) outside `env in {"development", "test"}` or when `research_preview_enabled=False`. `Settings` validator forbids `research_preview_enabled=True` in `staging`/`production`.
- **RBAC + Masking + Provenance:** Enforces `authorize_case_read` (`401`/`403`/`404` masking preserved) -> explicit `actor.permissions.can_view_research_preview` (`403 RESEARCH_PREVIEW_FORBIDDEN`, `can_view_cases` alone insufficient) -> `item.is_demo is True` & trusted `demo_provenance in {"CIPHER_D05_DEV_FIXTURE", "CIPHER_D05_DEV_SEED", "CIPHER_SYNTHETIC_V2", "CIPHER_B01_DEV_FIXTURE"}` (`403 OPERATIONAL_CASE_FORBIDDEN`).
- **Context-Bound HMAC Token:** Mints server-only short-lived (`ttl_seconds=60`) `ResearchPreviewAuthorization` bound to `(environment, grievance_id, snapshot_sha256, operation="research_preview")` and never exposes secrets to browser or logs.
- **Strict Response (`ResearchPreviewContract`, `extra="forbid"`, `allow_inf_nan=False`):**
  - Full IEEE-754 float64 precision (`|S_all + sum F_k - 1.0| <= 1e-10` post-HTTP serialization), zero `NaN`/`Infinity`.
  - Explicitly separates `cause_specific_survival_probs`, `overall_event_free_survival`, 4 competing-risk CIF maps (`substantive_resolution_cif`, `duplicate_closure_cif`, `withdrawal_cif`, `transfer_cif`), `synthetic_aalen_johansen_cif`, `cause_specific_quantiles` vs `observable_cif_quantiles`, and `uncertainty_intervals` (`formal_finite_sample_guarantee=False`).
  - Always preserves `authorized_for_operational_use=False`, `sla_breach_probability=None`, `statutory_sla_breach_prediction="UNIMPLEMENTED"`, and `Cache-Control: no-store, private`.
