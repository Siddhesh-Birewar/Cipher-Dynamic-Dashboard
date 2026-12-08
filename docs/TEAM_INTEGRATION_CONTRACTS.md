# CIPHER Team Integration Contracts (`B11` Handover)

- **Authoritative Contract Spec:** [shared/openapi/openapi.json](../shared/openapi/openapi.json) (`69` paths, `72` operations)
- **Generated Client Types:** [frontend/src/shared/api/types.generated.ts](../frontend/src/shared/api/types.generated.ts)
- **Synchronization Command:** `./scripts/generate_api_types.sh`

---

## 1. Cross-Dashboard & External Teammate Boundaries

### 1.1 Teammate Module A — Citizen Grievance Intake & Citizen Portal (`B11`)
- **Current Gap:** No public/citizen `POST /api/v1/grievances` route is exposed in the officer backend yet (`CIPHER` case creation enters `grievances` + `grievance_intake_records`).
- **Required Ingestion Contract (`B11`):**
  - Target additive route to implement in `B11`: `POST /api/v1/intake/grievances` (authenticated via service token / OIDC client credentials, NOT officer dev cookies).
  - Required canonical enumerations enforced by PostgreSQL `CheckConstraint`s in `backend/app/models/grievance.py`:
    - `status`: `"SUBMITTED" | "TRIAGE" | "IN_REVIEW" | "CLARIFICATION_REQUESTED" | "ASSIGNED" | "ESCALATED" | "RESOLVED" | "REOPENED" | "CLOSED"`
    - `priority`: `"P1" | "P2" | "P3" | "P4"`
    - `severity`: `"CRITICAL" | "HIGH" | "MEDIUM" | "LOW" | "UNKNOWN"`
    - `sla_state`: `"ON_TRACK" | "AT_RISK" | "BREACHED" | "PAUSED" | "COMPLETED" | "UNAVAILABLE"`
  - Immutable `grievance_intake_records` (1:1) must store original narrative, optional translation metadata, masked PII projection, and voice transcript/attachment linkage (`CASE-M03-03` once citizen audio uploads stream into `/api/v1/grievances/{id}/evidence`).
  - Fail-Closed Training Guard: Any initial `grievance_lifecycle_events` inserted by intake MUST set `is_training_eligible = False` unless real governance-approved labeling is enabled explicitly.
- **Citizen Portal Communication & Webhook Contracts (Ready Now):**
  - Inbound citizen reply: `POST /api/v1/grievances/{grievance_id}/communications/citizen-response`
    - Security: Requires HMAC-SHA256 header (`X-Cipher-Webhook-Signature` / citizen portal shared secret) and strict complainant identity match (`403` on mismatch). Returns `503` fail-closed when webhook secrets are unconfigured outside dev/test.
  - External provider delivery callback: `POST /api/v1/grievances/{grievance_id}/communications/messages/{message_id}/ack`
    - Security: Requires HMAC-SHA256 signature verification; updates `case_communication_delivery_attempts` and thread message states atomically.

### 1.2 Teammate View B — AI Summarization, Classification, RAG & Admin Governance
- **AI Intelligence & Priority (`CaseIntelligenceProvider`):**
  - Outputs map strictly to versioned `ai_intelligence_records` (`B02`, `M04-01..05`) and advisory `priority_assessments` (`M06-03..05`).
  - **Invariants:** Never auto-promote `AI_SUGGESTED` claims to `OFFICER_VERIFIED`; respect `CIPHER_EXTERNAL_AI_ENABLED=false` default so restricted/sensitive PII is never sent externally without clearance.
- **Historical Memory & Semantic Duplicates (`HistoricalCaseProvider` & `DuplicateCandidateProvider`):**
  - Interfaces defined in `backend/app/services/historical_duplicate_interfaces.py`.
  - **Invariants:** Operational backend uses `Local` / repository providers cleanly; external View B RAG providers must honor caller `jurisdiction_id` / `is_restricted` scope (`404` exclusion of unauthorized restricted cases) and fail closed to `UNAVAILABLE` if offline.
- **Admin Dashboard Coordination:**
  - Shared endpoints `GET /api/v1/admin/grievances`, `GET /api/v1/admin/officers`, and `PATCH /api/v1/admin/grievances/{id}/assignment` preserve backward compatibility with `AdminDashboardPage` (`ADMIN-01`–`ADMIN-07`).

---

## 2. Security, Session, CSRF & Concurrency Guarantees (Verified)
- **Authentication:** `HttpOnly` session cookie; fails closed (`401`) on missing/expired sessions. Dev persona switcher (`DevCookieAuthService`) refuses startup and endpoints (`403`/`404 DEV_AUTH_DISABLED`) outside `development`/`test`. Must be swapped for OIDC/JWT in `production`.
- **CSRF Protection:** Every state-changing non-webhook `POST` / `PATCH` endpoint enforces double-submit `X-CSRF-Token` validation (`403` when absent/mismatched).
- **RBAC + ABAC Masking:**
  - Special restricted cells (`WOMEN_SAFETY`, `CHILD_PROTECTION`, `SENSITIVE_CONTENT_REVIEW`) return `404 CASE_NOT_FOUND` (masked) to uncleared callers across queue listings, detail routes, related trends, duplicates, analytics, and reports.
  - Cross-domain/jurisdiction access on non-restricted cases returns `403 FORBIDDEN_CASE_ACCESS`.
  - `ROLE_READONLY_AUDITOR` can inspect audit/analytics routes within scope and is rejected (`403`) on all mutating routes.
- **Optimistic Concurrency & Idempotency:**
  - Case mutations (`status`, `priority`, `assignment`, `location`, `workflow/*`, `sla/*`) validate `expected_version` / `expected_record_version`, returning HTTP `409 VERSION_CONFLICT` with zero partial commit.
  - Communication dispatch validates `idempotency_key` via `uq_case_comm_grievance_idempotency` (safe idempotent replay).
- **No-Store Sensitivity Caching:** Sensitive case detail, intake, evidence, communication, analytics, and audit responses emit `Cache-Control: no-store, private`.

---

## 3. Frozen ML Boundary (`2.1.2-t14-r1`)
- Pinned release manifest: [scripts/resolution_prediction_release_pin.json](../scripts/resolution_prediction_release_pin.json) (`runtime_version: "2.1.0-t12"`, `release_schema_version: "2.1.1-t13-sec"`, `operational_predictions_enabled: false`, `allow_pickle_or_joblib: false`).
- Operational `/resolution-prediction` returns honest `UNAVAILABLE`. Authorized `ADMIN` Research Preview (`/resolution-prediction/research-preview`) requires explicit `CIPHER_RESEARCH_PREVIEW_ENABLED=true`, is blocked in `production`, and is excluded from all case PDF/CSV/JSON reports.
