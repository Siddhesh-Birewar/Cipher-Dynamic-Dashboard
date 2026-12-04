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

### D05 Implemented PostgreSQL Persistence Core (`0002_core_grievance_persistence`)

`D05` promotes the `6` core tables in [backend/app/models/grievance.py](../backend/app/models/grievance.py) via [0002_core_grievance_persistence.py](../backend/alembic/versions/0002_core_grievance_persistence.py), backed by [PostgresGrievanceRepository](../backend/app/services/postgres_grievance_repo.py) and idempotent CLI seed [backend/app/db/seed.py](../backend/app/db/seed.py) (`12` demo cases, `16` timeline entries, `24` lifecycle baseline observations):

- `departments`
- `configuration_references` (`schema_version`, `config_hash`, active domain/category mapping metadata)
- `grievances` (core lifecycle columns + `dynamic_fields_json` JSONB + optimistic concurrency `version`)
- `case_timeline_events`
- `grievance_lifecycle_events` (`18` `T00`–`T14` empirical lifecycle observation columns including `is_training_eligible` defaulted `false` for non-empirical fixtures)
- `audit_logs`

The remaining domain extension tables from the `26`-table catalog (evidence OCR, AI artifacts, duplicate clusters, citizen communications, redacted export jobs) remain deferred to `D07`/`D08`.

## 3. Migration & Indexing Discipline (`FOUND-13`)

- All schema changes flow exclusively through versioned **Alembic** migrations (paired `upgrade()` / `downgrade()` tested in CI).
- Critical indexes: `(status, created_at DESC)`, `(primary_domain_id, is_restricted)`, `(sla_due_at) WHERE status NOT IN ('RESOLVED', 'CLOSED')`, `(grievance_id, created_at ASC)` on `case_events`, `(actor_user_id, created_at DESC)` on `audit_logs`, and `GIN (dynamic_fields_json)` only as query patterns require.
