# B01 Completion Summary — Case Header, Complainant Information & Authorized Intake Integration

**Branch:** `feature/case-dashboard`
**Base Tag:** `v0.1.0-foundation` (`02f4cf7bd2097b56ff6ad4197e7895c1ceb72877`)
**B01 Overall Status:** **COMPLETE** *(with `CASE-M03-03` audio playback infrastructure explicitly deferred to `M07` evidence storage; `18/19` B01-targeted requirements implemented & verified, `1` explicitly deferred to `M07`, and `M02-05` remaining scheduled in `B08`)*

---

## 1. Authorized Backend & Shared Contract Integration (Option B)

- **Endpoint:** `GET /api/v1/grievances/{grievance_id}/intake` (`backend/app/api/v1/shared/grievances.py`) returning `CaseIntakeResponse` (`shared/openapi/openapi.json` -> `18` OpenAPI paths; zero modifications to existing 17 routes, queue items `GrievanceListItem`, or status mutation responses `GrievanceDetail`).
- **Response Cache Headers:** `Cache-Control: no-store, private`, `Pragma: no-cache`, `Vary: Cookie`.
- **Database Migration:** Alembic revision `0003_case_intake_records` (revising `0002_core_grievance_persistence`), adding normalized 1:1 `grievance_intake_records` table (`ON DELETE CASCADE`, UTC timestamps, immutable narrative handling, translation & transcript metadata, `data_provenance`). No generic update/overwrite path exists for `original_complaint_text`.
- **Fictional Seed Fixtures (`11` of `12` cases):** Includes bilingual Marathi/English complaint (`CIP-DEMO-2026-0042`), voice-recorded + transcript without translation (`CIP-DEMO-2026-0043`), PII-flagged narrative/transcript triggering server redaction for non-cleared officers (`CIP-DEMO-2026-0051`), general walk-in without translation/audio/transcript (`CIP-DEMO-2026-0110`), restricted special-cell records (`0084`, `0092`, `0099`), and explicit missing intake record (`CIP-DEMO-2026-0115`).

---

## 2. Authorization & 7-Field Redaction Matrix

Enforces `authorize_case_read` (`401` unauthenticated, `404 CASE_NOT_FOUND` on restricted cases without clearance, `403 FORBIDDEN_CASE_ACCESS` cross-domain / cross-jurisdiction) **plus** server-side field clearance (`can_view_sensitive_fields and sensitive_clearance and "ROLE_READONLY_AUDITOR" not in actor.roles`) preserving all persona privileges in `backend/app/core/personas.py`:

| Field Area | Non-Cleared Officers & Read-Only Auditor (`can_view_sensitive_fields=False`) | Cleared Safeguarding Officers (`can_view_sensitive_fields=True`, Scoped) |
|---|---|---|
| `complainant_identity` | `complainant_reference` pseudonym only; `complainant_display_name = None` (`MASKED`/`REDACTED`) | Fictional authorized display label when case record authorizes reveal (`VISIBLE`) |
| `contact_details` | `contact_summary_masked` only; `contact_authorized_detail = None` (`MASKED`/`REDACTED`) | Fictional liaison/contact when in scope (`VISIBLE`) |
| `precise_location` | `precise_location_label = None` (`REDACTED` or `UNAVAILABLE`) | Cleared fictional safezone/location (`VISIBLE`) |
| `original_narrative` | Safe narrative (`VISIBLE`) or `original_complaint_masked_text` (`MASKED`) when PII-flagged | Full immutable narrative within authorized restricted scope (`VISIBLE`) |
| `translation` | Safe translation (`VISIBLE`) / masked translation (`MASKED`) / `None` (`UNAVAILABLE`) | Full translation when present (`VISIBLE`) |
| `voice_transcript` | Safe transcript (`VISIBLE`) / `None` (`REDACTED`) when transcript contains PII / `None` (`UNAVAILABLE`) | Cleared transcript (`VISIBLE`) when present |
| `media_reference` | `voice_media_stream_path = None` (`DEFERRED` if recorded, else `UNAVAILABLE`) | `voice_media_stream_path = None` (`DEFERRED` until M07 media infra) |

- **Audit Trail:** Emits `"INTAKE_ACCESSED"` to `audit_logs` (`target_resource="grievance:<id>:intake"`, `reason_code="INTAKE_RECORD_FOUND_MASKED" | "INTAKE_RECORD_FOUND_CLEARED" | "INTAKE_RECORD_MISSING"`) with zero complaint text, contact values, credentials, or media tokens.

---

## 3. Requirement Traceability (`19` Target Requirements)

- **Completed (`18`):** `CASE-M01-01`–`08`, `CASE-M02-01`–`04`, `CASE-M02-06`, `CASE-M03-01`, `CASE-M03-02`, `CASE-M03-04`, `CASE-M03-05`, `CASE-M03-06`.
- **Placeholder / Deferred Media (`1`):** `CASE-M03-03` (*"Play/access original voice recording, if available"*) — deferred honestly until authorized M07 signed media infrastructure (`voice_media_status = "DEFERRED_MEDIA_INFRA"` / `UNAVAILABLE`, zero fake `<audio>` player).
- **Deferred Outside B01 (`1`):** `CASE-M02-05` (*citizen communication history*) scheduled in `B08`.

---

## 4. Verification Summary

- **Backend:** `uv lock --check`, `ruff check .`, `ruff format --check .`, **`44` Pytest passing** (`34` baseline + `10` new tests in `test_case_intake.py` including live PostgreSQL persistence, idempotent seeding, and isolated schema `alembic upgrade -> downgrade -> upgrade`).
- **Frontend:** `tsc` (`0` errors), `eslint` (`0` warnings/errors), `prettier --check .`, **`32` Vitest passing** (`9` files including `6` B01 unit/integration/`axe-core` tests verifying lazy fetch on overview only, missing intake `Case Summary` vs `Original Complaint Unavailable` separation, 503 recovery, and logout cache cleanup), and `vite build` (`CaseDetailPage` `61.74 kB`, main `494.74 kB`).
- **Live Browser (`1440x900` & `390x844`):** Verified across Financial Fraud & Bilingual (`0042`), Unassigned Voice/Transcript (`0043`), General Walk-In (`0110`), Missing Intake (`0115`), Restricted (`0084`), Logout/Persona isolation, and Admin Dashboard (`/dashboard/admin`), with `0` console/HTTP `>=400` errors.
