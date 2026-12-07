# B05 Checkpoint Summary — Historical Case Memory & Duplicate Detection (`M09` + `M10`)

**Branch:** `feature/case-dashboard`
**Baseline Commit:** `32f92d2750454626c6b107aad95e54491fe57f4e` (CI Run `#18` `47531630709` `success`)
**B05 Status:** **SHARED-CONTRACT CHECKPOINT READY (`M09-01..07` & `M10-01..06` Provider Interfaces, Validation Boundaries & UI Components Implemented; Live Retrieval, Shared OpenAPI Routes & PostgreSQL Persistence Pending Team Approval + Teammate RAG Service)**

---

## 1. Teammate Integration Audit (`origin/cipher-data-and-lifecycle`)

- Inspected `origin/cipher-data-and-lifecycle` (`8cec499`): `data-and-lifecycle/README.md`, `reports/TEAM_HANDOFF_README.md`, `reports/leakage_report.md`, `reports/phase5_views_report.md`, and `scripts/05b_export_view_b_case_memory.py`.
- **View B Artifacts Verified:**
  - `case_memory_corpus.parquet` (`99,214` rows: `cipher_phase01_cybercrime` `89,574` train/val, `safecity_multilabel` `8,897` `WOMEN_SAFETY_CONFIDENTIAL`, `indian_cyber_scam_hinglish` `743`; `0` overlap with `9,656` View A test records; `0` PII regex hits; restricted child/sexual abuse content quarantined).
  - `sop_policy_index.json` (`12` PDFs across `5` domains under `data-and-lifecycle/docs/sops/`, `intended_use = "RAG_POLICY_AND_OPA_GROUNDING"`).
- **Identified Integration Gaps / Blockers:**
  1. `case_memory_corpus.parquet` contains anonymized grievance narratives and taxonomy metadata **only** — it contains **zero verified historical resolutions or officer disposal notes**.
  2. `origin/cipher-data-and-lifecycle` deploys only View C SLA/survival (`models/lifecycle/api.py`); **no live View B RAG/OPA retrieval HTTP service exists yet** in the codebase (`pgvector` is also absent in `cipher_postgres_dev` `postgres:16-alpine`).
  3. Compliant with project constraints, datasets were not downloaded, no embedding model was trained, and no competing vector DB was installed.

---

## 2. Shared Contract Proposal & Boundary Preservation

- Created [`B05-SHARED-CONTRACT-PROPOSAL.md`](./B05-SHARED-CONTRACT-PROPOSAL.md) specifying:
  - Replaceable [`HistoricalCaseProvider`](../../../backend/app/services/historical_case_provider.py) & separate [`DuplicateCandidateProvider`](../../../backend/app/services/duplicate_detection_provider.py) (`Protocol`s + honest `UNAVAILABLE` defaults).
  - Decoupled observable duplicate signals (exact normalized text, authorized shared refs, semantic similarity with `score_semantics` + non-probability guarantee, B04 temporal delta, B04 Haversine distance with uncertainty note, domain/category compatibility — zero composite duplicate probability).
  - Proposed Alembic `0007_case_historical_duplicates` (`grievance_relationship_links` with canonical `canonical_low_grievance_id < canonical_high_grievance_id` self-link & symmetric-duplicate `CheckConstraint`, plus append-only `grievance_relationship_reviews` & cluster handling).
  - Authorization-safe **B04 recurrence deduplication plan**: collapse `CONFIRMED_DUPLICATE` connected components strictly *inside* the caller's authorized spatial subgraph after RBAC/ABAC filtering (never collapsing suspected duplicates and never revealing hidden restricted links).
  - **Shared Baseline Preserved:** Zero edits to `backend/app/api/v1/`, `shared/openapi/openapi.json` (`30` paths / `33` ops), `backend/alembic/` (`0006_case_location_intelligence` / `15` tables), `frontend/src/features/admin-dashboard/`, frozen taxonomy, root `AGENTS.md`, or `data-and-lifecycle/`.

---

## 3. Implemented Isolated Backend & Frontend Components

- **Backend Isolated Schemas & Provider Guards:**
  - [`historical_duplicate.py`](../../../backend/app/schemas/historical_duplicate.py): `extra="forbid"` Pydantic v2 contracts preventing `DATASET_CORPUS` rows from claiming `VERIFIED_OPERATIONAL_RESOLUTION` or navigable case links, rejecting `NaN`/out-of-range scores, and blocking self-links (`DuplicateReviewRequest` & `DuplicateCandidateItemModel`).
  - [`historical_case_provider.py`](../../../backend/app/services/historical_case_provider.py): Fail-closed validation, `ExternalHistoricalTransmissionBlockedError` for restricted/PII/non-workspace-filtered queries, pre-exposure RBAC/ABAC & workspace filtering, sensitive excerpt redaction, and `UnavailableHistoricalCaseProvider`.
  - [`duplicate_detection_provider.py`](../../../backend/app/services/duplicate_detection_provider.py): Reuses B04 [`location_service.py`](../../../backend/app/services/location_service.py) (`haversine_distance_meters`, `APPROXIMATE_PRECISIONS`), normalized exact text matching, canonical pair ordering, connected-component cluster calculation (`compute_authorized_duplicate_clusters`), pre-exposure candidate omission, forged-confirmation blocking, and human review/reversal workflow (`apply_human_duplicate_review`) preserving original records (`original_records_preserved = True`, `auto_mutation_prohibited = True`).
- **Frontend Functional UI & Validators:**
  - [`historicalDuplicateContracts.ts`](../../../frontend/src/features/case-dashboard/components/historicalDuplicateContracts.ts), [`HistoricalCaseMemoryPanel.tsx`](../../../frontend/src/features/case-dashboard/components/HistoricalCaseMemoryPanel.tsx), [`DuplicateDetectionPanel.tsx`](../../../frontend/src/features/case-dashboard/components/DuplicateDetectionPanel.tsx), and [`CaseTabPanels.tsx`](../../../frontend/src/features/case-dashboard/components/CaseTabPanels.tsx) (`AI & Intelligence` tab).
  - Supports loading, empty, unavailable, restricted, provider error, and insufficient-information states; retrieval filters; side-by-side comparison (`M09-05`); SOP PDF citations (`M09-04`); read-only gating; human confirm/related/dismiss/reverse controls with mandatory rationale; and review history. Defaults cleanly to honest `UNAVAILABLE` states in live runtime until B05 routes are approved.

---

## 4. Verification & Inventory Totals (`137` Automated Tests Passing)

- **Backend:** `uv run ruff format --check app tests` (`63` files), `uv run ruff check app tests`, `uv lock --check`, and `CIPHER_INTEGRATION_DATABASE_URL=... uv run pytest -v` -> **`84 passed, 1 warning`** (zero skipped; includes `4` comprehensive test suites in [`test_historical_and_duplicate_interfaces.py`](../../../backend/tests/test_historical_and_duplicate_interfaces.py)).
- **Frontend:** `npm run format:check`, `npm run typecheck`, `npm run lint` (`0` warnings), `npm run build`, and `npm run test` -> **Test Files `13 passed (13)`, Tests `53 passed (53)`** (includes `5` tests + `axe-core` `0` violations in [`case-dashboard-b05.test.tsx`](../../../frontend/tests/case-dashboard-b05.test.tsx)).
- **Live Browser Verification (`http://127.0.0.1:5173`, `1440x900` & `390x844`):** Verified `DEV_CYBER_ADMIN` on `CIP-DEMO-2026-0042` (`?tab=intelligence` rendering M04, M06, honest `UNAVAILABLE` M09 with `case_memory_corpus.parquet` limitation note, honest `UNAVAILABLE` M10 with B04 deduplication note, `0` console/API errors, `0px` mobile horizontal overflow, plus B04 `?tab=evidence` regression check).
- **Requirement Inventory (`142` Approved Requirements preserved; M09 & M10 stay unchecked until live integration):** `50` Implemented, `28` Partial, `18` Foundation Available (`M09` + `M10` interfaces & UI added), `2` Placeholder (`M19-03`, `M22-07`), `44` Not Implemented = **`142`**.
