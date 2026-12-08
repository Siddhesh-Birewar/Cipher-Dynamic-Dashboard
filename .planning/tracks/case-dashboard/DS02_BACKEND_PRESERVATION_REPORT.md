# DS02 Backend, Database, API & ML Preservation Report

- **Verified Baseline Source:** `feature/b10a-backend-consolidation` (`7d2e75e2af17be68c40f13e0a424046f2ce7c890`)
- **Current DS02 Head Branch:** `feature/ds02-editorial-workspace`

## 1. Zero-Backend-Modification Diff Verification
`git diff 7d2e75e2af17be68c40f13e0a424046f2ce7c890 --stat -- backend/ ml/ shared/openapi/ shared/configs/ shared/design-tokens/ docker-compose.yml frontend/src/shared/api/types.generated.ts scripts/resolution_prediction_release_pin.json` returned **empty (0 changed files)**.

## 2. Cryptographic SHA-256 Preservation Checksums

| Protected Artifact / Tree | Baseline SHA-256 (`B10-A`) | Observed DS02-07 SHA-256 | Match |
|---|---|---|---|
| `shared/openapi/openapi.json` | `34009f18335237a5665ffe8ef917afe842df23e213da6b5422cc4ce57f0ef249` | `34009f18335237a5665ffe8ef917afe842df23e213da6b5422cc4ce57f0ef249` | Exact |
| `frontend/src/shared/api/types.generated.ts` | `d83ce350b98fb4969e0df9d09de7050d7ffae4c2f87e4fda6c83162b67fc6dc4` | `d83ce350b98fb4969e0df9d09de7050d7ffae4c2f87e4fda6c83162b67fc6dc4` | Exact |
| `shared/design-tokens/cipher-tokens.v1.json` | `dc671112368be12a3e53c26de27170e2e0ceb9986364439fb402c505df41d572` | `dc671112368be12a3e53c26de27170e2e0ceb9986364439fb402c505df41d572` | Exact |
| `scripts/resolution_prediction_release_pin.json` | `5856c036ceabbeba70de8566c4dc955adfd9cc8e5fb667b9f9f707f1ca1f9ad2` | `5856c036ceabbeba70de8566c4dc955adfd9cc8e5fb667b9f9f707f1ca1f9ad2` | Exact |
| `docker-compose.yml` | `de7b04bb52ec7b2b00cc503f109725286a7128fac75865173d064c5bf235fa17` | `de7b04bb52ec7b2b00cc503f109725286a7128fac75865173d064c5bf235fa17` | Exact |
| `backend/app/` (`85` tracked files) | `417af746ea4233dc590762b642d37f72bc7088d8547f5b931537fe149ec72875` | `417af746ea4233dc590762b642d37f72bc7088d8547f5b931537fe149ec72875` | Exact |
| `backend/alembic/` (`12` tracked files) | `882e0d4f3056ecc5f7f79e96ab519cefeb803ce5383d06eea351828c62b0376c` | `882e0d4f3056ecc5f7f79e96ab519cefeb803ce5383d06eea351828c62b0376c` | Exact |
| `ml/resolution_prediction/` (`38` tracked files) | `d9062caa13eb8d0d799371a777ff9c366f1eae38735097056dd2c4ea0e108031` | `d9062caa13eb8d0d799371a777ff9c366f1eae38735097056dd2c4ea0e108031` | Exact |
| `shared/configs/` (`31` tracked files) | `48a9118b5522ec42651caebc7e984d3ff08f07f67ec5e19c86403f35056a1fd1` | `48a9118b5522ec42651caebc7e984d3ff08f07f67ec5e19c86403f35056a1fd1` | Exact |

## 3. Infrastructure & Boundary Invariants Confirmed
- **Database:** `PostgreSQL 16.16`, Alembic revision `0010_case_comm_timeline_audit (head)`, **`30` application tables** (`31` total including `alembic_version`).
- **API Contract:** **`69` paths / `72` HTTP operations** accounted for in [DS02_API_COVERAGE_MATRIX.md](./DS02_API_COVERAGE_MATRIX.md).
- **ML Runtime & Safety Gates:**
  - Health readiness `/health/ready`: `"Runtime 2.1.2-t14-r1 (cal=2.1.0-t10) loaded with operational predictions UNAVAILABLE."`
  - `CASE-M12-04` (ML statutory breach risk) remains explicitly **`BLOCKED`**; `CASE-M11-01..05` operational prediction remains **`NOT_IMPLEMENTED` / `UNAVAILABLE`**.
  - Research preview remains strictly restricted to `is_demo` cases for cleared roles (`can_view_research_preview`) behind disclosure/warning framing.
- **Shared Ownership Governance:** `frontend/src/features/admin-dashboard/**` carries shared ownership with **Swaroop Maluskar**. No queue filtering, URL sync, sorting, or assignment logic was removed; PR review with Swaroop Maluskar is explicitly required before merging to `main`.
