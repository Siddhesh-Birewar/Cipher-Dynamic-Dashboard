# Unified Dashboard Integration Plan & Preflight Compatibility Audit

- **Target Integration Branch:** `feature/unified-dashboard-integration` (branched from `feature/case-prediction-integration` at `5c778d19ba47c1c10694bc670476be846b3cf624`, integrating `origin/feature/admin-dashboard` at `5befbdb0978d3414b697cb68fcb861896cec0245`)
- **Status:** **`EXECUTED ON INTEGRATION BRANCH — PENDING DUAL-OWNER PR REVIEW FOR MAIN`**
  - **Recorded Authorizations (`2026-12-07`):**
    - **Siddhesh Birewar** (Individual Case Dashboard & ML owner): Directly authorized execution of `feature/unified-dashboard-integration` and Fixes 1–6 within the frozen `0006` / `2.1.2-t14-r1` boundaries.
    - **Swaroop Maluskar** (Administrator Dashboard owner): **Owner-reported approval confirmed by Siddhesh Birewar** (*"Swaroop Maluskar, the Administrator Dashboard owner, has approved the integration, as confirmed by Siddhesh Birewar"*). No separate original signed artifact or GitHub review/comment from Swaroop Maluskar was present on [PR #2](https://github.com/Siddhesh-Birewar/Cipher-Dynamic-Dashboard/pull/2) (`0` reviews / `0` approval comments) at execution time; therefore per `AGENTS.md` and `CONTRIBUTING.md`, **PR `#2` remains open and completely untouched**, original feature branches remain untouched, and merging `feature/unified-dashboard-integration` into `main` requires **separate formal dual-owner PR review**.

---

## 1. Verified Source Baselines & PR Status

| Component / Ref | Verified SHA | CI Evidence | Open PR / State |
|---|---|---|---|
| `origin/main` | `02f4cf7bd2097b56ff6ad4197e7895c1ceb72877` | `v0.1.0-foundation` (`PR #1` closed/merged) | Protected target |
| `origin/feature/admin-dashboard` | `5befbdb0978d3414b697cb68fcb861896cec0245` | `47839433672` (`44` backend / `35` frontend self-reported in PR `#2`) | [PR #2](https://github.com/Siddhesh-Birewar/Cipher-Dynamic-Dashboard/pull/2) **OPEN** targeting `main` (`0` reviews) |
| `origin/feature/case-prediction-integration` | `5c778d19ba47c1c10694bc670476be846b3cf624` | `CIPHER CI` `47794283466` + `ML CI` `47794283448` (`63` ML / `88+8 skip` backend / `57` frontend) | Clean fast-forward descendant of `feature/case-dashboard` (`bf4be17`) + `feature/resolution-prediction-v2` (`609ec82`) |
| Alembic Head | `0006_case_location_intelligence` | `15` PG tables (`admin` adds `0` migrations) | Unmodified |
| Combined API Scope | `31 + 3 = 34` paths (`34 + 3 = 37` operations) | Shared + Evidence + Location + Prediction + Research Preview + Admin Queue/Officers/Assignment | Must regenerate OpenAPI & TypeScript types after resolution |

---

## 2. Read-Only Merge Preflight & Overlapping Files (`git merge-tree --write-tree`)

Comparing `02f4cf7..5c778d1` against `02f4cf7..5befbdb` across all `30` files touched by Admin PR `#2` identified exact overlap on **`4` shared files** plus **`1` shared test file**:

| File | Preflight Verdict | Exact Conflict / Resolution Strategy |
|---|---|---|
| [`backend/app/api/v1/router.py`](file:///Users/siddheshbirewar/Projects/Cipher-Dynamic-Dashboard-integration/backend/app/api/v1/router.py) | **`CONFLICT (content)`** | Keep all integrated routers (`system_router`, `auth_router`, `dashboard_router`, `grievances_router`, `evidence_router`, `location_router`) **and** include `admin_router` from `app.api.v1.admin.router`. |
| [`backend/app/services/postgres_grievance_repo.py`](file:///Users/siddheshbirewar/Projects/Cipher-Dynamic-Dashboard-integration/backend/app/services/postgres_grievance_repo.py) | **`CONFLICT (content)`** | Preserve the entire newer `5c778d1` repository (`intake`, `ai_intelligence`, `priority`, `evidence`, `ocr`, `location`, `recurrence`, `lifecycle`, `AuditLogModel` persistence) and port Admin's `list_admin_authorized`, `get_officer_workloads` (clearance-scoped), and transactional `update_assignment` cleanly. |
| [`shared/openapi/openapi.json`](file:///Users/siddheshbirewar/Projects/Cipher-Dynamic-Dashboard-integration/shared/openapi/openapi.json) | Auto-merged textually (**reject textual merge**) | Regenerate strictly from the resolved unified FastAPI app (`34` paths / `37` operations expected). |
| [`frontend/src/shared/api/types.generated.ts`](file:///Users/siddheshbirewar/Projects/Cipher-Dynamic-Dashboard-integration/frontend/src/shared/api/types.generated.ts) | Auto-merged textually (**reject textual merge**) | Regenerate strictly via `scripts/generate_api_types.sh` from the regenerated `openapi.json`. |
| [`frontend/tests/auth-and-dashboards.test.tsx`](file:///Users/siddheshbirewar/Projects/Cipher-Dynamic-Dashboard-integration/frontend/tests/auth-and-dashboards.test.tsx) | Clean textual diff (semantic merge needed) | Accept Admin's mock URL matcher supporting `/api/v1/admin/grievances` alongside `/api/v1/grievances` while preserving all existing D04+ assertions. |

---

## 3. Semantic & Runtime Incompatibilities Discovered Beyond Git Conflicts

Inspecting `origin/feature/admin-dashboard` source (`admin_grievance_service.py`, `admin/deps.py`, `postgres_grievance_repo.py`, `QuickTriage*.tsx`) against `feature/case-prediction-integration` (`5c778d1`) uncovered **6 mandatory fixes** required during integration:

1. **`GrievanceService.build_prediction_contract(item)` Runtime Crash (`TypeError`):**
   - Admin's `admin_grievance_service.py` calls `GrievanceService.build_prediction_contract(item)` as a 1-arg static method when constructing `GrievanceDetail` on `PATCH /api/v1/admin/grievances/{id}/assignment`.
   - On `5c778d1`, `GrievanceService.build_prediction_contract(self, item)` is an **instance method** delegating to `self._prediction_service.evaluate_operational(...)`. Unmodified, `PATCH /assignment` raises `TypeError`!
   - **Resolution:** Pass `prediction_service=getattr(request.app.state, "resolution_prediction_service", None)` into `AdminGrievanceService` via `admin/deps.py` and invoke `self._prediction_service.evaluate_operational(...)` (with `UNAVAILABLE` fallback when disabled/unset), keeping runtime `2.1.2-t14-r1` consistent across both dashboards.
2. **Misleading Audit Event Classification (`DYNAMIC_FIELDS_UPDATED`):**
   - `admin_grievance_service.py` records `self._audit_log.record(event_type="DYNAMIC_FIELDS_UPDATED", reason_code="OFFICER_ASSIGNED" | "OFFICER_UNASSIGNED")`.
   - **Resolution:** Expand `AuditEventType` in `backend/app/core/audit.py` (`String(48)` in DB — zero migration needed) with approved assignment event types (`"OFFICER_ASSIGNED"` / `"OFFICER_UNASSIGNED"` or `"ASSIGNMENT_UPDATED"`) and use them in `update_grievance_assignment()`.
3. **Audit & Lifecycle Transactional Atomicity (`409` / Durable DB Gap):**
   - Admin calls `self._audit_log.record(...)` *outside* `PostgresGrievanceRepository.update_assignment()` (`session.commit()`) and does not append a `GrievanceLifecycleEventModel` record.
   - **Resolution:** Mirror `override_priority()` / `update_status()` in `postgres_grievance_repo.py`: pass `build_entry()` `AuditEventRecord` **and** `GrievanceLifecycleEventRecord` (`event_kind="OFFICER_ASSIGNED"` / `"OFFICER_UNASSIGNED"`, `provenance="DEMO_SIMULATION" if item.is_demo else "OPERATIONAL"`, `is_training_eligible=False`) into `PostgresGrievanceRepository.update_assignment()` within the **same DB transaction**, committing timeline + lifecycle + audit atomically (calling `append_committed_entry` only after commit, zero orphans on `409`).
4. **Workload Aggregation Authorization Scoping in `get_officer_workloads()`:**
   - `PostgresGrievanceRepository.get_officer_workloads` & `_compute_workloads` aggregate non-closed cases across all `is_restricted` values and do not consistently filter by every authorization dimension, potentially leaking restricted caseload counts or cross-scope workloads to non-cleared admins inspecting `GET /api/v1/admin/officers`.
   - **Resolution:** Scope workload aggregation cleanly across `domain`, `workspace`, `jurisdiction`, `sensitive_clearance`, and `restricted-case visibility` (filtering `is_restricted == False` whenever caller lacks clearance).
5. **SLA `"PAUSED"` Filter vs DB `valid_sla_state` Constraint:**
   - `AdminSlaFilterLiteral` and `list_admin_authorized` reference `sla_state == "PAUSED"`, whereas DB `valid_sla_state` (`backend/app/models/grievance.py`) permits only `ON_TRACK`, `AT_RISK`, `BREACHED`.
   - **Resolution:** Preserve `0006` DB schema and `PAUSED` ordering safely (0 DB matches while paused workflow stays deferred to `B06`), keep missing deadlines `UNAVAILABLE`, and keep operational ML breach probabilities `null` (`UNIMPLEMENTED`).
6. **Cross-Dashboard Query Invalidation & Safe `returnTo` Validation:**
   - Both `CaseDetailPage.tsx` (`statusMutation`) and `QuickTriageDrawer` (`assignment`/`status`) preserve `['grievances', 'list']` prefix compatibility (`cipherQueryKeys.grievanceLists` / `adminQueryKeys.grievanceList`), and `CaseDetailPage` currently checks `returnTo.startsWith('/dashboard/admin')`.
   - **Resolution:** Validate `returnTo` strictly as a safe internal path (rejecting scheme-relative `//`, backslash/encoded escapes, and external origins), ensure Case Dashboard status/priority/intake mutations invalidate admin queue/KPIs/officer workloads (`['admin', 'officers']`), and ensure `QuickTriageDrawer` mutations invalidate case detail, `caseDashboardDefinition(grievanceId)`, timeline, and prediction/assessment queries cleanly — using React Query only (no WebSockets/Redis; cross-client push stays documented under `FOUND-21` in `B10`).

---

## 4. Mandatory Approvals & PR #2 Disposition Needed Before Execution

Before creating `feature/unified-dashboard-integration` or applying any code changes:

1. **Shared-Owner Authorization Required (`Siddhesh Birewar` + `Swaroop Maluskar`):**
   - Supply explicit shared-owner approval evidence to merge `origin/feature/admin-dashboard` (`5befbdb`) onto `feature/case-prediction-integration` (`5c778d1`) in `feature/unified-dashboard-integration`.
   - Approve shared modifications to `router.py`, `postgres_grievance_repo.py`, `backend/app/core/audit.py` (`OFFICER_ASSIGNED`/`OFFICER_UNASSIGNED`), `admin_grievance_service.py` fixes (`build_prediction_contract`, atomic DB audit+lifecycle, scoped officer workload), regenerated `shared/openapi/openapi.json` (`34` paths / `37` ops) & `types.generated.ts`, and `CaseDetailPage` / `QuickTriageDrawer` query invalidation + `returnTo` validation.
2. **PR `#2` Mutually Approved Disposition:**
   - Confirm the mutually approved disposition of [PR #2](https://github.com/Siddhesh-Birewar/Cipher-Dynamic-Dashboard/pull/2) (`feature/admin-dashboard -> main`). Recommended disposition (subject to both owners' approval): keep PR `#2` open temporarily without merging, closing, or retargeting it, and prepare a unified integration PR after successful verification.
3. **Unchanged Boundaries Confirmed:**
   - `T00`–`T14-R1` (`2.1.2-t14-r1`, `TEST` sealed, operational `UNAVAILABLE`) remains frozen.
   - `B05` (`0007`) and `B06` (`0008` / remaining `M12`) remain stopped until after unified dashboard integration passes full backend/frontend/PostgreSQL/Playwright E2E acceptance (`Sections 17–22`).
