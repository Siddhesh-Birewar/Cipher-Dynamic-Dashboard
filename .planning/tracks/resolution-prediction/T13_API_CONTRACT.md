# CIPHER — T13 Coordinated API, Data, Caching & Orchestrator Contract

**Integration Branch:** `feature/case-prediction-integration`  
**OpenAPI Status:** `30` paths / `33` operations preserved (`0` unapproved API contract changes). See [T13-SHARED-CONTRACT-PROPOSAL.md](./T13-SHARED-CONTRACT-PROPOSAL.md) for the pending additive `/research-preview` contract.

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

## 4. Proposed Research Preview Endpoint (Pending Approval)

`GET /api/v1/grievances/{grievance_id}/resolution-prediction/research-preview` remains documented in [T13-SHARED-CONTRACT-PROPOSAL.md](./T13-SHARED-CONTRACT-PROPOSAL.md) and implemented only internally via `ResolutionPredictionService.evaluate_authorized_synthetic_preview(...)` (non-prod only, requires `research_preview_enabled=True` & `is_demo=True`, blocked in `staging`/`production` at `Settings` validation).
