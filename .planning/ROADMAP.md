# Roadmap: CIPHER Dynamic Dashboard & Resolution Prediction

## Overview

CIPHER delivers one unified multi-domain grievance intelligence application with two interconnected dashboards (**Dashboard A — Administrator** and **Dashboard B — Individual Case Intelligence**) alongside an independent **Resolution-Time Prediction Research Track (`T00`–`T14`)**. Milestone numbering preserves the approved `D00`–`D08+` and `T00`–`T14` sequences verbatim.

## Phases (Dashboard Track: D00–D08+)

- [x] **Phase 00: D00 — Environment and Plugin Audit** - Verified local toolchains, plugin versions (GSD 1.42.3, Graphify 0.9.93, Gravitas), and workspace readiness (completed prior to D01).
- [x] **Phase 01: D01 — Project Initialization, Requirements and Architecture Freeze** - Verify repo/branch, audit & import non-sensitive CIPHER configs, freeze 170 approved requirements + 15 pending proposals, initialize GSD state, and author architecture/API/DB/security/prediction specs.
- [x] **Phase 02: D02 — Shared UI Design System** - Establish Tailwind + shadcn/ui design tokens, accessible typography, status/priority/emergency badges, layout primitives, and component gallery.
- [x] **Phase 03: D03 — Frontend and Backend Foundation** - Scaffold React/Vite/TS strict frontend, FastAPI/SQLAlchemy/Alembic backend, standard PostgreSQL + JSONB Docker Compose, structured logging, centralized error handling, and CI checks.
- [x] **Phase 04: D04 — Authentication, Navigation and Mock Services** - Implement auth boundaries, RBAC/ABAC route & API guards, shared navigation with filter-preserving return routing, and explicitly fictional mock fixtures.
- [x] **Phase 05: D05 — Shared Schemas and Dynamic Configuration Engine** - Implement core + JSONB extension models, OpenAPI -> TypeScript type generation, schema/widget/workflow/action config resolvers, and dynamic rendering engine.
- [x] **Phase 06: D06 — Foundation Verification, Hardening and Release Preparation** - End-to-end acceptance verification on `feature/dashboard-foundation`, parity/concurrency/a11y/bundle hardening, developer handover (`v0.1.0-foundation`), and PR preparation targeting `main` (merge pending user approval).
- [ ] **Phase 07A: D07-A — Administrator Dashboard Development** - Build department-level queues, multi-criteria filtering, emergency highlighting, officer assignments, analytics, SLA queue monitoring, and case navigation (teammate-owned on `feature/admin-dashboard`).
- [ ] **Phase 07B: D07-B — Individual Case Intelligence Dashboard Development** - Build core Individual Case Intelligence modules (`M01`–`M06`, `M12`, `M13`, `M15`, `M16`, `M18`, `M19`, `M22`) on `feature/case-dashboard` with full schema-driven case header, complainant masking, dynamic fields, priority intelligence, workflow, actions, timeline, and audit trail.
- [ ] **Phase 08: D08 — Advanced Dynamic Rendering, Workflows, Persistence, Intelligence, Prediction, Synchronization and Security** - Deliver evidence OCR/media (`M07`), geospatial intelligence (`M08`), historical memory & duplicate detection (`M09`–`M10`), AI recommendations (`M14`), analytics & redacted PDF exports (`M20`–`M21`), live prediction API integration (`M11` + `T13`), SSE cross-dashboard synchronization, and security hardening.

## Phase Details (Dashboard Track)

### Phase 00: D00 — Environment and Plugin Audit
**Goal**: Audit host environment, installed plugins (GSD, Gravitas, Graphify), and reference CIPHER baseline before repository initialization.
**Depends on**: Nothing (pre-initialization audit)
**Requirements**: None (prerequisite environment check)
**Success Criteria** (what must be TRUE):
  1. D00 report reviewed and approved by user.
  2. Reference `~/Downloads/CIPHER` commit `af86602` identified as read-only baseline.
**Plans**: Complete (pre-D01).

### Phase 01: D01 — Project Initialization, Requirements and Architecture Freeze
**Goal**: Initialize `feature/dashboard-foundation`, import non-sensitive reference specs with migration manifest, freeze requirements with stable IDs and traceability, initialize GSD state, and freeze architecture/API/DB/engine/security/prediction documentation.
**Depends on**: Phase 00 (D00)
**Requirements**: `FOUND-01` (design), `FOUND-10` (proposed), `FOUND-12` (proposed) — documentation & architecture freeze milestone
**Success Criteria** (what must be TRUE):
  1. `feature/dashboard-foundation` exists with imported `shared/configs/` and zero sensitive data.
  2. All 22 modules (142 features), 21 foundation requirements, 7 admin capabilities, and 15 pending proposals are traceable in `.planning/REQUIREMENTS.md`.
  3. All authoritative `docs/*.md` and `docs/decisions/ADR-*.md` files pass structural verification and are pushed to `origin/feature/dashboard-foundation`.
**Plans**: 1 plan (D01 execution complete in this session).

### Phase 02: D02 — Shared UI Design System
**Goal**: Build shared design tokens, accessible UI primitives, status/priority/emergency indicators, and layout shell components reusable by both dashboards.
**Depends on**: Phase 01 (D01)
**Requirements**: `FOUND-02`, `CASE-M22-03`, `CASE-M22-04`, `CASE-M22-06`
**Success Criteria** (what must be TRUE):
  1. Shared UI tokens and reusable components render consistently across desktop and mobile viewports.
  2. Loading, empty, error, and keyboard-focus states pass accessibility checks.
**Plans**: TBD

### Phase 03: D03 — Frontend and Backend Foundation
**Goal**: Establish modular monorepo workspaces (`frontend/`, `backend/`, `tests/`, `.github/workflows/`), standard PostgreSQL + Alembic baseline, centralized error handling, structured logging, and CI pipelines.
**Depends on**: Phase 02 (D02)
**Requirements**: `FOUND-01`, `FOUND-12`, `FOUND-13`, `FOUND-16`, `FOUND-17`, `FOUND-18`, `FOUND-19`
**Success Criteria** (what must be TRUE):
  1. `docker compose up` starts PostgreSQL and backend API cleanly with initial Alembic migration.
  2. Ruff, ESLint, TypeScript strict check, Pytest, and Vitest execute in CI.
**Plans**: TBD

### Phase 04: D04 — Authentication, Navigation and Mock Services
**Goal**: Implement authentication boundary (explicitly distinguishing mock auth from production auth), RBAC/ABAC route & endpoint protection, shared navigation preserving queue filters, and fictional mock fixtures.
**Depends on**: Phase 03 (D03)
**Requirements**: `FOUND-03`, `FOUND-04`, `FOUND-05`, `FOUND-06`, `FOUND-11`, `FOUND-15`, `FOUND-20`, `CASE-M22-01`, `CASE-M22-02`
**Success Criteria** (what must be TRUE):
  1. Unauthenticated or unauthorized requests to restricted workspaces/routes are denied server-side and logged.
  2. Navigating from a filtered queue to a case and back preserves active queue filters.
**Plans**: 1 plan (D04 execution complete in this session).

### Phase 05: D05 — Shared Schemas and Dynamic Configuration Engine
**Goal**: Implement shared grievance schemas, priority/status/lifecycle definitions, OpenAPI-to-TypeScript generation, and the hybrid schema-driven rendering engine supporting multiple domains.
**Depends on**: Phase 04 (D04)
**Requirements**: `FOUND-07`, `FOUND-08`, `FOUND-09`, `FOUND-10`, `FOUND-14`, `CASE-M05-01`, `CASE-M05-02`, `CASE-M05-03`, `CASE-M05-04`, `CASE-M05-05`, `CASE-M05-06`
**Success Criteria** (what must be TRUE):
  1. TypeScript API types regenerate deterministically from FastAPI OpenAPI without manual edits.
  2. Dynamic form/card/widget engine renders domain-specific fields and ambiguous/unknown fallback configs safely.
**Plans**: 1 plan (`05-01-PLAN.md`) complete in this session (`05-01-SUMMARY.md`).

### Phase 06: D06 — Foundation Verification, Hardening and Release Preparation
**Goal**: Verify all shared foundation acceptance gates via Pytest/Vitest/axe-core/fresh-install/browser tests, harden concurrency/parity/responsiveness/bundle-splitting, publish `docs/DEVELOPER_HANDOVER.md` & `docs/releases/FOUNDATION_V0.1.0.md`, and prepare PR from `feature/dashboard-foundation` to `main` (awaiting explicit release approval).
**Depends on**: Phase 05 (D05)
**Requirements**: `FOUND-21` (cache sync foundation), integration verification of `FOUND-01`–`FOUND-20`, `CASE-M05-01`–`06`, `CASE-M22-01`–`04`, `CASE-M22-06`
**Success Criteria** (what must be TRUE):
  1. All `34` backend tests (live PostgreSQL), `24` frontend tests (`axe-core` + evaluator parity), fresh install check, and live browser Scenarios 1–14 pass cleanly.
  2. Handover docs, release notes, and PR preparation are complete on `feature/dashboard-foundation` ready for final merge approval to `main`.
**Plans**: 1 plan (`06-01-PLAN.md`) complete in this session (`06-01-SUMMARY.md`).

### Phase 07A: D07-A — Administrator Dashboard Development
**Goal**: Implement Dashboard A on `feature/admin-dashboard` using shared components, engine, and APIs.
**Depends on**: Phase 06 (D06)
**Requirements**: `ADMIN-01`, `ADMIN-02`, `ADMIN-03`, `ADMIN-04`, `ADMIN-05`, `ADMIN-06`, `ADMIN-07`
**Success Criteria** (what must be TRUE):
  1. Administrators view department queues, filter cases, highlight emergencies, assign officers, monitor SLAs, and navigate into Dashboard B preserving filters.
**Plans**: TBD

### Phase 07B: D07-B — Individual Case Intelligence Dashboard Development
**Goal**: Implement Dashboard B core modules on `feature/case-dashboard` covering case inspection, complainant masking, original grievance view, AI summary display/correction, priority intelligence, SLA timers, dynamic workflow, assignments, case actions, citizen communication, timeline, audit logs, and UX safeguards.
**Depends on**: Phase 06 (D06)
**Requirements**: `CASE-M01-01`..`CASE-M01-08`, `CASE-M02-01`..`CASE-M02-06`, `CASE-M03-01`..`CASE-M03-06`, `CASE-M04-01`..`CASE-M04-06`, `CASE-M06-01`..`CASE-M06-07`, `CASE-M12-01`..`CASE-M12-07`, `CASE-M13-01`..`CASE-M13-06`, `CASE-M15-01`..`CASE-M15-06`, `CASE-M16-01`..`CASE-M16-07`, `CASE-M17-01`..`CASE-M17-06`, `CASE-M18-01`..`CASE-M18-08`, `CASE-M19-01`..`CASE-M19-06`, `CASE-M22-05`, `CASE-M22-07`, `CASE-M22-08`
**Success Criteria** (what must be TRUE):
  1. Officers can inspect full case details, perform authorized workflow/status/assignment/communication actions with confirmation and audit trails, and switch seamlessly across domains.
**Plans**: TBD

### Phase 08: D08 — Advanced Dynamic Rendering, Workflows, Persistence, Intelligence, Prediction, Synchronization and Security
**Goal**: Deliver remaining intelligence, evidence, geospatial, similarity/duplicate, recommendation, analytics, export, prediction API integration, SSE synchronization, and security hardening capabilities.
**Depends on**: Phase 07A (D07-A), Phase 07B (D07-B)
**Requirements**: `FOUND-21`, `CASE-M07-01`..`CASE-M07-07`, `CASE-M08-01`..`CASE-M08-06`, `CASE-M09-01`..`CASE-M09-07`, `CASE-M10-01`..`CASE-M10-06`, `CASE-M11-01`..`CASE-M11-06`, `CASE-M14-01`..`CASE-M14-07`, `CASE-M20-01`..`CASE-M20-05`, `CASE-M21-01`..`CASE-M21-05`
**Success Criteria** (what must be TRUE):
  1. Evidence upload/OCR/preview, geospatial map/nearby incidents, historical retrieval, duplicate linking, AI action recommendations, case analytics, redacted PDF exports, resolution-time prediction UI (`Unavailable` when unsupported), and live SSE synchronization across Dashboards A & B pass end-to-end verification.
**Plans**: TBD

---

## Independent Research Track: Resolution-Time Prediction (T00–T14)

Maintained independently on `feature/resolution-prediction` (`ml/resolution_prediction/`) and documented in [docs/resolution-prediction-strategy.md](../docs/resolution-prediction-strategy.md). Feeds `D08` (`M11`) only after domain validation (`T11`–`T13`).

- [ ] **T00** — Research question and target definition
- [ ] **T01** — Dataset discovery
- [ ] **T02** — Dataset licensing and schema audit
- [ ] **T03** — Data preprocessing
- [ ] **T04** — Exploratory data analysis
- [ ] **T05** — Feature and target engineering
- [ ] **T06** — Baseline models
- [ ] **T07** — Advanced regression experiments
- [ ] **T08** — Survival analysis
- [ ] **T09** — Model comparison
- [ ] **T10** — Uncertainty and calibration
- [ ] **T11** — Domain applicability validation
- [ ] **T12** — Hybrid prediction engine
- [ ] **T13** — API integration
- [ ] **T14** — Evaluation documentation

## Progress

| Phase | Plans Complete | Status | Completed |
|-------|----------------|--------|-----------|
| 00. D00 — Environment & Plugin Audit | 1/1 | Complete | Pre-D01 |
| 01. D01 — Init, Requirements & Architecture Freeze | 1/1 | Complete | 2026-12-04 |
| 02. D02 — Shared UI Design System | 1/1 | Complete | 2026-12-04 |
| 03. D03 — Frontend & Backend Foundation | 1/1 | Complete | 2026-12-04 |
| 04. D04 — Auth, Navigation & Mock Services | 0/TBD | Not started | - |
| 05. D05 — Shared Schemas & Dynamic Engine | 0/TBD | Not started | - |
| 06. D06 — Foundation Acceptance & Release to main | 0/TBD | Not started | - |
| 07A. D07-A — Administrator Dashboard | 0/TBD | Not started | - |
| 07B. D07-B — Individual Case Dashboard | 0/TBD | Not started | - |
| 08. D08 — Advanced Intelligence, Sync & Security | 0/TBD | Not started | - |
