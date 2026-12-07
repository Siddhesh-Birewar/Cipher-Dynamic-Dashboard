# DESIGN_IMPLEMENTATION.md — Mapping `DESIGN.md` onto CIPHER Dynamic Dashboard

This document maps the canonical visual design system in [DESIGN.md](DESIGN.md) onto the production-oriented **CIPHER Dynamic Dashboard** repository without altering backend APIs, PostgreSQL/Alembic schemas (`0006_case_location_intelligence`), server-enforced RBAC/ABAC, dynamic schema rendering (`frontend/src/engine/`), or ML runtime `2.1.2-t14-r1`.

---

## 1. Current Baseline Audit (Verified Before Migration)

A full scan of `frontend/src/` on baseline `e5142fd` confirms that the existing frontend already uses centralized `--cipher-*` CSS custom properties across nearly all components:

| Area | Files Scanned | Hardcoded Hex Occurrences | Neutral/Dark Tailwind Utility Hits |
| --- | ---: | ---: | ---: |
| `frontend/src/shared/` | 40 | 37 (`tokens.css`: 25, `tokens.ts`: 12) | 3 (`AppShell.tsx`: 1, `overlays-and-disclosure.tsx`: 2) |
| `frontend/src/engine/` | 19 | 0 | 0 |
| `frontend/src/features/admin-dashboard/` | 14 | 0 | 1 (`QuickTriageDrawer.tsx`: 1) |
| `frontend/src/features/case-dashboard/` | 23 | 2 (`ResearchPredictionPreviewPanel.tsx`: 2) | 2 (`LocationMapViewer.tsx`: 2) |
| `frontend/src/features/design-system/` | 1 | 0 | 0 |

Additionally, `frontend/index.html` line 2 currently sets `<html lang="en" class="dark">`, and `frontend/src/shared/design-system/tokens/tokens.css` defines a dark-mode-first `:root, [data-theme='dark']` theme (`#0d131b` / `#18232f` / `#d8b67c`).

---

## 2. Canonical Palette & WCAG 2.1 AA Semantic Mapping

`DESIGN.md` mandates a **light-mode-first** institutional palette. Because several decorative accents (`#B38B52` brass, `#C58A25` amber) and muted slate on ivory (`#697586` on `#F8F7F3`) fall below WCAG 2.1 AA `4.5:1` for normal body text, the semantic token table below preserves every exact canonical hex value while pairing darker AA-compliant foreground variants for text readability:

| Semantic Role | CSS Custom Property | Value | Contrast Verification |
| --- | --- | --- | --- |
| Primary page canvas | `--color-ivory` / `--cipher-bg` | `#F8F7F3` | Base canvas |
| Card / panel / table surface | `--color-surface` / `--cipher-surface` | `#FFFFFF` | Base surface |
| Elevated / subtle neutral surface | `--color-stone-warm` / `--cipher-surface-elevated` | `#EAE6DE` | Neutral dividers, subtle tags |
| Hover surface | `--cipher-surface-hover` | `#F2EFE8` | Restrained warm hover |
| Hairline 1px border | `--color-border-warm` / `--cipher-border` | `#E8E4DC` | Structural 1px borders |
| Strong interactive border | `--cipher-border-strong` | `#C8C1B4` | Input/select boundaries (`>= 3:1` UI contrast) |
| Primary headings, actions, active nav | `--color-navy` / `--cipher-text-primary` / `--cipher-accent` | `#17283E` | `14.90:1` on `#FFFFFF`, `13.90:1` on `#F8F7F3` (AA/AAA) |
| Primary action hover | `--color-navy-hover` / `--cipher-accent-hover` | `#1F3552` | `12.43:1` with `#FFFFFF` inverse text (AA/AAA) |
| Secondary navy | `--color-navy-secondary` | `#293D53` | `11.13:1` on `#FFFFFF` (AA/AAA) |
| Secondary copy / metadata | `--color-slate-muted` / `--cipher-text-secondary` | `#697586` | `4.68:1` on `#FFFFFF` (AA); use `--cipher-text-muted-aa` (`#556274`, `5.79:1`) on `#F8F7F3` ivory |
| Inverse text on Navy | `--cipher-text-inverse` | `#FFFFFF` | `14.90:1` on `#17283E` (AA/AAA) |
| Architectural accent / focus ring | `--color-brass` / `--cipher-focus-ring` | `#B38B52` | `3.12:1` UI/focus indicator on `#FFFFFF` |
| Advisory / AI callout fill | `--color-brass-soft` / `--cipher-accent-subtle` | `#F6F1E7` | Advisory / simulated AI surface |
| Advisory / brass text (AA) | `--cipher-brass-text` | `#7D5D2E` | `5.36:1` on `#F6F1E7`, `6.04:1` on `#FFFFFF` (AA) |
| Verified / confirmed / success | `--color-teal-deep` / `--cipher-success` | `#287B69` | `5.09:1` on `#FFFFFF`, `4.63:1` on `#EDF6F4` (AA) |
| Success tint | `--color-teal-tint` / `--cipher-success-subtle` | `#EDF6F4` | Verified badge / success surface |
| Human review / abstention / SLA at-risk | `--color-amber-muted` / `--cipher-warning` | `#C58A25` | Decorative border/icon/chart stroke (`2.98:1` — do NOT use for small text) |
| Warning tint | `--color-amber-tint` / `--cipher-warning-subtle` | `#FBF5EA` | Human review / abstention surface |
| Warning text (AA) | `--cipher-warning-text` | `#8A5D12` | `5.29:1` on `#FBF5EA`, `5.98:1` on `#FFFFFF` (AA) |
| High priority / SLA breach / error | `--color-red-signal` / `--cipher-critical` | `#B94B47` | `5.05:1` on `#FFFFFF`, `4.63:1` on `#FCF3F2` (AA) |
| Error tint | `--color-red-tint` / `--cipher-critical-subtle` | `#FCF3F2` | Critical alert / SLA breach surface |
| Informational / institutional blue | `--cipher-info` / `--cipher-info-subtle` | `#293D53` / `#EEF2F6` | `9.82:1` on `#EEF2F6` (AA/AAA) |

### Chart Series Palette (Light-Mode Accessible)
- `--cipher-chart-1`: `#17283E` (Navy — primary series / survival curve)
- `--cipher-chart-2`: `#287B69` (Deep Teal — resolved / verified series)
- `--cipher-chart-3`: `#B38B52` (Brass — interval / advisory series)
- `--cipher-chart-4`: `#B94B47` (Signal Red — breach / escalation / competing risk)
- `--cipher-chart-5`: `#4E6785` (Slate Navy — secondary competing risk / baseline)
- `--cipher-chart-grid`: `#E8E4DC` (Warm Border)
- `--cipher-chart-axis`: `#556274` (AA Slate)

---

## 3. Typography & Self-Hosted Font Loading

To avoid runtime external Google Fonts CDN calls (air-gapped / sovereign public-sector readiness), DS01 bundles properly licensed OFL font assets locally via `@fontsource` packages imported in `frontend/src/main.tsx`:
- `@fontsource/manrope` (`500`, `600`, `700`) — `--font-heading` (`letter-spacing: -0.015em`)
- `@fontsource/inter` (`400`, `500`, `600`, `700`) — `--font-sans`
- `@fontsource/noto-sans-devanagari` (`400`, `500`, `600`) — multilingual fallback + `.devanagari-safe` (`line-height: 1.72; letter-spacing: 0`)
- `@fontsource/ibm-plex-mono` (`400`, `500`, `600`) — `--font-mono` (grievance IDs, evidence IDs, audit timestamps, tabular metrics)

### Documented Additional Conventions (Not Explicitly Specified in `DESIGN.md`)
- **Spacing scale:** 4px base grid (`4px`, `8px`, `12px`, `16px`, `20px`, `24px`, `32px`).
- **Border radius:** Restrained institutional geometry (`xs: 2px`, `sm: 4px`, `md: 6px`, `lg: 8px`).
- **Shadows:** Ultra-light warm elevation only (`0 1px 2px rgba(23, 40, 62, 0.06)`, `0 4px 12px -2px rgba(23, 40, 62, 0.08)`, `0 10px 24px -4px rgba(23, 40, 62, 0.12)`).
- **Motion:** Fast institutional micro-transitions (`120ms` / `180ms`, `cubic-bezier(0.2, 0, 0, 1)`), strictly zeroed under `@media (prefers-reduced-motion: reduce)`.
- **Shell dimensions:** Sidebar `248px` expanded / `64px` collapsed; Top Header `56px`.

---

## 4. Component & Feature Mapping

### 4.1 Shared Primitives (`frontend/src/shared/components/`)
All 28 required primitives already exist in `frontend/src/shared/components/` and will be restyled in place without creating duplicates:
- **Layout:** `AppShell.tsx` (collapsible left sidebar + restrained 56px ivory/white top bar), `page-primitives.tsx` (`PageHeader`, `SectionHeader`, `Breadcrumbs`), `header-menus.tsx` (`TopNavigation`), `BackendConnectivityBadge.tsx`, `ErrorBoundary.tsx`.
- **UI:** `button.tsx` (Navy `#17283E` primary with `#1F3552` hover, warm-bordered secondary, subtle ghost, Signal Red destructive), `input.tsx` (White `#FFFFFF` surface, `#E8E4DC` / `#C8C1B4` border, `#B38B52` focus ring), `selection-controls.tsx` (`Select`, `Tabs`, filters), `overlays-and-disclosure.tsx` (`Dialog`, `Drawer`, `Tooltip`, `ConfirmationDialog` — replacing dark `bg-black/...` backdrops with restrained `rgba(23, 40, 62, 0.35)` navy veil).
- **Data Display:** `cards.tsx` (`Card`, `KpiCard`), `table-and-filters.tsx` (`DataTable`, search, filters, pagination), `charts.tsx`.
- **Grievance & Provenance:** `indicators.tsx` (`StatusBadge`, `PriorityBadge`, `SlaBadge`, `ProvenanceBadge` distinguishing Citizen Statement / AI Advisory / Historical Context / Officer-Reviewed / Verified Fact / Synthetic Research Preview), `cards.tsx` (Timeline items, case summary cards).
- **Feedback:** `states.tsx` (`Alert`, `LoadingSkeleton`, `EmptyState`, `ErrorState`, `UnavailableState`).

### 4.2 Administrator Dashboard (`frontend/src/features/admin-dashboard/` — Swaroop Maluskar owned)
Restyled in place to match the Officer Command Centre visual language while preserving 100% of implemented functionality:
- `AdminDashboardPage.tsx`, `AdminOverviewKpis.tsx`, `AdminQueueToolbar.tsx`, `AdminQueueTable.tsx`, `AdminPriorityBadge.tsx`, `QuickTriageDrawer.tsx`, `QuickTriageActions.tsx`, `QuickTriageAssignment.tsx`, `WorkspaceSwitcher.tsx`, `DepartmentAnalytics.tsx`, `OperationalReadinessPanel.tsx`, `AdminPreviewPage.tsx`.
- Zero deletions of queue filtering, sorting, emergency prioritization, assignment, officer workload, analytics, or case navigation.

### 4.3 Individual Case Dashboard (`frontend/src/features/case-dashboard/` — Siddhesh Birewar owned)
Preserves all **22 approved modules (`CASE-M01`–`CASE-M22`)** and **142 requirements**, schema-driven dynamic rendering (`frontend/src/engine/`), and tab navigation, while adapting the desktop layout to reference the 3-column Intelligence Workspace hierarchy:
- **Left / Context Column:** Persistent citizen narrative (`OriginalGrievance.tsx`), complainant details (`ComplainantInformation.tsx`), confirmed intake fields, and evidence summary.
- **Centre / Intelligence & Evidence Workspace:** Tabbed dynamic modules covering AI summary (`AiCaseSummaryPanel.tsx`), priority assessment (`PriorityAssessmentPanel.tsx`), duplicate detection (`DuplicateDetectionPanel.tsx`), historical case memory (`HistoricalCaseMemoryPanel.tsx`), evidence & OCR (`EvidenceManagementPanel.tsx`), location intelligence (`LocationIntelligencePanel.tsx`, `LocationMapViewer.tsx`), and resolution prediction (`ResearchPredictionPreviewPanel.tsx`).
- **Right / Officer Review & Workflow Column:** Officer actions, status transitions, assignment, audit notes (`CaseActionsPanel.tsx`), and case timeline.
- Responsive collapse to 2-column at `1024px` and single-column tabbed layout at `768px` / `390px` so every module remains accessible without clipping or overflow.

### 4.4 ML & Intelligence Visualizations
- `ResearchPredictionPreviewPanel.tsx`: Remove its 2 hardcoded hex values; adopt `--cipher-chart-*` and `--cipher-brass-soft` / `--cipher-brass-text` provenance framing.
- Preserve runtime `2.1.2-t14-r1`, operational predictions `UNAVAILABLE`, and strict synthetic-only research preview labeling.

---

## 5. Design Enforcement & Localization Gap Inventory

### 5.1 Lightweight Design Enforcement (`frontend/eslint.config.js` + CI)
- Add a lightweight Node/ESLint check (`npm run lint:design`) verified in `.github/workflows/ci.yml` that fails on:
  1. Hardcoded hex color literals outside `tokens.css`, `tokens.ts`, and `cipher-tokens.v1.json`.
  2. Obsolete dark-theme default tokens (`#0d131b`, `#18232f`, `#202d3a`, `class="dark"` in `index.html`).
  3. Token parity drift between `cipher-tokens.v1.json`, `tokens.css`, and `tokens.ts`.

### 5.2 Honest Localization Gap Inventory
- **Current state:** All dashboard chrome, labels, navigation, and headings are currently authored in English (`<html lang="en">`). Only case metadata references Marathi/English (`CasePreviewPage.tsx`). No runtime i18n message catalog (`en`/`hi`/`mr`) is implemented yet.
- **DS01 scope:** DS01 equips the typography stack with `Noto Sans Devanagari` fallback and `.devanagari-safe` (`line-height: 1.72; letter-spacing: 0`) so Hindi and Marathi citizen narratives, names, and future localized screens render cleanly without clipping. DS01 does **not** claim untranslated operational screens are multilingual.
