# CIPHER — Dashboard Requirements Overview

> [!NOTE]
> The **single authoritative list of all requirement IDs, statuses, and traceability mappings** is maintained in [.planning/REQUIREMENTS.md](../.planning/REQUIREMENTS.md). This document summarizes module boundaries and engineering recommendations without duplicating the requirement table.

## 1. Scope Summary (Calculated Counts)

| Scope Category | Prefix | Count | Approval Status |
|---|---|---|---|
| **Individual Case Intelligence Dashboard (M01–M22)** | `CASE-M01`..`CASE-M22` | **142** | **Approved** |
| **Shared Foundation Requirements** | `FOUND-01`..`FOUND-21` | **21** | **Approved** |
| **Administrator Dashboard Capabilities** | `ADMIN-01`..`ADMIN-07` | **7** | **Approved** |
| **Total Approved Scope** | — | **170** | **Approved** |
| **Proposed Engineering Requirements** | `PROP-01`..`PROP-15` | **15** | **Pending Approval** |

## 2. Dashboard A vs. Dashboard B Responsibilities

- **Dashboard A — Administrator Dashboard (`ADMIN-01`–`ADMIN-07`)**: Provides department-level grievance queues, multi-criteria filtering, emergency highlighting, officer/department assignment workflows, workspace analytics, aggregate SLA monitoring, and navigation into individual cases while preserving active queue filters (`FOUND-20`).
- **Dashboard B — Individual Case Intelligence Dashboard (`M01`–`M22`)**: Provides comprehensive single-case inspection, investigation, AI-assisted intelligence, workflow governance, communication, auditability, and redacted reporting across **22 approved modules**:
  - **Core Identity & Context (`D07-B`)**: `M01` Case Header (8), `M02` Complainant Information (6), `M03` Original Grievance (6), `M04` AI-Generated Case Summary (6).
  - **Schema-Driven Fields (`D05` + `D07-B`)**: `M05` Dynamic Domain-Specific Information (6).
  - **Risk, SLA & Workflow (`D07-B`)**: `M06` Priority & Severity Intelligence (7), `M12` SLA Monitoring (7), `M13` Dynamic Workflow (6).
  - **Assignment, Actions & Accountability (`D07-B`)**: `M15` Department & Officer Assignment (6), `M16` Case Actions (7), `M17` Citizen Communication (6), `M18` Case Timeline & Activity (8), `M19` Audit & Accountability (6).
  - **Advanced Intelligence, Media & Reporting (`D08` + `T13`)**: `M07` Evidence Management (7), `M08` Location Intelligence (6), `M09` Historical Case Memory (7), `M10` Duplicate & Related Case Detection (6), `M11` Resolution Time Prediction (6), `M14` AI Action Recommendations (7), `M20` Case Analytics (5), `M21` Reports & Export (5).
  - **Cross-Cutting Security & UX (`D02`/`D04`/`D07-B`)**: `M22` Security and User Experience (8).

## 3. Proposed Engineering Requirements (`PROP-01`–`PROP-15`): Prerequisite Recommendations

All 15 proposed engineering requirements remain **Pending Approval** in [.planning/REQUIREMENTS.md](../.planning/REQUIREMENTS.md). Below is the engineering classification recommended for user sign-off before `D05`/`D07`:

### Recommended Mandatory Safety & Engineering Prerequisites (11 items)
1. **`PROP-02` Concurrent editing protection**: Prevents two officers from silently overwriting status, assignments, or verified fields via optimistic version checks (`ETag`/`version`).
2. **`PROP-04` AI output provenance**: Links every AI summary, classification, or recommendation to `model_version`, `prompt/pipeline_id`, timestamp, and confidence for `M19` auditability.
3. **`PROP-05` Graceful AI service degradation**: Ensures core triage, forms, SLA timers, and case resolution remain 100% operational if AI/prediction services are disabled or offline.
4. **`PROP-06` Evidence integrity verification**: Enforces SHA-256 checksums on upload and retrieval (`M07` chain of custody).
5. **`PROP-08` Secure file upload validation**: Enforces MIME allowlist, size limits, and scan status gating before inline preview (`M07`).
6. **`PROP-09` Idempotent case actions**: Prevents duplicate status transitions, assignments, or citizen messages on network retries (`M16`, `M17`).
7. **`PROP-10` Generic fallback dashboard**: Provides safe baseline rendering when domain/category is unknown or newly added (`CASE-M05-06`).
8. **`PROP-11` Reclassification handling**: Preserves historical field values while re-evaluating dynamic schemas, workflow stages, and SLA policies when an officer changes domain/category.
9. **`PROP-12` Timezone management**: Stores all timestamps in UTC and formats consistently in user/jurisdiction timezone (`Asia/Kolkata`) to avoid SLA drift.
10. **`PROP-15` Demo and production separation**: Isolates fictional mock fixtures (`FOUND-11`) and mock auth (`FOUND-04`) behind explicit non-production flags.
11. **`PROP-01` Configuration versioning**: Tracks schema/workflow versions on each grievance so historic cases remain interpretable after config updates.

### Recommended Operational & Quality Enhancements (4 items)
- **`PROP-03` Draft autosaving**: Improves officer UX on long notes/proposals (`M16`), complementing `CASE-M22-08`.
- **`PROP-07` Data retention and deletion policies**: Required before production deployment with real citizen records.
- **`PROP-13` Accessibility validation**: Automates WCAG keyboard/contrast checks (`axe`/Playwright) alongside `CASE-M22-06`.
- **`PROP-14` Database backup and recovery**: Operational runbook prerequisite prior to production launch.
