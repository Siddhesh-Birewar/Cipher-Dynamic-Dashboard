# B10A-PLAN.md — Backend Consolidation & Integration Readiness

- **Branch:** `feature/b10a-backend-consolidation` (created from verified B09 commit `2c099441bc31f85e591b5a79d96d22e79beda087`, `CIPHER CI` run `48048061182` `success`)
- **Strategy:** Bounded backend verification, cross-module consistency fixes, live infrastructure restoration (`cipher_clamav_dev` + PostgreSQL 16 fresh migration cycle), requirements reconciliation, teammate integration contracts (`B11`), and least-privilege production DB hardening blueprint. No feature rebuilds, no `DS02` UI overhaul, and no `B11` execution.

## Scope & Execution Plan
1. **Environment & Baseline Verification:** Clone clean worktree `/Users/siddheshbirewar/Projects/Cipher-Dynamic-Dashboard-b10a`, sync backend & ML frozen `uv` environments (`Python 3.12.16`), install frontend `npm ci`, and preserve ML runtime `2.1.2-t14-r1` (`ml/artifacts/resolution_prediction/v2_1`) without retraining or touching sealed `TEST`.
2. **Cross-Module Backend Consolidation Fixes (`6` Targeted Fixes):**
   - `CaseAnalyticsService._compute_risk_indicators`: align `RISK_EMERGENCY_PRIORITY` to canonical `PriorityLiteral` (`"P1"` -> `CRITICAL`, `"P2"` -> `HIGH`) and `_compute_investigation_time` stage labels to canonical `KnownStatusLiteral`.
   - `CaseAnalyticsService.compute_case_analytics_with_context` + `CaseReportService._build_redacted_report`: eliminate redundant fetches of SLA, workflow, communications, evidence, and location payloads during report generation.
   - `CaseWorkflowResponse` + `InvestigationWorkflowService._build_response` + `CaseWorkflowWorkspacePanel.tsx`: replace stale `NOT_DELIVERED_PENDING_B08` copy with dynamic `B08_COMMUNICATION_LINKED` boundary metadata when `CommunicationService` is wired.
   - `InMemoryMockGrievanceRepository.update_status` + `PostgresGrievanceRepository.update_status`: synchronize `sla_state = "COMPLETED"` on `RESOLVED`/`CLOSED` and reset `"COMPLETED" -> "ON_TRACK"` on `REOPENED`.
   - `CaseHistoricalDuplicateService.get_duplicate_candidates`: deduplicate `self._repo.list_all()` into a single call per request.
   - `frontend/src/shared/api/queryKeys.ts`: add `grievanceEvidence`, `grievanceLocationRoot`, `grievanceHistoricalCasesRoot`, and `grievanceDuplicates` to `invalidateCrossDashboardCaseQueries`.
3. **Live Infrastructure & Fresh Migration Verification:**
   - Restore `cipher_clamav_dev` (`clamav/clamav-debian:latest`) on `127.0.0.1:3310` and execute `test_live_clamd_eicar_and_clean_scan_integration`.
   - Run isolated PostgreSQL 16 verification on disposable database `cipher_b10a_verify`: `alembic upgrade head -> downgrade base -> upgrade head`, double idempotent `python -m app.db.seed`, verify `30` application tables + `alembic_version`, and `is_training_eligible=False`.
4. **End-to-End Lifecycle Verification & Benchmarks:**
   - Implement `backend/tests/test_b10a_consolidation_lifecycle_and_postgres.py` covering consolidation guarantees, fresh fictional case `CIP-FICT-2026-B10A` HTTP API lifecycle (memory + PostgreSQL 16), direct API RBAC/ABAC/CSRF/restricted-isolation checks, `409` optimistic concurrency, communication idempotency, and DB rollback integrity.
   - Execute SQLAlchemy query-count and median/p95 latency benchmarks across core endpoints on isolated `cipher_b10a_bench`.
5. **Suites, Documentation & CI Gate:**
   - Verify Backend (`141` tests + `ruff` + `uv lock --check`), ML (`61 passed, 2 skipped` + pin hashes + `ruff`), and Frontend (`format`, `typecheck`, `lint`, `lint:design`, `format:check`, `73` Vitest tests, `build`).
   - Author B10-A consolidation, requirement reconciliation (`REMAINING_REQUIREMENTS_MATRIX.md`), B11 readiness, team integration contracts, and production DB privilege docs; update `STATE.md`, `M01_M22_INVENTORY_POST_UNIFIED_INTEGRATION.md`, and `.github/workflows/ci.yml`; restart localhost stack from `-b10a`; push and confirm `CIPHER CI` `success`.
