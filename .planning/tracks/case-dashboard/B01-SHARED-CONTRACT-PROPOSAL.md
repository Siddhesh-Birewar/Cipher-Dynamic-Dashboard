# B01 Shared Contract Coordination Proposal (`M01`–`M03`)

**Track / Branch:** `feature/case-dashboard` (based on `v0.1.0-foundation`)
**Author:** Individual Case Intelligence Track (`Dashboard B`)
**Approval Checkpoint Status:** **PENDING REVIEW** (Zero shared backend/schema/Alembic/OpenAPI files modified prior to approval)

---

## 1. Problem Statement & Scope Gap

After completing the **B01 audit** across [backend/app/schemas/grievance.py](../../../backend/app/schemas/grievance.py) and [backend/app/models/grievance.py](../../../backend/app/models/grievance.py), all 8 **M01 — Case Header** requirements (`CASE-M01-01`–`08`) and **4** intake/metadata requirements (`CASE-M02-04`, `CASE-M03-05`, `CASE-M03-06`, plus masked summary view of `CASE-M02-06` and fallback narrative for `CASE-M03-01`) can be completed immediately on existing `GrievanceDetail`.

However, full completion of **7 backend-dependent requirements** in **M02** and **M03** requires coordinated backend schema and persistence additions:

| Requirement | Current State (`v0.1.0-foundation`) | Missing Backend Contract Field(s) |
|---|---|---|
| `CASE-M02-01` | Only combined `citizen_contact_masked` exists | Separate `complainant_reference`, `complainant_display_name` (clearance-gated), `is_identity_masked` |
| `CASE-M02-02` | Static masked string regardless of clearance | Clearance-gated `contact_authorized_detail` + server audit event when revealed |
| `CASE-M02-03` | Not stored or returned | `preferred_language` |
| `CASE-M02-06` | `citizen_contact_masked` sent, no dynamic per-field contact reveal | `field_masking_policy` + server-enforced masked vs authorized projection |
| `CASE-M03-01` | Shares short `summary` field with triage header | Dedicated immutable `original_complaint_text` separate from triage `summary` |
| `CASE-M03-02` | Not stored or returned | `original_language`, `translated_complaint_text`, `translation_target_language`, `translation_method` |
| `CASE-M03-03` | No media storage/streaming service exists | `voice_recording_available`, signed/authorized `voice_media_stream_path`, `voice_recording_duration_seconds` *(media infra optional/staged)* |
| `CASE-M03-04` | Not stored or returned | `voice_transcript_text`, `voice_transcript_language` |

---

## 2. Architecture Options Evaluation (Option A vs Option B)

### Option A — Backward-Compatible Optional Additions to `GrievanceDetail`
Extend `GrievanceDetail` (`backend/app/schemas/grievance.py`) with optional nullable fields (`preferred_language`, `original_complaint_text`, `translated_complaint_text`, `voice_recording_available`, `voice_transcript_text`, `complainant_reference`, etc.).
- **Pros:** Reuses `GET /api/v1/grievances/{grievance_id}` without an additional query.
- **Cons:** Couples PII-sensitive intake contact details and full immutable narratives directly to `GrievanceDetail`, which is also returned as the mutation response body by `PATCH /api/v1/grievances/{grievance_id}/status` and `PATCH /api/v1/grievances/{grievance_id}/dynamic-fields`. Auditing explicit PII/transcript access is also coarser when bundled into header loads.

### Option B — Dedicated Authorized Endpoint `GET /api/v1/grievances/{grievance_id}/intake` *(Recommended)*
Introduce a dedicated, clearance-aware endpoint returning `CaseIntakeResponse` strictly for Individual Case Intelligence views (`Dashboard B`).
- **Pros:**
  1. Cleanly isolates sensitive citizen identity, clearance-gated contact fields, full immutable complaints, translations, and transcripts from `GrievanceListItem`, administrator queue responses, and mutation responses (`PATCH /status`, `PATCH /dynamic-fields`).
  2. Allows server-side `audit_logs` emission (`INTAKE_PII_ACCESSED` / `INTAKE_READ`) whenever authorized contact detail or restricted intake text is viewed.
  3. Zero payload growth or breaking change on any of the 17 existing OpenAPI routes.
- **Cons:** One additional read-only TanStack Query call (`cipherQueryKeys.grievanceIntake(grievanceId)`) on `CaseDetailPage`.

**Recommendation:** Adopt **Option B (`GET /api/v1/grievances/{grievance_id}/intake`)** as the primary contract, keeping `GrievanceListItem` and `GrievanceDetail` lightweight and backward-compatible.

---

## 3. Proposed Endpoint & Pydantic Response Schema (`CaseIntakeResponse`)

- **Endpoint:** `GET /api/v1/grievances/{grievance_id}/intake`
- **Protection:** `HttpOnly` session cookie (`get_current_admin`) + `authorize_case_read` (`404 CASE_NOT_FOUND` on restricted cases without clearance, `403 FORBIDDEN_CASE_ACCESS` out-of-scope) + server audit event.

```python
class CaseIntakeResponse(BaseModel):
    grievance_id: str
    case_reference: str
    # M02 — Complainant Information (server-masked unless authorized)
    complainant_reference: str
    complainant_display_name: str | None = None
    is_identity_masked: bool = True
    contact_summary_masked: str
    contact_authorized_detail: str | None = None
    preferred_language: str | None = None
    jurisdiction_id: str
    jurisdiction_label: str
    incident_location_label: str
    field_masking_policy: Literal[
        "STANDARD_MASKED",
        "CLEARANCE_SCOPED_REVEAL",
        "RESTRICTED_SAFEGUARDED",
    ] = "STANDARD_MASKED"

    # M03 — Immutable Original Grievance, Translation & Voice
    intake_channel: str
    submitted_at: datetime
    original_complaint_text: str
    original_language: str | None = None
    translated_complaint_text: str | None = None
    translation_target_language: str | None = None
    translation_method: str | None = None
    voice_recording_available: bool = False
    voice_media_stream_path: str | None = None
    voice_recording_duration_seconds: int | None = None
    voice_transcript_text: str | None = None
    voice_transcript_language: str | None = None
```

---

## 4. Field Sensitivity Classifications

| Field(s) | Classification | Server Projection Rule |
|---|---|---|
| `grievance_id`, `case_reference`, `intake_channel`, `submitted_at`, `jurisdiction_id`, `jurisdiction_label`, `preferred_language` | `OPERATIONAL_METADATA` | Returned to any caller authorized to read the case |
| `complainant_reference`, `contact_summary_masked`, `is_identity_masked`, `field_masking_policy` | `PII_MASKED_DEFAULT` | Always masked/pseudonymized (`Citizen-Demo-0042`, `+91-XXXX-XX4210`) |
| `complainant_display_name`, `contact_authorized_detail` | `PII_CLEARANCE_REQUIRED` | Strictly `None` unless `actor.permissions.can_view_sensitive_fields` AND domain/workspace scope checks pass |
| `incident_location_label` | `LOCATION_SCOPED` | Coarse neighborhood/sector only on restricted safeguarding cases (`District-01 · Protected Address Masked`) |
| `original_complaint_text`, `translated_complaint_text`, `voice_transcript_text` | `NARRATIVE_IMMUTABLE` | Never overwritten by AI summaries; `404` hidden for unauthorized callers on restricted cases |
| `voice_media_stream_path` | `MEDIA_GATED` | `None` until M07 signed media storage service exists |

---

## 5. Authorization Matrix Across Active Personas

| Persona | Non-Restricted Scope (`CIP-DEMO-2026-0042` / `0110`) | Restricted Scope (`CIP-DEMO-2026-0084` / `0091`) | `contact_authorized_detail` / `complainant_display_name` |
|---|---|---|---|
| `DEV_DISTRICT_ADMIN` | `200 OK` (`can_view_sensitive_fields: false` -> masked) | `404 CASE_NOT_FOUND` | Strictly `null` |
| `DEV_CYBER_ADMIN` | `200 OK` (Cybercrime `DIST-01`) | `404 CASE_NOT_FOUND` | Strictly `null` |
| `DEV_FIN_FRAUD_OFFICER` | `200 OK` (`CYBER_FINANCIAL_FRAUD` only) | `404 CASE_NOT_FOUND` | Strictly `null` |
| `DEV_GENERAL_ADMIN` | `200 OK` (General intake `PROPERTY_THEFT_OTHER`, `CYBER_OTHER`, `UNCLASSIFIED`) | `404 CASE_NOT_FOUND` | Strictly `null` |
| `DEV_READONLY_AUDITOR` | `200 OK` (Read-only masked view) | `404 CASE_NOT_FOUND` | Strictly `null` |
| `DEV_WOMEN_SAFETY_OFFICER` | Out-of-scope (`403 FORBIDDEN_CASE_ACCESS`) | `200 OK` (`WOMEN_SAFETY` + clearance `true`) | Projected only within scoped Women Safety clearance (`is_identity_masked: false` or policy-controlled fictional demo label) |
| `DEV_CHILD_PROTECTION_OFFICER` | Out-of-scope (`403 FORBIDDEN_CASE_ACCESS`) | `200 OK` (`CHILD_PROTECTION` + clearance `true`) | Projected only within Child Protection clearance |
| `DEV_SENSITIVE_REVIEWER` | Out-of-scope (`403 FORBIDDEN_CASE_ACCESS`) | `200 OK` (`SENSITIVE_CONTENT_REVIEW` + clearance `true`) | Projected only within Sensitive Review clearance |
| `DEV_INACTIVE_OFFICER` | `403 ACCOUNT_INACTIVE` | `403 ACCOUNT_INACTIVE` | Denied |

---

## 6. Database Changes Required

Add normalized child table `grievance_intake_records` (1:1 with `grievances`, aligning with [docs/database-design.md](../../../docs/database-design.md) Section 2C) rather than adding wide nullable text columns to the shared `grievances` queue table:
- `grievance_id` (`VARCHAR(64)` PK, FK -> `grievances.grievance_id ON DELETE CASCADE`)
- `complainant_reference` (`VARCHAR(120)` NOT NULL)
- `complainant_display_name_fictional` (`VARCHAR(160)` NULL)
- `authorized_contact_fictional` (`VARCHAR(160)` NULL)
- `preferred_language` (`VARCHAR(64)` NULL)
- `original_complaint_text` (`TEXT` NOT NULL)
- `original_language` (`VARCHAR(64)` NULL)
- `translated_complaint_text` (`TEXT` NULL)
- `translation_target_language` (`VARCHAR(64)` NULL)
- `translation_method` (`VARCHAR(64)` NULL)
- `voice_recording_available` (`BOOLEAN` NOT NULL DEFAULT `false`)
- `voice_recording_duration_seconds` (`INTEGER` NULL)
- `voice_transcript_text` (`TEXT` NULL)
- `voice_transcript_language` (`VARCHAR(64)` NULL)
- `created_at` (`TIMESTAMPTZ` NOT NULL)

Populate **strictly fictional, non-PII demonstration fixtures** in [backend/app/db/seed.py](../../../backend/app/db/seed.py) and `_build_seed_grievances()` (including one bilingual demo fixture with honest `translated_complaint_text` and one case explicitly missing translation/audio/transcript to verify honest unavailable states).

---

## 7. Existing API Compatibility & Impact on Administrator Dashboard

- **Existing API Compatibility:** `100%` backward compatible. All 17 active OpenAPI routes keep identical URLs, request payloads, and response schemas (`GrievanceListItem`, `GrievanceDetail`, `CaseDashboardDefinitionResponse`, `ResolutionPredictionContract`).
- **Administrator Dashboard (`feature/admin-dashboard`) Impact:** **Zero breaking changes and zero payload bloat.** Queue table queries (`GET /api/v1/grievances`) and overview aggregates (`GET /api/v1/dashboard/overview`) do not query `grievance_intake_records`, keeping sensitive citizen narratives and clearance-gated contact fields isolated from bulk listing endpoints.

---

## 8. Migration Ownership, Sequencing & OpenAPI Regeneration

1. **Approval Checkpoint:** Obtain review/sign-off from Administrator track / project owner before touching `backend/app/schemas/`, `backend/app/api/v1/shared/`, `backend/app/models/`, or `backend/alembic/`.
2. **Migration Sequencing:** Add paired `upgrade()` / `downgrade()` migration `backend/alembic/versions/0003_case_intake_records.py` depending on `0002_core_grievance_persistence`, verify against PostgreSQL 16 (`alembic upgrade head` & `alembic downgrade 0002` & `upgrade head`), and run `app.db.seed`.
3. **OpenAPI & TypeScript Sync (`FOUND-14`):** Run `./scripts/generate_api_types.sh` to update [shared/openapi/openapi.json](../../../shared/openapi/openapi.json) and [frontend/src/shared/api/types.generated.ts](../../../frontend/src/shared/api/types.generated.ts), plus add `fetchGrievanceIntake()` in `frontend/src/shared/api/grievanceApi.ts` and `cipherQueryKeys.grievanceIntake(id)` in `queryKeys.ts`.
4. **Frontend UI Wiring:** Connect `CaseDetailPage` query result to `<ComplainantInformation intake={...} />` and `<OriginalGrievance intake={...} />` (UI components already accept `intake?: CaseIntakeDetails | null` in this B01 independent slice).
