# CIPHER — System Architecture

> [!NOTE]
> Status: **D03 Backend & Frontend Foundation Implemented**. `backend/` (FastAPI + SQLAlchemy + Alembic + frozen config loader), `docker-compose.yml` (PostgreSQL 16), `frontend/src/shared/api/` (TanStack Query + OpenAPI-generated types), and `.github/workflows/ci.yml` are active. Domain features arrive in `D04`–`D08`.

## 1. Architectural Style: Unified Dual-Dashboard Modular Monolith

CIPHER is **one unified application** serving **two interconnected dynamic dashboards** backed by a FastAPI modular monolith and standard PostgreSQL + JSONB database:

```mermaid
flowchart LR
    subgraph Frontend ["Frontend (React + TypeScript Strict + Vite)"]
        A["Dashboard A: Administrator\n(features/admin-dashboard)"]
        B["Dashboard B: Individual Case\n(features/case-dashboard)"]
        E["Hybrid Dynamic Engine\n(engine/)"]
        S["Shared UI, Auth, API Client\n(shared/ & routes/)"]
        A --> E
        B --> E
        A --> S
        B --> S
        E --> S
    end

    subgraph Backend ["Backend (Python 3.12 + FastAPI Modular Monolith)"]
        API["/api/v1/ (shared, admin, case_intel)"]
        CORE["core/ (Auth, RBAC/ABAC, Errors, Logging)"]
        SVC["services/ (Config, Workflow, Audit, Sync)"]
        MOD["models/ & schemas/ (SQLAlchemy + Pydantic)"]
        API --> CORE --> SVC --> MOD
    end

    DB[("PostgreSQL 16 + JSONB")]
    CFG["shared/configs/\n(Frozen Taxonomy, Forms, Widgets, Workspaces)"]

    S <-->|"REST + Generated TS Types + SSE"| API
    MOD <--> DB
    SVC --> CFG
```

### Shared Across Both Dashboards
- **Application foundation & navigation**: Shared shell, protected routes, and filter-preserving return navigation (`FOUND-20`).
- **Authentication & authorization**: Unified RBAC + ABAC (`access_policies`, workspace clearance, jurisdiction).
- **Design system**: Shared Tailwind CSS + shadcn/ui tokens and reusable components (`D02`).
- **Database, schemas & API contracts**: Single canonical grievance record (`grievances`), shared status/priority enums, unified `/api/v1/` OpenAPI contract, and generated TypeScript API types.
- **Dynamic domain configurations**: Multi-domain taxonomy and dashboard schemas (`shared/configs/`), avoiding separate per-domain applications.
- **Event synchronization**: SSE invalidation stream (`FOUND-21`) keeping queues and individual case views synchronized.

## 2. Target Monorepo Structure

Empty implementation directories are deliberately **not** scaffolded in `D01`; this structure governs `D02` onward:

```text
Cipher-Dynamic-Dashboard/
├── .github/workflows/                 # CI pipelines (lint, typecheck, pytest, vitest, OpenAPI sync)
├── .planning/                         # GSD project state, requirements registry, roadmap
├── docs/                              # Authoritative architecture, contracts, security, ADRs
│   └── decisions/                     # Architecture Decision Records (ADR-001+)
├── shared/
│   └── configs/                       # Imported & versioned taxonomy, feature flags, dashboard configs
│       ├── taxonomy/v1/
│       ├── feature_flags/
│       └── dashboards/
├── frontend/
│   └── src/
│       ├── shared/                    # Design system, API client, auth context, common types
│       ├── engine/                    # Hybrid dynamic dashboard/form/workflow/widget renderer
│       ├── features/
│       │   ├── admin-dashboard/       # Dashboard A (teammate-owned)
│       │   └── case-dashboard/        # Dashboard B (M01–M22, individual case lead-owned)
│       └── routes/                    # Shared router & filter-preserving route guards
├── backend/
│   └── app/
│       ├── core/                      # Config, auth, RBAC/ABAC policy guards, logging, error handling
│       ├── models/                    # SQLAlchemy 2.x ORM models
│       ├── schemas/                   # Pydantic v2 contracts (OpenAPI source of truth)
│       ├── services/                  # Domain logic, config resolver, workflow, audit, SSE
│       └── api/v1/
│           ├── shared/                # Auth, taxonomy, config, SSE, common endpoints
│           ├── admin/                 # Dashboard A queue/analytics/overview endpoints
│           └── case_intel/            # Dashboard B M01–M22 case intelligence endpoints
├── ml/
│   └── resolution_prediction/         # Independent T00–T14 prediction research track
├── scripts/                           # OpenAPI-to-TS codegen and validation scripts
└── tests/                             # Backend pytest, frontend vitest, and Playwright E2E suites
```

## 3. Technology Stack & Deferred Infrastructure

| Layer | Approved Selection | Notes / Deferrals |
|---|---|---|
| **Frontend** | React, TypeScript (`strict`), Vite, Tailwind CSS, shadcn/ui, React Router, TanStack Query, TanStack Table, React Hook Form, Zod, Recharts | Use `npm` (not `pnpm`); prefer Node 24 LTS subject to verified compatibility. |
| **Backend** | Python 3.12 (`uv` isolated env), FastAPI, Pydantic v2, SQLAlchemy 2.x, Alembic, PostgreSQL 16 + JSONB | Do not mutate system Python/Anaconda or global Node.js. |
| **Integration & QA** | FastAPI OpenAPI -> generated TypeScript types, SSE, Vitest, Pytest, Playwright, Ruff, ESLint, Prettier, GitHub Actions, Docker Compose | Choose maintained compatible versions at `D02`/`D03` implementation. |
| **Explicitly Deferred** | `pgvector`, `PostGIS`, `Redis`, `Ollama`, `LangGraph`, ML packages, OCR services, advanced geospatial infra | Start with standard PostgreSQL + JSONB. No Kubernetes or microservices. |

## 4. Reference Baseline Reconciliation

Specs from `~/Downloads/CIPHER` (commit `af86602`, read-only) were audited and reconciled in [migration-manifest.md](migration-manifest.md). Key reconciliations are recorded in [ADR-001](decisions/ADR-001-dual-dashboard-modular-monolith.md) and [ADR-003](decisions/ADR-003-standard-postgres-and-deferred-infra.md).
