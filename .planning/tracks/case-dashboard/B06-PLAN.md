# B06-PLAN.md — SLA Monitoring, Deadline Management, and Escalation

**Branch:** `feature/b06-sla-monitoring`
**Base Commit:** `1a245bb4d7fed3bec9fe62f4a224ad3f7c8525f0` (`feature/b05-historical-duplicate-backend`, CI `47893963223` SUCCESS)
**Strategy:** Backend-first (Alembic `0008_case_sla_monitoring`, policy engine, transactional PostgreSQL 16 persistence, additive SLA APIs, OpenAPI/TS sync, and minimal DS01-compliant `CaseSlaPanel` on `Prediction & SLA` tab). DS02 major UI/UX restructuring remains deferred.

## Scope & Phases
1. **SLA Policy Engine:** Versioned `shared/configs/sla/sla_policies.v1.json` (`DEMONSTRATION` provenance, never inventing official government durations; missing policies return honest `UNAVAILABLE`) + deterministic UTC `SlaPolicyEngine` with injectable clock.
2. **Persistence (`0008_case_sla_monitoring`):** Expand `grievances.valid_sla_state` (`ON_TRACK`, `AT_RISK`, `BREACHED`, `PAUSED`, `COMPLETED`, `UNAVAILABLE`) and add `case_sla_records`, append-only `case_sla_events`, and deduplicated `case_sla_escalations` (`20` application tables).
3. **Rule-Based Escalation & Controls:** `SlaMonitoringService` with idempotent escalation triggers (`APPROACHING_DEADLINE`, `BREACHED_DEADLINE`, `STAGE_DELAY`, `UNASSIGNED_APPROACHING`), supervisory pause/resume, officer extension request + supervisory approve/reject (preserving `original_deadline_at`), `409 VERSION_CONFLICT` optimistic locking, RBAC (`can_manage_sla`), CSRF, and atomic `audit_logs`.
4. **API & Contracts (`+6` endpoints -> `43` paths / `46` ops):** `/sla`, `/sla/pause`, `/sla/resume`, `/sla/extensions`, `/sla/extensions/{event_id}/decision`, `/sla/escalations/{escalation_id}/action`, regenerated via `./scripts/generate_api_types.sh`.
5. **Functional Frontend (`M12`):** `CaseSlaPanel.tsx` following `DESIGN.md` with cross-dashboard `invalidateCrossDashboardCaseQueries`.
6. **Verification:** Live PostgreSQL 16.16 migration (`0007 -> 0008 -> 0007 -> 0008`) & integration pytest, frontend `lint:design`/typecheck/ESLint/Prettier/Vitest/build, ML regression (`2.1.2-t14-r1`), and GitHub Actions CI.
