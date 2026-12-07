# CIPHER — T13 End-to-End Integration, Performance & Browser Verification

**Integration Branch:** `feature/case-prediction-integration`  
**Verification Scope:** ML validation (`56`), Backend API + research preview security (`95` collected), Frontend unit/a11y + Vite build (`57`), End-to-End Latency Benchmarks (`n = 50`), and Desktop (`1440x900`) / Mobile (`390x844`) Live Browser Checks.

---

## 1. Automated Verification Summary

| Suite | Command | Passed | Failed | Skipped | Notes |
| --- | --- | --- | --- | --- | --- |
| **ML V2 Suite** | `uv run ruff check . && uv run pytest -v` *(in `ml/resolution_prediction/`)* | **56** *(44 baseline + 12 T10–T13)* | **0** | **0** | Verified float64 conservation (`<= 1e-12`), TTL expiry, and context binding (`TEST` sealed). |
| **Backend Pytest + Ruff** | `uv run ruff check app tests && uv run pytest -v` | **87** *(82 baseline + 5 new research-preview tests)* | **0** | **8** | `8` skipped require live Docker Postgres (`CIPHER_INTEGRATION_DATABASE_URL`), `clamd`, or `ollama`. |
| **OpenAPI & Type Sync** | `./scripts/generate_api_types.sh` | **0 drift** | **0** | **0** | Shared-owner approved update: `shared/openapi/openapi.json` (`31` paths / `34` operations). |
| **Frontend Suite & Build** | `npm run format:check && typecheck && lint && test && build` | **57** *(14 files, 4 tests in `case-dashboard-t13-prediction.test.tsx` + `axe`)* | **0** | **0** | Vite build `220ms`, `0` ESLint warnings. |

---

## 2. Measured Performance & Conservation Metrics (`n = 50` iterations)

Measured via FastAPI `create_app()` + `ResolutionPredictionService` (`CIP-DEMO-2026-0042` + Mumbai `METRO_CITY` synthetic prior):
- **Engine Startup Initialization & Pin Verification:** `14.511 ms` cold bundle load; `scripts/install_resolution_prediction_bundle.py --verify-only` `VERIFIED` (`release_metadata_sha256 = 6db2b0f0...`)
- **Database / Causal Adapter Extraction:** `p50 = 0.030 ms`, `p95 = 0.044 ms`
- **Authorized Synthetic Full Inference:** `p50 = 0.671 ms`, `p95 = 0.880 ms`
- **Complete HTTP Request (`GET .../resolution-prediction`):** `p50 = 1.508 ms`, `p95 = 1.989 ms`
- **Complete HTTP Request (`GET .../resolution-prediction/research-preview`):** `p50 = 2.043 ms`, `p95 = 2.590 ms`
- **Probability Conservation Error (`|S_all + sum F_k - 1|` after premature rounding removal):**
  - ML CLI Runtime Benchmark (`2.1.1-t13-sec`): **`2.220446049250313e-15`** (down from `1.000000082740371e-10`)
  - Post-HTTP JSON serialization parity (`test_research_preview_end_to_end_statistical_parity_and_operational_invariant`): strictly `<= 1e-10`

---

## 3. Live Browser Verification (`http://127.0.0.1:5173` + FastAPI `:8000` with `CIPHER_RESEARCH_PREVIEW_ENABLED=true`)

- **Desktop (`1440x900`) `CIP-DEMO-2026-0042?tab=prediction` (`DEV_CYBER_ADMIN`):** HTTP `200 OK`, **`0` console errors**, **`0px` horizontal overflow** (`html=1291px <= 1440px`, preview `region=995px`), interactive horizon switching (`24h`/`72h`/`168h` active; `720h`/`2160h` disabled Unsupported), interactive mode switching (`Auto`/`Intake`/`Checkpoint`), SVG survival & Aalen-Johansen fallback visuals, suppressed interval policy banner (`COVARIATE_INTERVALS_SUPPRESSED_MISSING_PRIOR`), dark-theme contrast tokens, and unchanged operational `UNAVAILABLE` / `UNIMPLEMENTED` cards.
- **Mobile (`390x844`) `CIP-DEMO-2026-0042?tab=prediction` (`DEV_CYBER_ADMIN`):** **`0` console errors**, **`0px` horizontal overflow** (`html=390px`, `main=390px`, preview `region=358px`), clean badge wrapping (`MISSING_POLICE_PRIOR_EMPIRICAL_FALLBACK`, `COVARIATE_INTERVALS_SUPPRESSED_MISSING_PRIOR`).
- **Desktop (`1440x900`) Terminal Case `CIP-DEMO-2026-0071?tab=prediction`:** HTTP `200 OK`, `0` console errors, clean `UNAVAILABLE` research abstention (`TERMINAL_CASE_CLOSED_OR_RESOLVED`).
- **Desktop (`1440x900`) Restricted Case `CIP-DEMO-2026-0084?tab=prediction` (`DEV_CYBER_ADMIN`):** Preserved HTTP `404` masking (`Case Unavailable — CIP-DEMO-2026-0084`).
- **Desktop (`1440x900`) Role Boundary `DEV_FIN_FRAUD_OFFICER` on `CIP-DEMO-2026-0042?tab=prediction`:** **`0` console errors**; `Authorized Synthetic Research Prediction Preview` absent (`count=0`), operational `UNAVAILABLE` card intact.
