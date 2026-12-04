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
- Case-detail `widget_type` registry entries (e.g., `CASE_WIDGET_HEADER`, `CASE_WIDGET_KEY_VALUE`, `CASE_WIDGET_WORKFLOW_PROGRESS`, `CASE_WIDGET_EVIDENCE_VAULT`, `CASE_WIDGET_PREDICTION`, `CASE_WIDGET_TIMELINE`, `CASE_WIDGET_RESTRICTED_NOTICE`) alongside existing V1 aggregate types.
- **Generic Fallback Config (`DEFAULT_GENERIC_CASE`)**: Guaranteed fallback whenever a grievance's domain/category is `UNKNOWN`, `AMBIGUOUS`, or unmapped (`CASE-M05-06`).

---

## 5. D05 V1 -> V1.1 Compatibility Audit Report

All `16` imported V1 files under [shared/configs/](../shared/configs/) (taxonomy `1.0.0`, `engine_schemas.json`, `widget_registry.json`, `form_schemas.json`, and `11` workspace JSONs) remain **frozen and byte-identical** (`0` breaking edits). D05 adds additive v1.1.0 case-dashboard definitions rather than mutating V1:

| Artifact | Path | V1 Behavior | D05 V1.1 Additive Extension |
|---|---|---|---|
| Engine Schema | [shared/configs/dashboards/schemas/engine_schemas_v1_1.json](../shared/configs/dashboards/schemas/engine_schemas_v1_1.json) | Workspace dashboard summary & filter schemas | Adds `CaseDashboardConfig` (`schema_version: "1.1.0"`), `CaseSectionConfig`, `DynamicFieldDescriptor` (`12` field types), safe `DeclarativeCondition`, `WorkflowStageConfig`, and `ResolutionPredictionContract` |
| Widget Registry | [shared/configs/dashboards/widget_registry_v1_1.json](../shared/configs/dashboards/widget_registry_v1_1.json) | Aggregate KPI/table/chart widget IDs | Adds `12` individual case widget types (`CASE_WIDGET_*`) plus explicit fallback status/rendering hints |
| Case Configs (`10` files) | [shared/configs/dashboards/cases/](../shared/configs/dashboards/cases/) | Only workspace-level configs existed (`01_`..`11_`) | Adds `case_cyber_financial_fraud`, `case_cyber_identity_theft`, `case_cyber_security_attacks`, `case_cyber_harassment_social`, `case_cyber_other`, `case_general_grievances`, `case_women_safety`, `case_child_protection`, `case_sensitive_content_review`, and `case_generic_fallback` |
| Backend Models & Registry | [backend/app/schemas/config_engine.py](../backend/app/schemas/config_engine.py), [backend/app/core/config_registry.py](../backend/app/core/config_registry.py) | V1 static JSON loading only | Loads V1 workspaces AND validates all V1.1 case definitions at startup (`version = 1.1.0`) |
| Unknown Widget / Field Safety | [frontend/src/engine/widgets/WidgetRenderer.tsx](../frontend/src/engine/widgets/WidgetRenderer.tsx) | No frontend runtime engine in D04 | Unknown/unregistered `widget_type` renders an isolated placeholder card rather than crashing the dashboard |

---

## 6. Deterministic Configuration Resolution & Condition Evaluator (`D05`)

### Configuration Resolution Precedence

`BackendConfigRegistry.resolve_case_config(domain_id, category_id, workspace_id, explicit_config_id)` resolves case definitions deterministically using a `4`-tier fallback hierarchy:

1. `EXPLICIT_CASE_CONFIG`: Uses `explicit_config_id` when specified on the grievance and verified active.
2. `DOMAIN_AND_CATEGORY`: Matches exact `(domain_id, category_id)` (`UNCLASSIFIED` / `UNKNOWN` intentionally skip domain-default promotion).
3. `DOMAIN_DEFAULT`: Matches `is_domain_default: true` within matching `workspace_id` / `domain_id` (only when `category_id` is mapped, not `UNCLASSIFIED` or `UNKNOWN`).
4. `GENERIC_FALLBACK`: Falls back to `DEFAULT_GENERIC_CASE` (`case_generic_fallback.v1_1.json`) whenever category/domain classification is ambiguous, `UNCLASSIFIED`, `UNKNOWN`, or unmapped (`is_fallback: true`).

### Eval-Free Declarative Condition Evaluator

Both backend ([backend/app/core/conditions.py](../backend/app/core/conditions.py)) and frontend ([frontend/src/engine/conditions/evaluateCondition.ts](../frontend/src/engine/conditions/evaluateCondition.ts)) evaluate visibility rules strictly via AST parsing — **never** `eval()`, `exec()`, or `new Function`:

- **Allowed operators**: `eq`, `neq`, `in`, `exists`, `all`, `any`, `not`.
- **Safe path allowlist**: Regex-validated alphanumeric dot paths (`^[a-zA-Z][a-zA-Z0-9_]*(?:\.[a-zA-Z][a-zA-Z0-9_]*){0,4}$`), explicitly rejecting dunder segments (`__proto__`, `__class__`, `constructor`).
- **Hard execution bounds**: Maximum tree depth `5`, maximum AST node count `25`. Malformed rules or exceeded bounds fail closed (`false`).
- **Authority**: Client-side evaluation only controls live form field UX reactivity; server-side evaluation strips unauthorized/hidden fields before serializing API responses and rejects unauthorized field writes.

---

## 7. Case Widget Registry Catalog (`widget_registry_v1_1.json`)

Implemented `12` reusable case widgets in [frontend/src/engine/registry/caseWidgets.tsx](../frontend/src/engine/registry/caseWidgets.tsx):

- `CASE_WIDGET_HEADER`: Core case reference, workspace/domain/category badges, jurisdiction, officer assignment, masked complainant contact, and approximate location.
- `CASE_WIDGET_PRIORITY_STATUS`: Priority badge (`P1`–`P4`), severity, current lifecycle status, and emergency flag.
- `CASE_WIDGET_ASSIGNMENT`: Assigned department/officer summary and assignment readiness notice.
- `CASE_WIDGET_ORIGINAL_SUMMARY`: Immutable citizen-submitted summary text clearly separated from verified telemetry.
- `CASE_WIDGET_KEY_VALUE`: Financial/entity metric comparison card (e.g., reported loss vs. officer-verified recovery in INR).
- `CASE_WIDGET_WORKFLOW_PROGRESS`: Visual stage progress bar and required-task checklist (`WorkflowRenderer`).
- `CASE_WIDGET_TIMELINE`: Chronological `CaseTimelineEvent` feed linking mutations, actors, and reasons.
- `CASE_WIDGET_SLA_STATUS`: Deterministic SLA indicator (`ON_TRACK`, `AT_RISK`, `BREACHED`) with UTC remaining hours.
- `CASE_WIDGET_EVIDENCE_VAULT`: Evidence capability/placeholder notice (upload UI deferred to `D08`).
- `CASE_WIDGET_HISTORICAL_SIMILAR`: Historical similar-case memory notice (`M09` deferred to `D08`).
- `CASE_WIDGET_PREDICTION`: Honest `ResolutionPredictionContract` status card (`AVAILABLE` / `LIMITED` / `UNAVAILABLE`).
- `CASE_WIDGET_RESTRICTED_NOTICE`: Special-cell non-export, zero-auto-inference safeguarding banner for restricted workspaces.

---

## 8. Configuration Authoring & Extension Guide

### Adding a New Non-Sensitive Field Without Editing Renderer Code

1. Open the target v1.1 case config under `shared/configs/dashboards/cases/` (for example, `case_cyber_other.v1_1.json`) — never modify frozen V1 files in `shared/configs/dashboards/workspaces/`.
2. Add a field entry inside an existing `sections[*].fields` array:
   ```json
   {
     "field_id": "isp_ticket_reference",
     "label": "ISP / Telecom Escalation Ticket",
     "field_type": "text",
     "required": false,
     "editable_for_current_user": true,
     "is_verified_only": false,
     "pii_sensitive": false,
     "sensitivity_level": "STANDARD",
     "validation": { "max_length": 64 }
   }
   ```
3. Restart FastAPI so `BackendConfigRegistry` validates the schema and registers it in `configuration_references`.
4. Reload any case matching that configuration: [SectionRenderer.tsx](../frontend/src/engine/renderer/SectionRenderer.tsx) and [DynamicFormRenderer.tsx](../frontend/src/engine/forms/DynamicFormRenderer.tsx) automatically render, validate, and persist `isp_ticket_reference` into `grievances.dynamic_fields_json` via `PATCH /api/v1/grievances/{id}/dynamic-fields` with **zero `.tsx` changes**.

### Authoring Rules & Guardrails

- **Schema Versioning**: Bump `config_version` and register new files inside `engine_schemas_v1_1.json`-validated JSONs; track config hash references via `configuration_references`.
- **12 Supported `field_type`s**: `text`, `textarea`, `number`, `currency`, `boolean`, `enum`, `multi_select`, `date`, `datetime`, `masked_identifier`, `json_readonly`, `list`.
- **Unknown-Value & Unmapped-Category Fallback**: Never assume `domain_id`/`category_id` maps 1:1. Unknown or `UNCLASSIFIED` cases automatically resolve `DEFAULT_GENERIC_CASE` with `is_fallback: true`. Missing `dynamic_fields` keys render explicit `"Not provided"` placeholders cleanly.
- **Future AI Integration Rule (`D08+`)**: AI outputs (suggested category, summary, action recommendations) must enter only via separate AI-provenance widgets/tables (`ai_provenance_json`) marked as unverified suggestions and may never overwrite officer-verified `dynamic_fields_json` or bypass Pydantic/RBAC field validation.
