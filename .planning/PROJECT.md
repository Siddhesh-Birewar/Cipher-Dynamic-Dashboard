# CIPHER — Dynamic Multi-Domain Grievance Intelligence Platform

## What This Is

CIPHER is an agentic AI-powered, multi-domain grievance intelligence platform built as **one unified application** with **two interconnected dynamic dashboards**: **Dashboard A (Administrator Dashboard)** for department-level triage, queues, emergency highlighting, assignments, SLA monitoring, and analytics, and **Dashboard B (Individual Case Intelligence Dashboard)** for deep case investigation, dynamic domain fields, evidence, historical case memory, AI recommendations, resolution-time prediction, workflows, audit trails, and authorized actions.

## Core Value

Enable authorized officials to inspect, triage, investigate, and resolve multi-domain grievances with strict server-side access control, schema-driven UI adaptability, and honest, human-verified AI assistance — without building separate per-domain applications or exposing sensitive citizen data.

## Requirements

### Validated

(None yet — application implementation begins in `D02`–`D06`.)

### Active

- [ ] **Shared Foundation (`FOUND-01`–`FOUND-21`)**: Unified monorepo, shared UI design system, auth + RBAC/ABAC, grievance schemas/lifecycle, `/api/v1/` contracts, OpenAPI-generated TypeScript types, standard PostgreSQL + JSONB schema, structured logging, mock fixtures, and live cross-dashboard sync.
- [ ] **Dashboard A (`ADMIN-01`–`ADMIN-07`)**: Department-level grievance queues, filter-preserving navigation, emergency highlighting, assignments, analytics, and SLA monitoring.
- [ ] **Dashboard B (`CASE-M01-01`–`CASE-M22-08`)**: All 142 approved features across 22 modules (`M01`–`M22`) in [REQUIREMENTS.md](REQUIREMENTS.md).
- [ ] **Prediction Track (`T00`–`T14`)**: Independent resolution-time prediction research and API integration with honest unavailable state for unsupported domains.

### Out of Scope

- **Separate per-domain dashboard apps** — violates the hybrid schema-driven single-app architecture.
- **Autonomous AI execution of sensitive actions** — AI outputs are untrusted suggestions requiring human authorization (`M14`, `M22`).
- **Premature infrastructure (`pgvector`, `PostGIS`, `Redis`, `Ollama`, `LangGraph`, `Kubernetes`, ML/OCR runtime services)** — deferred past `D01`–`D06` foundation; start with standard PostgreSQL + JSONB.
- **Unverified datasets, raw citizen narratives, or unredacted PII in this public repo** — excluded strictly per [security.md](../docs/security.md).

## Context

- **Prior Reference Baseline**: `~/Downloads/CIPHER` (commit `af86602`, treated strictly READ-ONLY) completed Phase 0 dataset audit (`104,199` clean records; `99,230` clean Cybercrime) and Phase 1 V1 taxonomy freeze (`CIPHER_V1_TAXONOMY.json`) plus 11 workspace dashboard configs.
- **Multi-Domain Mandate**: While Cybercrime is the primary V1 AI domain from the reference baseline, this platform supports multiple grievance domains cleanly via configuration and generic fallback behavior.
- **Two-Developer Split**: Shared foundation (`D01`–`D06`) is built on `feature/dashboard-foundation`; post-D06, Dashboard A (`D07-A`) and Dashboard B (`D07-B`) diverge into separate feature branches off `main`.

## Constraints

- **Tech Stack**: React + TypeScript (strict) + Vite + Tailwind + shadcn/ui + React Router + TanStack Query/Table + RHF/Zod + Recharts; Python 3.12 (`uv`) + FastAPI + Pydantic + SQLAlchemy + Alembic + PostgreSQL + JSONB; Vitest/Pytest/Playwright/Ruff/ESLint/Prettier/GitHub Actions/Docker Compose.
- **Package Managers**: Use `npm` (not `pnpm`) for frontend; `uv` isolated env for backend; never mutate system Python/Anaconda or global Node.js.
- **Milestone Integrity**: Preserve `D00`–`D08+` and `T00`–`T14` numbering without merging or renumbering.
- **Public Repo Privacy**: Zero secrets, PII, raw datasets, or sensitive model artifacts committed.

## Key Decisions

| Decision | Rationale | Outcome |
|----------|-----------|---------|
| Unified dual-dashboard modular monolith | Shared auth, schemas, lifecycle, and API without microservice overhead | — Pending |
| Hybrid schema-driven + typed component registry | Prevents per-domain app duplication and arbitrary code execution | — Pending |
| Standard PostgreSQL + JSONB first (defer `pgvector`/`Redis`) | Simplifies D03–D06 foundation; preserves future extension path | — Pending |
| FastAPI OpenAPI -> generated TypeScript types | Single source of truth prevents frontend/backend contract drift | — Pending |
| Separate T-series prediction track & SLA deadlines | Avoids fabricated duration labels and policy/ML conflation | — Pending |
| RBAC + ABAC server-side policy guards + AI as untrusted data | Protects restricted CSAM/women-safety/PII cases | — Pending |

---
*Last updated: 2026-12-04 after D01 project initialization and architecture freeze*
