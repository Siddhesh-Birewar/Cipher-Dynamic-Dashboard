# CIPHER — Proposed Database Architecture (PostgreSQL 16 + JSONB)

> [!IMPORTANT]
> Status: **D03 Alembic & SQLAlchemy Baseline Implemented; Full Domain Schema Proposed (`D05`)**.
> - **Implemented (`D03`)**: Docker Compose `postgres:16-alpine` service ([docker-compose.yml](../docker-compose.yml)), SQLAlchemy `DatabaseManager` & `Base` metadata naming conventions (`backend/app/core/database.py`, `backend/app/models/base.py`), and Alembic baseline revision `0001_baseline_foundation` (`backend/alembic/`).
> - **Deferred to `D05`–`D08`**: All 26 domain tables (`grievances`, RBAC/ABAC, audit, etc.) remain proposed below; `pgvector`, `PostGIS`, and `Redis` remain deferred ([ADR-003](decisions/ADR-003-standard-postgres-and-deferred-infra.md)).

## 1. Core Design Principles (Reconciled with CIPHER V1)

1. **Single Canonical Grievance Identity**: Every grievance has one UUIDv7 `grievance_id` and human-readable `tracking_code` (e.g., `CIP-2026-MH-000123`), even when linked to multiple workspaces via `grievance_workspace_links`.
2. **Core + JSONB Dynamic Extension**: Stable lifecycle/query columns live on `grievances`; domain/category-specific fields live in `dynamic_fields_json (JSONB)` validated against the versioned form/field schema (`M05`).
3. **Reported vs. Verified Separation**: Citizen-reported text, amounts, voice transcripts, and `CITIZEN_REPORTED` / `AI_SUGGESTED` labels remain separate from officer-verified fields (`case_resolutions`, `OFFICER_VERIFIED` labels, verified duplicate links).
4. **Tamper-Resistant Append-Only Activity & Audit**: `case_events` (timeline `M18`) and `audit_logs` (`M19`) are append-only, capturing actor identity, timestamps, previous/updated values, AI provenance, and mandatory override reasons.
5. **Lifecycle Data for Future Prediction (`T00`–`T14`)**: Every grievance tracks `registered_at`, `first_assigned_at`, stage transition timestamps, and `verified_resolved_at` in UTC so real duration training data accumulates naturally from day one.

## 2. Proposed Entity Groups (Adapted from CIPHER V1 26-Table Baseline)

```mermaid
erDiagram
    users ||--o{ grievances : submits_or_handles
    roles ||--o{ access_policies : governs
    workspaces ||--o{ access_policies : scopes
    workspaces ||--o{ grievance_workspace_links : displays
    grievances ||--o{ grievance_workspace_links : linked_to
    domains ||--o{ categories : organizes
    categories ||--o{ subcategories : refines
    grievances ||--o{ grievance_labels : classified_by
    grievances ||--o{ case_assignments : routed_via
    grievances ||--o{ case_notes : annotated_by
    grievances ||--o{ citizen_communications : exchanges
    grievances ||--o{ evidence : attaches
    grievances ||--o{ case_events : logs
    grievances ||--o{ ai_intelligence_snapshots : enriched_by
    grievances ||--o{ resolution_predictions : estimated_by
    grievances ||--o| case_resolutions : resolved_by
    grievances ||--o{ sla_extensions : extended_by
    grievances ||--o{ incident_grievance_relationships : candidate_in
    incidents ||--o{ incident_grievance_relationships : groups
```

### A. Identity, RBAC & ABAC (`users`, `roles`, `permissions`, `user_roles`, `role_permissions`, `access_policies`)
- Preserves CIPHER V1 RBAC + ABAC design (`clearance_level`, `department_id`, `jurisdiction_id`, `access_policies.sensitivity_level`).

### B. Taxonomy, Workspaces & Dynamic Configs (`domains`, `categories`, `subcategories`, `domain_category_mappings`, `workspaces`, `dashboard_configurations`, `widget_registry`, `dynamic_form_schemas`, `dataset_registry`)
- Preserves CIPHER V1 frozen taxonomy (`CIPHER_V1_TAXONOMY.json`) while allowing non-cyber domains and generic fallback configs (`config_version` tracked for `PROP-01`).

### C. Core Grievance, Intake & Lifecycle (`grievances`, `grievance_workspace_links`, `grievance_labels`, `departments`, `jurisdictions`, `case_assignments`, `case_resolutions`)
- **Reconciliation Extensions**:
  - `grievances.status` enum includes `SUBMITTED`, `TRIAGE`, `IN_REVIEW`, `CLARIFICATION_REQUESTED`, `ASSIGNED`, `ESCALATED`, `RESOLVED`, `REOPENED`, `CLOSED` (supporting `M16-07` reopen flow).
  - `grievances` adds `priority`, `severity`, `urgency`, `affected_population_tier`, `emergency_flag`, `source_channel`, `preferred_language`, `incident_lat`, `incident_lng` (nullable standard floats; `PostGIS` deferred), `location_text`, `registered_at`, `verified_resolved_at`, `version` (optimistic locking).
  - `grievance_complainant_profiles` (or masked columns + access-controlled contact table) supports `M02` masking and `M03` original/translated text + voice metadata.

### D. Case Intelligence, Evidence, Comms, SLA & Audit (`evidence`, `case_notes`, `citizen_communications`, `ai_intelligence_snapshots`, `ai_action_recommendations`, `resolution_predictions`, `sla_policies`, `sla_extensions`, `incidents`, `incident_grievance_relationships`, `case_events`, `audit_logs`, `export_jobs`)
- **PostgreSQL-Only Similarity Note**: Until `pgvector` is introduced in `D08+`, `grievances.embedding` is deferred; duplicate/similarity candidates use relational/JSONB metadata, temporal/jurisdiction matching, or precomputed offline fixtures.
- **`audit_logs` Extensions (`M19`)**: Stores `previous_values_json`, `updated_values_json`, `override_reason`, `ai_model_version` / `ai_provenance_json` alongside `actor_user_id`, `action`, `decision (ALLOW|DENY)`, and UTC `created_at`.

### D05–B04 Verified PostgreSQL Persistence Core (`0002`–`0006`, `15` Tables)

`D05`–`B04` promote `15` persistent tables in [backend/app/models/grievance.py](../backend/app/models/grievance.py) via [0002_core_grievance_persistence.py](../backend/alembic/versions/0002_core_grievance_persistence.py), [0003_case_intake_records.py](../backend/alembic/versions/0003_case_intake_records.py), [0004_case_ai_and_priority.py](../backend/alembic/versions/0004_case_ai_and_priority.py), [0005_evidence_media_and_ocr.py](../backend/alembic/versions/0005_evidence_media_and_ocr.py), and [0006_case_location_intelligence.py](../backend/alembic/versions/0006_case_location_intelligence.py) (all `<= 32` chars for `alembic_version.version_num`), backed by [PostgresGrievanceRepository](../backend/app/services/postgres_grievance_repo.py) and idempotent CLI seed [backend/app/db/seed.py](../backend/app/db/seed.py):

| Table | Primary Responsibilities & Key Constraints |
|---|---|
| `departments` | Authorized operational unit directory (`department_id` PK, `workspace_id`, `domain_id`, `is_restricted`) |
| `configuration_references` | Versioned registry audit rows (`config_id` PK, `schema_version`, `config_hash`, domain/category tags) |
| `grievances` | Canonical grievance state (`grievance_id` PK, unique `case_reference`, FK to `departments`, `dynamic_fields_json` JSONB, UTC timestamps, non-null `version` enforced by atomic `UPDATE ... WHERE version = expected_version` throwing `409 VERSION_CONFLICT`) |
| `grievance_intake_records` | Immutable 1:1 citizen intake table (`grievance_id` PK + FK -> `grievances` `ON DELETE CASCADE`, anonymized reference, clearance-gated fictional contact/location fields, verbatim original narrative, optional masked excerpts, translation metadata, voice transcript & deferred media availability flags, explicit `data_provenance`, UTC `submitted_at`/`created_at`, no generic overwrite mutations) |
| `case_timeline_events` | Immutable case mutation & triage feed (`event_id` PK, FK `grievance_id -> grievances` cascade, UTC `created_at`) committed atomically inside the same DB transaction as parent updates |
| `grievance_lifecycle_events` | `18`-column `T00`–`T14` empirical lifecycle log (`lifecycle_event_id` PK, FK `grievance_id -> grievances`, `event_kind`, `occurred_at`/`observed_at` UTC, `provenance`, `is_training_eligible` defaulted `false` for non-empirical demo fixtures, distinguishing administrative disposal from criminal investigation closure) |
| `audit_logs` | Security & compliance ledger (`audit_id` PK, `event_type`, `actor_id`, `persona_id`, `outcome`, `reason_code`, `request_id`, UTC `created_at`) |
| `ai_intelligence_records` | Immutable versioned AI case summaries & extractions (`assessment_id` PK, FK `grievance_id -> grievances` cascade, `UniqueConstraint(grievance_id, assessment_version)`, partial unique index `ux_ai_intelligence_active_grievance` on `is_active IS TRUE`, `is_stale`, `source_grievance_version`, `classification_confidence_calibration`, `raw_ai_payload_json`, `source_references_json`, `review_version` concurrency counter) |
| `ai_review_events` | Append-only officer `ACCEPTED` \| `CORRECTED` \| `REJECTED` review log (`review_event_id` PK, FK `assessment_id -> ai_intelligence_records` + `grievance_id`, exact `assessment_version`, `actor_id`, `previous_review_status`, `updated_review_status`, `correction_reason`, `corrected_summary_text`, UTC `reviewed_at`) |
| `priority_assessments` | Immutable versioned advisory priority/severity recommendations (`assessment_id` PK, FK `grievance_id -> grievances`, partial unique index `ux_priority_assessments_active_grievance`, `is_stale`, `source_grievance_version`, kept separate from operational `grievances.priority`) |
| `priority_override_logs` | Append-only operational priority override history (`override_id` PK, FK `grievance_id -> grievances`, optional FK `assessment_id -> priority_assessments` `ON DELETE SET NULL`, `previous_priority`, `updated_priority`, `actor_id`, `reason`, `grievance_version_before`, `grievance_version_after`, UTC `overridden_at`) committed atomically with grievance, timeline & audit rows |
| `evidence_attachments` | Immutable attachment metadata (`evidence_id` PK, FK `grievance_id -> grievances` `ON DELETE RESTRICT` preventing accidental deletion/orphan storage objects, `sha256_checksum`, `quarantine_state`, `scan_status`, `availability_status`, `opaque_quarantine_id`/`opaque_storage_key`, `is_original_citizen_media`, `retention_policy_code`/`legal_hold_active` tracked separately pending `PROP-07`, DB CHECK `availability_status != 'AVAILABLE' OR (quarantine_state = 'RELEASED' AND scan_status = 'CLEAN' AND opaque_storage_key IS NOT NULL)`, synced atomically with `grievances.evidence_count` counting non-rejected attachments) |
| `evidence_ocr_records` | Versioned untrusted OCR extractions (`ocr_record_id` PK, composite FK `(grievance_id, evidence_id) -> evidence_attachments` `ON DELETE RESTRICT` blocking cross-grievance OCR at DB level, `UniqueConstraint(evidence_id, extraction_version)`, partial unique index `ux_evidence_ocr_active`, `source_sha256_checksum`, `extraction_mode`, `ocr_status`, `provider_id`/`model_name`, `is_untrusted_text IS TRUE`, `officer_verified_status='UNVERIFIED'`) |
| `case_location_records` | Normalized 1:1 incident location & geospatial table (`grievance_id` PK + FK -> `grievances` `ON DELETE RESTRICT`, separate complainant semantics `complainant_location_note`/`is_same_as_incident_location`, jurisdiction resolution fields, DB `CheckConstraint` requiring finite WGS84 `latitude`/`longitude` pair or both null, `coordinate_precision`, `accuracy_radius_meters`, `location_source`/`coordinate_source`, `verification_status`, distinct `incident_occurred_at`, `record_version`, indexed `(latitude, longitude)` for bounding-box prefiltering) |
| `location_recurrence_reviews` | Append-only officer `CONFIRMED_HOTSPOT` \| `DISMISSED_COINCIDENCE` review history (`review_id` PK, FK -> `grievances` `ON DELETE RESTRICT`, exact `assessment_id`, `assessment_fingerprint`, `radius_meters`, `time_window_days`, `time_basis`, `category_filter`, `source_location_version`, `matched_incident_count`, mandatory `reason`, `actor_id`, UTC `reviewed_at`; normalized separately from `audit_logs` so exact assessment staleness is verifiable cleanly alongside timeline/audit events) |

Notice that whenever `grievances` advances (`update_status`, `update_dynamic_fields`, or `override_priority`), active `ai_intelligence_records` and `priority_assessments` with `source_grievance_version < new_version` are marked `is_stale = True`, and older superseded versions (`is_active = False`) are never automatically promoted back to active. The remaining target entity groups (`case_notes`, `citizen_communications`, `ai_action_recommendations`, `resolution_predictions`, `duplicate_candidates`, `incidents`, `incident_links`, `sla_policies`, `sla_extensions`, `export_jobs`, `notifications`, `user_sessions`, `access_policies`, `jurisdictions`, `subdomains`, `workflows`) remain intentionally uncreated until `B04+` / `D08`.

**Storage & Backup Limitation (`LocalPrivateEvidenceStorageProvider`):** PostgreSQL transactions cover relational metadata, `evidence_count`, `case_timeline_events`, and `audit_logs`, while binary uploads live in private disk roots (`CIPHER_EVIDENCE_STORAGE_DIR`, outside `frontend/`/`public/`/`static/`). Backups must snapshot PostgreSQL **and** `CIPHER_EVIDENCE_STORAGE_DIR/objects` (plus `quarantine`) together; missing objects fail closed as `MISSING_STORAGE_OBJECT` rather than crashing or serving broken links.

## 3. Migration & Indexing Discipline (`FOUND-13`)

- All schema changes flow exclusively through versioned **Alembic** migrations (paired `upgrade()` / `downgrade()` tested in CI).
- Critical indexes: `(status, created_at DESC)`, `(primary_domain_id, is_restricted)`, `(sla_due_at) WHERE status NOT IN ('RESOLVED', 'CLOSED')`, `(grievance_id, created_at ASC)` on `case_events`, `(actor_user_id, created_at DESC)` on `audit_logs`, and `GIN (dynamic_fields_json)` only as query patterns require.
