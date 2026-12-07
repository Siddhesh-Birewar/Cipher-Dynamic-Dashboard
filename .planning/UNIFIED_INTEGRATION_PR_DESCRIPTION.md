# PR Title: feat(integration): unify admin and case intelligence dashboards

## Summary
Unifies **Dashboard A (Administrator Dashboard)** from `feature/admin-dashboard` (`5befbdb`) with **Dashboard B (Individual Case Intelligence Dashboard B00–B04)** and **Resolution Prediction Runtime `2.1.2-t14-r1` (`T00`–`T14-R1`)** from `feature/case-prediction-integration` (`5c778d1`) into a single React + FastAPI + PostgreSQL (`0006`) application on `feature/unified-dashboard-integration`.

## Approval & PR #2 Governance Notice
- Execution on `feature/unified-dashboard-integration` authorized by **Siddhesh Birewar** (Dashboard B & ML owner) with owner-reported approval from **Swaroop Maluskar** (Administrator Dashboard owner) confirmed by Siddhesh Birewar on `2026-12-07`.
- **PR #2 remains open and untouched** pending explicit dual-owner agreement on final PR disposition.
- Formal dual-owner review by both `@Siddhesh-Birewar` and Swaroop Maluskar is required before merging this PR into `main`.

## Resolved Conflicts & Six Compatibility Fixes
1. **Router & Repository Unification**: Mounted `admin_router` alongside `evidence_router` and `location_router` in `backend/app/api/v1/router.py`; unified `PostgresGrievanceRepository` preserving all B01–B04 persistence + `list_admin_authorized`, `get_officer_workloads`, and `update_assignment`.
2. **Fix 1 — Prediction DI Compatibility**: Injected `app.state.resolution_prediction_service` into `AdminGrievanceService` via `admin/deps.py` and unified `GrievanceService.build_operational_prediction_contract(...)`, keeping operational prediction `UNAVAILABLE` and runtime `2.1.2-t14-r1`.
3. **Fix 2 — Assignment Audit Semantics**: Added `OFFICER_ASSIGNED` / `OFFICER_UNASSIGNED` to `AuditEventType` (`backend/app/core/audit.py`).
4. **Fix 3 — Atomic Assignment Persistence**: `PostgresGrievanceRepository.update_assignment` atomically persists grievance version/assignment, timeline event, lifecycle event (`is_training_eligible=not item.is_demo`), `AuditLogModel`, and assessment staleness with zero orphan logs on `409`.
5. **Fix 4 — Authorization-Scoped Officer Workloads**: Scoped `get_officer_workloads` via SQL `_authorization_clauses(actor)` and in-memory `can_actor_access_grievance` across domain, category, workspace, jurisdiction, sensitive clearance, and restricted visibility.
6. **Fix 5 — SLA State Compatibility**: Preserved `0006` `valid_sla_state` (`0` new migrations) with safe `PAUSED` filter handling and null ML breach probabilities.
7. **Fix 6 — Cross-Dashboard Query Sync & Safe `returnTo`**: Added shared `invalidateCrossDashboardCaseQueries` and strict `sanitizeAdminReturnToPath` across `QuickTriageAssignment`, `QuickTriageActions`, and `CaseDetailPage`.

## Baseline Checks
- OpenAPI regenerated (`34` paths, `37` operations) & TypeScript API types synced.
- ML (`pytest`), Backend (`ruff`, `pytest`), Frontend (`typecheck`, `eslint`, `prettier`, `vitest`, `vite build`), CI PostgreSQL integration tests, and Desktop/Mobile E2E verification executed.
