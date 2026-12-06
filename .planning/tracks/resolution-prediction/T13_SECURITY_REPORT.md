# CIPHER — T13 Security & Authorization Report (`2.1.1-t13-sec`)

**Module Version:** `T13_RUNTIME_SECURITY_VERSION = "2.1.1-t13-sec"` (`ml/resolution_prediction/runtime_engine.py`, `runtime_transforms.py`, `applicability.py`)  
**Status:** Verified via automated security test suite (`tests/test_t13_runtime_security.py`). FastAPI endpoint wiring remains pending cross-branch merge with `origin/feature/case-dashboard` (`bf4be17`).

---

## 1. Runtime Security Hardening Implemented & Verified (`Section 2.A–2.H`)

| ID | Control / Vulnerability Mitigated | Implemented Mechanism | Verified Behavior |
| --- | --- | --- | --- |
| **2.A** | Fail-closed diagnostic exposure | `HybridResolutionEngine.predict_batch` & `predict_single` default to `include_research_diagnostics: bool = False`. | Returns `research_diagnostics = None` and strict `UNAVAILABLE` `OperationalContractOutput` by default. |
| **2.B** | Unauthorized diagnostic bypass | Requires server-minted `ResearchPreviewAuthorization` signed with HMAC-SHA256 (`mint_server_research_authorization`, `verify_server_research_authorization`, constant-time `hmac.compare_digest`, rejects `environment == "prod"`). | Unsigned `None`, client-forged token, wrong HMAC key, or tampered signature raises `OperationalAuthorizationError`. |
| **2.C** | Operational vs synthetic data confusion | Added fail-closed `record_provenance: Literal["OPERATIONAL", "SYNTHETIC_DEMO", "RESEARCH_EVALUATION"] = "OPERATIONAL"` on `ApplicabilityInput`; `allow_operational_override=True` blocked. | Requesting `include_research_diagnostics=True` on any `"OPERATIONAL"` record or passing `allow_operational_override=True` raises `OperationalAuthorizationError`. |
| **2.D** | Safeguarding / restricted domain leakage | `OperationalContractOutput.unavailable_reason` scrubs raw domain (`CHILD_PROTECTION` / `WOMEN_SAFETY`) to `"SAFEGUARDING_DOMAIN_EXCLUDED"`; `supported_domain` stays `False`. | Verified `CHILD_PROTECTION` is absent from operational `unavailable_reason` and `research_diagnostics is None`. |
| **2.E** | Operational log PII & research leakage | `sanitize_operational_log_record(result)` outputs strictly `{grievance_id, mode, availability_status, prediction_source, supported_domain, model_version, unavailable_reason}`. | Zero narrative text, zero survival quantiles, zero safeguarding categories logged. |
| **2.F** | Co-located bundle + checksum tamper risk | `export_trusted_release_metadata(..., output_release_path=...)` refuses to write inside `bundle_dir`; `from_bundle_dir(..., trusted_release_path=..., require_trusted_release=True)` checks external `bundle_file_sha256`, `bundle_sha256`, `runtime_version`, and `operational_predictions_enabled is False`. | Tampering external hash or attempting to set `operational_predictions_enabled: true` raises `RuntimeBundleError` / `OperationalAuthorizationError`. |
| **2.G** | JSON parser ambiguity & unsafe artifact paths | `_strict_json_loads` uses `object_pairs_hook=_reject_duplicate_keys` and `parse_constant=_reject_non_finite_constant`; `_validate_safe_bundle_dir` rejects `..`, root escapes (`allowed_root`), TEST split paths, and `{.pkl, .pickle, .joblib, .dill, .cbm, .parquet}` files. | Duplicate keys, `NaN`, `Infinity`, path traversal, and unsafe artifact extensions all raise `RuntimeBundleError`. |
| **2.H** | Heavy offline dependency & pickle isolation | Extracted lightweight `ml/resolution_prediction/runtime_transforms.py` (`RuntimeFeatureTransformer`, `StratumCurveRecord`, `lookup_stratum_curve`, `CAUSE_CODE_TO_NAME`); moved `pyarrow` / `baselines` imports inside offline audit functions in `applicability.py`; replaced SciPy `ndtr`/`norm.ppf` with pure-stdlib `_ndtr_array` / `_norm_ppf_scalar`. | Clean subprocess test importing `HybridResolutionEngine`, loading bundle with external release verification, and executing inference passes `assert_safe_runtime_imports(('scipy', 'sklearn', 'pyarrow', 'joblib', 'xgboost', 'dill'))` with 0 heavy modules loaded. |

---

## 2. Mandatory FastAPI Integration Security Rules (For Post-Merge Backend Wiring)

When wiring `HybridResolutionEngine` into `origin/feature/case-dashboard`'s FastAPI routes after cross-branch approval:
1. **Authorization Before Inference:** Enforce existing `backend/app/core/authz.py` RBAC/ABAC checks before reading case attributes or invoking `HybridResolutionEngine`; return `404` / `403` cleanly per project restricted-case policy without leaking existence of restricted safeguarding grievances.
2. **Server Secret Hygiene:** Configure `CIPHER_RESEARCH_PREVIEW_HMAC_SECRET` only on backend non-production environments; never ship fallback dev secret to production, and disable `/research-preview` route completely when `environment == "prod"`.
3. **Zero Client-Supplied Authorization or Provenance Escalation:** Determine `record_provenance` and `ResearchPreviewAuthorization` strictly server-side from database provenance & authenticated role claims, never trusting raw request booleans.
4. **Log Scrubbing:** Pipe operational prediction audit logs strictly through `sanitize_operational_log_record`.
