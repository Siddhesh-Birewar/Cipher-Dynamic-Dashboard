# CIPHER — Security, Privacy & AI Safety Architecture

> [!CAUTION]
> **This repository is public.** Zero secrets, credentials, raw grievance datasets, citizen PII, real case narratives, evidence files, unredacted logs, or sensitive model artifacts may ever be committed.

## 1. Repository & Data Hygiene

1. **Allowlist-Only Imports**: Reference artifacts from `~/Downloads/CIPHER` are imported strictly by explicit allowlist ([migration-manifest.md](migration-manifest.md)). Raw datasets, narratives, evidence, and PDFs are excluded.
2. **Defense-in-Depth Beyond `.gitignore`**: [.gitignore](../.gitignore) excludes `.env*`, keys, `datasets/`, `evidence/`, `uploads/`, `logs/`, `ml/artifacts/`, and `graphify-out/`, **and** contributors must inspect `git diff --cached` before every commit.
3. **External AI Provider Boundary**: Sensitive citizen/case PII and restricted case narratives (`CSAM_CRITICAL`, `SEXUAL_ABUSE_SENSITIVE`, `WOMEN_SAFETY_SENSITIVE`) must **never** be transmitted to external third-party AI APIs.

## 2. Least-Privilege Access Control (RBAC + ABAC)

- **Server-Side Enforcement (`CASE-M22-02`)**: Frontend visibility (`CASE-M22-01`) only hides unavailable UI controls; every API route, field projection, evidence download, and export executes a server-side policy guard checking:
  1. **Role (`RBAC`)**: `ROLE_CITIZEN`, `ROLE_INTAKE_TRIAGE_OFFICER`, `ROLE_CYBER_OFFICER`, `ROLE_FINANCIAL_CELL`, `ROLE_WOMEN_SAFETY_OFFICER`, `ROLE_CHILD_SAFEGUARDING_OFFICER`, `ROLE_SENSITIVE_CONTENT_SPECIALIST`, `ROLE_DISTRICT_ADMIN`, `ROLE_SUPERVISOR`.
  2. **Attributes (`ABAC`)**: `access_policies` per `workspace_id`, `department_id`, `jurisdiction_id`, `clearance_level`, and `is_restricted` / `sensitivity_flags`.
- **Complainant PII Masking (`CASE-M02-06`)**: Contact phone/email, financial account/UTR IDs, and restricted complainant identities are masked server-side unless the caller holds explicit permission and (where required) logs an override/access reason.
- **Export Redaction (`CASE-M21-05`)**: PDF/report exports redact PII and restricted evidence references according to caller clearance; restricted safeguarding queues disable public export (`NO_PUBLIC_EXPORT`).

## 3. Mock Authentication vs. Production Authentication

- **Mock Auth (`D04` Dev/Test Only)**: Uses explicitly fictional officer personas (`FOUND-11`), non-production demo flags (`is_demo`), and local test tokens to validate RBAC/ABAC UI and API behavior. **Mock authentication provides ZERO production security** and must be disabled/blocked whenever production environment mode is active (`PROP-15`).
- **Production Auth**: Requires signed, short-lived JWTs with refresh rotation, strong password/MFA or institutional SSO/OAuth2 integration, HTTPS-only cookies/headers, and rate limiting.

## 4. Human Authorization & AI Untrusted-Data Boundary

- **AI Outputs Are Untrusted Data**: Classification predictions, summaries, entity extractions, priority suggestions, duplicate candidates, and action recommendations (`M04`, `M06`, `M09`, `M10`, `M14`) are treated strictly as untrusted advisory inputs validated by Pydantic schemas.
- **No Autonomous Sensitive Actions (`CASE-M14-07`)**: AI never updates case status, assigns officers, transfers jurisdiction, triggers citizen communication, merges/closes duplicates, overrides SLA/priority, or closes cases without explicit human confirmation (`CASE-M22-07`).
- **Tamper-Resistant Audit Trail (`M19`)**: All `ALLOW`/`DENY` policy decisions, human overrides (with mandatory reason `CASE-M19-05`), AI recommendation decisions, and evidence accesses write immutable records to `audit_logs`.

## 5. Evidence Security (`M07`, B03 Active Pipeline)

- **Upload Validation (`PROP-08`), Structure & Symlink Defense**: Bounded chunked streaming (`CIPHER_MAX_EVIDENCE_UPLOAD_BYTES=10485760`), non-symlink private quarantine/object roots outside static web roots, safe display filenames, magic-byte + structural verification (`pypdf` active PDF script/JavaScript rejection, `Pillow` decompression-bomb `ocr_max_image_pixels` verification, incremental UTF-8 + `<script`/`<svg` chunk checks), and incremental SHA-256 checksums (`PROP-06`).
- **Malware Scan Gating & Fail-Closed Quarantine**: Isolated ClamAV Docker profile (`docker compose --profile security up -d --no-deps clamav` exposing `127.0.0.1:3310`) via pure-socket `zINSTREAM\0` (zero shell execution/filename interpolation). When ClamAV is stopped or unreachable, `UnavailableMalwareScannerProvider` fails closed (`SCAN_UNAVAILABLE`), keeping uploads quarantined and returning HTTP `423` on `/content`, `/stream`, and `/ocr`; genuine `INFECTED` detections (verified with EICAR fixture) discard quarantine binaries and never increment `evidence_count`.
- **Hardened Content & Range Streaming**: Every `/content` and `/stream` (`206`/`416`) request re-verifies RBAC/ABAC, sensitive clearance (`403`), cross-case ownership (`404`), and SHA-256 object integrity, returning `X-Content-Type-Options: nosniff`, `Content-Security-Policy: default-src 'none'; sandbox`, `Cache-Control: no-store, private`, and sanitized `Content-Disposition`.
- **Untrusted Local OCR Boundary**: Native PDF text (`pypdf`, `BSD-3-Clause`) runs before rasterized fallback (`pypdfium2`, `Apache-2.0`/`BSD-3-Clause` + `Pillow`, `MIT-CMU` + local loopback Ollama `http://127.0.0.1:11434` with bounded pages/pixels/dimensions/characters/concurrency). Extracted OCR text is stored separately with `is_untrusted_text=True` and `officer_verified_status='UNVERIFIED'`, XSS-filtered, never auto-verifies facts or updates priority, and never calls external services without `CIPHER_EXTERNAL_OCR_AUTHORIZED=true` and non-sensitive status.

---

## 5. D04 Development Authentication & Persona-Permission Matrix

- **Environment Fail-Closed Policy**:
  - `CIPHER_AUTH_MODE=development` is permitted **only** when `CIPHER_ENV` is `development` or `test`.
  - Backend configuration validation rejects `CIPHER_AUTH_MODE=development` whenever `CIPHER_ENV` is `staging` or `production`.
  - When `CIPHER_ENV=production` with `CIPHER_AUTH_MODE=production`, `/api/v1/auth/personas` (`404 DEV_AUTH_DISABLED`) and `/api/v1/auth/login` (`403 DEV_AUTH_DISABLED`) fail closed, and frontend production builds (`!import.meta.env.DEV`) disable persona selection UI.
- **Session & CSRF Boundary**:
  - Sign-in (`POST /api/v1/auth/login`) issues a server-authoritative session in `DevSessionStore` with `HttpOnly`, `SameSite=Lax` cookie `cipher_dev_session` and CSRF cookie `cipher_csrf_token` + response token stored only in React memory.
  - All mutating endpoints (`POST /api/v1/auth/logout`, `PATCH /api/v1/grievances/{id}/status`) enforce `X-CSRF-Token` constant-time validation against the server session.
  - Client headers (`X-Persona-Id`, `X-Roles`, `X-Actor-Id`) are ignored.
- **Restricted `404` Masking vs `403` Policy**:
  - Restricted cases (`WOMEN_SAFETY`, `CHILD_PROTECTION`, `SENSITIVE_CONTENT_REVIEW`) return `404 CASE_NOT_FOUND` to unauthorized callers (including `DEV_DISTRICT_ADMIN` and `DEV_READONLY_AUDITOR`) so record existence is never leaked.
  - Non-restricted out-of-scope cases (cross-domain, cross-subdomain, cross-jurisdiction) return `403 FORBIDDEN_CASE_ACCESS` without revealing record metadata.

### Canonical Fictional Personas (8 Active + 1 Inactive Verification Account)

| Persona ID | Frozen Role(s) | Workspaces | Domain / Category Scope | Jurisdictions | Sensitive Clearance | Mutations Permitted |
|---|---|---|---|---|---|---|
| `DEV_DISTRICT_ADMIN` | `ROLE_DISTRICT_ADMIN`, `ROLE_SUPERVISOR` | `DISTRICT_OVERVIEW`, `CYBERCRIME_WORKSPACE`, `GENERAL_GRIEVANCES` | `CYBERCRIME`, `PROPERTY_THEFT` (non-restricted) | `DIST-01` | No (`404` on restricted) | Yes |
| `DEV_CYBER_ADMIN` | `ROLE_CYBER_SUPERVISOR`, `ROLE_CYBER_OFFICER` | `CYBERCRIME_WORKSPACE` | All 5 cybercrime categories | `DIST-01` | No | Yes |
| `DEV_FIN_FRAUD_OFFICER` | `ROLE_FINANCIAL_CELL`, `ROLE_CYBER_OFFICER` | `CYBERCRIME_WORKSPACE` | `CYBER_FINANCIAL_FRAUD` only | `DIST-01`, `DIST-02` | No | Yes |
| `DEV_WOMEN_SAFETY_OFFICER` | `ROLE_WOMEN_SAFETY_OFFICER`, `ROLE_WOMEN_SAFETY_LIAISON` | `WOMEN_SAFETY` | `RESTRICTED_WOMEN_HARASSMENT_ONLINE` | `DIST-01`, `DIST-02` | Yes (scoped) | Yes |
| `DEV_CHILD_PROTECTION_OFFICER` | `ROLE_CHILD_SAFEGUARDING_OFFICER` | `CHILD_PROTECTION` | `RESTRICTED_CSAM` | `DIST-01`, `DIST-02` | Yes (scoped) | Yes |
| `DEV_GENERAL_ADMIN` | `ROLE_INTAKE_TRIAGE_OFFICER`, `ROLE_TRIAGE_SPECIALIST` | `GENERAL_GRIEVANCES` | `PROPERTY_THEFT_OTHER`, `CYBER_OTHER`, `UNCLASSIFIED` | `DIST-01`, `DIST-02` | No | Yes |
| `DEV_SENSITIVE_REVIEWER` | `ROLE_SENSITIVE_CONTENT_SPECIALIST`, `ROLE_SPECIAL_CELL_SUPERVISOR` | `SENSITIVE_CONTENT_REVIEW` | `RESTRICTED_ONLINE_SEXUAL_ABUSE`, `_SEXUALLY_OBSCENE`, `_SEXUALLY_EXPLICIT` | `DIST-01`, `DIST-02` | Yes (scoped) | Yes |
| `DEV_READONLY_AUDITOR` | `ROLE_READONLY_AUDITOR` | `DISTRICT_OVERVIEW`, `CYBERCRIME_WORKSPACE`, `GENERAL_GRIEVANCES` | Non-restricted `CYBERCRIME`, `PROPERTY_THEFT` | `DIST-01`, `DIST-02` | No | **No (`403`)** |
| `DEV_INACTIVE_OFFICER` *(test-only)* | `ROLE_CYBER_OFFICER` | `CYBERCRIME_WORKSPACE` | Inactive test account | `DIST-01` | No | Denied login (`403 ACCOUNT_INACTIVE`) |

### D05 Persistence & Dynamic Configuration Security Boundaries

- **SQL-Level RBAC/ABAC Pushdown**: [PostgresGrievanceRepository](../backend/app/services/postgres_grievance_repo.py) compiles actor workspace, domain/category, jurisdiction, and `sensitive_clearance` predicates directly into SQL `WHERE` clauses (`is_restricted = False` enforced at DB query level when caller lacks clearance, preserving `404` masking).
- **Eval-Free Condition Guardrails**: Declarative condition trees in `shared/configs/dashboards/cases/` disallow arbitrary expressions, restrict operators to `eq`, `neq`, `in`, `exists`, `all`, `any`, `not`, cap depth at `5` and nodes at `25`, and block dunder/prototype property segments.
- **Server-Authoritative Field Masking & Write Validation**: `PATCH /api/v1/grievances/{id}/dynamic-fields` rejects unknown keys, protected core column injection, readonly/hidden/clearance-restricted fields for unauthorized callers, type mismatches, and stale `version` writes (`409 VERSION_CONFLICT` mapped cleanly as an optimistic concurrency safeguard related to pending `PROP-02`).
- **Authorized Intake Endpoint & Field-Level Projection (`B01`)**: `GET /api/v1/grievances/{grievance_id}/intake` enforces `authorize_case_read` (`404` on restricted records, `403` cross-domain/cross-jurisdiction) plus independent server-side 7-field sensitivity projection (`complainant_identity`, `contact_details`, `precise_location`, `original_narrative`, `translation`, `voice_transcript`, `media_reference`) so callers without `can_view_sensitive_fields` (and all `ROLE_READONLY_AUDITOR` accounts) never receive unmasked identity/contact/location or flagged sensitive narrative/transcript payloads. Responses set `Cache-Control: no-store, private`, `Pragma: no-cache`, and `Vary: Cookie`, while emitting `INTAKE_ACCESSED` records into `audit_logs` without complaint narratives, contact values, credentials, or media tokens.
- **Persistent AI Intelligence, Provider Grounding & Priority Override Guardrails (`B02`)**:
  - **External AI Opt-In & Non-Restricted PII Block**: `CIPHER_EXTERNAL_AI_ENABLED` defaults to `false`; external transmission is blocked for all cases by default and strictly prohibited whenever `is_restricted=True` **or** underlying intake/transcript flags indicate sensitive PII (`contains_sensitive_pii=True`).
  - **Untrusted Provider Boundary**: `validate_provider_ai_output` rejects unexpected extra keys (`extra="forbid"`), unsafe HTML/script markup, out-of-range/NaN confidences, invented `"CALIBRATED"` claims on null confidence, cross-grievance source references, unknown taxonomy IDs, and forged `OFFICER_VERIFIED` claim statuses or officer review metadata. Accepting an AI summary (`ACCEPTED`) never automatically promotes `CITIZEN_REPORTED` / `AI_SUGGESTED` claims to `OFFICER_VERIFIED`.
  - **Sensitive Output Projection & Review Gate**: `redact_intelligence_for_actor` masks sensitive summaries, facts, entities, and source links for non-cleared callers, and `POST /ai-intelligence/review` requires clearance (`403 FORBIDDEN_SENSITIVE_REVIEW`), `X-CSRF-Token`, exact assessment/review versions (`409 VERSION_CONFLICT`), and writes to append-only `ai_review_events` without mutating raw `summary_text`.
  - **Explicit Priority Override Separation**: `PATCH /priority` enforces `authorize_priority_override` (`can_escalate_cases=True` required; generic `can_update_status=True` alone fails with `403 FORBIDDEN_PRIORITY_OVERRIDE`), requires supervisory/special-cell roles and substantive rationale (`>= 15` chars) to downgrade `CRITICAL`/Emergency `P1` cases, and commits parent `grievances` update, `priority_override_logs`, `case_timeline_events`, and `audit_logs` inside a single atomic PostgreSQL transaction.
- **Privacy-Aware Location Intelligence & Anti-Side-Channel Rules (`B04`)**:
  - **Pre-Query Authorization & Zero Hidden Counts**: Cross-case bounding-box and Haversine spatial calculations exclude restricted (`is_restricted=True`) and unauthorized records *before* computing distances, nearby lists, or `RECURRENT_LOCATION_PATTERN` counts. Hidden record counts (`suppressed_restricted_count`) are never returned so filter toggling cannot leak restricted existence.
  - **Coarse Coordinate Projection & Separate Privileges**: Callers lacking `can_view_sensitive_fields` never receive exact pinpoints (`COARSE_GRID` `round(..., 2)` only), `precise_location_label`, `complainant_location_note`, or `postal_code`. Location mutation (`PATCH /location`) requires explicit `can_edit_location=True` (rejecting generic `can_update_status=True` callers with `403 FORBIDDEN_LOCATION_MUTATION`), and geocoder coordinates cannot self-verify as `OFFICER_VERIFIED`.
  - **Disabled Third-Party Map Tiles & External Geocoding**: `CIPHER_EXTERNAL_MAP_TILES_ENABLED=false` and `CIPHER_EXTERNAL_GEOCODING_ENABLED=false` by default; UI renders an isolated SVG WGS84 coordinate & radius viewport without leaking case coordinates to third-party basemap hosts.
- **PostgreSQL Audit Trail**: Security-relevant mutations (`STATUS_CHANGED`, `DYNAMIC_FIELDS_UPDATED`, `INTAKE_ACCESSED`, `AI_INTELLIGENCE_ACCESSED`, `AI_INTELLIGENCE_REVIEWED`, `PRIORITY_ASSESSMENT_ACCESSED`, `PRIORITY_OVERRIDDEN`, `LOCATION_ACCESSED`, `LOCATION_UPDATED`, `LOCATION_RECURRENCE_REVIEWED`, `ACCESS_DENIED`) persist structured JSON audit rows in `audit_logs` alongside `CONFIG_RESOLVED` telemetry.
