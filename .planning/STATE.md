# Project State

## Project Reference

See: .planning/PROJECT.md (updated 2026-12-04)

**Core value:** Authorized multi-domain grievance triage, investigation, and resolution via one schema-driven app with strict server-side access control and honest, human-verified AI assistance.
**Current focus:** D05 Complete — Ready for D06 (Foundation Acceptance Testing & Merge to `main`)

## Current Position

Phase: 05 of 08 (D05 — Shared Schemas and Dynamic Configuration Engine)
Plan: 1 of 1 in current phase
Status: Complete (D05 verified)
Last activity: 2026-12-04 — Completed D05 V1.1 configuration schemas, eval-free condition evaluator, PostgreSQL core+JSONB persistence (Alembic 0002 + idempotent seed), versioned dynamic APIs, OpenAPI/TS codegen, shared frontend `engine/`, and live cross-domain/restart browser verification

Progress: [██████░░░░] 62%

## Performance Metrics

**Velocity:**
- Total plans completed: 6 (D00, D01, D02, D03, D04, D05)
- Average duration: N/A
- Total execution time: N/A

**By Phase:**

| Phase | Plans | Total | Avg/Plan |
|-------|-------|-------|----------|
| D00 | 1 | - | - |
| D01 | 1 | - | - |
| D02 | 1 | - | - |
| D03 | 1 | - | - |
| D04 | 1 | - | - |
| D05 | 1 | - | - |

## Accumulated Context

### Decisions

- `D01`–`D03`: Modular monolith, standard PG16 + JSONB, D02 design system, FastAPI foundation, OpenAPI->TS codegen.
- `D04`: Cookie-based `HttpOnly` dev session + double-submit `X-CSRF-Token` auth provider (`DevCookieAuthService`), failing closed outside `development`/`test` environments (`ValidationError` on startup and `403`/`404 DEV_AUTH_DISABLED` endpoints).
- `D04`: Server-side RBAC+ABAC policy masks restricted special-cell records (`WOMEN_SAFETY`, `CHILD_PROTECTION`, `SENSITIVE_CONTENT_REVIEW`) with `404 CASE_NOT_FOUND` for unauthorized callers while rejecting cross-domain/subdomain/jurisdiction non-restricted access with `403 FORBIDDEN_CASE_ACCESS`.
- `D04`: Frontend stores CSRF tokens strictly in JS memory, syncs admin queue filters in URL query params (`?search=...&domain=...&status=...`), clears `QueryClient` on logout/persona switch, and invalidates shared queries after status transitions.
- `D05`: Frozen V1 configs remain unmodified; V1.1 case schemas (`shared/configs/dashboards/cases/`) + `BackendConfigRegistry` resolve case UIs deterministically (`EXPLICIT_CASE_CONFIG -> DOMAIN_AND_CATEGORY -> DOMAIN_DEFAULT -> DEFAULT_GENERIC_CASE`).
- `D05`: Evaluators in Python & TypeScript are strictly AST/eval-free (`eq`, `neq`, `in`, `exists`, `all`, `any`, `not`, max depth `5`, max nodes `25`).
- `D05`: `PostgresGrievanceRepository` (Alembic `0002`, 6 core tables including `grievance_lifecycle_events` with `is_training_eligible=false`) enforces SQL-level RBAC/ABAC and optimistic `version` locking while defaulting `ResolutionPredictionContract` to `UNAVAILABLE`.
- **Branching Policy Override**: Foundation D05 stays on `feature/dashboard-foundation` until D06 acceptance release to `main` (per D05 Section 1).

### Pending Todos

None yet.

### Blockers/Concerns

- **Unresolved Decisions**: Teammate GitHub username for `CODEOWNERS`; formal approval of `PROP-01`–`PROP-15`; production OIDC/JWT auth provider choice for D05+.

## Deferred Items

| Category | Item | Status | Deferred At |
|----------|------|--------|-------------|
| Infra | pgvector, PostGIS, Redis, Ollama, LangGraph, OCR | Deferred | D01 |
| Prediction | T00–T14 resolution-time research & training | Independent Track | D01 |
| Auth | Production SSO/OIDC/JWT authentication provider | Deferred (fail-closed stub active) | D04 |

## Session Continuity

Last session: 2026-12-04 23:36
Stopped at: Completed D05 verification (Backend Pytest with live PG16, Vitest under Node 24 LTS, Vite production build, OpenAPI/TS sync, and live browser Scenarios A–F across backend restart)
Resume file: .planning/phases/05-d05-shared-schemas-and-dynamic-configuration-engine/05-01-SUMMARY.md
