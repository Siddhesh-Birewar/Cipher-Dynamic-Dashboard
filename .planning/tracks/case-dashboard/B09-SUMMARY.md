# B09-SUMMARY.md — Case Analytics, Reports & Secure Data Export (`M20`, `M21`)

- **Branch:** `feature/b09-case-analytics-reports` (branched from verified B08 commit `c4d138b8929a56473d8d073e8afac433c981d56f`, `CIPHER CI` run `47907947854` `success`)
- **Status:** **`COMPLETE` (Backend M20/M21 Services, `fpdf2` + `uharfbuzz` Devanagari A4 PDF Renderer, `+4` Additive APIs, OpenAPI/TS Sync, Functional DS01 Tab 7 UI, Visual PDF Inspection, PostgreSQL 16 Verification, and Live Browser Smoke Test Verified)**
- **Alembic Head:** `0010_case_comm_timeline_audit` (`30` application tables + `alembic_version`; zero redundant analytics tables created).
- **OpenAPI Baseline:** `69` paths / `72` operations (`+4` endpoints synchronized with `shared/openapi/openapi.json` and `frontend/src/shared/api/types.generated.ts`).
- **ML & Lifecycle Invariants Preserved:** Runtime `2.1.2-t14-r1` untouched, operational predictions remain `UNAVAILABLE`, synthetic research preview is excluded from operational reports, `CASE-M12-04` remains `BLOCKED`, and `is_training_eligible=False` remains fail-closed.

## 1. Exact B09 Functionality Implemented
- **M20 Case Analytics (`GET /api/v1/grievances/{grievance_id}/analytics`):**
  - `CaseAnalyticsService` computes dynamic category-specific completeness across `config_fields`, `intake_record`, `location_record`, and `operational_records`, excluding `NOT_APPLICABLE`, `RESTRICTED`, and `UNAVAILABLE` fields from denominators without penalizing anonymous or restricted cases.
  - Timezone-aware investigation duration analytics (`_ensure_utc`, `_merge_intervals`, negative skew clamping with `clock_anomaly_detected`, missing timestamp reporting without fabrication, `active_investigation_hours`, `sla_paused_hours`, and reopening cycle tracking).
  - Workflow progress derived from B07 stages/tasks/notes/coordination/resolutions plus B08 unanswered info requests and unreviewed citizen responses (`PENDING_REVIEW`).
  - 10 deterministic rule-based risk indicators (`is_statistical_prediction=False`) and authorized B04/B05 related-grievance aggregation excluding restricted cases and offline ML datasets.
- **M21 Secure Reports & Structured Exports (`POST /reports/preview`, `POST /reports/pdf`, `POST /exports`):**
  - Shared redacted structured report builder supporting all 5 report types (`CASE_SUMMARY`, `DETAILED_INVESTIGATION`, `INVESTIGATION_HISTORY`, `EVIDENCE_INVENTORY`, `RESOLUTION_SUMMARY`) and 4 server-enforced redaction profiles (`INTERNAL_INVESTIGATION`, `SUPERVISOR_AUTHORIZED`, `CITIZEN_SAFE`, `REDACTED_EXTERNAL`).
  - Enforces server-side RBAC/ABAC (`403` + `REPORT_EXPORT_DENIED`), blocks unauthorized restricted-case external exports, excludes quarantined/blocked evidence and raw storage keys, excludes T13 synthetic predictions, excludes PII & unauthorized notes **before** PDF rendering or CSV/JSON serialization, scrubs PDF metadata (`Info`), neutralizes CSV formula prefixes (`=`, `+`, `-`, `@`, `\t`, `\r` prefixed with `'`), and enforces `max_records <= 500`.
  - `pdf_renderer.py` renders A4 multi-page PDFs with institutional CIPHER styling, repeated table headers, `"Page X of Y"`, provenance & non-endorsement disclaimers (`NOT AN OFFICIALLY SIGNED OR ELECTRONICALLY ENDORSED RECORD`), and bundled SIL OFL-1.1 `NotoSans` + `NotoSansDevanagari` shaped cleanly via `uharfbuzz`.
  - Records B09 audit events (`ANALYTICS_ACCESSED`, `REPORT_PREVIEWED`, `REPORT_GENERATED`, `REPORT_EXPORTED`, `REPORT_EXPORT_DENIED`) atomically into PostgreSQL `audit_logs` and SHA-256 hash-chained `case_audit_entries`.
- **Functional DS01 UI (`CaseAnalyticsReportsPanel.tsx`):** Integrated on `Tab 7: Analytics & Reports` using `--cipher-*` tokens (`npm run lint:design` PASS), displaying completeness vs. progress KPIs, category completeness, `ChartContainer` stage-duration horizontal bar chart, 10 deterministic risk badges, related cases, and report/PDF/JSON/CSV generator controls.
- **Supporting Atomic Audit Fix (`evidence_service.py`):** Updated `_reconcile_row_storage_health` and quarantine-missing branch in `rescan_evidence` to use `build_entry` + `append_committed_entry` around `mark_evidence_storage_issue`, preventing duplicate `pk_audit_logs` key collisions when inspecting missing storage objects in PostgreSQL mode.

## 2. Exact `M01`–`M22` Requirement Reconciliation (`142` Approved)
- **`IMPLEMENTED`:** `121` (`+10` from B09: `CASE-M20-01..05`, `CASE-M21-01..05`)
- **`PARTIAL`:** `12` (`-1` `CASE-M20-01` graduated)
- **`FOUNDATION_AVAILABLE`:** `2`
- **`BLOCKED`:** `1` (`CASE-M12-04`)
- **`NOT_IMPLEMENTED`:** `6` (`-9` `CASE-M20-02..05`, `CASE-M21-01..05` graduated)
- **Total Approved (`M01`–`M22`):** **`142`**
