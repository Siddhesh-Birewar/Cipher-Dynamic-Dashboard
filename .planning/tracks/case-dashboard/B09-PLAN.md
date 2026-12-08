# B09-PLAN.md — Case Analytics, Reports & Secure Data Export (`M20`, `M21`)

- **Branch:** `feature/b09-case-analytics-reports` (branched from verified B08 commit `c4d138b8929a56473d8d073e8afac433c981d56f`, `CIPHER CI` run `47907947854` `success`)
- **Strategy:** Backend-first (derive analytics & redacted exports directly from authoritative B00–B08 PostgreSQL tables without redundant analytics tables; Alembic remains at `0010_case_comm_timeline_audit`), bundle SIL OFL fonts for `fpdf2` + `uharfbuzz`, sync OpenAPI/TS types, build functional DS01 `Analytics & Reports` tab UI. DS02 remains deferred.
- **Authorization Note:** Executed on feature branch `feature/b09-case-analytics-reports` under Siddhesh Birewar's development authorization; independent PR review from Swaroop Maluskar remains required before merging shared changes into `main`.

## Scope & Architecture
1. **M20 Deterministic Case Analytics (`backend/app/services/analytics_service.py`):**
   - Category-specific completeness computed dynamically over visible configured fields, intake metadata, spatial fields, and operational records, excluding `NOT_APPLICABLE`, `RESTRICTED`, and `UNAVAILABLE` items from denominators without penalizing anonymous or restricted cases, and separating completeness from workflow progress.
   - Timezone-aware investigation duration analytics normalizing naive timestamps to UTC, merging overlapping stage/status intervals, clamping negative clock skews (`clock_anomaly_detected=True`, `0.0h`), never fabricating missing timestamps, and counting reopening cycles.
   - Workflow & action progress derived strictly from B07 tasks, notes, recommendations, coordination requests, and B08 citizen communications.
   - 10 deterministic rule-based risk/attention indicators (`is_statistical_prediction=False`), keeping operational ML predictions explicitly `UNAVAILABLE`.
   - Authorized B04/B05 related-grievance aggregation excluding restricted cases outside caller clearance and excluding synthetic ML corpora.
2. **M21 Secure Reports & Structured Exports (`backend/app/services/report_service.py`, `backend/app/services/pdf_renderer.py`):**
   - Single server-side redacted structured builder supporting 5 report types (`CASE_SUMMARY`, `DETAILED_INVESTIGATION`, `INVESTIGATION_HISTORY`, `EVIDENCE_INVENTORY`, `RESOLUTION_SUMMARY`) and 4 server-enforced redaction profiles (`INTERNAL_INVESTIGATION`, `SUPERVISOR_AUTHORIZED`, `CITIZEN_SAFE`, `REDACTED_EXTERNAL`).
   - Actual content exclusion prior to PDF generation, CSV export formula-injection neutralization (`'`), JSON schema versioning (`1.0.0`) with `<= 500` record bounds, quarantined/raw-path evidence exclusion, T13 synthetic preview exclusion, and explicit provenance & non-endorsement disclaimers.
   - Bundled SIL OFL-1.1 `NotoSans` + `NotoSansDevanagari` TTF fonts shaped with `uharfbuzz` (`fpdf2` fallback font support) for clean English, Hindi, and Marathi A4 multi-page rendering with scrubbed PDF metadata.
   - Atomic audit logging (`ANALYTICS_ACCESSED`, `REPORT_PREVIEWED`, `REPORT_GENERATED`, `REPORT_EXPORTED`, `REPORT_EXPORT_DENIED`) into both `audit_logs` and hash-chained `case_audit_entries`.
3. **Functional DS01 UI:** `CaseAnalyticsReportsPanel.tsx` integrated into `Tab 7: Analytics & Reports` using `--cipher-*` CSS tokens and `ChartContainer`.
