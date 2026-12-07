# B05 Continuation Summary — Historical Case Memory & Duplicate Detection (`M09` + `M10`)

- **Branch:** `feature/unified-case-dashboard-development` (branched from verified unified baseline `6b748dbb5d8ae0a0d4b4d7084b2325a16b30a59d`)
- **Status:** **`PARTIAL — INDEPENDENT CASE-TRACK IMPLEMENTATION COMPLETE; STOPPED AT SHARED-CONTRACT APPROVAL BOUNDARY`**
- **Preserved Baselines:** `feature/unified-dashboard-integration` (`6b748db`), `main` (`02f4cf7`), open `PR #2`, Alembic `0006_case_location_intelligence`, OpenAPI `34` paths / `37` ops, ML runtime `2.1.2-t14-r1` (`UNAVAILABLE` operational), and frozen ML artifacts.

---

## 1. Independently Owned Work Completed

1. **Historical Case Memory Providers (`M09`, `backend/app/services/historical_case_provider.py`):**
   - `RepositoryHistoricalCaseProvider`: Queries authorized resolved operational grievances (`can_actor_access_grievance`, domain/category/jurisdiction/time-window/`verified_resolution_only` filters), computes non-probability lexical overlap (`score_semantics="LEXICAL_BM25_RANK"`, `is_probability_of_correctness=False`), builds structured `HistoricalComparisonRowModel[]` side-by-side comparison, and sets `VERIFIED_OPERATIONAL_RESOLUTION` strictly when genuinely resolved (never inventing resolutions).
   - `HttpViewBHistoricalCaseProvider`: Fail-closed HTTP client adapter for Teammate 2's View B RAG/OPA service (`99,214`-row `case_memory_corpus.parquet` + `12` SOP PDFs) enforcing timeouts, payload caps, restricted/PII egress blocks, and `DATASET_CORPUS` non-resolution invariants.
   - `CompositeHistoricalCaseProvider`: Combines operational precedents with optional View B RAG/SOP retrieval while keeping `OPERATIONAL_CASE`, `DATASET_CORPUS`, and `SOP_DOCUMENT` strictly distinct.
2. **Duplicate Detection & B04 Deduplication (`M10`, `backend/app/services/duplicate_detection_provider.py` & `backend/app/services/case_historical_duplicate_service.py`):**
   - `CaseHistoricalDuplicateService` & `InMemoryDuplicateRelationshipStore`: Complete orchestration for `get_historical_cases`, `get_duplicate_candidates` (exact normalized text match, clearance-gated reference tokens, B04 temporal + Haversine geographic proximity, domain/category compatibility, optional semantic provider scores without composite probabilities), and `review_duplicate_relationship` (canonical pair ordering, `can_review_duplicates`, blocking `ROLE_READONLY_AUDITOR`, mandatory rationale `>= 10` chars, `409 VERSION_CONFLICT` optimistic locking, safe human reversal, original records untouched).
   - `deduplicate_authorized_recurrence_incidents(...)`: Pure B04 recurrence deduplication helper collapsing ONLY `CONFIRMED_DUPLICATE` connected components inside the caller's authorized spatial subgraph (zero side-channel leakage from restricted/out-of-scope links).
3. **Frontend (`frontend/src/features/case-dashboard/`):**
   - Verified existing `HistoricalCaseMemoryPanel.tsx` (`554` lines), `DuplicateDetectionPanel.tsx` (`497` lines), `historicalDuplicateContracts.ts` (`508` lines), and `CaseTabPanels.tsx` wiring (`AI & Intelligence` tab) cover similar case cards, similarity explanations, SOP citations, side-by-side comparison, confirm/dismiss/reverse controls, loading/empty/error/unavailable states, read-only gating, and responsive/accessible (`axe-core` `0` violations) layout without redesigning unrelated screens.
4. **Updated Shared-Contract Approval Package:**
   - Updated [`B05-SHARED-CONTRACT-PROPOSAL.md`](./B05-SHARED-CONTRACT-PROPOSAL.md) to align with the unified **`34 -> 37` OpenAPI paths / `37 -> 40` operations** baseline and `0007_case_historical_duplicates` migration spec.

---

## 2. Exact Shared-Contract Stop Boundary (Awaiting Dual-Owner Approval)

No unauthorized shared modifications were made. The following changes require explicit dual-owner approval (`Siddhesh Birewar` + `Swaroop Maluskar`) before execution:

1. **Alembic Migration `0007_case_historical_duplicates` & ORM Models (`backend/alembic/`, `backend/app/models/grievance.py`, `postgres_grievance_repo.py`):** Create `grievance_relationship_links` & append-only `grievance_relationship_reviews` tables.
2. **Shared API Routes & OpenAPI Regeneration (`backend/app/api/v1/shared/grievances.py`, `shared/openapi/openapi.json` `34 -> 37` paths / `37 -> 40` ops, `frontend/src/shared/api/types.generated.ts`):** Expose `GET /historical-cases`, `GET /duplicates`, and `POST /duplicates/review`.
3. **Shared Permissions & Audit Enum (`backend/app/core/personas.py`, `backend/app/core/audit.py`):** Add `can_review_duplicates` and `HISTORICAL_CASES_ACCESSED` / `DUPLICATE_CANDIDATES_ACCESSED` / `DUPLICATE_RELATIONSHIP_REVIEWED`.
4. **B04 Shared Recurrence Hook (`backend/app/services/location_service.py`):** Wire `deduplicate_authorized_recurrence_incidents(...)` into `get_location_intelligence`.
5. **Shared Frontend API Client Wiring (`frontend/src/shared/api/`):** Add B05 fetch/mutation functions & query keys and wire live queries in `CaseDetailPage.tsx`.

---

## 3. Requirement Inventory Status (`142` Approved Individual Requirements Preserved)

Per [`M01_M22_INVENTORY_POST_UNIFIED_INTEGRATION.md`](./M01_M22_INVENTORY_POST_UNIFIED_INTEGRATION.md), `CASE-M09-01..07` (`7`) and `CASE-M10-01..06` (`6`) remain honestly classified as **`FOUNDATION_AVAILABLE`** until the shared API routes, `0007` PostgreSQL persistence, and live frontend query wiring are approved and merged:

- **`IMPLEMENTED`:** `53`
- **`PARTIAL`:** `32`
- **`FOUNDATION_AVAILABLE`:** `16` (includes `CASE-M09-01..07` and `CASE-M10-01..06`, now backed by complete isolated service, providers, deduplication helper, and UI components)
- **`BLOCKED`:** `1` (`CASE-M12-04`)
- **`NOT_IMPLEMENTED`:** `40`
- **Total Approved (`M01`–`M22`):** **`142`** (`ADMIN-01`–`ADMIN-07` tracked separately)
