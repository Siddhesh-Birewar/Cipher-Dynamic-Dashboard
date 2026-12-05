# CIPHER — Proposed Shared API Contracts (`/api/v1/`)

> [!IMPORTANT]
> Status: **D03 Foundation + D04 Auth/Queue + D05 Dynamic Engine + B01 Authorized Intake Endpoint Active (`18` OpenAPI Paths); Remaining Domain Feature Endpoints Proposed (`D07`–`D08`)**.
> - **Implemented & OpenAPI-Exported (`D03`–`B01`)**: Health (`2`), system info (`1`), dev auth (`4`), dashboard overview & workspace config (`2`), and grievance/dynamic schema/prediction/lifecycle/intake endpoints (`9`).
> - **OpenAPI & TypeScript Sync (`FOUND-14`)**: Exported to [shared/openapi/openapi.json](../shared/openapi/openapi.json) and generated into [frontend/src/shared/api/types.generated.ts](../frontend/src/shared/api/types.generated.ts) via `./scripts/generate_api_types.sh`.
> - **Remaining domain endpoints in Section 3 below remain PROPOSED** until their target phases (`D07`–`D08`).

## 1. Conventions: Versioning, Auth, Errors, Pagination & Timestamps

- **Base Path**: `/api/v1`
- **Authentication**: `Authorization: Bearer <JWT>` (HTTP-only refresh cookie or token rotation in production; clearly isolated mock auth in `D04` dev mode).
- **Timestamps**: ISO-8601 UTC (`YYYY-MM-DDTHH:MM:SSZ`, e.g., `2026-12-04T14:30:00Z`).
- **Pagination (List Endpoints)**: Standard envelope `{ "items": [...], "total": int, "page": int, "page_size": int, "has_next": bool }` (cursor support optional for append-only timelines).
- **Standard Error Format (RFC 7807-aligned)**:

```json
{
  "error": {
    "code": "FORBIDDEN_WORKSPACE_ACCESS",
    "message": "Clearance level insufficient for requested workspace or case.",
    "details": {},
    "request_id": "req_01J..."
  }
}
```

## 2. Core Grievance Model + Dynamic Extension Mechanism

Every grievance endpoint shares a canonical core payload plus a schema-validated `dynamic_fields` extension object:
- **Core fields**: `grievance_id` (UUIDv7), `tracking_code`, `title`, `summary_short`, `domain_id`, `category_id`, `subdomain_id`, `status`, `priority`, `severity`, `emergency_flag`, `jurisdiction_id`, `department_id`, `assigned_officer_id`, `sla_due_at`, `created_at`, `updated_at`, `version` (for optimistic concurrency if `PROP-02` approved).
- **Dynamic extension**: `dynamic_fields: Record<string, unknown>` validated against the active `FormFieldDefinition[]` resolved for `(domain_id, category_id, user_clearance)`. `is_verified_only` and PII-sensitive fields are stripped or masked server-side based on caller clearance.

### D04 Implemented Auth, Overview & Mock Grievance Endpoints

| Method | Path | Protection | Purpose |
|---|---|---|---|
| `GET` | `/api/v1/auth/personas` | Dev/test only (`DEV_AUTH_DISABLED` outside `development`/`test`) | List 8 canonical non-secret fictional development personas |
| `POST` | `/api/v1/auth/login` | Dev/test only | Issue `HttpOnly` session cookie (`cipher_dev_session`), CSRF cookie, and `AuthSessionResponse` |
| `POST` | `/api/v1/auth/logout` | Cookie session + `X-CSRF-Token` | Revoke server-side session, clear cookies, and log `LOGOUT` audit event |
| `GET` | `/api/v1/auth/me` | Cookie session | Return authenticated `AdministratorIdentity` + capability summary + session expiry |
| `GET` | `/api/v1/dashboard/overview` | Cookie session + RBAC/ABAC | Compute aggregate counts strictly over authorized non-restricted/cleared subset |
| `GET` | `/api/v1/grievances` | Cookie session + RBAC/ABAC | Filtered paginated queue (`search`, `domain`, `status`, `priority`, `emergency_only`, `page`, `page_size`) |
| `GET` | `/api/v1/grievances/{grievance_id}` | Cookie session + RBAC/ABAC | Case detail with masked contact, prediction status, and `404`/`403` isolation |
| `GET` | `/api/v1/grievances/{grievance_id}/timeline` | Cookie session + RBAC/ABAC | Chronological case timeline & status transition history |
| `PATCH` | `/api/v1/grievances/{grievance_id}/status` | Cookie session + `X-CSRF-Token` + Mutation permission | Validated workflow status transition + optimistic `version` check + timeline & audit event |

### D05 Implemented Dynamic Configuration, Persistence & Prediction Endpoints

| Method | Path | Protection | Purpose |
|---|---|---|---|
| `GET` | `/api/v1/dashboard/workspace-definition` | Cookie session + Workspace scope | Resolve workspace dashboard configuration, filters, and feature flags from `shared/configs/` |
| `GET` | `/api/v1/grievances/{grievance_id}/dashboard-definition` | Cookie session + RBAC/ABAC | Resolve V1.1 case config (`DEFAULT_GENERIC_CASE` fallback on unknown), server-evaluate field visibility, mask restricted attributes |
| `PATCH` | `/api/v1/grievances/{grievance_id}/dynamic-fields` | Cookie session + `X-CSRF-Token` + Mutation permission | Type-validate & persist `dynamic_fields_json` updates with optimistic `version` check (`409` on conflict) and audit log |
| `GET` | `/api/v1/grievances/{grievance_id}/resolution-prediction` | Cookie session + RBAC/ABAC | Return `ResolutionPredictionContract` (honest `UNAVAILABLE` default until `T00`–`T14` trained model) |
| `GET` | `/api/v1/grievances/{grievance_id}/lifecycle` | Cookie session + RBAC/ABAC | Return `T00`–`T14` lifecycle timestamp sequence (`grievance_lifecycle_events`) |
| `GET` | `/api/v1/grievances/{grievance_id}/intake` | Cookie session + RBAC/ABAC + Field Clearance | Return `CaseIntakeResponse` (`M02`–`M03`): anonymized/cleared complainant identity, server-redacted contact/location/narrative/transcript visibility (`field_visibility`), translations, deferred media status, and `Cache-Control: no-store, private` |

### B02 Implemented Persistent AI Intelligence & Priority Assessment Endpoints

| Method | Path | Protection | Cache Policy | Purpose |
|---|---|---|---|---|
| `GET` | `/api/v1/grievances/{grievance_id}/ai-intelligence` | Cookie session + `authorize_case_read` + field PII redaction | `no-store, private` | Return active immutable `CaseAiIntelligenceResponse` (`assessment_id`, `assessment_version`, `is_stale`, calibration status, and honest `UNAVAILABLE` default when no live provider exists) |
| `POST` | `/api/v1/grievances/{grievance_id}/ai-intelligence/review` | Cookie session + `X-CSRF-Token` + `authorize_case_mutation` + sensitive clearance gate | `no-store, private` | Persist officer decision (`ACCEPTED` \| `CORRECTED` \| `REJECTED`) referencing exact `assessment_id` & `assessment_version` without altering raw AI summary or promoting claims to `OFFICER_VERIFIED` |
| `GET` | `/api/v1/grievances/{grievance_id}/priority-assessment` | Cookie session + `authorize_case_read` | `no-store, private` | Return operational `priority`/`severity`/`is_emergency` from canonical `grievances` cleanly separated from advisory recommendations (`UNAVAILABLE` default) |
| `PATCH` | `/api/v1/grievances/{grievance_id}/priority` | Cookie session + `X-CSRF-Token` + `authorize_priority_override` (`can_escalate_cases`) + critical/emergency policy | `no-store, private` | Execute atomic manual operational priority override (`expected_version` optimistic lock -> `409 VERSION_CONFLICT`) with mandatory rationale, `priority_override_logs`, timeline & audit entry |

### B03 Implemented Persistent Evidence, Media Streaming & Local OCR Endpoints (`6` Unique Paths / `8` Operations)

| Method | Path | Protection | Cache & Security Headers | Purpose |
|---|---|---|---|---|
| `GET` | `/api/v1/grievances/{grievance_id}/evidence` | Cookie session + `authorize_case_read` + storage health reconciliation | `no-store, private` | List evidence metadata, malware scan status, `M03-03` original citizen audio status, and read-cleared download/stream URLs without leaking raw paths |
| `POST` | `/api/v1/grievances/{grievance_id}/evidence` | Cookie session + `X-CSRF-Token` + `authorize_evidence_upload` (`403` read-only) | `no-store, private` | Bounded streaming multipart upload to quarantine (`10 MiB` default), magic-byte + structural check (`pypdf`/`Pillow`/UTF-8), duplicate SHA-256 deduplication, ClamAV `INSTREAM` scan, atomic `0o440` promotion + compensating rollback |
| `POST` | `/api/v1/grievances/{grievance_id}/evidence/{evidence_id}/rescan` | Cookie session + `X-CSRF-Token` + `authorize_case_mutation` + clearance check | `no-store, private` | Explicitly re-run malware scanner on quarantined/failed items; promotes to immutable storage only on verified `CLEAN` + SHA-256 match |
| `GET` | `/api/v1/grievances/{grievance_id}/evidence/{evidence_id}/content` | Cookie session + `authorize_evidence_access` + SHA-256 integrity verify | `nosniff`, `CSP: default-src 'none'; sandbox`, `no-store, private`, safe `Content-Disposition` | Authenticated download or sandboxed preview of `CLEAN` released bytes (`423` on quarantined/unscanned, `403` without sensitive clearance, `404` cross-case) |
| `GET` | `/api/v1/grievances/{grievance_id}/evidence/{evidence_id}/stream` | Cookie session + `authorize_evidence_access` on every request/range + SHA-256 verify | `Accept-Ranges: bytes`, `nosniff`, `CSP: default-src 'none'; sandbox`, `no-store, private` | Authenticated audio/video playback with HTTP `Range` (`206 Partial Content`, `416 Range Not Satisfiable`) |
| `GET` | `/api/v1/grievances/{grievance_id}/evidence/{evidence_id}/ocr` | Cookie session + `authorize_evidence_access` | `no-store, private` | Strictly read-only retrieval of active stored OCR output or honest `UNAVAILABLE` / `UNSUPPORTED` state (never runs inference on `GET`) |
| `POST` | `/api/v1/grievances/{grievance_id}/evidence/{evidence_id}/ocr` | Cookie session + `X-CSRF-Token` + `authorize_case_mutation` + `authorize_evidence_access` | `no-store, private` | Execute bounded native PDF (`pypdf`) or scanned PDF/image (`pypdfium2` + `Pillow` + local Ollama GLM-OCR) extraction, persisting immutable versioned `UNVERIFIED` untrusted OCR rows |
| `GET` | `/api/v1/grievances/{grievance_id}/evidence/{evidence_id}/access-history` | Cookie session + `authorize_case_read` + sensitive clearance gate | `no-store, private` | Retrieve filtered `audit_logs` security events for the attachment (excludes raw bytes and OCR text) |

### B04 Implemented Location Intelligence & Recurrence Review Endpoints (`2` Unique Paths / `3` Operations)

| Method | Path | Protection | Cache Policy | Purpose |
|---|---|---|---|---|
| `GET` | `/api/v1/grievances/{grievance_id}/location` | Cookie session + `authorize_case_read` + SQL RBAC/ABAC neighborhood filter + sensitive coordinate/address redaction | `no-store, private` | Return `CaseLocationIntelligenceResponse` (`M08-01..06`) supporting `radius_meters`, `time_window_days`, `time_basis` (`INCIDENT_OCCURRED_AT` vs `REGISTERED_AT`), and `category_filter`; omits restricted records & hidden counts cleanly |
| `PATCH` | `/api/v1/grievances/{grievance_id}/location` | Cookie session + `X-CSRF-Token` + explicit `authorize_location_mutation` (`can_edit_location=True`, rejects generic `can_update_status` alone) | `no-store, private` | Update verified location/WGS84 coordinates (`expected_version` optimistic lock -> `409 LOCATION_VERSION_CONFLICT`) with mandatory audit reason while keeping `grievance_intake_records.original_complaint_text` immutable |
| `POST` | `/api/v1/grievances/{grievance_id}/location/recurrence-review` | Cookie session + `X-CSRF-Token` + `authorize_location_recurrence_review` | `no-store, private` | Confirm or dismiss an observed `RECURRENT_LOCATION_PATTERN` referencing exact `assessment_id`, `assessment_fingerprint`, filter config, and `source_location_version` (`409 STALE_RECURRENCE_ASSESSMENT` on staleness); never auto-escalates |

## 3. Proposed Endpoint Catalog (`D07`–`D08`, Not Yet Active)

All endpoints below are **Proposed**:

| Domain Area | Proposed Endpoints | Primary Consumers |
|---|---|---|
| **Authentication & Session** | `POST /api/v1/auth/login`, `POST /api/v1/auth/refresh`, `POST /api/v1/auth/logout`, `GET /api/v1/auth/me` | Shared (`FOUND-04`, `FOUND-06`) |
| **Authorization & Policy** | `GET /api/v1/authz/workspaces`, `GET /api/v1/authz/cases/{grievance_id}/capabilities` | Shared (`FOUND-05`, `M22-01`) |
| **Taxonomy & Config Resolution** | `GET /api/v1/configs/taxonomy`, `GET /api/v1/configs/dashboards/{dashboard_id}`, `GET /api/v1/configs/cases/{grievance_id}/schema`, `POST /api/v1/dashboards/widgets/{widget_id}/query` | Engine (`M05`, `ADMIN-05`) |
| **Administrator Overview & Listing** | `GET /api/v1/admin/overview`, `GET /api/v1/grievances` (filterable by domain, category, status, priority, emergency, SLA state, department, officer, date range, search) | Dashboard A (`ADMIN-01`–`07`) |
| **Individual Grievance Details** | `GET /api/v1/grievances/{grievance_id}`, `PATCH /api/v1/grievances/{grievance_id}/dynamic-fields` | Dashboard B (`M01`–`M05`) |
| **Status Transitions & Workflow** | `GET /api/v1/grievances/{grievance_id}/workflow`, `POST /api/v1/grievances/{grievance_id}/status`, `POST /api/v1/grievances/{grievance_id}/resolve`, `POST /api/v1/grievances/{grievance_id}/reopen` | Dashboard B (`M13`, `M16`) |
| **Assignment & Jurisdiction** | `GET /api/v1/grievances/{grievance_id}/assignments`, `POST /api/v1/grievances/{grievance_id}/assign`, `POST /api/v1/grievances/{grievance_id}/transfer-jurisdiction` | Dashboards A & B (`M15`, `ADMIN-04`) |
| **Priority & Emergency Escalation** | `POST /api/v1/grievances/{grievance_id}/priority` (override with mandatory reason), `POST /api/v1/grievances/{grievance_id}/escalate` | Dashboard B (`M06`, `M16-04`) |
| **Case Notes** | `GET /api/v1/grievances/{grievance_id}/notes`, `POST /api/v1/grievances/{grievance_id}/notes` | Dashboard B (`M16-03`) |
| **Evidence Management** | `GET /api/v1/grievances/{grievance_id}/evidence`, `POST /api/v1/grievances/{grievance_id}/evidence`, `GET /api/v1/evidence/{evidence_id}/download` (short-lived signed URL + audit), `GET /api/v1/evidence/{evidence_id}/ocr` | Dashboard B (`M07`) |
| **Timeline & Audit** | `GET /api/v1/grievances/{grievance_id}/timeline`, `GET /api/v1/grievances/{grievance_id}/audit-logs` | Dashboard B (`M18`, `M19`) |
| **Citizen Communication** | `GET /api/v1/grievances/{grievance_id}/communications`, `POST /api/v1/grievances/{grievance_id}/communications` (clarification request / status update / multilingual template) | Dashboard B (`M02-05`, `M17`) |
| **Historical Case Memory** | `GET /api/v1/grievances/{grievance_id}/similar-cases` (filterable by domain, timeframe, verified-resolution availability) | Dashboard B (`M09`) |
| **Duplicate & Related Detection** | `GET /api/v1/grievances/{grievance_id}/duplicates`, `POST /api/v1/grievances/{grievance_id}/duplicates/{candidate_id}/verify` (confirm/reject link) | Dashboard B (`M10`) |
| **AI Summary & Recommendations** | `GET /api/v1/grievances/{grievance_id}/ai-intelligence`, `POST /api/v1/grievances/{grievance_id}/ai-summary/correct`, `POST /api/v1/grievances/{grievance_id}/recommendations/{rec_id}/decision` (accept/modify/dismiss) | Dashboard B (`M04`, `M14`) |
| **Resolution-Time Prediction** | `GET /api/v1/grievances/{grievance_id}/resolution-prediction` (returns structured `PredictionResponse` with honest `UNAVAILABLE` state when unsupported) | Dashboard B (`M11`, `T13`) |
| **SLA Monitoring** | `GET /api/v1/sla/overview`, `GET /api/v1/grievances/{grievance_id}/sla`, `POST /api/v1/grievances/{grievance_id}/sla/extend` (authorized extension + reason) | Dashboards A & B (`M12`, `ADMIN-06`) |
| **Reports & Exports** | `POST /api/v1/grievances/{grievance_id}/exports` (summary, investigation history, evidence inventory PDF with server-side PII redaction) | Dashboard B (`M21`) |
| **Live Events (SSE)** | `GET /api/v1/stream/workspaces/{workspace_id}`, `GET /api/v1/stream/cases/{grievance_id}` (lightweight invalidation payloads only; zero PII on event stream) | Shared (`FOUND-21`) |

## 4. OpenAPI -> TypeScript Synchronization Pipeline

1. FastAPI generates `openapi.json` deterministically from Pydantic v2 schemas (`D03`/`D05`).
2. `scripts/generate_api_types.sh` runs OpenAPI-to-TS codegen into `frontend/src/shared/api/types.generated.ts`.
3. CI verifies `git diff` is empty after re-running codegen so frontend types can never drift silently from backend contracts.

## 5. Foundation v0.1.0 & Case Track Additive Compatibility Policy

- **Implemented Endpoints (`30` Active Paths / `33` Operations in `shared/openapi/openapi.json`)**:
  - Health & System (`3`): `/health/live`, `/health/ready`, `/api/v1/system/info`
  - Dev Auth (`4`, dev/test only): `/api/v1/auth/personas`, `/api/v1/auth/login`, `/api/v1/auth/logout`, `/api/v1/auth/me`
  - Shared Workspace & Queue (`2`): `/api/v1/dashboard/overview`, `/api/v1/dashboard/workspace-definition`
  - Grievances, Dynamic Engine, Intake, Prediction & B02 Intelligence (`13`): `/api/v1/grievances`, `/api/v1/grievances/{grievance_id}`, `/api/v1/grievances/{grievance_id}/intake`, `/api/v1/grievances/{grievance_id}/ai-intelligence`, `/api/v1/grievances/{grievance_id}/ai-intelligence/review`, `/api/v1/grievances/{grievance_id}/priority-assessment`, `/api/v1/grievances/{grievance_id}/priority`, `/api/v1/grievances/{grievance_id}/timeline`, `/api/v1/grievances/{grievance_id}/status`, `/api/v1/grievances/{grievance_id}/dashboard-definition`, `/api/v1/grievances/{grievance_id}/dynamic-fields`, `/api/v1/grievances/{grievance_id}/resolution-prediction`, `/api/v1/grievances/{grievance_id}/lifecycle`
  - Evidence Management, Media Streaming & Local OCR (`6` unique paths / `8` operations): `/api/v1/grievances/{grievance_id}/evidence`, `/api/v1/grievances/{grievance_id}/evidence/{evidence_id}/rescan`, `/api/v1/grievances/{grievance_id}/evidence/{evidence_id}/content`, `/api/v1/grievances/{grievance_id}/evidence/{evidence_id}/stream`, `/api/v1/grievances/{grievance_id}/evidence/{evidence_id}/ocr`, `/api/v1/grievances/{grievance_id}/evidence/{evidence_id}/access-history`
  - Location Intelligence & Recurrence Review (`2` unique paths / `3` operations): `/api/v1/grievances/{grievance_id}/location`, `/api/v1/grievances/{grievance_id}/location/recurrence-review`
- **All Other Catalog Entries in Section 3 Remain Proposed (`D07`–`D08`)**: Frontend callers must only depend on generated schemas in `types.generated.ts` and must handle optional/nullable fields (`estimated_remaining_duration_hours: null`, `assigned_officer_name: null`, etc.) cleanly.
- **Auth & Mutation Headers**: Mutating requests (`POST /api/v1/auth/logout`, `PATCH /api/v1/grievances/{id}/status`, `PATCH /api/v1/grievances/{id}/dynamic-fields`) require both the `HttpOnly` session cookie (`credentials: 'include'`) and matching `X-CSRF-Token` header, returning standardized `ApiProblemResponse` payloads (`400`, `401`, `403`, `404`, `409 VERSION_CONFLICT`, `422`, `500`, `503`).
- **Post-Release Contract Change Rule**: Neither `feature/admin-dashboard` nor `feature/case-dashboard` may modify any existing `/api/v1/` shared endpoint path, status enum, or `ApiProblemResponse` contract without a coordinated PR reviewed by both owners and updated OpenAPI/TS types.
