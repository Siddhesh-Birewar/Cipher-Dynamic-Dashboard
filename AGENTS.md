# AGENTS.md — Permanent Repository Instructions for CIPHER Dynamic Dashboard

This repository builds **CIPHER**, an Agentic AI-Powered Multi-Domain Grievance Intelligence Platform consisting of **one unified application** with **two interconnected dynamic dashboards** (Dashboard A: Administrator Dashboard; Dashboard B: Individual Case Intelligence Dashboard).

These rules apply permanently to all coding agents and human contributors working in this repository.

## 1. Grounding & State First
1. **Read current project state first**: Before planning or editing, read `.planning/STATE.md`, `.planning/ROADMAP.md`, `.planning/REQUIREMENTS.md`, and [DESIGN.md](DESIGN.md) (canonical visual and product-design specification for all frontend work; see also [DESIGN_IMPLEMENTATION.md](DESIGN_IMPLEMENTATION.md) and [DESIGN_HANDOVER.md](DESIGN_HANDOVER.md)).
2. **Inspect before editing**: Read target files, callers, configs, and tests before modifying anything. Never act on assumed file state.
3. **Work only within the authorized phase**: Do not start future phases (e.g., D02+ implementation, dependency installation, or ML training) unless explicitly authorized.
4. **Update GSD project state**: Update `.planning/STATE.md` (and requirement statuses in `.planning/REQUIREMENTS.md` / `.planning/ROADMAP.md`) after each completed phase or milestone.

## 2. Requirements & Architecture Integrity
5. **Preserve approved requirements**: Do not drop, weaken, or silently simplify any of the 22 Individual Case Intelligence modules (`CASE-M01` through `CASE-M22`) or shared foundation requirements (`FOUND-01` through `FOUND-21`). Keep proposed requirements (`PROP-01` through `PROP-15`) clearly marked pending until explicitly approved.
6. **Never build duplicate domain-specific dashboard apps**: Use the shared hybrid schema-driven dynamic rendering architecture (`frontend/src/engine/` + `shared/configs/` + backend config endpoints). Support multiple grievance domains via configuration, never via separate hardcoded per-domain applications.
7. **Never silently change API contracts**: Any change to `/api/v1/` endpoints, schemas, status enums, or error contracts requires coordinated review and OpenAPI/TypeScript type regeneration.
8. **Keep frontend and backend types synchronized**: FastAPI OpenAPI is the authoritative contract once implemented; generate TypeScript API types rather than duplicating definitions by hand.

## 3. Security, Privacy & AI Safety
9. **Public repository — never commit secrets or sensitive grievance data**: Never commit `.env` files, credentials, raw datasets, citizen PII, real case narratives, evidence files, unredacted logs, or sensitive model artifacts. Do not rely solely on `.gitignore`; inspect `git diff --cached` before every commit.
10. **Treat the reference repository (`~/Downloads/CIPHER`) as READ-ONLY**: Never modify, delete, move, or overwrite files in `~/Downloads/CIPHER`, and never import raw datasets or sensitive records from it.
11. **Enforce backend authorization**: UI visibility is convenience only. Every case, field, evidence download, export, and action must enforce server-side RBAC + ABAC (`access_policies`, workspace clearance, jurisdiction, and ownership). Distinguish mock authentication clearly from production authentication.
12. **Treat AI outputs as untrusted data**: AI services may suggest classifications, summaries, entities, priorities, similar cases, or actions, but must **never** generate executable dashboard code/SQL, define permissions, bypass backend validation, auto-execute sensitive actions, or fabricate predictions/facts.

## 4. Collaboration, Git & Verification Discipline
13. **Respect ownership boundaries**: Never modify another teammate's owned module (`frontend/src/features/admin-dashboard/`, `backend/app/api/v1/admin/`) without explicit coordination. Shared modules (`shared/`, `frontend/src/shared/`, `frontend/src/engine/`, `backend/app/core/`, `backend/app/models/`, `backend/app/schemas/`, `backend/app/api/v1/shared/`) require coordinated PRs.
14. **Git safety**: Work on the designated feature branch (`feature/dashboard-foundation` through D06, then feature branches from `main`). Never commit directly to `main`, never force-push, and never rewrite Git history. Follow Conventional Commits (`<type>(<scope>): <subject>`, subject <= 72 chars).
15. **Never fabricate results or claim completion without evidence**: Report only file paths, symbols, behaviors, and test/check outputs directly observed after the final edit. If a check cannot run (e.g., runtime hooks or future app tests), state that explicitly.
16. **Run deterministic verification**: Execute applicable lint, type-check, schema, config, and test checks before committing, then commit and push verified milestones to the authorized branch.
17. **Use Graphify appropriately**: Once meaningful application source code exists (`D03+`), use the standalone Graphify CLI (`graphify-out/` is gitignored) for codebase intelligence. Do not spend tokens running Graphify on empty scaffolding.
