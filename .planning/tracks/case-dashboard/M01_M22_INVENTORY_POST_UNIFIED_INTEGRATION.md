# Case Intelligence Dashboard (M01–M22): Post-Unified Integration Incremental Reconciliation

- **Branch:** `feature/unified-dashboard-integration`
- **Reconciled Baseline Reused:** Post-ML `142`-requirement baseline (`52 IMPLEMENTED`, `32 PARTIAL`, `16 FOUNDATION_AVAILABLE`, `1 BLOCKED`, `41 NOT_IMPLEMENTED`) established after `T14-R1` (`5c778d1`).
- **Administrator Requirements Kept Separate:** Dashboard A (`ADMIN-01`–`ADMIN-07`) lives cleanly in `frontend/src/features/admin-dashboard/` & `backend/app/api/v1/admin/` and is tracked independently of the `142` Individual Case Intelligence Dashboard requirements (`CASE-M01`–`CASE-M22`).

---

## 1. Revised Individual Dashboard Requirement Summary (`142` Total Preserved)

| Classification | Post-ML Baseline | Post-Unified | Post-B05 | Post-B06 | Post-B07 | Post-B08 | Delta (B08) |
|---|---|---|---|---|---|---|---|
| **`IMPLEMENTED`** | `52` | `53` | `66` | `72` | `94` | **`111`** | **`+17`** (`M02-05`, `M17-01..04,06`, `M18-01..03,05,07,08`, `M19-01..03,05,06`) |
| **`PARTIAL`** | `32` | `32` | `32` | `26` | `16` | **`13`** | **`-3`** (`+1 M17-05`, `-4 M18/M19`) |
| **`FOUNDATION_AVAILABLE`** | `16` | `16` | `3` | `3` | `3` | **`2`** | **`-1`** (`M19-03`) |
| **`BLOCKED`** | `1` (`CASE-M12-04`) | `1` (`CASE-M12-04`) | `1` (`CASE-M12-04`) | `1` (`CASE-M12-04`) | `1` (`CASE-M12-04`) | **`1`** (`CASE-M12-04`) | `0` |
| **`NOT_IMPLEMENTED`** | `41` | `40` | `40` | `40` | `28` | **`15`** | **`-13`** |
| **Total Approved (`M01`–`M22`)** | **`142`** | **`142`** | **`142`** | **`142`** | **`142`** | **`142`** | **`0`** |

---

## 2. Incremental Integration Deltas (`M15`, `M16`, `M18`, `M19`, `M22`)

Only modules affected by integrating `origin/feature/admin-dashboard` (`5befbdb`) with `feature/case-prediction-integration` (`5c778d1`) and Fixes 1–6 are revised below:

| Req ID | Module | Requirement | Prior Status | Revised Status | Evidence & Remaining Scope on Unified Branch |
|---|---|---|---|---|---|
| `CASE-M15-01` | `M15` | Display and update responsible department | `PARTIAL` | **`PARTIAL`** | Backend `PATCH /api/v1/admin/grievances/{id}/assignment` now updates `department_id` atomically when reassigning across units and syncs `CasePersistentHeader`; inline `CaseDetailPage` department transfer workflow remains scheduled for `B07`. |
| `CASE-M15-02` | `M15` | Display and update assigned officer | `PARTIAL` | **`PARTIAL`** | Backend `PATCH /assignment` + `GET /api/v1/admin/officers` + Dashboard A `QuickTriageAssignment` implement full assignment/unassignment with cross-dashboard React Query sync to `CasePersistentHeader`; inline assignment selector within `CaseDetailPage` itself (`M16-04`) stays scheduled for `B07`. |
| `CASE-M16-04` | `M16` | Assign or escalate case | `NOT_IMPLEMENTED` | **`NOT_IMPLEMENTED`** | Escalation (`ESCALATED` status transition) exists in both `CaseActionsPanel` & `QuickTriageActions`, and officer assignment works from `QuickTriageAssignment`; inline officer assignment control directly inside `CaseDetailPage` remains scheduled for `B07`. |
| `CASE-M18-04` | `M18` | Record officer assignments | `NOT_IMPLEMENTED` | **`IMPLEMENTED`** | `AdminGrievanceService.update_grievance_assignment` & `PostgresGrievanceRepository.update_assignment` atomically persist `CASE_ASSIGNED` / `CASE_UNASSIGNED` `CaseTimelineEvent` rows (`previous_officer_id`, `new_officer_id`, `persona_id`) + `GrievanceLifecycleEventModel` (`OFFICER_ASSIGNED`/`OFFICER_UNASSIGNED`, `is_training_eligible=False`), rendered immediately in `TimelineFeedWidget` & `QuickTriageDrawer` and verified in `test_admin_assignment.py`, `test_unified_dashboard_integration.py`, and E2E browser tests. |
| `CASE-M19-01` | `M19` | Maintain human action logs | `PARTIAL` | **`PARTIAL`** | Expanded atomically with `OFFICER_ASSIGNED` and `OFFICER_UNASSIGNED` in `AuditLogModel` (`core/audit.py`); searchable Audit Explorer UI remains scheduled for `B08`. |
| `CASE-M19-03` | `M19` | Record previous and updated field values | `PARTIAL` | **`PARTIAL`** | `AuditLogModel.details_json` now atomically records `previous_officer_id`, `new_officer_id`, `department_id`, and `grievance_version_after`; full field-diff coverage across `dynamic_fields` stays scheduled for `B08`. |
| `CASE-M19-05` | `M19` | Require and record reason for sensitive overrides | `PARTIAL` | **`PARTIAL`** | Officer assignment/unassignment now validates mandatory reason (`>= 3` chars) and persists it in timeline + lifecycle; SLA extension (`B06`) & transfer (`B07`) reasons remain future. |
| `CASE-M22-05` | `M22` | Provide error handling and retry | `PARTIAL` | **`PARTIAL`** | Added `409 VERSION_CONFLICT` detection & `Refresh Case` controls in `QuickTriageAssignment` & `QuickTriageActions`, cross-dashboard invalidation (`invalidateCrossDashboardCaseQueries`), and strict `sanitizeAdminReturnToPath`; `PROP-09` idempotency remains scheduled for `B10`. |

---

## 3. Separate Administrator Dashboard Requirements (`ADMIN-01`–`ADMIN-07` Reference)

- `ADMIN-01`..`ADMIN-07` (department queue filtering, SLA/priority sorting, emergency highlighting, interactive analytics/KPIs, officer workload sorting, Quick Triage assignment/actions, and filter-preserving `returnTo` navigation into `CaseDetailPage`) are integrated cleanly on `feature/unified-dashboard-integration` without altering the `142` individual requirement denominator (`M01`–`M22`).
