# CIPHER — T13 Security & Authorization Report (`feature/case-prediction-integration`)

**Runtime Security Module:** `T13_RUNTIME_SECURITY_VERSION = "2.1.1-t13-sec"`  
**Integration Security Scope:** FastAPI configuration validation, artifact integrity verification, RBAC/ABAC enforcement, causal intake safety, and online dependency isolation.

---

## 1. Verified Security Controls

| Control Area | Implemented Enforcement | Verified Test Coverage |
| --- | --- | --- |
| **Offline Dependency Exclusion** | Backend `.venv` adds only `numpy==2.5.5`; startup & inference import zero `scipy`, `sklearn`, `pyarrow`, `xgboost`, `joblib`, or `dill` (`assert_safe_runtime_imports`). | `test_runtime_lifecycle_readiness_and_zero_offline_imports` |
| **Independent Trusted Digest Pin** | External `trusted_release_v2_1_t13.json` verified against independent pin file `scripts/resolution_prediction_release_pin.json` (`CIPHER_RESOLUTION_PREDICTION_EXPECTED_RELEASE_SHA256`), strictly outside `bundle_dir`. | `test_missing_or_tampered_bundle_degrades_gracefully` |
| **Fail-Closed Operational Mode** | `GET /api/v1/grievances/{id}/resolution-prediction` runs `include_research_diagnostics=False`, suppresses ETAs/ranges/breach probs, sets `Cache-Control: no-store, private`. | `test_operational_endpoint_suppression_authz_safeguarding_and_headers` |
| **RBAC / ABAC & Restricted 404 Masking** | `authorize_case_read` runs before causal extraction (`401` unauthenticated, `403` cross-domain, `404` masked restricted). Cleared officers receive `SAFEGUARDING_DOMAIN_EXCLUDED` without `CHILD_PROTECTION`/`WOMEN_SAFETY`. | `test_operational_endpoint_suppression_authz_safeguarding_and_headers` + live browser verification on `CIP-DEMO-2026-0092` |
| **Production Preview & HMAC Secret Isolation** | `Settings.validate_auth_mode_security` raises `ValueError` if `research_preview_enabled=True` in `staging`/`production`; `research_preview_hmac_secret` has `repr=False`, is never exposed to frontend/logs, and `evaluate_authorized_synthetic_preview` rejects `is_demo=False` records. | `test_test_path_rejection_and_production_preview_block`, `test_authorized_synthetic_preview_adapter_conservation_and_horizons` |
| **Causal `t0` Invariance & Evidence Timing** | Refuses mutable post-intake reconstruction (`CAUSAL_ORIGINAL_INTAKE_SNAPSHOT_MUTATED` / `CAUSAL_PRIORITY_OR_SEVERITY_MUTATED`), ignores `item.evidence_count`, filters evidence strictly by `uploaded_at <= obs_at` & quarantine/availability status, and abstains cleanly when intake record missing. | `test_causal_adapter_intake_invariance_evidence_timing_and_version_bump` |
| **Research Preview RBAC, Provenance & Context-Bound HMAC** | `GET /resolution-prediction/research-preview` enforces `env in {"development", "test"}` + `research_preview_enabled` (`404` otherwise), `authorize_case_read` (`404` restricted masking), explicit `can_view_research_preview` permission (`403` for auditors/officers), trusted `demo_provenance` (`403` on operational/`is_demo=False` records), `RESEARCH_PREVIEW_ACCESSED` audit events, `Cache-Control: no-store, private`, and short-lived (`ttl_seconds=60`) `(grievance_id, snapshot_sha256)`-bound HMAC tokens (`extra="forbid"`, `allow_inf_nan=False`). | `test_research_preview_disabled_by_default_and_forbidden_in_prod`, `test_research_preview_rbac_auditor_and_officer_denied`, `test_research_preview_case_isolation_provenance_and_tamper_guards`, `test_research_preview_schema_strictness_terminal_and_cache_headers` |
| **TEST Split Block** | Paths matching `test_*.parquet` or `*_test_*` fail closed at initialization & inference without touching sealed `TEST`. | `test_test_path_rejection_and_production_preview_block` |
