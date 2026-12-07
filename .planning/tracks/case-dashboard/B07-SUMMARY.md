# B07-SUMMARY.md — Dynamic Investigation Workflow & Officer Actions (`M13`–`M16`)

- **Branch:** `feature/b07-investigation-workflow` (branched from `a2adf52426fff7f2618bb54f3413329168f2d8ff`)
- **Status:** **`COMPLETE` (Backend Engine, PostgreSQL 16 Persistence, `+13` Additive Workflow APIs, OpenAPI/TS Sync, Functional DS01 `Workflow & Actions` UI Panel, and Live Browser Smoke Test Verified)**
- **Alembic Head:** `0009_case_investigation_workflow` (`26` total application tables; verified `0008 -> 0009 -> 0008 -> 0009` on live PostgreSQL 16.16).
- **OpenAPI Baseline:** `56` paths / `59` operations (`+13` additive workflow endpoints synchronized with `frontend/src/shared/api/types.generated.ts`).
- **ML & Lifecycle Invariants Preserved:** Runtime `2.1.2-t14-r1` untouched, operational predictions remain `UNAVAILABLE`, synthetic research preview intact, `CASE-M12-04` remains `BLOCKED`, and all workflow/resolution lifecycle events enforce fail-closed `is_training_eligible=False`.

## 1. Exact B07 Functionality Implemented
- **Config-Driven Workflow Engine (`M13`):** `shared/configs/workflows/investigation_workflows.v1.json` + `backend/app/services/workflow_engine.py` supporting category -> domain -> generic fallback (`WF-DEMO-CYBER-FIN-FRAUD`, `WF-DEMO-CYBER-DEFAULT`, `WF-DEMO-WOMEN-SAFETY`, `WF-DEMO-PROPERTY-DEFAULT`, `WF-DEMO-GENERIC-FALLBACK`), conditional stages (`STAGE_NODAL_FREEZE`), required tasks, approval checkpoints (`STAGE_SUPERVISORY_APPROVAL`), progress %, and next recommended action.
- **Transactional Persistence (`backend/app/services/workflow_store.py`):** 6 PostgreSQL 16 tables (`case_workflow_states`, `case_investigation_tasks`, `case_investigation_notes`, `case_recommendation_reviews`, `case_coordination_requests`, `case_resolution_proposals`), `SELECT ... FOR UPDATE`, optimistic `record_version`, append-only note `revision_history`, non-destructive task cancellation (`CANCELLED`), and atomic `audit_logs` + `grievance_lifecycle_events` (`is_training_eligible=False`).
- **Deterministic Assistive Recommendations (`M14`):** Explainable rule-based recommendations derived from classification, stage, SLA, and B05 duplicates; `confidence: null` (zero fabricated confidence scores); persisted officer `ACCEPTED`/`MODIFIED`/`DISMISSED` decisions; AI never auto-executes actions.
- **Officer Coordination, Info Requests & Resolution Proposals (`M15`–`M16`):** 13 additive endpoints under `/api/v1/grievances/{grievance_id}/workflow*` with RBAC/ABAC/CSRF/restricted-case isolation (`404` for uncleared callers, `403` for read-only auditors and non-supervisors on checkpoints/resolutions, `409` on stale `record_version`).
- **Functional DS01 UI (`CaseWorkflowWorkspacePanel.tsx`):** Integrated on the `Workflow & Actions` tab with zero hardcoded hex (`npm run lint:design` PASS), cross-dashboard cache invalidation, and verified in live browser smoke testing against PostgreSQL 16.16.

## 2. Exact `M01`–`M22` Requirement Reconciliation (`142` Approved)
- **`IMPLEMENTED`:** `94` (`+22` from B07: `CASE-M13-01..06`, `CASE-M14-01..05`, `CASE-M15-01..05`, `CASE-M16-01..03,05..07`)
- **`PARTIAL`:** `16` (`-10`)
- **`FOUNDATION_AVAILABLE`:** `3`
- **`BLOCKED`:** `1` (`CASE-M12-04` — operational ML SLA breach probability)
- **`NOT_IMPLEMENTED`:** `28` (`-12`)
- **Total Approved (`M01`–`M22`):** **`142`**

## 3. Clear Distinction: Implemented vs. Demonstration vs. Pending B08+
- **Implemented:** Deterministic workflow engine, conditional stages, task dependencies & non-destructive cancellation, immutable note revision history, deterministic M14 recommendations with officer feedback, M15 coordination/transfer requests, M16 info requests & supervisory resolution proposals, PostgreSQL 16 persistence, and functional DS01 UI.
- **Demonstration Workflows Only:** `shared/configs/workflows/investigation_workflows.v1.json` is explicitly labelled `DEMONSTRATION` (`is_verified_official_procedure: false`); zero verified official government SOPs are claimed.
- **Pending B08 / Deferred:** Citizen external SMS/email delivery for info requests is honestly marked `NOT_DELIVERED_PENDING_B08`; B06 SLA escalation evaluation remains request-triggered on `GET /sla` (no background scheduler); LLM/RAG generative recommendations remain deferred (`CASE-M14-06..07`); DS02 major UI restructuring remains deferred.
