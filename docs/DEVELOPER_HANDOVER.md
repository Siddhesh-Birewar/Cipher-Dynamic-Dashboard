# CIPHER Developer Handover & Collaboration Guide (`v0.1.0-foundation`)

> [!IMPORTANT]
> **Release Scope Notice**: This repository is a **Shared Development Foundation Release (`v0.1.0-foundation`)** for parallel implementation of **Dashboard A (Administrator Dashboard)** and **Dashboard B (Individual Case Intelligence Dashboard)**. It is **not** a production-ready grievance management system. Isolated development authentication, mock/demo fictional fixtures, and unavailable `T00`–`T14` ML predictions must never be deployed as production capabilities.

---

## 1. Project Overview

CIPHER (**Crime Intelligence, Prevention, Handling & Evidence-based Redressal**) is one unified multi-domain grievance intelligence application comprising:

- **Dashboard A — Administrator Dashboard**: Department-level grievance queues, multi-criteria URL-synchronized filters, emergency highlighting, officer/unit assignment, SLA queue monitoring, analytics, and case navigation.
- **Dashboard B — Individual Case Intelligence Dashboard**: Deep single-case triage & investigation (`M01`–`M22` approved capabilities), schema-driven domain fields, workflow checkpoints, resolution-time prediction boundary (`M11` / `T00`–`T14`), timeline/audit trails, and restricted safeguarding controls.

Both dashboards share one React + TypeScript frontend (`frontend/src/engine/` & `frontend/src/shared/`), one FastAPI + PostgreSQL 16 + JSONB backend (`backend/`), frozen taxonomy/configuration catalogs (`shared/configs/`), and generated OpenAPI -> TypeScript API types.

## 2. Repository Cloning Instructions

```bash
git clone https://github.com/Siddhesh-Birewar/Cipher-Dynamic-Dashboard.git
cd Cipher-Dynamic-Dashboard
```

> [!CAUTION]
> Treat any local CIPHER reference research checkout (`~/Downloads/CIPHER`) strictly as **READ-ONLY**. Never copy raw datasets, citizen PII, or evidence files into this repository.

## 3. Prerequisites

Install standard user-space toolchains (no project-specific global packages or hardcoded home paths required):

- **Node.js `24` LTS** + `npm` (see `frontend/.nvmrc`)
- **Python `3.12`** + **`uv`** package/environment manager
- **Docker** / **Docker Compose** (or local PostgreSQL `16` server)
- **Make** (optional convenience via [Makefile](../Makefile); every target maps directly to standard shell commands)

## 4. Installation

Use lockfile-enforced commands from the repository root:

```bash
# 1. Create environment file
cp .env.example .env

# 2. Install isolated Python 3.12 backend environment from uv.lock
cd backend && uv sync --frozen --dev && cd ..

# 3. Install Node 24 frontend dependencies from package-lock.json
cd frontend && npm ci && cd ..
```

Or run `make setup`.

## 5. Environment Configuration

Copy [.env.example](../.env.example) to `.env` (never commit `.env`):

| Variable | Default | Purpose |
|---|---|---|
| `CIPHER_ENV` | `development` | `development`, `test`, `staging`, or `production` (`development` auth rejected in `staging`/`production`) |
| `CIPHER_AUTH_MODE` | `development` | Enables isolated dev persona login (`development` rejected in `staging`/`production`) |
| `CIPHER_PERSISTENCE_MODE` | `auto` | `auto`, `postgres`, or `memory` (backend validates Postgres readiness cleanly) |
| `CIPHER_SEED_DEMO_ON_STARTUP` | `true` | Automatically ensures the `12` fictional grievances exist when starting in dev/test |
| `POSTGRES_PORT` | `5432` | Host PostgreSQL port (override e.g. `5433` if port `5432` is already occupied) |
| `CIPHER_PORT` | `8000` | FastAPI listen port (override e.g. `8010` if host port `8000` is occupied) |
| `CIPHER_DATABASE_URL` | `postgresql+psycopg://cipher_dev:cipher_dev_local_only@127.0.0.1:5432/cipher_dev` | Must match `POSTGRES_PORT` when customized |
| `CIPHER_ALLOWED_ORIGINS` | `http://127.0.0.1:5173,http://localhost:5173` | Explicit CORS origins (`*` rejected at startup) |
| `VITE_API_BASE_URL` | `http://127.0.0.1:8000` | Frontend Vite target URL for FastAPI (`8010` when overriding `CIPHER_PORT`) |

## 6. Database Setup

```bash
# Start PostgreSQL 16 container (use POSTGRES_PORT=5433 if 5432 is busy)
POSTGRES_PORT=5432 docker compose up -d postgres --wait

# Apply all Alembic schema migrations (0001 -> 0002)
cd backend
CIPHER_DATABASE_URL="postgresql+psycopg://cipher_dev:cipher_dev_local_only@127.0.0.1:5432/cipher_dev" \
  uv run alembic upgrade head
```

## 7. Development Seed Setup

The fictional seed script is idempotent (safe to re-run at any time):

```bash
cd backend
CIPHER_DATABASE_URL="postgresql+psycopg://cipher_dev:cipher_dev_local_only@127.0.0.1:5432/cipher_dev" \
  uv run python -m app.db.seed
```

It populates:
- `12` fictional grievances (`CIP-DEMO-2026-*`) across Cybercrime (`FINANCIAL_FRAUD`, `IDENTITY_THEFT`, `SECURITY_ATTACKS`, `HARASSMENT_SOCIAL`, `OTHER`), `PROPERTY_THEFT`, Restricted cells (`WOMEN_SAFETY`, `CHILD_PROTECTION`, `SENSITIVE_CONTENT_REVIEW`), unassigned edge cases, and `UNCLASSIFIED` fallback.
- `16` initial `case_timeline_events` and `24` baseline `grievance_lifecycle_events` (`is_training_eligible=false`).
- Note: Running `seed_development_data` in `staging` or `production` raises a hard `RuntimeError`.

## 8. Backend Startup

```bash
cd backend
uv run uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

Custom port example (`POSTGRES_PORT=5433`, `BACKEND_PORT=8010`):

```bash
make backend BACKEND_PORT=8010 POSTGRES_PORT=5433 FRONTEND_PORT=5173
```

Health verification:
- Liveness: `GET http://127.0.0.1:8000/health/live`
- Readiness: `GET http://127.0.0.1:8000/health/ready`

## 9. Frontend Startup

```bash
cd frontend
npm run dev
```

Or with custom backend port: `make frontend BACKEND_PORT=8010 FRONTEND_PORT=5173`.
Open `http://127.0.0.1:5173/`.

## 10. Development Login Personas

Visit `/login` in development mode to switch across `8` canonical active fictional personas (plus `DEV_INACTIVE_OFFICER` for deactivation test coverage):

- **Supervisors / Cross-Domain**: `DEV_DISTRICT_ADMIN`, `DEV_CYBER_ADMIN`, `DEV_GENERAL_ADMIN`
- **Restricted Specialists (`sensitive_clearance: true`)**: `DEV_WOMEN_SAFETY_OFFICER`, `DEV_CHILD_PROTECTION_OFFICER`, `DEV_SENSITIVE_REVIEWER`
- **Domain Officer**: `DEV_FIN_FRAUD_OFFICER` (`CYBER_FINANCIAL_FRAUD` only)
- **Read-Only Audit**: `DEV_READONLY_AUDITOR` (`403` on all write endpoints)

**Auth Limitations**: Dev persona cookies (`cipher_dev_session` `HttpOnly`, double-submit `X-CSRF-Token` kept strictly in browser JS memory) exist **only** in `development`/`test` builds. Production builds compile out dev persona login UI (`404`/`403` server-side + `Development Persona Login Disabled in Production Build` client-side). Institutional OIDC/JWT auth is deferred to `D07`/`D08`.

## 11. Dashboard Routes

| Route | Auth Required | Purpose |
|---|---|---|
| `/` | Public redirect | Redirects to `/dashboard/admin` when auth provider mounted |
| `/login` | Public (Dev-only cards) | Persona selection in dev; production boundary notice in prod builds |
| `/dashboard/admin` | Authenticated | Administrator department queue with URL-synced search/domain/status filters |
| `/dashboard/cases/:grievanceId` | Authenticated | Individual Case Intelligence Dashboard powered by shared dynamic engine |
| `/unauthorized` | Public | Standardized access denial notice |
| `/preview/admin`, `/preview/case/:caseId` | Public layout prototype | Static D02 shell layout previews |
| `/dev/design-system` | **Dev build only** | Interactive token/component gallery (statically omitted from production builds) |

## 12. Shared Components

Located in [frontend/src/shared/components/](../frontend/src/shared/components/):
- **Layout**: `AppShell`, `Sidebar`, `TopNavigation`, `Breadcrumbs`, `PageContainer`, `PageHeader`, `SectionHeader`, `ContentGrid`, `BackendConnectivityBadge`, `NotificationPanelShell`, `ProfileMenuShell`, `ErrorBoundary`.
- **UI Primitives**: Radix-backed `Button`, `IconButton`, `Input`, `Textarea`, `Label`, `Select`, `Checkbox`, `RadioGroup`, `Switch`, `ConfirmationDialog`, `DropdownMenu`, `Tabs`, `Accordion`.
- **Data & Feedback**: `DataTable`, `MetricCard`, `InformationCard`, `KeyValueList`, `SearchInput`, `FilterControl`, `PaginationControl`, `ChartContainer`, `EmptyState`, `LoadingSkeleton`, `ErrorState`, `UnavailableState`.
- **Grievance Visuals**: `PriorityBadge`, `SeverityBadge`, `StatusBadge`, `EmergencyIndicator`, `DomainBadge`, `SLAIndicator`, `PredictionAvailabilityIndicator`, `CaseReference`, `AssignmentIndicator`, `WorkflowStep`, `TimelineItem`, `SensitiveDataPlaceholder`.

## 13. Dynamic Engine Architecture

See [docs/dynamic-dashboard-engine.md](./dynamic-dashboard-engine.md) for the complete architecture, compatibility report, and authoring guide:
- **Frozen V1 Specs (`16` files)**: [shared/configs/](../shared/configs/) taxonomy `1.0.0`, `engine_schemas.json`, `widget_registry.json`, `form_schemas.json`, and `11` workspace JSONs — **must not be modified silently**.
- **V1.1 Case Configs (`10` files)**: `shared/configs/dashboards/cases/*.v1_1.json` + [widget_registry_v1_1.json](../shared/configs/dashboards/widget_registry_v1_1.json) (`12` `CASE_WIDGET_*` types).
- **Safe AST Evaluators**: [backend/app/core/conditions.py](../backend/app/core/conditions.py) and [frontend/src/engine/conditions/evaluateCondition.ts](../frontend/src/engine/conditions/evaluateCondition.ts) share `24` language-neutral test vectors in [condition-evaluator-parity.json](../shared/test-vectors/condition-evaluator-parity.json) (`eq`, `neq`, `in`, `exists`, `all`, `any`, `not`, max depth `5`, max nodes `25`, zero `eval`).
- **Frontend Renderers**: `frontend/src/engine/` renders fields (`12` types), conditional visibility, typed validation, workflow progress stages, and isolated unknown-widget fallbacks without per-domain `.tsx` pages.

## 14. API Contracts

- Authoritative OpenAPI spec: [shared/openapi/openapi.json](../shared/openapi/openapi.json) (`17` paths).
- Generated TypeScript types: [frontend/src/shared/api/types.generated.ts](../frontend/src/shared/api/types.generated.ts).
- **Regeneration command** (always run after backend schema/route changes):
  ```bash
  ./scripts/generate_api_types.sh
  ```
- See [docs/api-contracts.md](./api-contracts.md) Section 5 for the foundation freeze rules.

## 15. Database Ownership and Migrations

- **Implemented Core Tables (`6` tables in Alembic `0002_core_grievance_persistence`)**: `departments`, `configuration_references`, `grievances` (`dynamic_fields_json` + atomic `version` optimistic locking), `case_timeline_events`, `grievance_lifecycle_events` (`T00`–`T14` observation timestamps with `is_training_eligible=false`), and `audit_logs`.
- **Deferred Entity Groups (`20` remaining logical entities)**: Evidence attachments/OCR, AI summaries/recommendations, duplicate/incident clusters, citizen communications, SLA extensions, notifications, and redacted export jobs remain uncreated until `D07`/`D08` Alembic migrations (`0003+`).
- **Rule**: Never edit an already-committed migration (`0001` or `0002`). Always create new sequential Alembic revisions with tested `upgrade()` + `downgrade()`.

## 16. Testing Commands

```bash
# Backend lock + Ruff + Live PostgreSQL Pytest (34 tests)
cd backend
uv lock --check
uv run ruff check . && uv run ruff format --check .
CIPHER_INTEGRATION_DATABASE_URL="postgresql+psycopg://cipher_dev:cipher_dev_local_only@127.0.0.1:5432/cipher_dev" \
  uv run pytest -v

# Alembic migration round-trip test (run against disposable DB, never cipher_dev)
# CIPHER_DATABASE_URL="postgresql+psycopg://cipher_dev:cipher_dev_local_only@127.0.0.1:5432/cipher_test_migration" \
#   uv run alembic upgrade head && uv run alembic downgrade base && uv run alembic upgrade head

# Frontend TypeScript + ESLint + Prettier + Vitest/axe-core + Vite Build (24 tests)
cd ../frontend
npm run typecheck && npm run lint && npm run format:check && npm run test && npm run build
```

## 17. Git Workflow & Post-Release Branches

Planned branches (created **only after** `feature/dashboard-foundation` is approved and merged to `main` and tagged `v0.1.0-foundation`):

| Branch | Purpose | Owner Track |
|---|---|---|
| `main` | Protected verified baseline (`v0.1.0-foundation`) | Shared coordinated PR merges only |
| `feature/admin-dashboard` | `D07-A` Administrator Dashboard features | Administrator Dashboard developer |
| `feature/case-dashboard` | `D07-B` Individual Case Intelligence Dashboard (`M01`–`M22`) | Case Intelligence Dashboard developer |
| `feature/resolution-prediction` | `T00`–`T14` Resolution-Time Prediction research & models | ML / Prediction track |

Standard post-release collaboration steps:
1. Pull latest `main`: `git checkout main && git pull origin main`
2. Branch from tagged `main`: `git checkout -b feature/<your-track> main`
3. Keep commits scoped and Conventional Commit formatted (`feat(admin): ...`, `feat(case): ...`).
4. Before opening a PR, run `make test`, `./scripts/generate_api_types.sh` (if backend contracts touched), and confirm CI passes (`Node 24`, `Python 3.12 + Postgres 16`, `OpenAPI sync`, `Gitleaks`).
5. Never touch the other developer's feature directory (`frontend/src/features/admin-dashboard/` vs `frontend/src/features/case-dashboard/`). Any change to shared code (`shared/`, `frontend/src/shared/`, `frontend/src/engine/`, `backend/app/core/`, `backend/app/models/`, `backend/app/schemas/`, `backend/app/api/v1/shared/`, `backend/alembic/`) requires coordinated review from both dashboard owners.

## 18. Known Limitations

- **Dev Authentication Only**: Production OIDC/SSO/JWT validation is not active yet (`401`/`403`/`404` fail-closed outside `development`/`test`).
- **Prediction Unavailable by Design**: `GET /api/v1/grievances/{id}/resolution-prediction` returns `availability_status: "UNAVAILABLE"` with `null` estimates/probabilities pending `T00`–`T14` empirical training.
- **Placeholder Case Widgets (`D07`/`D08`)**: Evidence upload/OCR preview (`M07`), geospatial map (`M08`), historical similarity search (`M09`), duplicate verification (`M10`), AI summaries/recommendations (`M04`/`M14`), PDF exports (`M21`), and SSE live event streams (`FOUND-21`) render clean capability/unavailable notices until implemented in `D07`/`D08`.
- **Accessibility Scope**: `axe-core` structural checks ran in Vitest (`jsdom` with computed color-contrast disabled; palette contrast checked programmatically in D02 tokens); full browser screen-reader (`VoiceOver`) & computed CSS contrast verification remain part of `PROP-13`.
- **GitHub `CODEOWNERS`**: Template lives in [CONTRIBUTING.md](../CONTRIBUTING.md); `.github/CODEOWNERS` remains pending teammate GitHub handle confirmation.

## 19. Troubleshooting

- **Host port `5432` or `8000` already in use**: Set `POSTGRES_PORT=5433` and `BACKEND_PORT=8010` in `.env` (or pass via `make`), matching `CIPHER_DATABASE_URL`, `CIPHER_ALLOWED_ORIGINS`, and `VITE_API_BASE_URL`.
- **`npm` / Node version mismatch**: Confirm `node -v` prints `v24.x.x` (`nvm use` / `$HOME/.local/node24/bin`).
- **CORS error on API calls**: Verify exact browser origin (`127.0.0.1` vs `localhost` + port) appears in `CIPHER_ALLOWED_ORIGINS`.
- **`503 Database dependency unavailable` on `/health/ready`**: Confirm `docker compose ps` shows PostgreSQL healthy and `alembic upgrade head` ran against the target DB.
- **OpenAPI drift CI failure**: Run `./scripts/generate_api_types.sh` and commit updated `shared/openapi/openapi.json` + `frontend/src/shared/api/types.generated.ts`.

## 20. Ownership Boundaries & Rules for Modifying Shared Code

| Scope | Path(s) | Ownership |
|---|---|---|
| **Dashboard A (Administrator)** | `frontend/src/features/admin-dashboard/`, future `backend/app/api/v1/admin/` | Administrator Dashboard developer |
| **Dashboard B (Individual Case)** | `frontend/src/features/case-dashboard/`, future `backend/app/api/v1/case_intel/` | Individual Case Dashboard developer |
| **Prediction Research** | Future `ml/resolution_prediction/` | Independent `T00`–`T14` prediction track |
| **Coordinated Shared Core** | `shared/`, `frontend/src/shared/`, `frontend/src/engine/`, `backend/app/core/`, `backend/app/models/`, `backend/app/schemas/`, `backend/app/api/v1/shared/`, `backend/alembic/`, `docs/api-contracts.md`, `docs/database-design.md` | **Coordinated Review Required (Both Owners)** |

*(Teammate GitHub usernames remain intentionally omitted until confirmed; `.github/CODEOWNERS` will be activated once handles are verified.)*
