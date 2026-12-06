# T13 Execution Plan — Coordinated Platform `ResolutionPredictionContract` Integration

- **Prerequisite Milestone:** `T12` (`2.1.0-t12` portable runtime bundle & `HybridResolutionEngine`)
- **Objective:** Implement the backend read-only prediction adapter and API endpoint wiring for `GET /api/v1/grievances/{id}/resolution-prediction` (`ResolutionPredictionContract`) + frontend honest availability/abstention UX following `T13_INTEGRATION_REQUIREMENTS.md`.
- **Boundary Constraints:**
  - Keep `TEST` strictly sealed until `T14` (`EVALUATION_PROTOCOL` final execution).
  - Keep `operational_predictions_enabled = False` (`availability_status: "UNAVAILABLE"`, `sla_breach_probability: null`) until `T14` + real operational validation authorization.
  - Preserve `data-and-lifecycle/`, frozen taxonomy, and `v2`/`v2_1` datasets untouched.

---

## 1. Planned Scope & Gates (`T13`)

1. **Backend Causal Feature Adapter & Engine Singleton (`backend/`):**
   - Load `HybridResolutionEngine.from_bundle_dir()` in FastAPI lifespan (`~12 ms`, `1.5 MB` JSON).
   - Map `GrievanceModel`, `CaseLocationRecordModel`, causal `EvidenceAttachment` (`created_at <= submitted_at` only at intake), and `GrievanceLifecycleEventModel` cleanly to `ApplicabilityInput` while strictly enforcing RBAC (`is_restricted`) before engine calls.
   - Return `ResolutionPredictionContract` with `availability_status="UNAVAILABLE"`, `prediction_source="NONE"`, `sla_breach_probability=None`, structured `unavailable_reason`, and `is_demo=False`.
2. **Frontend Availability & Restraint UI (`frontend/`):**
   - Display transparent unavailability/pending-validation messaging without conflating deterministic statutory SLA timers or fabricated duration bounds.
   - Keep restricted-case redaction and existing B00–B05 UI invariants intact.
3. **End-to-End Integration Verification (`T13`):**
   - Verify FastAPI schema compatibility, causal `t=0` evidence query invariance, restricted/safeguarding RBAC + `UNAVAILABLE` enforcement, and zero operational bypass across API + browser tests before preparing `T14`.
