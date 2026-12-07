# Unified Dashboard Integration Handover & Dual-Owner PR Guide

## 1. Integration Scope & Branch Disposition

- **Review Branch (Unified Integration):** `feature/unified-dashboard-integration` (branched from `feature/case-prediction-integration` at `5c778d1`, merging `origin/feature/admin-dashboard` at `5befbdb`)
- **Target Base for Unified PR:** `main` (`02f4cf7bd2097b56ff6ad4197e7895c1ceb72877`)
- **PR `#2` (`feature/admin-dashboard` -> `main`):** Kept **open and untouched** (`0` reviews, `0` approval comments). Do not merge, close, or retarget PR `#2` until both owners explicitly agree on its disposition.
- **Frozen Constraints Preserved:**
  - Alembic head stays at `0006_case_location_intelligence` (`0` new migrations).
  - Resolution prediction runtime stays `2.1.2-t14-r1` with operational numerical predictions `UNAVAILABLE` and sealed `TEST` outcomes untouched.
  - Neither `B05` (`0007`) nor `B06` (`0008`) was started.

---

## 2. Shared & Cross-Module Changes Requiring Joint Review (`Siddhesh Birewar` + `Swaroop Maluskar`)

Per `AGENTS.md` and `CONTRIBUTING.md`, dual-owner review applies to the following shared / cross-dashboard changes on `feature/unified-dashboard-integration`:

- `backend/app/api/v1/router.py` — Unified v1 router mounting `admin_router` alongside `evidence_router` and `location_router`.
- `backend/app/core/audit.py` — Added `OFFICER_ASSIGNED` and `OFFICER_UNASSIGNED` to `AuditEventType`.
- `backend/app/api/v1/admin/deps.py` & `backend/app/services/admin_grievance_service.py` — Passed `resolution_prediction_service`, delegated through `GrievanceService.build_operational_prediction_contract`, scoped `_compute_workloads` to `actor`, and persisted transactional assignment lifecycle + audit events.
- `backend/app/services/grievance_service.py` — Extracted `build_operational_prediction_contract` shared helper.
- `backend/app/services/postgres_grievance_repo.py` — Unified repository preserving B01–B04 + T13–T14-R1 methods alongside `list_admin_authorized`, authorization-scoped `get_officer_workloads`, and atomic `update_assignment`.
- `shared/openapi/openapi.json` & `frontend/src/shared/api/types.generated.ts` — Regenerated unified API contract (`34` paths, `37` operations).
- `frontend/src/shared/api/queryKeys.ts`, `frontend/src/features/admin-dashboard/components/QuickTriageAssignment.tsx`, `frontend/src/features/admin-dashboard/components/QuickTriageActions.tsx`, `frontend/src/features/case-dashboard/CaseDetailPage.tsx` — Added shared `invalidateCrossDashboardCaseQueries` and strict `sanitizeAdminReturnToPath`.
- `.github/workflows/ci.yml` & `.github/workflows/ml-resolution-prediction.yml` — Added `feature/unified-dashboard-integration` trigger coverage.

---

## 3. Developer Quickstart (Unified Stack)

```bash
# Backend (port 8000 or 8096)
cd backend && uv sync --frozen --dev
CIPHER_ENV=test CIPHER_AUTH_MODE=development CIPHER_PERSISTENCE_MODE=memory PYTHONPATH=.. \
  uv run uvicorn app.main:app --host 127.0.0.1 --port 8000

# Frontend (port 5173 or 4176)
cd frontend && npm ci
VITE_API_BASE_URL=http://127.0.0.1:8000 npm run dev
```
