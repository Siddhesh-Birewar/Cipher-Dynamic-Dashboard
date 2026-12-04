# CIPHER Foundation Release Notes — `v0.1.0-foundation` (`D01`–`D06`)

> [!WARNING]
> **Development Foundation Release Only**: `v0.1.0-foundation` is an internal engineering milestone providing shared architecture, UI primitives, PostgreSQL persistence, OpenAPI contracts, and dynamic configuration rendering for parallel Dashboard A & Dashboard B development. It is **NOT** a production-ready grievance management system.

- **Release Branch**: `feature/dashboard-foundation` -> proposed PR to `main` (not yet merged)
- **Previous Milestone Baseline**: `main` at `5b138de`, D05 at `7356154`
- **Onboarding Guide**: [docs/DEVELOPER_HANDOVER.md](../DEVELOPER_HANDOVER.md)

---

## 1. Release Summary

Between `D01` and `D06`, the CIPHER repository established:
1. Frozen requirements (`170` approved + `15` pending engineering proposals) and `16` read-only V1 taxonomy/workspace/schema JSON configs ([shared/configs/](../../shared/configs/)).
2. Shared Tailwind v4 + Radix UI design system with accessible dark tokens, `17` grievance badges/indicators, and dev-gated component showcase (`D02`).
3. FastAPI + PostgreSQL 16 + Alembic migration discipline, structured JSON logging, RFC 7807 error envelopes, and CI workflows (`D03`).
4. Isolated development persona cookie+CSRF auth, fail-closed production boundaries, RBAC+ABAC policy enforcement (`404` restricted masking / `403` cross-scope refusal), and URL-synced queue/case routing (`D04`).
5. Shared PostgreSQL core+JSONB ORM + Alembic `0002` + idempotent `12`-case seed, deterministic v1.1.0 schema/widget/workflow configuration engine (`10` case configs, `12` widgets, `DEFAULT_GENERIC_CASE` fallback), eval-free AST condition evaluators, and `T00`–`T14` lifecycle event recording (`D05`).
6. Cross-language Python/TypeScript condition evaluator parity (`24` vectors), atomic SQL optimistic concurrency (`409 VERSION_CONFLICT`), restricted fallback hardening, `React.lazy` bundle splitting (`491.82 kB` main chunk), responsive fixes (`390px`/`768px`/`1280px`/`1440px`), `axe-core` structural checks, isolated fresh-install verification, and developer handover docs (`D06`).

## 2. Exact Versioned Contracts & Inventory

- **Frozen Taxonomy**: `1.0.0-frozen` ([CIPHER_V1_TAXONOMY.json](../../shared/configs/taxonomy/v1/CIPHER_V1_TAXONOMY.json))
- **Case Configuration Schema**: `1.1.0` ([engine_schemas_v1_1.json](../../shared/configs/dashboards/schemas/engine_schemas_v1_1.json))
- **OpenAPI Specification**: `17` active endpoints ([shared/openapi/openapi.json](../../shared/openapi/openapi.json)), synchronized into [types.generated.ts](../../frontend/src/shared/api/types.generated.ts) via `./scripts/generate_api_types.sh`
- **Database Migrations**: `0001_baseline_foundation` -> `0002_core_grievance_persistence` (`6` core PostgreSQL tables: `departments`, `configuration_references`, `grievances`, `case_timeline_events`, `grievance_lifecycle_events`, `audit_logs`)
- **Supported Configurations**: `16` V1 frozen files + `10` V1.1 case definitions (`cases/*.v1_1.json`)
- **Supported Case Widgets (`12`)**: `CASE_WIDGET_HEADER`, `CASE_WIDGET_PRIORITY_STATUS`, `CASE_WIDGET_ASSIGNMENT`, `CASE_WIDGET_ORIGINAL_SUMMARY`, `CASE_WIDGET_KEY_VALUE`, `CASE_WIDGET_WORKFLOW_PROGRESS`, `CASE_WIDGET_TIMELINE`, `CASE_WIDGET_SLA_STATUS`, `CASE_WIDGET_EVIDENCE_VAULT`, `CASE_WIDGET_HISTORICAL_SIMILAR`, `CASE_WIDGET_PREDICTION`, `CASE_WIDGET_RESTRICTED_NOTICE`
- **Supported Field Types (`12`)**: `text`, `textarea`, `number`, `currency`, `boolean`, `enum`, `multi_select`, `date`, `datetime`, `masked_identifier`, `json_readonly`, `list`

## 3. Verification & Quality Evidence

- **Backend**: `uv lock --check`, `uv run ruff check .`, `uv run ruff format --check .`, Alembic `upgrade head -> downgrade base -> upgrade head`, idempotent seed check, and `pytest -v` with live PostgreSQL (`34 passed, 0 failed, 0 skipped`).
- **Frontend (Node 24 LTS)**: `npm run format:check`, `npm run typecheck`, `npm run lint` (`--max-warnings 0`), `npm run test` (`7 files, 24 tests passed`, including `24` condition evaluator parity vectors and `axe-core` structural audit), and `npm run build` (`491.82 kB` main chunk, `153.42 kB` gzip).
- **Fresh Installation Verification**: Verified in an isolated clean temporary directory from `.env.example` using `npm ci`, `uv sync --frozen --dev`, Alembic `0001 -> 0002`, double seed (`12 -> 0` inserted), and live `/health/ready` + `/api/v1/auth/login` + `/api/v1/grievances`.
- **Live Browser Acceptance (Scenarios 1–14 + Responsive)**: Verified dev login, cybercrime financial fraud & identity theft rendering, general grievance rendering, `404` restricted masking & specialist clearance, read-only auditor write hiding, unknown fallback (`DEFAULT_GENERIC_CASE`), live dynamic field & status persistence across FastAPI restart, Scenario 14 live dynamic field extension (`isp_ticket_reference`) without touching `.tsx` renderers, outage handling (`Backend unavailable`), production build dev-route/login exclusion, and `390px`/`768px`/`1280px`/`1440px` layouts.

## 4. Security Boundaries

- **Server-Authoritative Enforcement**: UI visibility hints never authorize API reads/writes. `PostgresGrievanceRepository` pushes domain, workspace, category, jurisdiction, and `is_restricted` filters down to SQL `WHERE` clauses.
- **Session & CSRF Hygiene**: Dev session cookies use `HttpOnly` + `SameSite=Lax`; CSRF tokens stay strictly in JavaScript memory (`zero` `localStorage`/`sessionStorage` token persistence).
- **Eval-Free Condition Engine**: Condition rules are Pydantic-parsed ASTs bounded to depth `5` and `25` nodes with strict `bool` vs `int` parity.
- **Production Isolation**: Dev login endpoints & startup demo seeding fail closed when `env in {"staging", "production"}`. Production Vite builds strip `LoginPage` dev personas and `/dev/design-system`.

## 5. Known Limitations & Pending Approvals

- **Known Limitations**:
  - Institutional SSO/OIDC authentication is deferred (`D07`/`D08`); only dev personas exist in `development`/`test`.
  - `20` logical entity tables (`evidence`, `ocr`, `ai_*`, `duplicates`, `communications`, `exports`, etc.) remain deferred cleanly to `D07`/`D08`.
  - Evidence upload/OCR, GIS mapping, similarity search, AI summaries, redacted PDF export, SSE live updates (`FOUND-21`), and empirical `T00`–`T14` prediction models remain upcoming or `UNAVAILABLE`.
  - Automated `axe-core` assertions run in `jsdom` with computed color-contrast disabled; full VoiceOver & live CSS contrast audits are deferred to `PROP-13`.
- **Pending Engineering Proposals (`15` items — ALL Pending User Approval)**: `PROP-01` through `PROP-15` in [.planning/REQUIREMENTS.md](../../.planning/REQUIREMENTS.md) retain `Pending Approval` status (minimal concurrency `version` checks, input validation, fallback `DEFAULT_GENERIC_CASE`, and dev/prod isolation safeguards are documented separately without altering formal approval status).

## 6. Future Parallel Tracks

1. **`feature/admin-dashboard` (`D07-A`)**: Administrator queue filtering enhancements, bulk assignments, department analytics charts, SLA queue monitors.
2. **`feature/case-dashboard` (`D07-B` & `D08`)**: Full Individual Case Intelligence modules (`M01`–`M22`), timeline/audit/comms workflows, evidence vault, AI provenance widgets, SSE live sync, PDF redaction.
3. **`feature/resolution-prediction` (`T00`–`T14`)**: Independent dataset audit, feature engineering, survival/regression modeling, calibration, and `M11`/`T13` API integration.
