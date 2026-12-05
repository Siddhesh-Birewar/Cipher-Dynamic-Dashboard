# B04 Shared Contract Coordination Proposal (`M08 — Location Intelligence`)

**Track / Branch:** `feature/case-dashboard` (Approved from `3776d3fa255dad3ae60ada517f5cc56691eefdbe` / CI Run `#17` `success`)
**Approval Checkpoint Status:** **AUTHORIZED & IMPLEMENTED (With B04 Corrections)** *(Implemented Alembic `0006_case_location_intelligence`, `15` PostgreSQL tables adding `case_location_records` + justified `location_recurrence_reviews`, `30` OpenAPI paths (`+3` operations across `2` unique `/location` paths), `can_edit_location` separation, Haversine + SQL bbox prefilter, zero `suppressed_restricted_count`, coarse grid projection, and live browser + E2E integration.)*

---

## 1. Collaboration Boundary & Database Capability Verification

- **Remote Branches Checked:**
  - `origin/main` and `origin/feature/admin-dashboard` remain at `02f4cf7bd2097b56ff6ad4197e7895c1ceb72877` (`v0.1.0-foundation`).
  - `origin/cipher-data-and-lifecycle` (`8cec499`) touches isolated `data-and-lifecycle/` artifacts only (`0` overlap with `backend/app/`, `frontend/`, or `shared/openapi/`).
- **Proposed Next Alembic Revision:** **`0006_case_location_intelligence`** (`down_revision = "0005_evidence_media_and_ocr"`, `30` chars within Alembic `VARCHAR(32)` `version_num`).
- **PostgreSQL Extension Check (`cipher_postgres_dev` / `postgres:16-alpine`):**
  - `postgis` is **not** installed in standard `postgres:16-alpine` (`ADR-003` intentionally deferred custom PostGIS images in dev/CI).
  - Built-in contrib extensions `cube` (`1.5`) and `earthdistance` (`1.2`) are available without custom container images.
  - **Recommended Persistence Choice (Option A):** Standard relational `DOUBLE PRECISION` `latitude` / `longitude` columns (`WGS84` / `SRID 4326`, DB `CheckConstraint` enforcing `[-90, 90]` and `[-180, 180]`) with indexed bounding-box prefiltering and exact server-side Haversine distance computation (upwards-compatible with future PostGIS `GEOGRAPHY(Point, 4326)` without breaking CI/Docker startup).

---

## 2. Proposed Database Schema (`0006_case_location_intelligence`)

Reuse existing `audit_logs` and `case_timeline_events` (no duplicate audit tables) and add **`1`** relational table (or `2` if recurring-hotspot officer review history is normalized separately):

1. **`case_location_records`** (`1:1` per grievance):
   - `grievance_id` (`String(64)` PK + FK -> `grievances.grievance_id` `ON DELETE RESTRICT`, matching evidence protection guarantees).
   - `reported_location_label` (`String(200)`), `precise_location_label` (`String(255)` nullable, clearance-gated).
   - `locality_or_ward` (`String(120)` nullable), `city_or_tehsil` (`String(120)` nullable), `postal_code` (`String(24)` nullable, clearance-gated).
   - `latitude` (`Float` nullable, `CheckConstraint` `latitude BETWEEN -90 AND 90`), `longitude` (`Float` nullable, `CheckConstraint` `longitude BETWEEN -180 AND 180`), `srid` (`Integer` default `4326`).
   - `coordinate_precision` (`'EXACT_POINT'|'APPROXIMATE_LOCALITY'|'COARSE_GRID'|'JURISDICTION_CENTROID'|'UNAVAILABLE'`), `accuracy_radius_meters` (`Float` nullable `>= 0`).
   - `location_source` / `coordinate_source` (`'CITIZEN_REPORTED'|'INTAKE_PARSED'|'GEOCODER_VERIFIED'|'OFFICER_VERIFIED'|'NONE'`).
   - `jurisdiction_type` (`String(64)` nullable), `station_or_unit_name` (`String(160)` nullable), `jurisdiction_resolution_status` (`'MATCHED'|'AMBIGUOUS'|'CROSS_JURISDICTION'|'UNRESOLVED'`), `cross_jurisdiction_note` (`Text` nullable).
   - `recurrence_review_status` (`'NOT_REVIEWED'|'CONFIRMED_HOTSPOT'|'DISMISSED_COINCIDENCE'`), `recurrence_reviewed_by_actor_id` (`String(80)` nullable), `recurrence_reviewed_at` (UTC nullable), `recurrence_review_reason` (`Text` nullable).
   - `data_provenance` (`'NONE'|'DEMONSTRATION'|'SYNTHETIC'|'VERIFIED_REAL'`), `is_demo` (`Boolean`), `recorded_at` / `updated_at` (UTC), `record_version` (`Integer` optimistic concurrency).
   - Indexes: `ix_case_location_lat_lng` on `(latitude, longitude)` where non-null.

---

## 3. Proposed Additive Case-Scoped API Endpoints (`+3` Paths)

Prefer additive case-scoped routes under `/api/v1/grievances/{grievance_id}/...` so `GrievanceListItem` (`GET /api/v1/grievances`) and Administrator Dashboard contracts remain 100% unchanged:

| Method & Path | Purpose | Security, Authorization & Headers |
|---|---|---|
| `GET /api/v1/grievances/{grievance_id}/location` | Retrieve `CaseLocationIntelligenceResponse` (`M08-01..06`) with optional `?radius_meters=500..25000` bounded spatial lookup | Session + `authorize_case_read` (`404`/`403`) + field-level `can_view_sensitive_fields` redaction (`precise_location_label` & exact coordinates nulled for restricted/non-clearance actors) + nearby SQL pushed down through `accessible_grievance_ids` excluding unauthorized/restricted records (exposes only non-identifying `suppressed_restricted_count`) + `no-store, private` + `LOCATION_ACCESSED` audit log |
| `PATCH /api/v1/grievances/{grievance_id}/location` | Authorized officer location/coordinate/jurisdiction verification or update (requires reason & `expected_version`, preserves immutable citizen original narrative) | Session + `X-CSRF-Token` + `authorize_case_mutation` (blocks `ROLE_READONLY_AUDITOR`) + validates WGS84 ranges (`[-90,90]` / `[-180,180]`) + `audit_logs` + `case_timeline_events` |
| `POST /api/v1/grievances/{grievance_id}/location/recurrence-review` | Authorized officer confirmation/dismissal of detected spatial cluster (`CONFIRMED_HOTSPOT` / `DISMISSED_COINCIDENCE`, mandatory `reason`, never auto-escalates) | Session + `X-CSRF-Token` + `authorize_case_mutation` (blocks `ROLE_READONLY_AUDITOR`) + `audit_logs` + `case_timeline_events` |

---

## 4. Map Tile Privacy & Spatial Security Policy

- **Zero External Third-Party Map Tile Leakage:** Restricted or sensitive case coordinates must **never** be transmitted to third-party public map/tile providers (or geocoding APIs unless explicitly enabled & sanitized under production policy). The B04 frontend renders an interactive local SVG tangent-plane coordinate & radius viewport (`LocationMapViewer.tsx`) with zoom, pan, radius-ring toggle, and keyboard-accessible pin inspection.
- **Zero Fabricated Geospatial Data:** When coordinates are absent, redacted, or invalid, `coordinates` stays `null` (`availability_status = 'UNAVAILABLE'` or `'REDACTED'`) and `LocationIntelligencePanel` renders an honest unavailable state (`map_eligible = false`).
- **Administrator Compatibility:** Zero changes to `frontend/src/features/admin-dashboard/`, `GrievanceListItem`, or existing queue filters.
