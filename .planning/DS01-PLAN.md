# DS01-PLAN.md — Canonical Design System Adoption Plan

**Branch:** `feature/ds01-canonical-design-system`
**Base Commit:** `e5142fd6d3ae5bedeb066f61dbac1cd9c674711e` (`feature/unified-case-dashboard-development`, built on verified `feature/unified-dashboard-integration` `6b748dbb5d8ae0a0d4b4d7084b2325a16b30a59d`)
**Governance Gate:** Shared foundation (`frontend/src/shared/`, `frontend/src/engine/`, `shared/`, `frontend/package.json`, `AGENTS.md`, `CONTRIBUTING.md`) and Administrator Dashboard (`frontend/src/features/admin-dashboard/`) require explicit dual-owner authorization (`Siddhesh Birewar` + `Swaroop Maluskar`) under `AGENTS.md` Rule 13 & `CONTRIBUTING.md`.

---

## Phase 0 — Completed Isolated Deliverables (This Commit)
- [x] Read-only token, hardcoded-color, dark-utility, localization, and WCAG 2.1 contrast audit across `frontend/src/`.
- [x] Dedicated branch `feature/ds01-canonical-design-system` created from clean B05 baseline `e5142fd` (preserving `feature/unified-dashboard-integration` `6b748db`, `feature/unified-case-dashboard-development` `e5142fd`, `main` `02f4cf7`, and `PR #2`).
- [x] Canonical `DESIGN.md`, `DESIGN_IMPLEMENTATION.md`, `DESIGN_HANDOVER.md`.
- [x] Portable token manifest draft `.planning/ds01-proposal/cipher-tokens.v1.json`.
- [x] Dual-owner governance proposal `.planning/DS01-SHARED-PROPOSAL.md`.

---

## Phase 1 — Shared Tokens, Fonts & Governance Docs (Requires Dual-Owner Approval)
1. Add `DESIGN.md` reference to `AGENTS.md`, `CONTRIBUTING.md`, and frontend README/docs.
2. Promote `.planning/ds01-proposal/cipher-tokens.v1.json` to `shared/design-tokens/cipher-tokens.v1.json`.
3. Install self-hosted OFL fonts in `frontend/package.json`: `@fontsource/manrope`, `@fontsource/inter`, `@fontsource/noto-sans-devanagari`, `@fontsource/ibm-plex-mono`; import in `frontend/src/main.tsx`.
4. Remove `class="dark"` from `frontend/index.html`.
5. Migrate `frontend/src/shared/design-system/tokens/tokens.css`, `tokens.ts`, `typography.ts`, and `frontend/src/shared/styles/globals.css` to the canonical light-mode-first palette with WCAG AA foreground variants (`--cipher-brass-text`, `--cipher-warning-text`, `--cipher-text-muted-aa`) and `.devanagari-safe`.

## Phase 2 — Shared Primitives & Engine (Requires Dual-Owner Approval)
1. Capture **BEFORE** screenshots across all 12 views on the running unified stack before modifying UI code.
2. Restyle `AppShell.tsx` (collapsible left sidebar + restrained 56px top bar), `overlays-and-disclosure.tsx` (light navy veil backdrop), `button.tsx`, `input.tsx`, `selection-controls.tsx`, `cards.tsx`, `table-and-filters.tsx`, `charts.tsx`, `indicators.tsx` (explicit provenance badges), `states.tsx`, and `DesignSystemShowcasePage.tsx`.
3. Verify `frontend/src/engine/` renders cleanly under light-mode tokens without schema changes.

## Phase 3 — Administrator Dashboard Restyling (Requires Swaroop Maluskar Approval)
1. Restyle all 14 files in `frontend/src/features/admin-dashboard/` to match Officer Command Centre visual language, replacing the 1 dark utility hit in `QuickTriageDrawer.tsx`.
2. Preserve 100% of implemented queue, KPI, workspace switcher, search, filter, sort, pagination, emergency prioritization, triage, assignment, workload, status transition, analytics, and case navigation behavior.

## Phase 4 — Individual Case Dashboard & ML Visualizations (Siddhesh Birewar Owned — Coordinated with Phase 1–2)
1. Restyle all 23 files in `frontend/src/features/case-dashboard/` preserving all 22 modules / 142 requirements and dynamic tabs.
2. Adapt desktop layout toward the 3-column Intelligence Workspace reference (Left: narrative/intake/evidence; Centre: intelligence/classification/duplicates/memory/evidence/reports; Right: officer actions/workflow/timeline) with responsive collapse at `1024px`, `768px`, and `390px`.
3. Remove the 2 hardcoded hex values in `ResearchPredictionPreviewPanel.tsx` and 2 dark utilities in `LocationMapViewer.tsx`; restyle survival/competing-risk/interval charts using `--cipher-chart-*` while preserving `2.1.2-t14-r1` and operational `UNAVAILABLE`.

## Phase 5 — Lightweight Design Enforcement & Verification
1. Add `npm run lint:design` script + CI step checking unauthorized hardcoded hex colors, obsolete dark-theme tokens, and token parity with `cipher-tokens.v1.json`.
2. Capture **AFTER** screenshots across all 12 required views: Admin overview, Admin grievance queue, Quick triage drawer, Individual case overview, AI & Intelligence, Evidence & Location, Workflow & Actions, Prediction & SLA, Communication & Timeline, Analytics & Reports, Restricted case state, Mobile navigation.
3. Verify responsive layout at `390px`, `768px`, `1024px`, `1280px`, `1440px` and run `axe-core` WCAG AA checks.
4. Run full frontend (`typecheck`, `lint`, `lint:design`, `format:check`, `test`, `build`) and backend regression suites, commit `feat(design): adopt unified CIPHER institutional design system`, push, and verify GitHub Actions CI.
