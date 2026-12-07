# B05 Shared Contract Coordination Proposal (`M09` Historical Case Memory & `M10` Duplicate / Related Detection)

**Track / Branch:** `feature/unified-case-dashboard-development` (branched from verified unified integration `6b748dbb5d8ae0a0d4b4d7084b2325a16b30a59d`; CI `47878737763` + `47878737791` `SUCCESS`)
**Approval Checkpoint Status:** **PENDING DUAL-OWNER APPROVAL (`Siddhesh Birewar` + `Swaroop Maluskar`)** *(Per B05 governance boundaries, `backend/app/api/v1/`, `shared/openapi/openapi.json` [`34` paths / `37` ops], `backend/alembic/` [`0006_case_location_intelligence`], `backend/app/models/`, `backend/app/core/audit.py`, `backend/app/core/personas.py`, and `backend/app/services/location_service.py` remain unmodified until shared-owner approval. All independently owned providers, service orchestration, duplicate relationship store, B04 deduplication helper, UI components, and unit tests are implemented.)*

---

## 1. Collaboration Boundary, Unified Baseline & Teammate Audit Findings

- **Unified Baseline Verified (`6b748dbb5d8a`):**
  - `34` OpenAPI paths (`37` HTTP operations), `15` persistent PostgreSQL tables at Alembic `0006_case_location_intelligence`, ML runtime `2.1.2-t14-r1` (`UNAVAILABLE` operational), and fail-closed `is_training_eligible=False` lifecycle policy.
  - **Expected Post-B05 OpenAPI Count (after shared approval):** **`37` paths / `40` operations** (`+3` additive endpoints: `GET /historical-cases`, `GET /duplicates`, `POST /duplicates/review`).
  - `origin/main`, `origin/feature/unified-dashboard-integration`, and open `PR #2` remain untouched.
- **PostgreSQL Capability Check (`cipher_postgres_dev`, `postgres:16-alpine`):**
  - `pgvector` (`vector`) is **not** installed (`pg_trgm` `1.6`, `cube` `1.5`, and `earthdistance` `1.2` exist in `pg_available_extensions`). Do **not** install a new vector database or download datasets without team coordination.
- **Proposed Next Alembic Revision:** **`0007_case_historical_duplicates`** (`down_revision = "0006_case_location_intelligence"`, `30` chars within `alembic_version.version_num` `VARCHAR(32)`).
- **Teammate Audit (`origin/cipher-data-and-lifecycle`, `8cec499`):**
  - Reviewed `data-and-lifecycle/README.md`, `reports/TEAM_HANDOFF_README.md`, `reports/leakage_report.md`, `reports/phase5_views_report.md`, and `scripts/05b_export_view_b_case_memory.py`.
  - **View B Corpus (`case_memory_corpus.parquet`):** `99,214` rows (`cipher_phase01_cybercrime` `89,574` train/val, `safecity_multilabel` `8,897` `WOMEN_SAFETY_CONFIDENTIAL`, `indian_cyber_scam_hinglish` `743`), schema `(record_id, source_dataset, source_type, complaint_text, language, domain_id, group_id, subgroup_id, workspace_id, context_tags, sensitivity_flags, domain_attributes, split)`, `0` test overlap (`9,656` test records), `0` regex PII hits, `RESTRICTED_SEXUAL_CONTENT`/`CHILD_PROTECTION` quarantined out.
  - **View B SOP Index (`sop_policy_index.json`):** `12` PDFs across `5` domains under `data-and-lifecycle/docs/sops/`, tagged `intended_use = "RAG_POLICY_AND_OPA_GROUNDING"`.
  - **Critical Integration Findings / Blockers:**
    1. `case_memory_corpus.parquet` contains grievance texts and taxonomy/context metadata **only** — it contains **zero verified resolution outcomes, disposal actions, or officer closure notes**.
    2. `origin/cipher-data-and-lifecycle` serves only View C SLA/survival (`data-and-lifecycle/models/lifecycle/api.py`). **No live View B RAG or duplicate retrieval HTTP service exists yet** in the workspace or remote branches; parquet artifacts live out-of-band on Google Drive for Teammate 2.

---

## 2. Replaceable Provider Interfaces (`M09` + `M10`)

Both interfaces are implemented cleanly in isolated backend modules ([`historical_case_provider.py`](../../../backend/app/services/historical_case_provider.py) and [`duplicate_detection_provider.py`](../../../backend/app/services/duplicate_detection_provider.py)) backed by strict `extra="forbid"` Pydantic v2 schemas in [`historical_duplicate.py`](../../../backend/app/schemas/historical_duplicate.py):

### A. `HistoricalCaseProvider` (`M09-01..07`)
- **Purpose:** Connects cleanly to Teammate 2's future View B RAG + OPA service and/or authorized historical resolved cases in PostgreSQL.
- **Default:** `UnavailableHistoricalCaseProvider` returning honest `availability_status = "UNAVAILABLE"` (`provider_id = "NONE"`).
- **Input (`HistoricalRetrievalQuery`):** Strictly scoped query containing `grievance_id`, target `domain_id`/`category_id`/`workspace_id`, `jurisdiction_id`, actor RBAC/ABAC scope tokens (`allowed_workspaces`, `allowed_domains`, `allowed_categories`, `allowed_jurisdictions`, `actor_sensitive_clearance`), redacted/safe query summary, and retrieval filters (`domain_id`, `category_id`, `source_kind`, `verified_resolution_only`, `time_window_days`, `jurisdiction_scope`, `limit`).

### B. `DuplicateCandidateProvider` (`M10-01..06` — Justified Separate Interface)
- **Justification for Separate Interface:** Unlike `HistoricalCaseProvider` (cross-source precedent search over offline anonymized corpora and static policy PDFs), duplicate/related detection (`M10`) operates across **live/historical operational grievances** within PostgreSQL (`grievances`, `grievance_intake_records`, `case_location_records`, `grievance_relationship_links`), reuses B04's Haversine geometry (`haversine_distance_meters`) and separated `incident_occurred_at` vs `registered_at` windows, requires normalized pair-state persistence, and participates in B04 hotspot deduplication without fabricating weighted composite probabilities.
- **Default:** `UnavailableDuplicateCandidateProvider` returning honest `availability_status = "UNAVAILABLE"` when no semantic/matching service is configured (while clean deterministic structural/geographic/temporal helper comparators remain ready for authorized relational matching).

### C. Teammate Integration Contract (RAG / Retrieval Service Boundary)
- Teammate 2's service must return structured JSON conforming strictly to `HistoricalCaseProviderOutput` (or `DuplicateCandidateProviderOutput`), wrapped in fail-closed timeouts, size caps, schema validation, and server-side RBAC/ABAC re-filtering:
  - Must carry `provider_id`, `model_version`, `retrieved_at` (UTC), `data_provenance` (`NONE` | `DEMONSTRATION` | `SYNTHETIC` | `VERIFIED_REAL`), and explicit `enforced_opa_workspace_filter` confirmation.
  - External third-party retrieval APIs are **prohibited** when `is_restricted=True` or `contains_sensitive_pii=True`, mirroring B02's `ExternalAiTransmissionBlockedError` boundary.

---

## 3. Provenance, Similarity Semantics, Resolutions, SOPs & Filters

| Aspect | Contract Design | Safety Invariant |
|---|---|---|
| **Record Kind Separation (`source_kind`)** | Explicitly distinguishes `OPERATIONAL_CASE`, `DATASET_CORPUS` (View B `99,214`-row corpus), and `SOP_DOCUMENT` (`12` SOP PDFs) | Never mixes offline anonymized corpus texts into operational system case links or impersonates legal closure |
| **Historical Record Provenance** | `source_record_id`, `source_system_or_dataset`, `domain_id`, `category_id`, `excerpt`, `similarity_score`, `score_semantics`, `retrieval_model_version`, `retrieved_at`, `data_provenance`, `is_demo` | Rejects `VERIFIED_REAL` on demo cases and rejects unexpected keys (`extra="forbid"`) or embedded HTML/script tags |
| **Similarity Score Semantics (`M09-02`)** | `score: float \| None` (`0.0..1.0` or explicit scale), `score_semantics`: `COSINE_EMBEDDING_SIMILARITY` \| `LEXICAL_BM25_RANK` \| `HYBRID_RANK_UNSPECIFIED` \| `UNAVAILABLE`, `is_probability: Literal[False] = False` | Cosine similarity / BM25 rank is **never** labeled "duplicate probability" or "correctness probability" |
| **Verified Resolution Availability (`M09-03`)** | `outcome_available: bool`, `resolution_status`: `VERIFIED_OPERATIONAL_RESOLUTION` \| `UNAVAILABLE_CORPUS_TEXT_ONLY` \| `NOT_RECORDED`, `resolution_summary: str \| None`, `resolution_provenance` | Validator **rejects** any `DATASET_CORPUS` or `SOP_DOCUMENT` candidate claiming `VERIFIED_OPERATIONAL_RESOLUTION` |
| **SOP & Policy References (`M09-04`)** | Dedicated `SopPrecedentReference`: `doc_id` (`SOP_001`..`SOP_012`), `domain`, `filename`, `relative_path`, `section_label`, `excerpt`, `intended_use = "RAG_POLICY_AND_OPA_GROUNDING"` | SOP citations act strictly as procedural references; never emitted as resolved cases or duplicate links |
| **Retrieval Filters (`M09-06`)** | `domain_id`, `category_id`, `source_kind`, `verified_resolution_only`, `time_window_days`, `jurisdiction_scope` (`SAME_JURISDICTION` \| `ALL_AUTHORIZED`), `limit` | Server clamps bounds (`limit <= 25`) and strips unauthorized domains/jurisdictions |
| **Side-by-Side Comparison (`M09-05`)** | Structured `HistoricalComparisonField[]` (`field_label`, `active_case_value`, `active_claim_status`, `candidate_value`, `candidate_provenance`, `comparison_note`) | Keeps active case `OFFICER_VERIFIED` / `CITIZEN_REPORTED` claims strictly separated from candidate/corpus text |
| **Authorized Original Case Refs (`M09-07`)** | `referenced_grievance_id: str \| None`, `can_open_reference: bool` | Deep-link navigation enabled **only** for authorized `OPERATIONAL_CASE` records; `DATASET_CORPUS` / unauthorized rows never receive openable grievance URLs |

---

## 4. Duplicate & Related Incident Representation (`M10-01..06`)

### A. Decoupled Matching Signals (Zero Fabricated Weighted Scores)
`DuplicateMatchingSignals` keeps every signal strictly distinct — **never** blending heterogeneous signals into a synthetic probability:
- `exact_normalized_text_match: bool` (SHA-256 on Unicode/whitespace-normalized narrative text)
- `shared_authorized_references: list[str]` (e.g., matching UTR/transaction/FIR/IMEI tokens **only** when the caller holds clearance to inspect both cases' references)
- `semantic_similarity: { score, score_semantics, model_version, retrieved_at } | None` (from approved retrieval provider only; `None` if unavailable)
- `temporal_proximity: { delta_hours, time_basis: 'INCIDENT_OCCURRED_AT' | 'REGISTERED_AT', within_window }` (reuses B04 timestamps; `None` instead of guessing when timestamp missing)
- `geographic_proximity: { distance_meters, precision_a, precision_b, is_uncertain_distance_match }` (reuses B04 `haversine_distance_meters` + uncertainty awareness)
- `domain_category_compatibility: 'EXACT_CATEGORY_MATCH' | 'SAME_DOMAIN_DIFFERENT_CATEGORY' | 'CROSS_DOMAIN_RELATED' | 'INCOMPATIBLE'`

### B. Relationship States & Human Governance
- **States:** `POTENTIAL_DUPLICATE`, `CONFIRMED_DUPLICATE`, `RELATED_INCIDENT`, `DISMISSED`, `INSUFFICIENT_INFORMATION`.
- **Mandatory Non-Automation Rule:** Suspected or confirmed relationships **never** auto-merge, close, delete, assign, or change priority/SLA on either grievance. Both `grievances` and `grievance_intake_records` remain 100% preserved independently (`M10-06`).
- **Confirmation, Dismissal & Reversal (`M10-04`):**
  - Requires explicit permission (`can_review_duplicates` beyond generic read-only / triage where restricted) + `can_update_status`, blocks `ROLE_READONLY_AUDITOR`, requires substantive `reason` (`>= 10` chars), and checks optimistic versions (`expected_source_version`, `expected_target_version`, and `expected_link_version` when transitioning an existing link).
  - Supports **full human reversal** (e.g., `CONFIRMED_DUPLICATE -> DISMISSED` or `RELATED_INCIDENT`) via a new append-only `grievance_relationship_reviews` row plus updating the link row with bumped `link_version` — never hard-deleting audit history.

---

## 5. Persistent Case Links & Authorization Architecture (`0007_case_historical_duplicates`)

### A. Proposed Database Tables (`+2` Tables -> `17` Total)
1. **`grievance_relationship_links`** (`ON DELETE RESTRICT` -> `grievances`):
   - `link_id` (`String(64)` PK)
   - `canonical_low_grievance_id` (`String(64)` FK `grievances.grievance_id ON DELETE RESTRICT`)
   - `canonical_high_grievance_id` (`String(64)` FK `grievances.grievance_id ON DELETE RESTRICT`)
   - `CheckConstraint("canonical_low_grievance_id < canonical_high_grievance_id", name="ck_grievance_rel_no_self_or_swap")` — enforces canonical pair ordering at DB level, preventing **both** self-links (`A = A`) and symmetric inverted duplicates (`(A, B)` alongside `(B, A)`).
   - `UniqueConstraint("canonical_low_grievance_id", "canonical_high_grievance_id", name="uq_grievance_rel_pair")` — prevents duplicate pair records while supporting active transitions cleanly.
   - `relationship_type` (`'POTENTIAL_DUPLICATE' | 'CONFIRMED_DUPLICATE' | 'RELATED_INCIDENT' | 'DISMISSED' | 'INSUFFICIENT_INFORMATION'`)
   - `review_status` (`'UNREVIEWED_CANDIDATE' | 'CONFIRMED_DUPLICATE' | 'CONFIRMED_RELATED' | 'DISMISSED' | 'REVERSED'`)
   - `candidate_provenance` (`'RULE_BASED_SIGNALS' | 'RAG_SEMANTIC_PROVIDER' | 'OFFICER_MANUAL_LINK'`), `data_provenance`
   - `signals_snapshot_json` (`JSONB` storing decomposed signals & model version at creation/update)
   - `source_grievance_version_snapshot` (`Integer`), `target_grievance_version_snapshot` (`Integer`), `link_version` (`Integer`, optimistic concurrency)
   - `last_reviewed_by_actor_id` (`String(80)` nullable), `last_reviewed_at` (UTC nullable), `last_review_reason` (`Text` nullable)
   - `created_at` / `updated_at` (UTC)
   - Indexes on `(canonical_low_grievance_id, relationship_type)` and `(canonical_high_grievance_id, relationship_type)`.
2. **`grievance_relationship_reviews`** (Append-only history, `ON DELETE RESTRICT`):
   - `review_id` (`String(64)` PK), `link_id` (`String(64)` FK `grievance_relationship_links.link_id ON DELETE RESTRICT`), `initiated_from_grievance_id` (`String(64)` FK `grievances.grievance_id ON DELETE RESTRICT`)
   - `previous_relationship_type` / `new_relationship_type`, `actor_id`, `actor_role`, `reason` (`Text` non-empty), `source_version_at_review`, `target_version_at_review`, `link_version_after`, UTC `reviewed_at`.
- **Cluster Handling & Reversals:** Incident duplicate clusters are derived dynamically as connected components over active `relationship_type == 'CONFIRMED_DUPLICATE'` edges inside the caller's authorized subgraph (`min(grievance_id)` as canonical cluster key). Reversing an edge from `CONFIRMED_DUPLICATE` to `DISMISSED` or `RELATED_INCIDENT` cleanly recomputes connected components on subsequent reads without mutating original cases or deleting historical review rows.

### B. Privacy, Redaction & Side-Channel Prevention
- **Pre-Computation Authorization:** Both operational candidate generation and link/history responses run `can_actor_access_grievance(actor, candidate)` **before** generating IDs, excerpts, similarity scores, locations, shared token names, or aggregate counts. Restricted (`is_restricted=True`) and unauthorized cases are completely invisible (**no** `suppressed_restricted_count` or hidden count metadata).
- **Provider Constraints:** If an external retrieval provider does not support verifiable workspace/sensitivity enforcement (`supports_workspace_filtering=False`) or fails OPA parity, queries for restricted/sensitive cases are **rejected fail-closed** before transmission, and any returned candidate failing caller authorization or PII-redaction projection is stripped before serialization.
- **Permission Matrix Update:** Proposes explicit `can_review_duplicates: bool` (mirroring B04's `can_edit_location`) enforced alongside `authorize_case_mutation`, with `audit_logs` events (`HISTORICAL_CASES_ACCESSED`, `DUPLICATE_CANDIDATES_ACCESSED`, `DUPLICATE_RELATIONSHIP_REVIEWED`).

---

## 6. Coordination Plan for B04 Location Recurrence Counts

B04 (`backend/app/services/location_service.py`) explicitly left `Known duplicate clustering awaits B05 duplicate detection` unresolved until `B05` shared contracts are approved. **Do not modify B04 shared code until coordinated approval.** Once approved in B05 Completion:
1. Inside `location_service.py`, after building the caller-authorized `nearby_items` spatial neighborhood (and confirming target case `grievance_id` accessibility), load active `CONFIRMED_DUPLICATE` edges from `grievance_relationship_links` **only where both endpoints belong to `{grievance_id} ∪ {authorized nearby/accessible grievance IDs}`**.
2. Compute connected-component clusters over that authorized `CONFIRMED_DUPLICATE` subgraph (`component_id`).
   - Count **distinct incident clusters** for `matched_incident_count` (or expose both `distinct_incident_count` and `raw_accessible_case_count` cleanly labeled), so 3 confirmed duplicate reports of one pothole/outage count as **1** incident rather than inflating recurrence patterns into false hotspots.
   - **Never** collapse or exclude `POTENTIAL_DUPLICATE`, `RELATED_INCIDENT`, `DISMISSED`, or `INSUFFICIENT_INFORMATION` cases from recurrence counts.
3. **Zero Side-Channel Leakage Guarantee:** Because restricted or out-of-scope duplicates are excluded *before* cluster contraction, whether an unauthorized/restricted case is linked as a `CONFIRMED_DUPLICATE` can **never** alter an unauthorized actor's visible incident count, cluster label, or `assessment_fingerprint`.

---

## 7. Proposed Additive OpenAPI Operations (`+4` Ops Across `+3` Paths)

Keep `GET /api/v1/grievances` (`GrievanceListItem`) and all `feature/admin-dashboard` contracts untouched:

| Method & Path | Purpose | Protection & Cache |
|---|---|---|
| `GET /api/v1/grievances/{grievance_id}/historical-cases` | Retrieve filtered `M09` historical matches + `12`-PDF SOP precedent citations + structured comparison data (`UNAVAILABLE` when no provider) | Session + `authorize_case_read` + pre-exposure workspace/clearance filter + `HISTORICAL_CASES_ACCESSED` + `no-store, private` |
| `GET /api/v1/grievances/{grievance_id}/duplicates` | Retrieve `M10` duplicate/related candidates with decomposed signals, active persisted links, and review history | Session + `authorize_case_read` + pre-exposure RBAC/ABAC & token-clearance redaction + `DUPLICATE_CANDIDATES_ACCESSED` + `no-store, private` |
| `POST /api/v1/grievances/{grievance_id}/duplicates/review` | Confirm duplicate (`CONFIRMED_DUPLICATE`), mark `RELATED_INCIDENT`, mark `DISMISSED` / `INSUFFICIENT_INFORMATION`, or reverse an existing link (`reason`, optimistic locks, never mutates intakes/priority) | Session + `X-CSRF-Token` + `authorize_duplicate_review` (`can_review_duplicates=True`, blocks `ROLE_READONLY_AUDITOR`) + atomic link + `grievance_relationship_reviews` + timeline + audit |
| `POST /api/v1/grievances/{grievance_id}/duplicates/compare` *(Optional if comparison fetched on-demand for selected candidate)* | Server-projected side-by-side `M09-05`/`M10` structured comparison for one authorized candidate | Session + `authorize_case_read` + target case authorization + field redaction + `no-store, private` |
