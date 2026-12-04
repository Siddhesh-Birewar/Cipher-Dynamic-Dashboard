# CIPHER — Shared UI Design System (`D02`)

> [!NOTE]
> Authoritative requirements and traceability live in [.planning/REQUIREMENTS.md](../.planning/REQUIREMENTS.md) (`FOUND-02`, `CASE-M22-03`, `CASE-M22-04`, `CASE-M22-06`). This guide documents tokens, components, shell conventions, and developer workflow without duplicating the requirement ledger.

## 1. Running the Frontend & Opening the Showcase

```bash
cd frontend
npm install          # Uses package-lock.json (Node 24 LTS preferred; Node >=24.0.0)
npm run dev          # Starts Vite dev server
```

- **Component Showcase (Dev-Only)**: `http://localhost:5173/dev/design-system`
  Gated behind `import.meta.env.DEV || import.meta.env.VITE_ENABLE_DESIGN_SHOWCASE === 'true'` so production builds do not expose it unconditionally.
- **Administrator Layout Preview**: `http://localhost:5173/preview/admin`
- **Individual Case Intelligence Preview**: `http://localhost:5173/preview/case/CIP-DEMO-2026-0042`

### Verification Commands

```bash
npm run typecheck    # Strict TypeScript check (tsconfig.app.json + tsconfig.node.json)
npm run lint         # ESLint (--max-warnings 0)
npm run format:check # Prettier formatting verification
npm run test         # Vitest + React Testing Library
npm run build        # Production build to frontend/dist/
```

## 2. Design Tokens

Defined in [tokens.css](../frontend/src/shared/design-system/tokens/tokens.css) and mirrored as typed metadata in [tokens.ts](../frontend/src/shared/design-system/tokens/tokens.ts) and [typography.ts](../frontend/src/shared/design-system/typography/typography.ts).

| Token | CSS Variable | Value | Role |
|---|---|---|---|
| Background | `--cipher-bg` | `#0D131B` | Primary dark command-centre canvas |
| Surface | `--cipher-surface` | `#18232F` | Cards, sidebar, table containers |
| Elevated Surface | `--cipher-surface-elevated` | `#202D3A` | Table headers, popovers, dialogs |
| Border | `--cipher-border` | `#293645` | Subtle structural dividers |
| Border Strong | `--cipher-border-strong` | `#4B5E75` | Interactive control borders (`>= 3:1` on `#18232F`) |
| Brand Accent | `--cipher-accent` | `#D8B67C` | Primary actions, active nav, focus rings |
| Primary Text | `--cipher-text-primary` | `#E4EAF2` | Primary headings & body (`15.41:1` on `#0D131B`) |
| Secondary Text | `--cipher-text-secondary` | `#95A6B8` | Labels & metadata (`7.48:1` on `#0D131B`) |
| Critical | `--cipher-critical` | `#F17D85` | Emergency alerts, SLA breach, errors |
| Warning | `--cipher-warning` | `#D8B67C` | SLA at-risk, review-needed, demo badges |
| Success | `--cipher-success` | `#67C3A4` | Resolved states, clean scans, SLA on-track |
| Information | `--cipher-info` | `#76A8E5` | Active triage, informational/AI advisory tags |

- **Typography**: System-first sans & monospace stacks (`--cipher-font-sans`, `--cipher-font-mono`); zero external font CDN calls.
- **Reduced Motion**: `@media (prefers-reduced-motion: reduce)` forces `0ms` transition/animation durations.
- **Theme Extensibility**: Default dark tokens sit under `:root, [data-theme='dark']` so future themes can override CSS variables cleanly.

## 3. Shared Component & Layout Inventory

- **Shell (`src/shared/components/layout/`)**: `AppShell`, `Sidebar` (desktop collapsible + mobile drawer), `TopNavigation`, `Breadcrumbs`, `PageContainer`, `PageHeader`, `SectionHeader`, `ContentGrid`, `NotificationPanelShell`, `ProfileMenuShell`, `ErrorBoundary`.
- **UI Primitives (`src/shared/components/ui/`)**: `Button`, `IconButton`, `Input`, `Textarea`, `Label`, `Select`, `Checkbox`, `RadioGroup`, `Switch`, `Separator`, `Tooltip`, `Dialog`, `ConfirmationDialog`, `DropdownMenu`, `Tabs`, `Accordion`.
- **Data Display & Chart Foundation (`src/shared/components/data-display/`)**: `Card` family, `MetricCard`, `InformationCard`, `KeyValueList`, `DataTable`, `TableHeader`, `PaginationControl`, `SearchInput`, `FilterControl`, `ChartContainer`, `ChartLegend`, `ChartLoadingState`, `ChartEmptyState`.
- **Feedback (`src/shared/components/feedback/`)**: `EmptyState`, `LoadingSkeleton`, `ErrorState`, `UnavailableState`.
- **Grievance Visuals (`src/shared/components/grievance/`)**: `PriorityBadge`, `SeverityBadge`, `StatusBadge`, `EmergencyIndicator`, `DomainBadge`, `SLAIndicator`, `PredictionAvailabilityIndicator`, `ConfidenceIndicator`, `CaseReference`, `AssignmentIndicator`, `EvidenceFileCard`, `TimelineItem`, `WorkflowStep`, `ProgressIndicator`, `SensitiveDataPlaceholder`, `AIRecommendationCard`, `AuditEventCard`.

### Chart Integration Convention (`D07` / `D08`)
When `recharts` is added in `D07+`, mount `<ResponsiveContainer>` inside `ChartContainer` and style strokes/fills using `chartTokens.series`, `chartTokens.gridStroke`, and `chartTokens.axisText` so charts inherit loading/empty states, legends, and `aria-label` descriptions automatically.

## 4. Accessibility & Semantic Fallback Conventions

- **Never rely on colour alone**: All priority, severity, status, SLA, emergency, domain, and prediction badges pair colour with an icon, text label, and explicit `aria-label`.
- **Safe Unknown Fallbacks**: [grievance-presentation.ts](../frontend/src/shared/utils/grievance-presentation.ts) maps frozen V1 taxonomy/lifecycle identifiers and degrades gracefully (`data-fallback="true"`) for any unrecognized domain, status, or priority string.
- **Keyboard & Focus**: All interactive controls use Radix UI primitives or native HTML elements with visible `--cipher-focus-ring` (`#D8B67C`) focus outlines and a "Skip to main content" link in `AppShell`.
- **Verification Scope Note**: Automated accessibility assertions in D02 cover semantic roles, `aria-*` attributes, keyboard `Tab`/`Enter`/`Space` interactions, and programmatic contrast calculation of palette hex tokens. Full `axe-core`/screen-reader audit (`PROP-13`) remains planned for later phases.

## 5. Ownership & Avoiding Domain Hardcoding

- **Ownership**: `frontend/src/shared/` is **shared** (requires coordinated PRs from both Dashboard A and Dashboard B owners per [CONTRIBUTING.md](../CONTRIBUTING.md)). Feature previews and future feature code stay isolated inside `frontend/src/features/admin-dashboard/` (teammate) and `frontend/src/features/case-dashboard/` (case lead).
- **Adding a Reusable Component**:
  1. Place generic primitives in `src/shared/components/<category>/`, using CSS variables from `tokens.css` (never hardcoded hex values).
  2. Accept typed domain-agnostic props; do not hardcode crime categories, officer roles, or workflow rules inside `src/shared/`.
  3. Export via the category `index.ts`, showcase it on `/dev/design-system`, and add Vitest + RTL tests in `frontend/tests/`.
