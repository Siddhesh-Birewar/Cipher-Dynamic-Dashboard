# CIPHER — Shared Foundation & Prototype (Dynamic Multi-Domain Grievance Intelligence Platform)

> [!NOTE]
> **Current Repository Stage: Shared Foundation, PostgreSQL Core Persistence & Dynamic Engine (`D01`–`D05`)**
> `feature/dashboard-foundation` now provides the **shared Base UI design system, FastAPI + PostgreSQL 16 + Alembic `0002` core persistence, idempotent 12-case dev seed (`app.db.seed`), V1.1 metadata-driven schema/widget/workflow engine (`shared/configs/dashboards/cases/` & `frontend/src/engine/`), OpenAPI -> TypeScript contracts (`17` endpoints), isolated cookie+CSRF dev persona auth, and honest `T00`–`T14` prediction unavailability contracts**. Full `M01`–`M22` feature expansion (`D07`–`D08`), production OIDC/JWT auth, and trained ML prediction models (`T01`–`T14`) remain upcoming.

CIPHER (**Crime Intelligence, Prevention, Handling & Evidence-based Redressal**) is an agentic AI-powered, multi-domain grievance intelligence platform built as **one unified application** with **two interconnected dynamic dashboards**:

1. **Dashboard A — Administrator Dashboard (Layout Prototype at `/preview/admin`)**: Department-level grievance queues, multi-criteria filtering, emergency highlighting, officer assignments, analytics, SLA monitoring, and case navigation.
2. **Dashboard B — Individual Case Intelligence Dashboard (Layout Prototype at `/preview/case/CIP-DEMO-2026-0042`)**: Deep case inspection across 22 approved modules (`M01`–`M22`), dynamic domain-specific fields, evidence management, historical case memory, duplicate detection, AI recommendations, resolution-time prediction, workflow checkpoints, authorized case actions, citizen communication, audit trails, and redacted exports.

## Architecture Highlights

- **Hybrid Schema-Driven Engine**: One metadata-driven React + TypeScript frontend (`frontend/src/engine/`) backed by FastAPI configuration endpoints and frozen taxonomy/config definitions in `shared/configs/`. Supports multiple grievance domains without building separate dashboard apps.
- **Shared Foundation**: Both dashboards share authentication, RBAC/ABAC authorization, design tokens, reusable UI components, grievance lifecycle states, PostgreSQL + JSONB data models, `/api/v1/` OpenAPI contracts, generated TypeScript API types, and live synchronization.
- **Human-in-the-Loop AI**: AI services provide assistive classification, entity extraction, summaries, similarity candidates, and action recommendations as untrusted data. All sensitive actions, priority overrides, duplicate confirmations, and resolutions require explicit human authorization.
- **Independent Prediction Track (`T00`–`T14`)**: Resolution-time prediction is developed on an independent research track using real lifecycle timestamps and explicitly degrades to an honest unavailable state when domain data is unsupported.

## Current Milestone Status

- **D00 — Environment and Plugin Audit**: Complete.
- **D01 — Project Initialization, Requirements & Architecture Freeze**: Complete (`e1d6567`).
- **D02 — Shared UI Design System**: Complete (`3ee3887`).
- **D03 — Frontend and Backend Foundation**: Complete (`e2924aa`).
- **D04 — Authentication, Navigation and Mock Services**: Complete (`4301fde`, isolated HttpOnly cookie + CSRF development persona auth, server-side RBAC+ABAC policy with `404` restricted masking, 12-case shared fictional repository, regenerated OpenAPI/TS types, protected `/dashboard/admin` & `/dashboard/cases/:grievanceId` flows preserving URL queue filters, and security matrix verification).
- **D05 — Shared Schemas, Persistence and Dynamic Configuration Engine**: Complete on `feature/dashboard-foundation` (`0002_core_grievance_persistence` PostgreSQL+JSONB ORM + idempotent `app.db.seed`, additive V1.1 case schemas & `DEFAULT_GENERIC_CASE` fallback, eval-free condition evaluator, `17` OpenAPI-synced endpoints, shared `frontend/src/engine/` dynamic renderer, and `T00`–`T14` lifecycle storage with honest `UNAVAILABLE` prediction default).
- **D06**: Foundation acceptance release & merge to `main` before parallel `D07-A` / `D07-B` feature development.
- **D07-A / D07-B**: Parallel feature development for Administrator and Individual Case Intelligence dashboards.

## Quick Start (Local Development — D04 Foundation)

### Prerequisites
- Node.js `24` LTS + `npm`
- Python `3.12` + `uv`
- Docker Desktop / Docker Compose

### 1. Environment & PostgreSQL
```bash
cp .env.example .env
docker compose up -d postgres --wait
# Optional port override if host 5432 is already in use:
# POSTGRES_PORT=5433 docker compose up -d postgres --wait
```

### 2. Backend (FastAPI + Alembic)
```bash
cd backend
uv sync --dev
uv run alembic upgrade head
uv run uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
# If port 8000 is occupied locally (and POSTGRES_PORT=5433 was used):
# CIPHER_DATABASE_URL="postgresql+psycopg://cipher_dev:cipher_dev_local_only@127.0.0.1:5433/cipher_dev" \
#   uv run uvicorn app.main:app --host 127.0.0.1 --port 8010 --reload
```
- Liveness: `GET http://127.0.0.1:8000/health/live`
- Readiness (PostgreSQL + frozen configs): `GET http://127.0.0.1:8000/health/ready`
- System Info: `GET http://127.0.0.1:8000/api/v1/system/info`
- Development Auth, Dynamic Engine & Persistent Grievance API (`dev`/`test` auth + PG16 persistence): `/api/v1/auth/*`, `/api/v1/dashboard/{overview,workspace-definition}`, `/api/v1/grievances/{id,timeline,status,dashboard-definition,dynamic-fields,resolution-prediction,lifecycle}`
- CLI Seed Command (when running PostgreSQL locally): `cd backend && uv run python -m app.db.seed`

### 3. Frontend (Vite + TanStack Query)
```bash
cd frontend
npm install
npm run dev
# If backend runs on a non-default port such as 8010:
# VITE_API_BASE_URL=http://127.0.0.1:8010 npm run dev
```
- Development Sign-In (`/login`, `development` mode only — 8 canonical fictional personas)
- Authorized Department Queue (`/dashboard/admin`) & Case Detail (`/dashboard/cases/:grievanceId`)
- Component Showcase (dev-only; excluded from production builds): `/dev/design-system`
- Administrator Layout Preview: `/preview/admin`
- Individual Case Layout Preview: `/preview/case/CIP-DEMO-2026-0042`

### 4. Tests, Linters & OpenAPI Type Sync
```bash
# Backend checks
cd backend && uv run ruff check . && uv run ruff format --check . && uv run pytest

# Frontend checks (Node 24 LTS)
cd frontend && npm run typecheck && npm run lint && npm run format:check && npm run test && npm run build

# Regenerate OpenAPI spec & TypeScript API types
./scripts/generate_api_types.sh
```

### 5. Stop Services Safely
```bash
# Stop FastAPI and Vite dev servers with Ctrl+C, then stop PostgreSQL (preserves volume cipher_postgres_data):
docker compose stop postgres
```

See [docs/design-system.md](docs/design-system.md) for UI tokens/components and [docs/api-contracts.md](docs/api-contracts.md) for API contract status.

## Repository Documentation (Authoritative Sources)

- [AGENTS.md](AGENTS.md) — Permanent rules for agents and contributors.
- [CONTRIBUTING.md](CONTRIBUTING.md) — Branching strategy, CODEOWNERS proposal, and GitHub protection setup.
- [.planning/PROJECT.md](.planning/PROJECT.md) — Project context, core value, constraints, and key decisions.
- [.planning/REQUIREMENTS.md](.planning/REQUIREMENTS.md) — Authoritative requirement ID registry (170 approved + 15 proposed pending) and traceability matrix.
- [.planning/ROADMAP.md](.planning/ROADMAP.md) — Dashboard (`D00`–`D08+`) and Prediction (`T00`–`T14`) milestone roadmap.
- [.planning/STATE.md](.planning/STATE.md) — Live GSD project state and session continuity.
- [docs/architecture.md](docs/architecture.md) — Modular monolith, target monorepo layout, tech stack, and deferred services.
- [docs/design-system.md](docs/design-system.md) — Shared UI design system tokens, components, shell conventions, and preview usage.
- [docs/dashboard-requirements.md](docs/dashboard-requirements.md) — Module architecture for M01–M22, shared foundation, and pending requirement recommendations.
- [docs/dynamic-dashboard-engine.md](docs/dynamic-dashboard-engine.md) — Hybrid schema-driven + AI-assisted rendering engine and 7 conceptual engines.
- [docs/api-contracts.md](docs/api-contracts.md) — Proposed `/api/v1/` REST + SSE contracts and OpenAPI-to-TypeScript workflow.
- [docs/database-design.md](docs/database-design.md) — Proposed PostgreSQL + JSONB schema, core + extension model, and migration discipline.
- [docs/resolution-prediction-strategy.md](docs/resolution-prediction-strategy.md) — Independent `T00`–`T14` prediction strategy and API contract.
- [docs/security.md](docs/security.md) — Public repository privacy rules, RBAC/ABAC least privilege, and AI safety boundaries.
- [docs/migration-manifest.md](docs/migration-manifest.md) — Audit and migration ledger from reference `CIPHER` commit `af86602`.
- [docs/decisions/](docs/decisions/) — Architecture Decision Records (`ADR-001` through `ADR-006`).
