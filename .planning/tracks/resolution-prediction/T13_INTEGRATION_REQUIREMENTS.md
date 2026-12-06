# T13 Dashboard & Backend Integration Requirements (`ml` $\to$ `backend` / `frontend`)

- **Purpose:** Exact adapter and UI contract checklist required for **`T13`** (`GET /api/v1/grievances/{id}/resolution-prediction`) on coordinated integration branches without modifying frozen `T05`–`T12` ML code or violating causal/safeguarding guarantees.
- **Hard Operational Rule for `T13`:** Even once wired in backend/frontend during `T13`, operational predictions MUST stay `availability_status: "UNAVAILABLE"` (`is_demo: false`, `sla_breach_probability: null`, `estimated_remaining_duration_hours: null`) unless explicit authorized preview/sandbox flags are isolated cleanly from operational claims.

---

## 1. Backend Data Adapter Mapping (`T13` Service Layer)

The backend adapter (`backend/app/services/resolution_prediction_service.py`) must extract inputs **strictly causal as of `now_utc`** from CIPHER ORM tables (never trusting client-supplied macro priors or mutable total counters):

| Engine Input (`ApplicabilityInput`) | CIPHER ORM Source | Mandatory Adapter Invariant |
|---|---|---|
| `mode` | Case observation context | `"intake"` only when building `t=0` registration snapshot; `"checkpoint"` when `elapsed_at_observation_hours > 0`. |
| `domain_id`, `workspace_id`, `category_id` | `GrievanceModel` | Exact canonical string codes; unknown strings route cleanly to `UNAVAILABLE`. |
| `sub_cohort_tag` | Derive from `category_id` / rule | Map `"SENIOR_CITIZENS"` -> `"SENIOR_CITIZENS"`, else `None`. |
| `severity_tier` | `GrievanceModel.severity` | Direct enum mapping (`LOW`, `MEDIUM`, `HIGH`, `CRITICAL`, `UNKNOWN`). |
| `jurisdiction_tier`, `resolved_state`, `prior_resolution_basis`, `police_pendency_prior_pct`, `recovery_rate_prior_pct` | `CaseLocationRecordModel` + server-side `VersionedBenchmarkRegistry` lookup | **Never client-supplied.** Use `T02` canonical city aliases; pass `None` when structurally inapplicable (`GENERAL_GRIEVANCES` `recovery_rate_prior_pct = None`; restricted domains priors = `None`). |
| `has_initial_evidence` | `EvidenceAttachment` | **CRITICAL Causal Query:** Query `EXISTS (EvidenceAttachment WHERE grievance_id = :id AND created_at <= grievance.submitted_at)`. **Never** use mutable `GrievanceModel.evidence_count`. |
| `elapsed_at_observation_hours`, `stage_count_at_observation`, `evidence_supplemented_by_t0`, `clarifications_requested_by_t0` | `submitted_at`, `GrievanceLifecycleEventModel`, `EvidenceAttachment`, `CaseTimelineEvent` | Filtered strictly `<= now_utc`; **never** populated in `"intake"` mode (`None`). |
| `case_status`, `is_terminal` | `GrievanceModel.status` | Pass current status so terminal cases deterministically abstain (`TERMINAL_CASE_NO_REMAINING_DURATION`). |
| `is_restricted` | `GrievanceModel.is_restricted` | Enforced via RBAC **before** calling `HybridResolutionEngine`; **never** passed into feature vectors. |

---

## 2. `ResolutionPredictionContract` & Dashboard UI Rules (`T13`)

1. **Contract Population (`backend/app/schemas/config_engine.py`):**
   - Preserve all existing fields of `ResolutionPredictionContract` (`availability_status="UNAVAILABLE"`, `prediction_source="NONE"`, `sla_breach_probability=None`, `unavailable_reason`, `is_demo=False`).
   - Do **not** conflate statutory SLA countdown widgets (deterministic policy rules) with ML resolution estimates.
2. **Frontend Display Guardrails:**
   - Render an honest **Unavailable / Research-Gated Banner** displaying `unavailable_reason` whenever `availability_status == "UNAVAILABLE"`.
   - Never fabricate or display `p90` / `2160h` / `CYBERCRIME 720h` estimates or numerical `sla_breach_probability`.
   - Preserve restricted-case redaction and RBAC separation identically to `B00`–`B05`.
3. **Startup Lifecycle & Memory Budget:**
   - Load `HybridResolutionEngine.from_bundle_dir()` once as a singleton in FastAPI `lifespan` (`11.83 ms` cold load, `1.50 MB` pure JSON artifact, zero `.pkl`/`.joblib` memory overhead, thread-safe read-only NumPy buffers).
