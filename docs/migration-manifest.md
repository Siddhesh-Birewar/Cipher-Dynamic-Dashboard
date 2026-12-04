# CIPHER — Reference Repository Migration Manifest

- **Reference Repository**: `~/Downloads/CIPHER` (treated strictly **READ-ONLY**)
- **Verified Reference Commit**: `af86602` (`af86602841e2f1e94adf16b3c7a7d0c2e4973404`, branch `feature/phase-1-taxonomy-freeze-architecture`)
- **Primary Phase 1 Architecture Commit**: `eedd985` (`eedd985987d2f17ac5cac4892ef0dbecd89ce472`, parent of `af86602`)

---

## 1. Reference File Audit & Disposition Ledger

| Original File / Directory | Proposed Destination | Purpose | Source Commit | Sensitivity | Compatibility | Disposition |
|---|---|---|---|---|---|---|
| `configs/taxonomy/v1/CIPHER_V1_TAXONOMY.json` | `shared/configs/taxonomy/v1/CIPHER_V1_TAXONOMY.json` | Frozen V1 domains, workspaces, 5 cybercrime & 5 restricted categories | `eedd985` (`af86602` HEAD) | Public / Non-sensitive (aggregate counts only) | High — preserves frozen V1 domain/category IDs | **Imported Unchanged** |
| `configs/feature_flags/v1_feature_flags.json` | `shared/configs/feature_flags/v1_feature_flags.json` | V1 safety & AI gating flags | `eedd985` | Public / Non-sensitive | High — enforces AI disabled until validated | **Imported Unchanged** |
| `configs/dashboards/schemas/engine_schemas.json` | `shared/configs/dashboards/schemas/engine_schemas.json` | JSON Schema definitions for workspaces, forms, widgets, dashboards | `eedd985` | Public / Non-sensitive | Compatible baseline; needs V1.1 extensions in D05 for M01–M22 | **Imported Unchanged** |
| `configs/dashboards/widget_registry.json` | `shared/configs/dashboards/widget_registry.json` | Allowlisted `backend_query_id` widget registry | `eedd985` | Public / Non-sensitive | Compatible baseline for Dashboard A & engine | **Imported Unchanged** |
| `configs/dashboards/form_schemas.json` | `shared/configs/dashboards/form_schemas.json` | Common & category-specific dynamic form field schemas | `eedd985` | Public / Non-sensitive | Compatible baseline for M05 dynamic fields | **Imported Unchanged** |
| `configs/dashboards/workspaces/01..11_*.json` (11 files) | `shared/configs/dashboards/workspaces/01..11_*.json` | 11 frozen workspace/category dashboard configs | `eedd985` | Public / Non-sensitive | Compatible baseline; preserves all 11 workspace configs | **Imported Unchanged** |
| `docs/phase_1/ARCHITECTURE.md` | `docs/architecture.md` | Modular monolith & module boundaries | `eedd985` | Public / Non-sensitive | Adapted to dual-dashboard monorepo & standard PG first | **Adapted / Synthesized** |
| `docs/phase_1/API_CONTRACTS.md` | `docs/api-contracts.md` | `/api/v1/` REST & SSE contract baseline | `eedd985` | Public / Non-sensitive | Adapted & expanded for all M01–M22 + prediction endpoints | **Adapted / Synthesized** |
| `docs/phase_1/DATABASE_SCHEMA.md` & `DATABASE_ER_DIAGRAM.md` | `docs/database-design.md` | 26-table schema & ER design | `eedd985` | Public / Non-sensitive | Adapted to standard PG + JSONB first & M01–M22 entities | **Adapted / Synthesized** |
| `docs/phase_1/DYNAMIC_DASHBOARD_ENGINE.md` | `docs/dynamic-dashboard-engine.md` | Metadata-driven engine & security rules | `eedd985` | Public / Non-sensitive | Adapted to 7-engine hybrid schema + AI-assisted architecture | **Adapted / Synthesized** |
| `docs/phase_1/SECURITY_AND_ACCESS_CONTROL.md` | `docs/security.md` | RBAC/ABAC, PII redaction, evidence & audit rules | `eedd985` | Public / Non-sensitive | Adapted with mock vs prod auth & public-repo guardrails | **Adapted / Synthesized** |
| `docs/phase_1/CITIZEN_WORKFLOW.md` & `OFFICER_WORKFLOW.md` | `docs/dashboard-requirements.md`, `docs/api-contracts.md` | Intake, verification, clarification, resolution flows | `eedd985` | Public / Non-sensitive | Adapted into Dashboard A/B officer & citizen-comms (`M17`) flows | **Adapted / Synthesized** |
| `docs/phase_1/FINAL_V1_SCOPE.md` & `IMPLEMENTATION_ROADMAP.md` | `.planning/PROJECT.md`, `.planning/ROADMAP.md` | Frozen V1 scope & phase sequence | `eedd985` | Public / Non-sensitive | Adapted to D00–D08+ & T00–T14 dual-track roadmap | **Adapted / Synthesized** |
| `README.md` & `PROJECT_STATE.md` | `README.md`, `.planning/STATE.md` | Reference Phase 0/1 context | `eedd985` | Public / Non-sensitive | Context absorbed; superseded by new repo docs | **Adapted (Reference Only)** |
| `configs/taxonomy/DASHBOARD_DATA_REQUIREMENTS.json`, `FINAL_TAXONOMY.json`, `proposed_*.json`, `source_label_mapping.csv` | — | Pre-freeze Phase 0/1 taxonomy drafts & label mappings | `f094018` / `6aa669d` | Non-sensitive metadata | Superseded by `CIPHER_V1_TAXONOMY.json` | **Excluded (Superseded)** |
| `tests/test_phase_1_architecture.py` & `scripts/` | — | Phase 0/1 audit scripts & path-coupled tests | `eedd985` / `a8e0264` | Mixed (scripts touch local dataset paths) | Path-coupled to `configs/` & dataset audit pipeline | **Excluded** |
| `datasets/` (raw, interim, processed, metadata) | — | Crime narratives, citizen records, splits | `6aa669d` | **SENSITIVE / RESTRICTED** | Out of scope for public dashboard repo | **Deliberately Excluded** |
| `reports/`, `CIPHER_Phase_0_Final_Report.pdf` | — | Phase 0 EDA outputs & binary PDF report | `a8e0264` | Mixed / Large artifact | Belongs to dataset audit repo, not dashboard app | **Deliberately Excluded** |
| `.venv/`, `.pytest_cache/`, `.agents/` | — | Local Python venv, test cache, repo-local Gravitas copy | `af86602` | Local / Duplicate tooling | Global skills already installed; env not committed | **Deliberately Excluded** |

---

## 2. Specification Conflicts & Proposed Resolutions

| # | Conflict Observed | Reference Spec (`~/Downloads/CIPHER`) | New Project Requirement | Proposed Resolution |
|---|---|---|---|---|
| 1 | **Database Extensions & Cache** | `DATABASE_SCHEMA.md` & `ARCHITECTURE.md` specify PostgreSQL + `pgvector` (`vector(768)`) + `Redis` + `MinIO` immediately. | Prompt Sec. 9 defers `pgvector`, `PostGIS`, `Redis`, ML/OCR infra; start with standard PostgreSQL. | Start `D03`–`D06` with standard PostgreSQL 16 + JSONB; keep `pgvector` / `Redis` / object storage as clean `D08+` extensions ([ADR-003](decisions/ADR-003-standard-postgres-and-deferred-infra.md)). |
| 2 | **Portal Topology** | `docs/phase_1/` frames a Citizen + Officer portal across 11 workspace dashboards. | Prompt Sec. 2 requires **one app with two interconnected dashboards** (Admin A + Case Intelligence B). | Preserve shared backend, taxonomy, and citizen-comms data model (`M17`) while structuring frontend around Dashboard A (`ADMIN-01`–`07`) and Dashboard B (`M01`–`M22`) ([ADR-001](decisions/ADR-001-dual-dashboard-modular-monolith.md)). |
| 3 | **Config Directory Path** | Reference paths use `configs/...` and `docs/phase_1/...`. | Prompt Sec. 12 specifies `shared/configs/` and `docs/`. | Place imported frozen configs under `shared/configs/` and synthesize phase 1 docs into `docs/`. |
| 4 | **Core Status Enum & `REOPENED`** | `DATABASE_SCHEMA.md` defines 7 grievance statuses (`SUBMITTED..CLOSED`) without `REOPENED` or `ESCALATED`, while workspace configs mix workflow stage names. | `M16-07` requires reopening disputed grievances; `M12`/`M16` require escalation. | Use canonical core statuses (`SUBMITTED`, `TRIAGE`, `IN_REVIEW`, `CLARIFICATION_REQUESTED`, `ASSIGNED`, `ESCALATED`, `RESOLVED`, `REOPENED`, `CLOSED`) and keep workspace-specific stage names in workflow metadata. |
| 5 | **Engine Schema Coverage for M01–M22** | `engine_schemas.json` & `widget_registry.json` cover queue/aggregate widgets and intake fields only. | `M01`–`M22` require conditional case-detail cards, workflow checkpoints, action rules, and prediction cards. | Keep imported V1 schemas intact and extend backward-compatibly (`v1.1.0`) during `D05` ([ADR-002](decisions/ADR-002-hybrid-schema-driven-engine.md)). |
