# Case Intelligence Dashboard (M01–M22): Post-Unified Integration Incremental Reconciliation

- **Branch:** `feature/unified-dashboard-integration`
- **Reconciled Baseline Reused:** Post-ML `142`-requirement baseline (`52 IMPLEMENTED`, `32 PARTIAL`, `16 FOUNDATION_AVAILABLE`, `1 BLOCKED`, `41 NOT_IMPLEMENTED`) established after `T14-R1` (`5c778d1`).
- **Administrator Requirements Kept Separate:** Dashboard A (`ADMIN-01`–`ADMIN-07`) lives cleanly in `frontend/src/features/admin-dashboard/` & `backend/app/api/v1/admin/` and is tracked independently of the `142` Individual Case Intelligence Dashboard requirements (`CASE-M01`–`CASE-M22`).

---

## 1. Revised Individual Dashboard Requirement Summary (`142` Total Preserved)

| Classification | Post-ML Baseline | Post-Unified | Post-B05 | Post-B06 | Post-B07 | Post-B08 | Post-B09 | Post-B10-A | Delta (B10-A) |
|---|---|---|---|---|---|---|---|---|---|
| **`IMPLEMENTED`** | `52` | `53` | `66` | `72` | `94` | `111` | `121` | **`121`** | `0` (consolidation only) |
| **`PARTIAL`** | `32` | `32` | `32` | `26` | `16` | `13` | `12` | **`12`** | `0` |
| **`FOUNDATION_AVAILABLE`** | `16` | `16` | `3` | `3` | `3` | `2` | `2` | **`2`** | `0` |
| **`BLOCKED`** | `1` (`CASE-M12-04`) | `1` (`CASE-M12-04`) | `1` (`CASE-M12-04`) | `1` (`CASE-M12-04`) | `1` (`CASE-M12-04`) | `1` (`CASE-M12-04`) | `1` (`CASE-M12-04`) | **`1`** (`CASE-M12-04`) | `0` |
| **`NOT_IMPLEMENTED`** | `41` | `40` | `40` | `40` | `28` | `15` | `6` | **`6`** | `0` |
| **Total Approved (`M01`–`M22`)** | **`142`** | **`142`** | **`142`** | **`142`** | **`142`** | **`142`** | **`142`** | **`142`** | **`0`** |

> Full itemized breakdown of all `21` non-`IMPLEMENTED` ledger items (`12 PARTIAL`, `2 FOUNDATION_AVAILABLE`, `1 BLOCKED`, `6 NOT_IMPLEMENTED`) and historical overlap reconciliation recorded in [REMAINING_REQUIREMENTS_MATRIX.md](./REMAINING_REQUIREMENTS_MATRIX.md).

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

| `CASE-M20-01` | `M20` | Dynamic category-specific field completeness metrics | `PARTIAL` | **`IMPLEMENTED`** | `CaseAnalyticsService._compute_completeness` dynamically computes completeness across visible category fields, intake, location, and operational records, excluding `NOT_APPLICABLE`, `RESTRICTED`, and `UNAVAILABLE` from denominators without penalizing anonymous/restricted cases (`CASE_SUMMARY` & Tab 7). |
| `CASE-M20-02` | `M20` | Investigation duration and stage-time analytics | `NOT_IMPLEMENTED` | **`IMPLEMENTED`** | `CaseAnalyticsService._compute_investigation_time` normalizes UTC timestamps, merges overlapping intervals, clamps negative skews (`clock_anomaly_detected`), avoids fabricating missing timestamps, separates calendar vs. active vs. SLA time, and handles reopenings. |
| `CASE-M20-03` | `M20` | Workflow and investigation action progress analytics | `NOT_IMPLEMENTED` | **`IMPLEMENTED`** | `CaseAnalyticsService._compute_workflow_progress` aggregates persisted B07 stages, tasks, notes, recommendations, coordination requests, and B08 pending citizen communications. |
| `CASE-M20-04` | `M20` | Deterministic risk & attention indicators | `NOT_IMPLEMENTED` | **`IMPLEMENTED`** | Computes 10 deterministic rule-based risk indicators (`is_statistical_prediction=False`) while keeping operational ML predictions `UNAVAILABLE`. |
| `CASE-M20-05` | `M20` | Authorized related-grievance pattern analytics | `NOT_IMPLEMENTED` | **`IMPLEMENTED`** | Reuses B04/B05 within caller RBAC/ABAC boundaries, excluding restricted cases and offline ML corpora. |
| `CASE-M21-01` | `M21` | Structured case report generation (`CASE_SUMMARY`..`RESOLUTION_SUMMARY`) | `NOT_IMPLEMENTED` | **`IMPLEMENTED`** | `CaseReportService` builds all 5 report types via a shared structured pipeline with provenance and non-endorsement disclaimers. |
| `CASE-M21-02` | `M21` | Multi-profile PII redaction prior to PDF/export generation | `NOT_IMPLEMENTED` | **`IMPLEMENTED`** | Server enforces `INTERNAL_INVESTIGATION`, `SUPERVISOR_AUTHORIZED`, `CITIZEN_SAFE`, and `REDACTED_EXTERNAL` before rendering PDF/JSON/CSV and blocks unauthorized restricted-case exports (`403` + `REPORT_EXPORT_DENIED`). |
| `CASE-M21-03` | `M21` | Multilingual A4 PDF rendering (`fpdf2` + `uharfbuzz`) | `NOT_IMPLEMENTED` | **`IMPLEMENTED`** | `pdf_renderer.py` renders A4 multi-page PDFs with SIL OFL `NotoSans` + `NotoSansDevanagari`, English/Hindi/Marathi shaping, repeated table headers, `Page X of Y`, and scrubbed metadata. |
| `CASE-M21-04` | `M21` | Bounded CSV/JSON structured exports with formula safety | `NOT_IMPLEMENTED` | **`IMPLEMENTED`** | `POST /exports` enforces `<= 500` record limits, schema versioning (`1.0.0`), and formula neutralization (`'`) on CSV cells. |
| `CASE-M21-05` | `M21` | Clean evidence inventory & atomic audit trail | `NOT_IMPLEMENTED` | **`IMPLEMENTED`** | Excludes quarantined/blocked artifacts and raw storage paths, excludes T13 synthetic outputs, and writes `ANALYTICS_ACCESSED`/`REPORT_*` audit entries into hash-chained PostgreSQL audit logs. |

---

## 3. Separate Administrator Dashboard Requirements (`ADMIN-01`–`ADMIN-07` Reference)

- `ADMIN-01`..`ADMIN-07` (department queue filtering, SLA/priority sorting, emergency highlighting, interactive analytics/KPIs, officer workload sorting, Quick Triage assignment/actions, and filter-preserving `returnTo` navigation into `CaseDetailPage`) are integrated cleanly on `feature/unified-dashboard-integration` without altering the `142` individual requirement denominator (`M01`–`M22`).
