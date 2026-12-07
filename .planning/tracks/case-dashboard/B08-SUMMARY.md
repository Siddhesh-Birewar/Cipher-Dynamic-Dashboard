# B08-SUMMARY.md — Citizen Communication, Case Timeline & Audit (`M02-05`, `M17`–`M19`)

- **Branch:** `feature/b08-citizen-communication-audit` (branched from verified B07 commit `c63df86eadf9e7d9cbfefb1130a10bd502c86740`, `CIPHER CI` run `47904448693` SUCCESS)
- **Status:** **`COMPLETE` (Backend Services, PostgreSQL 16 Persistence, `+9` Additive APIs, OpenAPI/TS Sync, Functional DS01 `Comms & Timeline` UI Panel, and Live Browser Smoke Test Verified)**
- **Alembic Head:** `0010_case_comm_timeline_audit` (`30` total application tables; verified `0009 -> 0010 -> 0009 -> 0010` on live PostgreSQL 16.16).
- **OpenAPI Baseline:** `65` paths / `68` operations (`+9` additive endpoints synchronized with `frontend/src/shared/api/types.generated.ts`).
- **ML & Lifecycle Invariants Preserved:** Runtime `2.1.2-t14-r1` untouched, operational predictions remain `UNAVAILABLE`, `CASE-M12-04` remains `BLOCKED`, and all communication/citizen-response lifecycle events enforce fail-closed `is_training_eligible=False`.

## 1. Exact B08 Functionality Implemented
- **Authorized Citizen Contact Profile (`M02-05`):** `case_citizen_contact_profiles` hydrated without fabricating missing phone/email (`NOT_PROVIDED`, `UNVERIFIED`, `RESTRICTED`), enforcing sensitive-clearance masking (`_mask_name`, `_mask_phone`, `_mask_email`), channel permission flags, and optimistic concurrency (`409`).
- **Communication Engine, Templates & Providers (`M17`):**
  - `shared/configs/communications/communication_templates.v1.json` + `backend/app/services/communication_templates.py`: 8 versioned templates in `en`, `hi`, `mr` with strict `allowed_variables` substitution and injection syntax rejection (`422 INVALID_TEMPLATE_VARIABLES`).
  - `backend/app/services/communication_provider.py`: `INTERNAL_PORTAL` always available (`SENT`); external `EMAIL`/`SMS` return honest `UNAVAILABLE` (`UNCONFIGURED`) by default (`CIPHER_COMM_EXTERNAL_DELIVERY_ENABLED=false`, `CIPHER_COMM_PROVIDER_MODE=disabled`); dev/test `LOCAL_TEST_SIMULATOR` emits `QUEUED` with `is_simulated=True` (prohibited in `staging`/`production`).
  - Transactional outbox/attempt persistence (`case_communication_messages` + `case_communication_delivery_attempts`), idempotency (`uq_case_comm_grievance_idempotency`), bounded retries (`comm_max_delivery_retries`), HMAC-verified provider delivery ack (`POST .../ack`), HMAC-verified citizen portal response contract (`POST .../citizen-response`) enforcing citizen owner match (`403`), and B07 info-request integration (`B08_COMMUNICATION_LINKED`).
- **Consolidated Chronological Timeline (`M18`) & Hash-Chained Audit (`M19`):**
  - `GET /api/v1/grievances/{grievance_id}/timeline/consolidated`: merges registration, `case_timeline_events`, `grievance_lifecycle_events`, SLA events & escalations, workflow tasks/resolutions, and communications with deterministic ordering, category filter, pagination, and `OFFICER_INTERNAL` vs `CITIZEN_SAFE` filtering applied before total count.
  - `GET /api/v1/grievances/{grievance_id}/audit`: returns `case_audit_entries` linked via SHA-256 hash chain (`chain_verified`) + grievance-scoped `audit_logs`, excluding tokens/secrets/raw message bodies.
- **Functional DS01 UI (`CaseCommunicationAuditPanel.tsx`):** Integrated on `Comms & Timeline` tab using `--cipher-*` tokens (`npm run lint:design` PASS), displaying contact permissions, provider readiness, template composer, delivery status, timeline scope toggle, and audit chain status.

## 2. Exact `M01`–`M22` Requirement Reconciliation (`142` Approved)
- **`IMPLEMENTED`:** `111` (`+17` from B08: `CASE-M02-05`, `CASE-M17-01..04,06`, `CASE-M18-01..03,05,07,08`, `CASE-M19-01..03,05,06`)
- **`PARTIAL`:** `13` (`+1` `CASE-M17-05` external gateway / external citizen portal deployment pending; `-4` `M18-01,08`, `M19-01,05` graduated)
- **`FOUNDATION_AVAILABLE`:** `2` (`-1` `CASE-M19-03` graduated)
- **`BLOCKED`:** `1` (`CASE-M12-04`)
- **`NOT_IMPLEMENTED`:** `15` (`-13`)
- **Total Approved (`M01`–`M22`):** **`142`**

## 3. Honest Boundaries: Implemented vs. Simulated vs. Pending Deployment
- **Internal Portal & Persistence:** Fully backed by PostgreSQL 16 (`30` tables). Internal drafts and B07 investigation notes remain isolated from citizen-visible views.
- **Delivery Processing Model:** Synchronous per-request dispatch and HMAC-authenticated webhook callbacks (`SYNCHRONOUS_REQUEST_OR_SIGNED_WEBHOOK`); **no background worker/scheduler runs automatically**.
- **External Email/SMS & Citizen Portal UI:** Disabled by default in production (`UNCONFIGURED` / `503`); local test simulator is strictly for `development`/`test`. External citizen portal login UI awaits citizen-portal integration (`CASE-M17-05`).
- **Demonstration Templates:** Templates are explicitly `DEMONSTRATION` (`is_verified_official_notice: false`), not verified official notices. Translation requests without a configured translation provider report `UNAVAILABLE_NO_PROVIDER`.
- **Audit Tamper-Evidence:** Application-level SHA-256 chaining is verified in `get_audit_history`; full cryptographic immutability in production also requires PostgreSQL `REVOKE UPDATE, DELETE` privilege separation for the app role.
