# CIPHER — T13 Repository & Cross-Branch Integration Audit

**Audit Branch:** `feature/resolution-prediction-v2` (based at `4a061afdbe150c7065903364ae136ce935322fa8`)  
**Status:** **STOPPED AT MANDATORY CROSS-BRANCH & SHARED-CONTRACT COORDINATION BOUNDARY**  
**Scope Executed Safely on This Branch:** Section 2 ML runtime security & import-isolation hardening (`ml/resolution_prediction/`), external release verification (`v2_1/t13_release/`), and full coordination specifications (`.planning/tracks/resolution-prediction/T13_*.md`).  
**Untouched Directories:** `backend/`, `frontend/`, `shared/`, `data-and-lifecycle/`, `.github/workflows/ci.yml` (`0` lines modified).

---

## 1. Branch, Commit, PR & Alembic Topology (Directly Observed)

| Branch / Ref | Latest Commit | Divergence vs `02f4cf7` | Backend / Frontend / Alembic State | Open PRs |
| --- | --- | --- | --- | --- |
| `main` / `origin/main` | `02f4cf7` (`v0.1.0-foundation`) | Baseline (`0`) | PR #1 foundation (`0001_baseline_foundation.py`, `0002_core_grievance_persistence.py`) | `0` |
| `origin/feature/admin-dashboard` | `02f4cf7` (`v0.1.0-foundation`) | `0` commits ahead | Still at PR #1 baseline | `0` |
| `origin/feature/resolution-prediction` | `02f4cf7` (`v0.1.0-foundation`) | `0` commits ahead | Still at PR #1 baseline | `0` |
| `origin/feature/case-dashboard` | `bf4be17` | **10 commits ahead** (`0d61a7c`..`bf4be17`) | **B00–B05 implemented** (`77` files changed across `backend/`, `frontend/`, `shared/`; `+38,812 / -1,837` lines); Alembic `0001`–`0006` (`15` tables, up to `0006_case_location_intelligence.py`); `B05` stopped cleanly at shared-contract checkpoint (`0007_case_historical_duplicates` proposed) | `0` |
| `feature/resolution-prediction-v2` *(this worktree)* | `4a061af` (T12) | Branched from `02f4cf7` + `8cec499` (`data-and-lifecycle/`) | **Zero** changes in `backend/`, `frontend/`, `shared/` vs `02f4cf7`; misses all `B00`–`B05` schemas, `authz.py`, `CaseTabPanels.tsx`, `CaseLocationRecordModel`, `EvidenceAttachment`, and `0003`–`0006` | `0` |

---

## 2. Shared Contract, Dependency & Endpoint Ownership Analysis

1. **Alembic Migration Sequence & Teammate Ownership:**
   - `origin/feature/case-dashboard` (`bf4be17`) owns `0003_case_intake_records.py`, `0004_case_ai_and_priority.py`, `0005_evidence_media_and_ocr.py`, and `0006_case_location_intelligence.py` (`15` database tables).
   - `B05-SUMMARY.md` already reserves **`0007_case_historical_duplicates`** (pending team approval) prior to B06 (**Resolution Prediction & SLA**, M11 + M12).
   - Creating any prediction/snapshot migration on `feature/resolution-prediction-v2` without first merging `origin/feature/case-dashboard` (`bf4be17`) and agreeing on migration number (`0008+` after `0007`, or coordinated ordering) would break Alembic linear history.

2. **OpenAPI & Shared Contract Freeze (`B05` & `T13` Boundaries):**
   - `origin/feature/case-dashboard` preserves `shared/openapi/openapi.json` (`30` paths / `33` ops) and `backend/app/api/v1/` frozen pending shared-contract review.
   - Extending `ResolutionPredictionContract`, adding a separate dev/research `/research-preview` route, or exposing survival/competing-risk/applicability payloads to `CaseTabPanels.tsx` requires explicit shared API contract approval across the case-dashboard and ML tracks.

3. **Runtime Python Dependency Boundary (`backend/pyproject.toml`):**
   - Audited `backend/pyproject.toml`: lists only `alembic`, `fastapi`, `psycopg[binary]`, `pydantic`, `pydantic-settings`, `sqlalchemy`, `uvicorn`.
   - It intentionally excludes offline heavy training dependencies (`scipy`, `scikit-learn`, `pyarrow`, `xgboost`, `joblib`).
   - Prior to T13 Section 2 hardening, importing `ml.resolution_prediction.runtime_engine` transitively imported `applicability`, `baselines`, `features`, and `survival`, pulling `pyarrow`, `scipy`, `sklearn`, `xgboost`, and `joblib` into process memory.
   - T13 resolves this in `ml/resolution_prediction/runtime_transforms.py`, `applicability.py`, and `runtime_engine.py` so online runtime inference requires only Python stdlib + `pydantic` (+ lightweight array primitives) with zero `scipy`/`sklearn`/`pyarrow`/`xgboost`/`joblib` imports (note: `numpy` parity/addition vs pure-stdlib vectorization should also be explicitly confirmed before adding to `backend/pyproject.toml` or keeping `numpy` optional/lightweight).

4. **Frontend Prediction & SLA Tab Status (`origin/feature/case-dashboard`):**
   - `CaseTabPanels.tsx` (`Tab 5: Prediction & SLA`), `grievanceService.build_prediction_contract`, and `frontend/src/shared/api/types.generated.ts` live on `origin/feature/case-dashboard` (`bf4be17`), **not** on `feature/resolution-prediction-v2`.
   - Any attempt to implement T13 UI tabs on `feature/resolution-prediction-v2` prior to merging `bf4be17` would build against the obsolete `02f4cf7` stub and cause severe merge conflicts across `77` dashboard files.

---

## 3. Required Coordination Sequence Before Unblocking T13 Backend/Frontend Wiring

1. **Merge / Rebase Coordination:** Approve merging `origin/feature/case-dashboard` (`bf4be17`, B00–B05) with the shared foundation, or open a dedicated integration branch combining `bf4be17` + `feature/resolution-prediction-v2` (leaving `main` clean until CI passes).
2. **Alembic & Shared Schema Sign-Off:** Finalize `0007_case_historical_duplicates` (`B05`) and assign the next revision ID (e.g., `0008_*`) if prediction audit/snapshot persistence is needed, plus approve [`T13_API_CONTRACT.md`](./T13_API_CONTRACT.md).
3. **Runtime Packaging Decision:** Confirm whether `ml/artifacts/resolution_prediction/v2_1/t12_runtime_bundle/` and `t13_release/trusted_release_v2_1_t13.json` are mounted via runtime volume / release artifact fetch or checked into an environment bundle store, and confirm `CIPHER_RESEARCH_PREVIEW_HMAC_SECRET` provisioning in non-prod.
4. **Full-Stack Verification:** Execute backend pytest, OpenAPI codegen (`types.generated.ts`), frontend vitest/typecheck/build, and Playwright browser checks on the merged integration branch **before** beginning **T14**.
