# B01 Implementation Plan — Case Header, Complainant & Original Grievance

> [!NOTE]
> Prepared at the close of B00. **Do not start B01 without explicit authorization.**

## Goal
Deliver complete backend-backed views for **M01 — Case Header**, **M02 — Complainant Information** (`M02-01`–`04`, `06`), and **M03 — Original Grievance** (`M03-01`–`06`), while preserving shared RBAC/ABAC masking and `feature/admin-dashboard` compatibility.

## Modules & Requirements Targeted
- **M01 (`CASE-M01-01`–`08`):** Registration timestamp formatting (UTC + local display note), complainant/intake cross-links, clear restricted cell banners.
- **M02 (`CASE-M02-01`, `02`, `03`, `04`, `06`):** Complainant profile summary card inside Overview tab showing masked vs authorized clearance contact reveal (`can_view_sensitive_fields`), preferred language badge, jurisdiction/location metadata, and explicit redaction indicators (`SensitiveDataPlaceholder`).
- **M03 (`CASE-M03-01`–`06`):** Dedicated Original Grievance panel showing original complaint narrative, toggleable translated view (if present; honest unavailable if none), voice recording playback state (only when authorized media metadata exists; honest unavailable otherwise), transcript panel, intake channel, and submission UTC.

## Coordinated Shared Contract Additions Required Before B01 Implementation
1. Extend `GrievanceDetail` (via coordinated shared schema review + `./scripts/generate_api_types.sh`) with optional fields: `preferred_language`, `original_complaint_text`, `translated_complaint_text`, `has_voice_recording`, `voice_transcript_text`, `complainant_display_mode`.
2. Add optional `Alembic` migration (`0003_*`) only for approved non-sensitive columns/complainant metadata table.

## Verification Scope for B01
- Pytest: permission-gated contact masking for `DEV_FIN_FRAUD_OFFICER` vs `DEV_WOMEN_SAFETY_OFFICER` vs `DEV_READONLY_AUDITOR`.
- Vitest + `axe-core`: M01/M02/M03 components, missing translation/audio honest unavailable states.
- Live browser checks across non-restricted, restricted, and general grievance records.
