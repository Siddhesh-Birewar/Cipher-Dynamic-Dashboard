# CIPHER Dynamic Investigation Workflow & Officer Actions Specification (B07)

## 1. Provenance & Governance Notice
All workflows in `shared/configs/workflows/investigation_workflows.v1.json` carry `workflow_provenance: "DEMONSTRATION"` and `is_verified_official_procedure: false`. They exist for engineering validation and must be replaced or ratified against official departmental Standard Operating Procedures (SOPs) before operational deployment.

## 2. Workflow Resolution & Execution (`M13`)
- **Resolution Order:** Exact `(domain_id, category_id)` -> domain default -> `WF-DEMO-GENERIC-FALLBACK`.
- **Version Preservation:** Applied `workflow_id` and `workflow_version` are persisted in `case_workflow_states` on first initialization so existing cases are not silently migrated when catalog versions evolve.
- **Conditional Stages:** Evaluated deterministically from case attributes (e.g., `STAGE_NODAL_FREEZE` activates for high-loss `CYBER_FINANCIAL_FRAUD` cases).
- **Server-Side Transition Validation:** `POST /api/v1/grievances/{id}/workflow/transition` verifies optimistic `expected_record_version` (`409`), allowed next stage (`422`), active condition (`422`), required tasks completed (`422`), and supervisory approval checkpoint (`422`).

## 3. Tasks & Immutable Notes
- **Tasks (`case_investigation_tasks`):** Support stage linkage, required flag, task dependencies (`depends_on_task_ids` enforced on completion), optimistic `record_version`, and non-destructive `CANCELLED` status with mandatory `cancelled_reason`.
- **Notes (`case_investigation_notes`):** Types `OBSERVATION`, `INTERNAL`, `ACTION_RECORD`, `FOLLOW_UP`, `INFO_REQUEST`; visibility `INTERNAL_ONLY`, `SUPERVISOR_ONLY`, `CITIZEN_PREPARED_DRAFT`; edits append the prior body/actor/timestamp to `revision_history` and increment `revision_number` (never silently overwritten or deleted).

## 4. Assistive Recommendations (`M14`)
- Deterministically generated from case classification, current stage, SLA state (note: B06 SLA escalation evaluation is request-triggered on `GET /api/v1/grievances/{id}/sla`, not a background worker), and B05 duplicates.
- Always set `confidence: null` and `human_review_required: true`. Never auto-execute actions.
- Officer `ACCEPTED`, `MODIFIED`, or `DISMISSED` feedback is persisted in `case_recommendation_reviews` and audited.

## 5. Coordination, Info Requests & Resolution Proposals (`M15`–`M16`)
- **Coordination (`case_coordination_requests`):** `REASSIGNMENT_REQUEST`, `INTERDEPARTMENTAL_COORDINATION`, `JURISDICTION_TRANSFER` with supervisory `APPROVED`/`REJECTED`/`COMPLETED` decisions.
- **Info Requests:** `POST /workflow/info-requests` transitions canonical status to `CLARIFICATION_REQUESTED` via `GrievanceService` and records an `INFO_REQUEST` note tagged `[NOT_DELIVERED_PENDING_B08]`. External citizen delivery arrives in B08.
- **Resolution Proposals (`case_resolution_proposals`):** Distinguish `SUBSTANTIVE_RESOLUTION`, `ADMINISTRATIVE_DISPOSAL`, `DUPLICATE_LINKAGE`, `CITIZEN_WITHDRAWAL`, and `JURISDICTION_TRANSFER`. Supervisory approval transitions canonical status to `RESOLVED` while preserving fail-closed `grievance_lifecycle_events.is_training_eligible = false`.
