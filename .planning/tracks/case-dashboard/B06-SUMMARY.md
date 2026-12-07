# B06-SUMMARY.md — SLA Monitoring, Deadline Management, and Escalation (`M12`)

- **Branch:** `feature/b06-sla-monitoring` (branched from `1a245bb4d7fed3bec9fe62f4a224ad3f7c8525f0`)
- **Status:** **`COMPLETE` (Backend, PostgreSQL 16 Persistence, Additive SLA APIs, OpenAPI/TS Sync, and Functional M12 Panel Verified; `CASE-M12-04` Honestly Preserved as `BLOCKED`)**
- **Alembic Head:** `0008_case_sla_monitoring` (`20` total application tables; verified `0007 -> 0008 -> 0007 -> 0008` on live PostgreSQL 16.16).
- **OpenAPI Baseline:** `43` paths / `46` operations (`+6` additive SLA endpoints synchronized with `frontend/src/shared/api/types.generated.ts`).
- **ML Invariants Preserved:** Runtime `2.1.2-t14-r1` untouched, operational predictions remain `UNAVAILABLE`, synthetic research preview intact, `CASE-M12-04` (probabilistic ML breach risk) remains `BLOCKED`.

## 1. Exact SLA Functionality Implemented
- **Configuration-Driven Policy Engine:** `shared/configs/sla/sla_policies.v1.json` + `backend/app/services/sla_policy_engine.py` supporting category-specific overrides, domain defaults, explicit versions (`1.0.0-demo`), effective dates, stage deadlines, warning thresholds, unassigned approaching alerts, pause rules, extension caps, injectable UTC clock, and honest `UNAVAILABLE` for missing policies.
- **Transactional Persistence (`backend/app/services/sla_store.py`):** `case_sla_records`, append-only `case_sla_events`, deduplicated `case_sla_escalations` (`uq_case_sla_esc_dedupe`), `SELECT ... FOR UPDATE`, optimistic `record_version`, atomic `audit_logs`, and `grievances.sla_state` / `sla_remaining_hours` sync.
- **Controls & Security (`backend/app/services/sla_service.py` + `backend/app/api/v1/shared/sla.py`):**
  - `GET /api/v1/grievances/{grievance_id}/sla`
  - `POST /api/v1/grievances/{grievance_id}/sla/pause`
  - `POST /api/v1/grievances/{grievance_id}/sla/resume`
  - `POST /api/v1/grievances/{grievance_id}/sla/extensions`
  - `POST /api/v1/grievances/{grievance_id}/sla/extensions/{event_id}/decision`
  - `POST /api/v1/grievances/{grievance_id}/sla/escalations/{escalation_id}/action`
  - Enforces `can_manage_sla` for supervisory pause/resume/approve/reject/escalation actions (blocking ordinary investigators from self-approving or bypassing SLA and blocking `ROLE_READONLY_AUDITOR`), CSRF, `409 VERSION_CONFLICT`, and restricted-case isolation.
- **Functional M12 UI (`CaseSlaPanel.tsx`):** Displays SLA state, effective/original deadlines, remaining/overdue time, stage deadline, active escalations with acknowledge/resolve actions, pause/resume and extension controls, append-only history, on-demand Policy Source & Version disclosure, and ML breach separation notice following `DESIGN.md`.

## 2. Exact `M01`–`M22` Requirement Reconciliation (`142` Approved)
- **`IMPLEMENTED`:** `72` (`+6` from B06: `CASE-M12-01`, `CASE-M12-02`, `CASE-M12-03`, `CASE-M12-05`, `CASE-M12-06`, `CASE-M12-07`)
- **`PARTIAL`:** `26` (`-6` graduated to `IMPLEMENTED`)
- **`FOUNDATION_AVAILABLE`:** `3`
- **`BLOCKED`:** `1` (`CASE-M12-04` — operational ML SLA breach probability)
- **`NOT_IMPLEMENTED`:** `40`
- **Total Approved (`M01`–`M22`):** **`142`**

## 3. Clear Distinction: Implemented vs. Demonstration vs. Blocked
- **Implemented:** Deterministic UTC deadline engine, PostgreSQL 16 persistence, pause/resume, extension request/approval/rejection, deduplicated rule-based escalations, RBAC/ABAC/CSRF/audit, and M12 UI panel.
- **Demonstration Policies Only:** `shared/configs/sla/sla_policies.v1.json` uses explicitly labelled `DEMONSTRATION` durations (`is_verified_official_policy: false`); **zero verified official government SLA durations are claimed**.
- **Blocked / Unsupported:** Operational ML SLA breach probabilities (`CASE-M12-04`) remain `BLOCKED` pending genuine empirical validation; automated external notifications/webhooks remain out of scope for B06.
