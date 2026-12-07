# Project State

## Project Reference

See: .planning/PROJECT.md (updated 2026-12-04)

**Core value:** Authorized multi-domain grievance triage, investigation, and resolution via one schema-driven app with strict server-side access control and honest, human-verified AI assistance.
**Current focus:** B05 Historical Case Memory & Duplicate Detection (`feature/b05-historical-duplicate-backend`) Complete on DS01 + Unified + ML Baseline — Ready for Coordinated PR Review Before Merge to `main`

## Current Position

Phase: B05 Complete (`M09` Historical Case Memory + `M10` Duplicate Detection + Alembic `0007_case_historical_duplicates` + OpenAPI `37` paths / `40` ops + DS01 Canonical Design System + ML Runtime `2.1.2-t14-r1`)
Plan: `.planning/tracks/case-dashboard/B05-SUMMARY.md`
Status: B05 Backend, PostgreSQL 16 Persistence, Shared API Routes, B04 Recurrence Deduplication, OpenAPI/TS Sync, and Frontend Live Wiring Complete on `feature/b05-historical-duplicate-backend` (Awaiting Dual-Owner PR Review before `main`; `PR #2` and source branches untouched)
Last activity: 2026-12-08 — Completed B05 (`0007_case_historical_duplicates` upgrade/downgrade/upgrade on live PostgreSQL 16.16, `PostgresDuplicateRelationshipStore`, `+3` additive B05 endpoints -> `37` paths / `40` ops, `can_review_duplicates` RBAC, B04 `LocationService` recurrence deduplication, frontend live wiring in `CaseDetailPage.tsx`), reconciled `M01`–`M22` (`66 IMPLEMENTED / 142`).

Progress: [███████░░░] 75%

## Performance Metrics

**Velocity:**
- Total plans completed: 7 (D00, D01, D02, D03, D04, D05, D06)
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
| D06 | 1 | - | - |

## Accumulated Context

### Decisions

- `D01`–`D03`: Modular monolith, standard PG16 + JSONB, D02 design system, FastAPI foundation, OpenAPI->TS codegen.
- `D04`: Cookie-based `HttpOnly` dev session + double-submit `X-CSRF-Token` auth provider (`DevCookieAuthService`), failing closed outside `development`/`test` environments (`ValidationError` on startup and `403`/`404 DEV_AUTH_DISABLED` endpoints).
- `D04`: Server-side RBAC+ABAC policy masks restricted special-cell records (`WOMEN_SAFETY`, `CHILD_PROTECTION`, `SENSITIVE_CONTENT_REVIEW`) with `404 CASE_NOT_FOUND` for unauthorized callers while rejecting cross-domain/subdomain/jurisdiction non-restricted access with `403 FORBIDDEN_CASE_ACCESS`.
- `D04`: Frontend stores CSRF tokens strictly in JS memory, syncs admin queue filters in URL query params (`?search=...&domain=...&status=...`), clears `QueryClient` on logout/persona switch, and invalidates shared queries after status transitions.
- `D05`: Frozen V1 configs remain unmodified; V1.1 case schemas (`shared/configs/dashboards/cases/`) + `BackendConfigRegistry` resolve case UIs deterministically (`EXPLICIT_CASE_CONFIG -> DOMAIN_AND_CATEGORY -> DOMAIN_DEFAULT -> DEFAULT_GENERIC_CASE`).
- `D05`: Evaluators in Python & TypeScript are strictly AST/eval-free (`eq`, `neq`, `in`, `exists`, `all`, `any`, `not`, max depth `5`, max nodes `25`).
- `D05`: `PostgresGrievanceRepository` (Alembic `0002`, 6 core tables including `grievance_lifecycle_events` with `is_training_eligible=false`) enforces SQL-level RBAC/ABAC and optimistic `version` locking while defaulting `ResolutionPredictionContract` to `UNAVAILABLE`.
- `D06`: Shared Python/TS condition parity (`24` vectors including strict `bool` vs `int` and `null`/missing semantics), atomic SQL `UPDATE ... WHERE version = expected_version` eliminating concurrency TOCTOU races, `NotificationPanelShell` ARIA trigger fix (`axe-core` verified), responsive `390px`/`768px`/`1280px`/`1440px` cleanup, and `React.lazy` route splitting (`491.82 kB` main chunk).
- **Branching Policy Override**: Foundation `D06` stays on `feature/dashboard-foundation` with a prepared PR to `main`; merge, `v0.1.0-foundation` tag, and `feature/*` child branches await explicit user release sign-off.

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

Last session: 2026-12-05 00:11
Stopped at: Completed D06 foundation verification, hardening, isolated fresh install, Scenarios 1–14 browser verification, handover docs, and release preparation
Resume file: .planning/phases/06-d06-foundation-acceptance-testing-and-release-to-main/06-01-SUMMARY.md
