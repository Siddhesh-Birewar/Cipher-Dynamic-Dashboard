# CIPHER — T13 End-to-End Integration, Performance & Browser Verification

**Integration Branch:** `feature/case-prediction-integration`  
**Verification Scope:** ML validation (`56`), Backend API + causal adapter + lifecycle (`90` collected), Frontend unit/a11y + Vite build (`55`), End-to-End Latency (`bench_t13_api.py`), and Desktop (`1440x900`) / Mobile (`390x844`) Live Browser Checks.

---

## 1. Automated Verification Summary

| Suite | Command | Passed | Failed | Skipped | Notes |
| --- | --- | --- | --- | --- | --- |
| **ML V2 Suite** | `uv run pytest -v` *(in `ml/resolution_prediction/`)* | **56** *(44 baseline T02–T09 + 12 T10–T13)* | **0** | **0** | Verified with `v2_1` runtime artifacts installed; `TEST` remained sealed. |
| **Backend Pytest + Ruff** | `uv run ruff check/format && uv run pytest` | **82** *(76 existing + 6 new T13)* | **0** | **8** | `8` skipped require live Docker Postgres (`CIPHER_INTEGRATION_DATABASE_URL`), `clamd`, or local `ollama`. Verified Postgres CI runs in GitHub Actions. |
| **OpenAPI & Type Sync** | `./scripts/generate_api_types.sh` | **0 drift** | **0** | **0** | Preserves `shared/openapi/openapi.json` (`30` paths) unchanged. |
| **Frontend Suite & Build** | `npm run format:check && typecheck && lint && test && build` | **55** *(14 files, incl. 2 T13 tests + `axe`)* | **0** | **0** | Vite production build `146ms`, `0` ESLint warnings. |

---

## 2. Measured Performance & Conservation Metrics (`n = 50` iterations)

Measured via FastAPI `create_app()` + `ResolutionPredictionService` (`CIP-DEMO-2026-0042` causal extraction + Mumbai `METRO_CITY` synthetic preview probe):
- **Engine Startup Initialization (`initialize` + pin SHA-256 verification):** `14.333 ms`
- **Database / Causal Adapter Extraction:** `p50 = 0.03 ms`, `p95 = 0.1472 ms`
- **Operational Early-Abstention Inference (`include_research_diagnostics=False`):** `p50 = 0.2069 ms`, `p95 = 0.8414 ms`
- **Authorized Synthetic Full Inference (eligible case):** `p50 = 0.6952 ms`, `p95 = 1.0551 ms`
- **Pydantic Response JSON Serialization:** `p50 = 0.0035 ms`, `p95 = 0.032 ms`
- **Complete HTTP Request (`GET /api/v1/grievances/CIP-DEMO-2026-0042/resolution-prediction`):** `p50 = 1.6052 ms`, `p95 = 3.2787 ms`
- **Eligible Synthetic Numerical Output (`CIP-DEMO-2026-0042`, Mumbai `METRO_CITY`, `6h` checkpoint):**
  - Cause-specific `S(t | X)`: `24h = 0.99293628`, `72h = 0.9450799`, `168h = 0.75050871`, `720h = null`, `2160h = null`
  - Overall competing-risk `S_all(t | X)`: `24h = 0.9320760643`, `72h = 0.7924333006`, `168h = 0.5928897761`, `720h = null`, `2160h = null`
  - **Max Probability Conservation Error (`|S_all + sum F_k - 1|`):** `1.000000082740371e-10`
  - Interval `p25-p75`: `ipcw_cqr_log_scale`, capped cleanly (`QUANTILE_EXCEEDS_SUPPORTED_HORIZON_168H`, `formal_finite_sample_guarantee = false`).

---

## 3. Live Browser Verification (`http://127.0.0.1:5173` + FastAPI `:8000`)

- **Desktop (`1440x900`) `CIP-DEMO-2026-0042?tab=prediction` (`DEV_CYBER_ADMIN`):** HTTP `200 OK`, `0` console errors, `0px` horizontal overflow (`html=1291px <= 1440px`), displays `UNAVAILABLE`, `2.1.1-t13-sec|cal=2.1.0-t10`, `Supported Domain (Operational Disabled)`, `UNAVAILABLE (Real-World Validation Pending)`, SLA strict separation (`UNIMPLEMENTED (sla_breach_probability = null)`), and governance boundary notice.
- **Mobile (`390x844`) `CIP-DEMO-2026-0042?tab=prediction`:** `0px` document overflow (`html=390px`, `tabpanel=358px`), clean vertical card stacking.
- **Desktop (`1440x900`) `CIP-DEMO-2026-0092?tab=prediction` (`DEV_CHILD_PROTECTION_OFFICER`):** HTTP `200 OK`, `0` console errors, displays `Excluded / Ineligible` and scrubbed `SAFEGUARDING_DOMAIN_EXCLUDED` without leaking `CHILD_PROTECTION`.
- **UI Polish Fix Verified Post-Inspection:** Added `[overflow-wrap:anywhere]` to `UnavailableState` in `frontend/src/shared/components/feedback/states.tsx` after browser check observed long token clipping on `reasonBox` (followed by full Prettier/TSC/ESLint/Vitest/Vite re-run passing `55/55`).
