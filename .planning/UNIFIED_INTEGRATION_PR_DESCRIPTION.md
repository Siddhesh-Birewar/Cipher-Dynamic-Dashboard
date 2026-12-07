# PR Title: feat(integration): unify admin and case intelligence dashboards

- **Source Branch -> Target:** `feature/unified-dashboard-integration` -> `main` (`02f4cf7bd2097b56ff6ad4197e7895c1ceb72877`)
- **Integrated Source SHAs:**
  - `feature/case-prediction-integration`: `5c778d19ba47c1c10694bc670476be846b3cf624` (`v2.1.2-t14-r1`, B00–B04 + T00–T14-R1)
  - `origin/feature/admin-dashboard`: `5befbdb0978d3414b697cb68fcb861896cec0245` (PR `#2` open & untouched)
- **Pre-Review Integration Execution Authorization:** Directly authorized by **Siddhesh Birewar** (Individual Case Dashboard & ML owner) with **owner-reported approval** from **Swaroop Maluskar** (Administrator Dashboard owner) confirmed by Siddhesh Birewar on `2026-12-07`.

> [!IMPORTANT]
> **PR #2 Disposition & Merge Gate:** [PR #2](https://github.com/Siddhesh-Birewar/Cipher-Dynamic-Dashboard/pull/2) remains **open and untouched** until both owners record mutual agreement on its final disposition. Per `AGENTS.md` and `CONTRIBUTING.md`, **both Siddhesh Birewar and Swaroop Maluskar must formally review and approve this unified PR before merging into `main`.**

---

## Combined Architecture & Baseline

- **One React SPA (`frontend/`)**: Shared design system, dynamic schema engine (`src/engine/`), unified authentication (`DevCookieAuthService`), Administrator Queue + Quick Triage (`src/features/admin-dashboard/`), and Individual Case Intelligence (`src/features/case-dashboard/`).
- **One FastAPI Monolith (`backend/`)**: Unified `/api/v1` router (`34` paths, `37` operations) with server-enforced RBAC+ABAC, optimistic concurrency locking, atomic audit/lifecycle logging, and runtime prediction engine (`2.1.2-t14-r1`, operational predictions `UNAVAILABLE`).
- **One PostgreSQL 16 Schema (`alembic/` head `0006_case_location_intelligence`, `0` new migrations)**.

---

## Six Integration Compatibility Fixes + Training Eligibility Review

1. **Prediction DI Compatibility**: Unified `GrievanceService.build_operational_prediction_contract(...)` and injected `app.state.resolution_prediction_service` into `AdminGrievanceService` (`admin/deps.py`), resolving `TypeError` on `PATCH /assignment` while keeping operational predictions `UNAVAILABLE`.
2. **Assignment Audit Semantics**: Added `"OFFICER_ASSIGNED"` & `"OFFICER_UNASSIGNED"` to `AuditEventType` (`backend/app/core/audit.py`).
3. **Transactional Assignment, Timeline, Lifecycle & Audit Persistence**: `PostgresGrievanceRepository.update_assignment` commits version increment, `CaseTimelineEventModel`, `GrievanceLifecycleEventModel` (`is_training_eligible=False`), `AuditLogModel`, and assessment staleness atomically; `409` leaves zero orphans.
4. **Complete Authorization-Scoped Officer Workloads**: Scoped `get_officer_workloads` & `_compute_workloads` across `domain`, `category`, `workspace`, `jurisdiction`, `sensitive_clearance`, and `restricted-case visibility`.
5. **SLA State Compatibility**: Preserved `0006` `valid_sla_state` with safe `PAUSED` filter ordering and `null` ML SLA breach probabilities.
6. **Cross-Dashboard Query Invalidation & Safe Navigation**: Added `invalidateCrossDashboardCaseQueries` and `sanitizeAdminReturnToPath` (`frontend/src/shared/api/queryKeys.ts`) across `QuickTriageAssignment`, `QuickTriageActions`, and `CaseDetailPage`.
7. **Fail-Closed Training Eligibility Enforcement**: Enforced `is_training_eligible=False` across both assignment lifecycle events (`admin_grievance_service.py`) and status transition lifecycle events (`grievance_service.py:947`, updated under explicit shared-owner authorization), backed by demo and non-demo regression tests. Bounded audit of `backend/app/` confirmed zero remaining `is_training_eligible=not item.is_demo` assignments.

---

## Shared Changes Requiring Dual-Owner Review

- `backend/app/api/v1/router.py`
- `backend/app/core/audit.py`
- `backend/app/services/grievance_service.py`, `backend/app/services/postgres_grievance_repo.py`
- `backend/app/api/v1/admin/deps.py`, `backend/app/services/admin_grievance_service.py`
- `shared/openapi/openapi.json`, `frontend/src/shared/api/types.generated.ts`, `frontend/src/shared/api/queryKeys.ts`
- `frontend/src/features/case-dashboard/CaseDetailPage.tsx`, `frontend/src/features/admin-dashboard/components/QuickTriageAssignment.tsx`, `QuickTriageActions.tsx`
- `.github/workflows/ci.yml`, `.github/workflows/ml-resolution-prediction.yml`

---

## Verification Evidence & Remaining Limitations

- **CI Workflows (`feature/unified-dashboard-integration`):** Both `CIPHER CI` (live `postgres:16-alpine` Alembic + seed + Pytest, Frontend, OpenAPI sync, Gitleaks) and `CIPHER ML Resolution Prediction V2` verified passing.
- **Local Verification (with SHA-256-verified ML runtime bundle `0308984b...22da3cdd`):** Backend `100 passed, 11 skipped` (Ollama GLM-OCR + 3 ML bundle tests passed; 10 PG tests + 1 ClamAV test skipped locally); ML `61 passed, 2 skipped`; Frontend `70 passed` (`18` files, typecheck, lint, format, build); live browser smoke verified assignment/unassignment, `returnTo` filter restoration, Evidence & Location panels, Authorized Synthetic Research Preview (`2.1.2-t14-r1`, operational `UNAVAILABLE`), and `390x844` mobile zero horizontal overflow.
- **Reconciled Case Requirements (`M01`–`M22`):** `53 IMPLEMENTED + 32 PARTIAL + 16 FOUNDATION_AVAILABLE + 1 BLOCKED + 40 NOT_IMPLEMENTED = 142`.
- **Remaining Limitations:** Local Docker/PostgreSQL & ClamAV unavailable on workstation (`postgres:16-alpine` verified in `CIPHER CI`; ClamAV scanner integration awaits host daemon); formal dual-owner approval of this PR required before merge to `main`.
