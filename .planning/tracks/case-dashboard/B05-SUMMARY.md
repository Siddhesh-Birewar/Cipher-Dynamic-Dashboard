# B05 Summary — Historical Case Memory & Duplicate Detection (`M09` + `M10`)

- **Branch:** `feature/b05-historical-duplicate-backend` (branched cleanly from DS01 verified baseline `a5cdbab9f8e027c4f7692298024d18cc9dac33d4`, which linearly includes `feature/unified-case-dashboard-development` `e5142fd` and `feature/unified-dashboard-integration` `6b748db`).
- **Status:** **`COMPLETE` (Backend, PostgreSQL 16 Persistence, Shared API Contracts, B04 Recurrence Deduplication, Frontend Live Wiring, and Automated Tests Verified)**
- **Alembic Head:** `0007_case_historical_duplicates` (`17` application tables; verified `upgrade head -> downgrade -1 -> upgrade head` on live PostgreSQL 16.16).
- **OpenAPI Baseline:** `37` paths / `40` operations (`+3` additive B05 endpoints; `shared/openapi/openapi.json` & `frontend/src/shared/api/types.generated.ts` synchronized via `./scripts/generate_api_types.sh`).
- **Preserved Constraints:** ML runtime `2.1.2-t14-r1` (`UNAVAILABLE` operational), frozen ML artifacts untouched, DS01 light-mode-first tokens (`npm run lint:design` PASS), `main` (`02f4cf7`), `PR #2`, and all source branches preserved.

---

## 1. Completed B05 Implementation

1. **PostgreSQL 16 Persistence (`0007_case_historical_duplicates`):**
   - Added `grievance_relationship_links` (enforcing `canonical_low_grievance_id < canonical_high_grievance_id` DB check constraint, unique pair constraint, optimistic `link_version`, `ON DELETE RESTRICT` FKs) and append-only `grievance_relationship_reviews` in `backend/app/models/grievance.py` and `backend/alembic/versions/0007_case_historical_duplicates.py`.
   - Implemented transactional `PostgresDuplicateRelationshipStore` (`backend/app/services/postgres_duplicate_store.py`) with `SELECT ... FOR UPDATE`, atomic link upsert + append-only review insert + `audit_logs` insert in a single transaction.
2. **Additive B05 API Endpoints (`backend/app/api/v1/shared/historical_duplicates.py`):**
   - `GET /api/v1/grievances/{grievance_id}/historical-cases` — authorized operational historical retrieval + optional View B RAG/SOP composite adapter, strict `no-store, private` headers, `HISTORICAL_CASES_ACCESSED` audit log.
   - `GET /api/v1/grievances/{grievance_id}/duplicates` — normalized text match, clearance-gated reference tokens, temporal & Haversine geographic proximity, active links, connected-component cluster size, review history, `DUPLICATE_CANDIDATES_ACCESSED` audit log.
   - `POST /api/v1/grievances/{grievance_id}/duplicates/review` — CSRF-protected human confirmation (`CONFIRMED_DUPLICATE`), dismissal (`DISMISSED`), related marking (`RELATED_INCIDENT`), and safe reversal preserving original grievance records and append-only history, `409 VERSION_CONFLICT` optimistic locking, `can_review_duplicates` permission check (`ROLE_READONLY_AUDITOR` blocked with `403`), `DUPLICATE_RELATIONSHIP_REVIEWED` audit log.
3. **B04 Recurrence Deduplication Hook (`backend/app/services/location_service.py`):**
   - Wired `deduplicate_authorized_recurrence_incidents(...)` into `LocationService.get_case_location_intelligence` so active `CONFIRMED_DUPLICATE` clusters inside the caller's authorized spatial subgraph collapse cleanly into distinct incident counts without leaking restricted/out-of-scope links.
4. **Minimal Functional Frontend Wiring (`frontend/src/shared/api/` & `CaseDetailPage.tsx`):**
   - Added B05 query keys and typed API client functions (`fetchGrievanceHistoricalCases`, `fetchGrievanceDuplicates`, `reviewDuplicateRelationship`) and wired live queries/mutations into `HistoricalCaseMemoryPanel` and `DuplicateDetectionPanel` on the `AI & Intelligence` tab (with location query invalidation on review).

---

## 2. Exact Requirement Completion (`142` Approved Requirements)

All **13** B05 requirements (`CASE-M09-01..07` and `CASE-M10-01..06`) graduated from `FOUNDATION_AVAILABLE` to **`IMPLEMENTED`**:
- **`IMPLEMENTED`:** `66` (`+13` from B05)
- **`PARTIAL`:** `32`
- **`FOUNDATION_AVAILABLE`:** `3`
- **`BLOCKED`:** `1` (`CASE-M12-04`)
- **`NOT_IMPLEMENTED`:** `40`
- **Total Approved (`M01`–`M22`):** **`142`**

---

## 3. Remaining Honest Limitations
1. **External View B RAG / Semantic Provider:** Teammate 2's live View B HTTP RAG service (`99,214`-row `case_memory_corpus.parquet` + `12` SOP PDFs) is not yet deployed in the workspace; `HttpViewBHistoricalCaseProvider` is ready and fail-closed, while `RepositoryHistoricalCaseProvider` serves live authorized operational precedents with honest provenance (`UNAVAILABLE` when no verified external RAG source is configured).
2. **Governance / Merge Gate:** Executed under Siddhesh Birewar's development authorization on `feature/b05-historical-duplicate-backend`; independent PR review from Swaroop Maluskar remains required before merging shared changes into `main`.
