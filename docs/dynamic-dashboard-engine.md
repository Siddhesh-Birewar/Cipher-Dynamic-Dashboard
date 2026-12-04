# CIPHER — Dynamic Dashboard Engine Architecture

## 1. Hybrid Schema-Driven + AI-Assisted Model

CIPHER renders multi-domain dashboards through **one unified frontend engine (`frontend/src/engine/`)** driven by **backend-validated domain configurations (`shared/configs/`)**. AI services enrich cases asynchronously with structured suggestions, while deterministic backend policies and typed UI registries control layout, validation, workflow transitions, and permissions.

```mermaid
flowchart TB
    CFG["Domain & Workspace Configs\n(shared/configs/ + DB overrides)"] --> RES["Backend Config Resolver\n(Validates permissions, feature flags, fallback)"]
    AI["AI Services (Untrusted Data)\nClassification, Entities, Summary, Recommendations"] -->|"Validated DTOs + Provenance"| CASE["Case Context Payload"]
    RES -->|"Resolved Config Schema"| FE["Frontend Dynamic Engine\n(Typed Component Registry)"]
    CASE --> FE
    FE --> UI["Rendered Dashboard A / Dashboard B Views"]
```

## 2. The Seven Conceptual Engines

| # | Conceptual Engine | Responsibility | Authoritative Source |
|---|---|---|---|
| 1 | **Dynamic Field Engine** | Resolves common + domain/category fields, conditional visibility (`when`), required vs optional flags, `is_verified_only` gating, and Zod/Pydantic validation (`M05`). | `form_schemas.json` + domain field schemas |
| 2 | **Dynamic Widget Engine** | Maps allowlisted `widget_type` and `backend_query_id` definitions to typed React components with explicit `data_source_tier` and empty/unavailable states. | `widget_registry.json` + typed React registry |
| 3 | **Dynamic Workflow Engine** | Renders domain/category-specific processing stages, progress indicators, task checklists, conditional branches, and officer approval checkpoints (`M13`). | `DashboardDefinition.workflow_stages` + V1.1 stage rules |
| 4 | **Dynamic Action Engine** | Determines permitted case actions (`M16`), confirmation prompts (`M22-07`), override-reason requirements (`M19-05`), and role/status preconditions. | Server-side state machine + RBAC/ABAC policy |
| 5 | **Dynamic Risk Engine** | Evaluates priority/severity/urgency/affected-population indicators (`M06`), emergency flags (`M01-08`), and rule-based SLA breach risk (`M12`). | Deterministic SLA/risk rules + human overrides |
| 6 | **Dynamic Intelligence Engine** | Surfaces untrusted AI summaries (`M04`), historical matches (`M09`), duplicate candidates (`M10`), action suggestions (`M14`), and resolution predictions (`M11`) with explicit availability/confidence badges. | Feature flags + AI/T-series service adapters |
| 7 | **Dynamic Synchronization Engine** | Propagates case mutations (status, priority, assignment, evidence, notes) via SSE invalidation events (`FOUND-21`) across Dashboards A and B without leaking PII over the event stream. | `/api/v1/stream/workspaces/{id}` + TanStack Query |

## 3. Strict AI Boundaries

**AI Services MAY Provide:**
- Domain/category classification candidates with confidence scores (`M04-05`).
- Extracted facts, entities, events, and missing-information prompts (`M04-02`..`04`).
- Short case overview summaries (`M04-01`) subject to officer correction (`M04-06`).
- Priority/urgency recommendations with explanations (`M06-05`).
- Semantic/temporal/geographic candidate matches (`M09`, `M10`).
- Suggested investigation steps, missing evidence, and coordination tips (`M14`).

**AI Services MUST NEVER:**
- Generate arbitrary executable dashboard code, HTML/JS, or raw SQL.
- Define or escalate user permissions or workspace clearance.
- Bypass Pydantic/server-side schema validation or state-machine guards.
- Automatically execute sensitive actions (reclassification lock, assignment, escalation, resolution, closure, citizen messaging).
- Fabricate case facts, evidence, legal sections, or numerical resolution-time predictions.

## 4. Configuration Capabilities & V1 Compatibility

All imported V1 files in [shared/configs/dashboards/](../shared/configs/dashboards/) (`engine_schemas.json`, `widget_registry.json`, `form_schemas.json`, and 11 workspace configs) are preserved unchanged as the baseline.

To support all 22 Individual Case Intelligence modules (`M01`–`M22`) across multiple grievance domains, `D05` will extend `engine_schemas.json` backward-compatibly (`v1.1.0`) with:
- `domain_id` + `subdomain_id` + `config_version` metadata.
- `conditional_visibility` predicates on `FormFieldDefinition` and `WorkflowStageDefinition`.
- `validation_rules` (min/max, regex, cross-field constraints) compiled to Pydantic (backend) and Zod (frontend).
- `allowed_actions` + `required_permissions` declarations per stage/role.
- Case-detail `widget_type` registry entries (e.g., `CASE_HEADER`, `AI_SUMMARY_CARD`, `WORKFLOW_STEPPER`, `EVIDENCE_VAULT`, `PREDICTION_CARD`, `TIMELINE_FEED`) alongside existing V1 aggregate types.
- **Generic Fallback Config (`DEFAULT_GENERIC_CASE`)**: Guaranteed fallback whenever a grievance's domain/category is `UNKNOWN`, `AMBIGUOUS`, or unmapped (`CASE-M05-06`).
