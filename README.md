# CIPHER — Base UI & Prototype (Dynamic Multi-Domain Grievance Intelligence Platform)

> [!NOTE]
> **Current Repository Stage: Base UI & Interactive Prototype (`D01`–`D02`)**
> This `main` branch snapshot provides the **shared Base UI design system, application shell, reusable component library, dev component showcase, and interactive layout prototypes** for both dashboards using **fictional demonstration data only**. Backend APIs, PostgreSQL persistence, production authentication, and ML prediction models are intentionally not wired yet (`D03`–`D08` / `T00`–`T14`).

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
- **D02 — Shared UI Design System**: Complete on branch `feature/dashboard-foundation` (`frontend/` design tokens, shell, component library, showcase, and layout previews).
- **D03–D06**: Backend & frontend integration foundation, auth/mocks, dynamic config engine, and acceptance release to `main`.
- **D07-A / D07-B**: Parallel feature development for Administrator and Individual Case Intelligence dashboards.

## Quick Start (Frontend Design System — D02)

```bash
cd frontend
npm install
npm run dev
```

- Component Showcase (dev-only): `/dev/design-system`
- Administrator Layout Preview: `/preview/admin`
- Individual Case Layout Preview: `/preview/case/CIP-DEMO-2026-0042`

See [docs/design-system.md](docs/design-system.md) for tokens, component inventory, and verification commands.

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
