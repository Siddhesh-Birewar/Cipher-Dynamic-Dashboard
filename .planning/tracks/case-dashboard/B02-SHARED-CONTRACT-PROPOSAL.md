# B02 Shared Contract Coordination Proposal (`M04`–`M06`)

**Track / Branch:** `feature/case-dashboard` (based on `v0.1.0-foundation` + `B01` commit `f8fd132`)
**Approval Checkpoint Status:** **PENDING REVIEW** *(Per B02 authorization, shared API routes, `shared/openapi/openapi.json`, and `backend/alembic/` remain untouched at `18` OpenAPI paths and `7` core DB tables until approved.)*

---

## 1. Collaboration Boundary Check
- Verified `origin/main` and `origin/feature/admin-dashboard` remain at `02f4cf7bd2097b56ff6ad4197e7895c1ceb72877` (`v0.1.0-foundation`) with zero competing migrations or shared schema changes.
- Next available Alembic revision on synchronized merge: **`0004_case_ai_intelligence_and_priority`** (`down_revision = "0003_case_intake_records"`).

---

## 2. Proposed Additive Case-Specific API Endpoints

Prefer additive case-scoped routes under `/api/v1/grievances/{grievance_id}/...` so ordinary `GET /api/v1/grievances` queue listings (`GrievanceListItem`) and `PATCH /status` payloads remain completely unchanged:

| Method & Path | Purpose | Protection | Cache Policy |
|---|---|---|---|
| `GET /api/v1/grievances/{grievance_id}/ai-intelligence` | Retrieve latest validated `CaseAiIntelligenceResponse` (`UNAVAILABLE` when no provider) | Session + `authorize_case_read` (`404`/`403`) + narrative/fact PII projection | `no-store, private` |
| `POST /api/v1/grievances/{grievance_id}/ai-intelligence/review` | Record officer review (`ACCEPTED` \| `CORRECTED` \| `REJECTED`) without mutating raw AI record or original intake | Session + `X-CSRF-Token` + `authorize_case_mutation` (blocks `ROLE_READONLY_AUDITOR`) | `no-store, private` |
| `GET /api/v1/grievances/{grievance_id}/priority-assessment` | Retrieve current operational `priority`/`severity` alongside separate `recommended_priority`/`severity`, urgency, affected population tier, & policy rationale (`UNAVAILABLE` default) | Session + `authorize_case_read` | `no-store, private` |
| `PATCH /api/v1/grievances/{grievance_id}/priority` | Authorized manual priority override (`new_priority`, mandatory `reason`, `expected_version` optimistic concurrency) + audit & timeline entry | Session + `X-CSRF-Token` + `authorize_case_mutation` + escalation/priority policy | `no-store, private` |

---

## 3. Core Response Contracts

### A. AI Intelligence Record (`CaseAiIntelligenceResponse`)
Defined in isolated typed validator module [backend/app/schemas/case_intelligence.py](../../../backend/app/schemas/case_intelligence.py):
- `availability_status`: `"AVAILABLE" | "UNAVAILABLE" | "NOT_ASSESSED" | "PROVIDER_ERROR" | "RESTRICTED_REDACTION"`
- `review_status`: `"NOT_ASSESSED" | "REVIEW_PENDING" | "ACCEPTED" | "CORRECTED" | "REJECTED"`
- **Provenance Metadata**: `provider_id`, `model_version`, `data_provenance` (`"NONE" | "DEMONSTRATION" | "SYNTHETIC" | "VERIFIED_REAL"`), `is_demo`, `assessed_at` (UTC), `record_version`.
- **Classification & Summary (`M04-01, M04-05`)**: `suggested_domain_id`, `suggested_category_id`, `summary_text` *(nullable; never replaces citizen narrative)*, `confidence_score` *(strict `0.0 <= score <= 1.0 | None`, never fabricated)*, `confidence_band`.
- **Extracted Facts, Entities, Events & Missing Info (`M04-02..04`)**:
  - `extracted_facts`: Each item carries `fact_id`, `statement`, `claim_type` (`"CITIZEN_REPORTED" | "AI_SUGGESTED" | "OFFICER_VERIFIED"`), `source_reference` (intake/evidence span ref), `is_pii_redacted`.
  - `extracted_entities`: Each item carries `entity_type`, `value_or_masked`, `claim_type`, `source_reference`, `is_masked`.
  - `extracted_events`: Chronological extracted events with explicit uncertainty/reported status (`event_label`, `timestamp_note`, `claim_type`, `source_reference`).
  - `missing_information`: Explicitly flagged gaps (`missing_item`, `importance`, `policy_basis`).
- **Source References & Officer Correction Separation (`M04-06`)**:
  - `source_references` (`intake` / authorized `evidence_id` links).
  - Separate `officer_review`: `review_status`, `reviewer_actor_id`, `reviewer_name`, `reviewed_at`, `correction_reason`, `corrected_summary_text` (preserving raw AI `summary_text` and immutable `original_complaint_text` untouched).

### B. Priority & Severity Assessment (`CasePriorityAssessmentResponse`)
- **Operational Truth (Immutable by AI):** `current_priority`, `current_severity`, `is_emergency`.
- **Separate Advisory Assessment (`M06-03..07`):**
  - `availability_status`: `"AVAILABLE" | "UNAVAILABLE" | "NOT_ASSESSED" | "PROVIDER_ERROR"`
  - `recommended_priority`, `recommended_severity` *(nullable; strictly advisory)*
  - `urgency_assessment`: `{ level, summary, basis } | None` *(no arbitrary synthetic urgency calculation)*
  - `affected_population_tier`: `{ scope_label, estimated_count_note } | None` *(only when actually known/reported)*
  - `assessment_explanation`, `assessment_source`, `policy_or_model_version`, `assessed_at`, `review_status`, `data_provenance`.
- **Override Record:** `previous_priority`, `updated_priority`, `actor_id`, `reason`, `overridden_at`, `record_version`, emitting `PRIORITY_OVERRIDDEN` into `case_timeline_events` and `audit_logs` (blocking `ROLE_READONLY_AUDITOR` & `can_escalate_cases=false` where escalation is restricted).

---

## 4. Classifier & Extractor Integration Interface (`CaseIntelligenceProvider`)

Implemented cleanly in [backend/app/services/intelligence_provider.py](../../../backend/app/services/intelligence_provider.py) so teammate's external classifier (e.g. `feature/resolution-prediction` or future service) plugs in cleanly:
- **Input (`IntelligenceProviderInput`):** Strictly sanitized non-PII/authorized fields (`grievance_id`, `domain_id`, `category_id`, `is_restricted`, `intake_narrative`, `translated_narrative`, `dynamic_fields`, `active_taxonomy_version`) wrapped inside an explicit untrusted-data boundary (external third-party AI transmission disabled when `is_restricted=True` or external API disabled).
- **Output (`CaseAiIntelligenceResponse` + `CasePriorityAssessmentResponse`):** Validated through `validate_ai_intelligence_payload()` / `validate_priority_assessment_payload()` enforcing strict schema checking (`extra="forbid"`), rejecting malformed outputs/NaN/out-of-range confidences/prompt-injection/executable script fragments, and defaulting to `UnavailableCaseIntelligenceProvider` whenever no real classifier is registered.

---

## 5. Database Migration Requirements (`0004_case_ai_intelligence_and_priority`)
1. `ai_intelligence_records` (`1:1` or latest active FK -> `grievances.grievance_id ON DELETE CASCADE`, immutable raw AI JSONB payload + provenance + version).
2. `ai_review_events` (append-only officer accept/correct/reject log with `actor_id`, `previous_summary_ref`, `corrected_summary`, `correction_reason`, UTC `reviewed_at`).
3. `priority_assessments` (advisory policy/model assessment separated from `grievances.priority`/`severity`).
4. `priority_override_logs` (append-only override history with `previous_priority`, `updated_priority`, `actor_id`, `reason`, `record_version`, UTC `created_at`).

---

## 6. Impact on Administrator Dashboard & Root `AGENTS.md` Proposal
- **Administrator Dashboard Impact:** Zero breaking changes to `GrievanceListItem` or `/api/v1/grievances`. When `PATCH /priority` is approved and invoked, `CaseDetailPage` invalidates `cipherQueryKeys.grievanceLists` and `cipherQueryKeys.overview` so the Admin queue stays automatically synchronized.
- **Proposed Root `AGENTS.md` Amendment:** Incorporate the 12 permanent data-integrity rules recorded in [CASE_TRACK_RULES.md](./CASE_TRACK_RULES.md) into root `AGENTS.md` via coordinated PR.
