# CIPHER — T13 Coordinated API, Data & Lifecycle Cache Contract

**Target Branch Readiness:** Coordinated merge of `origin/feature/case-dashboard` (`bf4be17`) + `feature/resolution-prediction-v2` (pending shared-contract sign-off)  
**Operational Mode Policy:** Strictly `UNAVAILABLE` for all operational grievances until genuine prospective real-world validation & T14 sealed TEST sign-off.

---

## 1. Operational Prediction Contract (`ResolutionPredictionContract` — Unchanged Behavior)

Operational endpoints (`GET /api/v1/grievances/{id}` / resolution-prediction contract builder) MUST preserve:
- `availability_status: "UNAVAILABLE"` (`Literal["UNAVAILABLE"]` enforced by `OperationalContractOutput`)
- `prediction_source: "NONE"`
- `estimated_remaining_duration_hours: null`
- `prediction_range_hours: null`
- `sla_breach_probability: null` (`statutory_sla_breach_prediction = "UNIMPLEMENTED"` until T14+ verified statutory SLA benchmarks)
- `supported_domain: bool` (reflects domain eligibility without leaking restricted/safeguarding domain labels)
- `unavailable_reason`: canonical reason code (`OPERATIONAL_PREDICTIONS_DISABLED_PENDING_EMPIRICAL_VALIDATION|GATE_UNAVAILABLE:SAFEGUARDING_DOMAIN_EXCLUDED` on restricted/safeguarding records — zero raw `CHILD_PROTECTION` / `WOMEN_SAFETY` leak in operational messages)
- `research_diagnostics`: always `None` / omitted on operational calls (`include_research_diagnostics=False` default).

---

## 2. Proposed Isolated Research-Preview Contract (`dev` / `test` / `research_sandbox` Only)

Pending shared OpenAPI sign-off after merging `bf4be17`, a separate server-guarded research-preview endpoint (e.g., `POST /api/v1/resolution-prediction/research-preview`) or strictly gated non-operational panel may surface `ResearchInferencePayload` **only when all of the following hold**:
1. Non-production environment (`environment in {"dev", "test", "research_sandbox"}` — strictly forbidden in `prod`).
2. Caller holds server-side research/demo inspection permission (RBAC + case ABAC already verified before feature extraction).
3. Request carries `record_provenance == "SYNTHETIC_DEMO"` or `"RESEARCH_EVALUATION"` (`"OPERATIONAL"` raises `OperationalAuthorizationError`).
4. Backend mints short-lived server `ResearchPreviewAuthorization` signed via HMAC-SHA256 (`CIPHER_RESEARCH_PREVIEW_HMAC_SECRET`, `mint_server_research_authorization`), never accepted from unsigned client query/body parameters.

### Estimand Separation Inside `ResearchInferencePayload`

Every research response enforces explicit separation so UI tabs never conflate estimands:
- **`cause_specific_survival_probs` (`S(t | X)`)**: Counterfactual cause-specific survival assuming competing events did not remove the case (`SUBSTANTIVE_VERIFIED_RESOLUTION` under LogNormal/LogLogistic AFT). Not an observable closure probability.
- **`competing_risk_overall_survival` & `competing_risk_cif_by_cause` (`F_k(t | X)`)**: Subdistribution / cause-specific cumulative incidence across `(SUBSTANTIVE_VERIFIED_RESOLUTION, DUPLICATE_CLOSURE, CITIZEN_WITHDRAWAL, JURISDICTION_TRANSFER)`, conserving `S_all(t) + sum_k F_k(t) = 1.0` (`max error <= 1e-10`).
- **`empirical_aj_cif_substantive`**: TRAIN Aalen-Johansen stratum curve (`StratumCurveRecord`), labeled `provenance.source_type = "SYNTHETIC_CALIBRATED_V2"`, `is_synthetic = true`, `is_demo = false`, `is_training_eligible_operational = false`.
- **`uncertainty_intervals`**: Horizon-capped `p25_p75` / `p10_p90` (`QuantileIntervalResult`) with `formal_finite_sample_guarantee = false`, `null`/`available=false` whenever `CYBERCRIME` 720h, fallback stratum, `ESS < 50` checkpoint cohort, or exceeding `DOMAIN_FOLLOWUP_CEILING_HOURS - elapsed_at_observation_hours`.

---

## 3. Causal `t0` Landmark, Caching & Orchestrator Boundaries

- **Single Canonical Orchestrator Output (`HybridPredictionResult`):** Upstream backend orchestrators call `HybridResolutionEngine.predict_single` / `predict_batch` only after RBAC/ABAC authorization and causal `t = 0` evidence snapshot isolation (no post-`t0` evidence or clarifying notes read into `intake` mode; `checkpoint` mode requires exact `elapsed_at_observation_hours > 0`, `stage_count_at_observation >= 1`, `evidence_supplemented_by_t0`, `clarifications_requested_by_t0`).
- **Forbidden Training/Target Fields Rejected:** Any payload containing keys in `FORBIDDEN_TRAINING_FEATURE_NAMES` (e.g., `observed_duration_hours`, `resolved_at`, `sla_breached`, `split`) or checkpoint keys in `intake` mode raises `LeakageViolationError`.
- **Caching & Invalidation Keys:** Cache entries (when enabled post-merge) MUST key by `(grievance_id, mode, model_version, bundle_sha256, evidence_count_at_t0, clarifications_count_at_t0, record_provenance)` so new evidence supplements or bundle reloads invalidate stale checkpoint summaries without recomputing untouched rows.
- **CPU / Threading Bound:** Verified `0.569 ms` (`intake` p50) and `0.563 ms` (`checkpoint` p50) single-row authorized latency (`0.143 ms` operational early abstention p50), safe for bounded FastAPI worker pools (`runtime_engine.py` uses immutable precompiled read-only NumPy coefficient views, `concurrency_4_workers_exact_match = true`).
