# CIPHER Report & Secure Data Export Specification (`M21`)

**Endpoints (`POST` require valid session + `X-CSRF-Token`, returning `Cache-Control: no-store, private`):**
- `POST /api/v1/grievances/{grievance_id}/reports/preview` -> JSON `CaseReportPreviewResponse`
- `POST /api/v1/grievances/{grievance_id}/reports/pdf` -> `application/pdf` attachment
- `POST /api/v1/grievances/{grievance_id}/exports` -> `application/json` or formula-safe UTF-8 `text/csv` attachment (`max_records <= 500`)

**Services:** `backend/app/services/report_service.py`, `backend/app/services/pdf_renderer.py`

## 1. Report Types & Server-Enforced Redaction Profiles
- **Report Types:** `CASE_SUMMARY`, `DETAILED_INVESTIGATION`, `INVESTIGATION_HISTORY`, `EVIDENCE_INVENTORY`, `RESOLUTION_SUMMARY`.
- **Redaction Profiles:**
  - `INTERNAL_INVESTIGATION`: Operational officer scope; excludes `SUPERVISOR_ONLY` notes and keeps citizen contacts masked unless sensitive clearance allows reveal.
  - `SUPERVISOR_AUTHORIZED`: Requires supervisor role and prohibits read-only auditors (`403 PROFILE_NOT_AUTHORIZED`).
  - `CITIZEN_SAFE`: Strips internal & supervisor notes, strips internal officer actor IDs, strips exact coordinates, and uses `CITIZEN_SAFE` timeline scope.
  - `REDACTED_EXTERNAL`: Strictest external disclosure; replaces complainant/officer names, actor IDs, contacts, street addresses, and raw narratives with `[REDACTED]` / `[REDACTED STREET]` before rendering or serialization.
- **Restricted Cases (`is_restricted=True`):** External profiles and structured CSV/JSON exports are blocked (`403 RESTRICTED_EXPORT_BLOCKED`) unless explicit `sensitive_clearance + can_view_sensitive_fields + can_export_masked` are held.

## 2. PDF, Evidence, CSV & Audit Guarantees
- **Content Exclusion First:** Redaction runs on the canonical `CaseReportPreviewResponse` before `render_case_report_pdf`, JSON dump, or CSV serialization runs. PDF `Info` metadata (`title`, `author`, `creator`, `subject`) is explicitly scrubbed.
- **Multilingual PDF Rendering:** Uses `fpdf2` + `uharfbuzz` text shaping with bundled SIL Open Font License 1.1 `NotoSans` + `NotoSansDevanagari` TTF fallback (`backend/app/assets/fonts/`) supporting English, Hindi, and Marathi on A4 pages with repeated table headers and `Page X of Y`.
- **Provenance & Non-Endorsement:** Every report embeds data provenance (`DEMONSTRATION FIXTURE` / `OPERATIONAL RECORD`), SLA/workflow provenance, `ML PREDICTION STATUS: UNAVAILABLE`, and `"NOT AN OFFICIALLY SIGNED OR ELECTRONICALLY ENDORSED RECORD"`.
- **Evidence Integrity:** Only `RELEASED` + `CLEAN` evidence artifacts are included; quarantined/blocked artifacts are counted in summary only, and raw storage keys/paths are never exposed.
- **CSV Formula Neutralization:** Every cell starting with `=`, `+`, `-`, `@`, `\t`, or `\r` (including after leading whitespace) is prefixed with `'` (`neutralize_csv_cell`).
- **Atomic Audit Logging:** `REPORT_PREVIEWED`, `REPORT_GENERATED`, `REPORT_EXPORTED`, and `REPORT_EXPORT_DENIED` persist atomically into PostgreSQL `audit_logs` and SHA-256 hash-chained `case_audit_entries` without storing PII or message bodies.
