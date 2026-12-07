# DS01-SHARED-PROPOSAL.md — Dual-Owner Governance Gate for Canonical Design System Adoption

**Governance Basis:** `AGENTS.md` Rule 13 & `CONTRIBUTING.md` Section 1.5
**Required Approvers:**
- **Siddhesh Birewar** — Individual Case Intelligence Dashboard & ML Owner
- **Swaroop Maluskar** — Administrator Dashboard Owner

**Current Approval Status:** **AUTHORIZED FOR FEATURE-BRANCH IMPLEMENTATION BY SIDDHESH BIREWAR** *(Recorded 2026-12-07: Siddhesh Birewar authorized full DS01 frontend migration across shared foundation, Admin Dashboard, and Case Dashboard on `feature/ds01-canonical-design-system` under confirmed team development access. No separate approval statement from Swaroop Maluskar has been fabricated; under `AGENTS.md` Rule 13 & `CONTRIBUTING.md` Section 1.5, independent PR review from Swaroop Maluskar remains required before merging into `main`.)*

---

## 1. Exact Gated Files Requiring Dual-Owner Authorization

### A. Shared Repository Governance & Build Config (Dual-Owner)
- `AGENTS.md` — add permanent reference to `DESIGN.md`
- `CONTRIBUTING.md` — add permanent reference to `DESIGN.md` and `npm run lint:design`
- `.github/workflows/ci.yml` — add lightweight `npm run lint:design` check
- `frontend/package.json` & `frontend/package-lock.json` — add self-hosted OFL font packages (`@fontsource/manrope`, `@fontsource/inter`, `@fontsource/noto-sans-devanagari`, `@fontsource/ibm-plex-mono`) and `lint:design` script
- `frontend/index.html` — remove `class="dark"` from `<html>`
- `frontend/src/main.tsx` — import self-hosted font CSS entrypoints

### B. Shared Token Manifest & Frontend Design Foundation (Dual-Owner)
- `shared/design-tokens/cipher-tokens.v1.json` *(staged for review at `.planning/ds01-proposal/cipher-tokens.v1.json`)*
- `frontend/src/shared/design-system/tokens/tokens.css` — migrate `:root` from dark `#0d131b`/`#18232f` to canonical light-mode-first `#F8F7F3`/`#FFFFFF`/`#17283E`/`#B38B52` palette with WCAG AA text foregrounds
- `frontend/src/shared/design-system/tokens/tokens.ts` — sync typed tokens with `cipher-tokens.v1.json`
- `frontend/src/shared/design-system/typography/typography.ts` — add `Manrope` heading family (`-0.015em`), `Inter`, `Noto Sans Devanagari` (`.devanagari-safe`, `line-height: 1.72`), and `IBM Plex Mono`
- `frontend/src/shared/styles/globals.css` — light-mode base styles + `.devanagari-safe` + reduced-motion support
- `frontend/src/shared/components/**` — restyle existing 28 primitives in place (removing dark Tailwind hits in `AppShell.tsx` and `overlays-and-disclosure.tsx`)
- `frontend/src/engine/**` — verify visual alignment under light-mode tokens (0 hardcoded hex values currently)

### C. Administrator Dashboard (Owned by Swaroop Maluskar)
- `frontend/src/features/admin-dashboard/**` (14 files) — restyle in place to match Officer Command Centre visual language and remove 1 dark utility hit in `QuickTriageDrawer.tsx`, preserving 100% of implemented functionality and tests.

---

## 2. Explicit Non-Changes (Guarantees)
- **Zero backend code changes**, zero API contract changes, zero OpenAPI changes, zero Alembic migrations (`0006_case_location_intelligence` unchanged).
- **Zero ML changes** (`2.1.2-t14-r1` unchanged, frozen artifacts untouched, operational predictions remain `UNAVAILABLE`, synthetic research preview unchanged).
- **Zero architecture replacement** (FastAPI, PostgreSQL, React Router, TanStack Query, RBAC+ABAC, CSRF, optimistic concurrency, dynamic engine all preserved).
- **Zero protected branch mutations** (`main` `02f4cf7`, `PR #2`, `feature/unified-dashboard-integration` `6b748db`, and `feature/unified-case-dashboard-development` `e5142fd` remain untouched).

---

## 3. Authorization Required to Proceed to Phase 1–5 Execution

To unblock full DS01 frontend execution on `feature/ds01-canonical-design-system`:
1. Confirm dual-owner authorization from **Siddhesh Birewar** and **Swaroop Maluskar** covering:
   - Shared foundation & governance docs (`AGENTS.md`, `CONTRIBUTING.md`, `shared/design-tokens/`, `frontend/src/shared/`, `frontend/package.json`, `frontend/index.html`, CI `lint:design`), and
   - Administrator Dashboard restyling (`frontend/src/features/admin-dashboard/`).
2. Upon recorded authorization, execute Phases 1–5 from `.planning/DS01-PLAN.md`, capture all 12 before/after screenshots, run 5-viewport responsive + `axe-core` WCAG AA + full regression suites, and commit `feat(design): adopt unified CIPHER institutional design system`.
