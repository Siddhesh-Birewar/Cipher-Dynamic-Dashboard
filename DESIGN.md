# DESIGN.md — Canonical CIPHER Design & Product Reference

> **Status:** Canonical project-wide visual and product-design specification (adopted via `DS01`).
> **Audience:** Every frontend developer, teammate, and coding agent contributing to CIPHER.
> **Companion Guides:** See [DESIGN_IMPLEMENTATION.md](DESIGN_IMPLEMENTATION.md) for codebase mapping onto the production-oriented unified application, and [DESIGN_HANDOVER.md](DESIGN_HANDOVER.md) for teammate token consumption and onboarding.

---

## Governance & Architecture Demarcation (Production vs. Prototype)

The supplied reference specification preserved verbatim below originates from the CIPHER interactive frontend prototype. All contributors **must** distinguish the four categories below:

| Category | Status | Scope in This Repository |
| --- | --- | --- |
| **Mandatory Visual Design Rules** | **MANDATORY** | Light-mode-first institutional theme, exact color palette (`#F8F7F3` ivory canvas, `#FFFFFF` surface, `#17283E` navy, `#1F3552` / `#293D53` navy states, `#697586` muted slate, `#B38B52` brass, `#F6F1E7` soft brass, `#EAE6DE` warm stone, `#E8E4DC` warm border, `#287B69` / `#EDF6F4` deep teal, `#C58A25` / `#FBF5EA` muted amber, `#B94B47` / `#FCF3F2` signal red), WCAG AA-compliant text foregrounds, `Manrope` / `Inter` / `Noto Sans Devanagari` / `IBM Plex Mono` typography, and calm, restrained institutional hierarchy. |
| **Mandatory Product & Safety Principles** | **MANDATORY** | All 7 core invariants: human authority over consequential decisions; no autonomous rejection/closure/merging/enforcement; strict visual & structural information provenance; honest abstention (`GENERAL_GRIEVANCES`); contextual-only historical case memory; strict financial separation (`reportedLoss` vs. `verifiedRecovery`); explicit synthetic/simulation/research-preview boundaries. |
| **Prototype-Specific Implementation References** | **REFERENCE ONLY — DO NOT ADOPT AS ARCHITECTURE** | Hash routing (`#`, `#/portal`, `#/officer`), `localStorage` persistence (`cipher_portal_state_v1`, `cipher_prototype_data_service_v1`), `cipherDataService.ts`, simulated frontend-only Demo Mode auth, Three.js / `@react-three/fiber` landing-page 3D scenes, Vite 8 / `oxfmt` prototype toolchain versions, and 9-module prototype grouping. |
| **Existing Production-Oriented CIPHER Architecture** | **PRESERVED & AUTHORITATIVE** | FastAPI backend (`/api/v1/`), PostgreSQL + Alembic (`0006_case_location_intelligence`), React 19 + React Router v7 + TanStack Query v5, generated OpenAPI TypeScript contracts (`types.generated.ts`), hybrid schema-driven dynamic rendering engine (`frontend/src/engine/` + `shared/configs/`), server-enforced RBAC + ABAC, CSRF protection, optimistic concurrency, persistent audit/lifecycle tables, evidence storage + OCR, location intelligence, B05 historical/duplicate provider interfaces, all 22 approved Case Intelligence modules (`CASE-M01`–`CASE-M22`, 142 requirements), and ML resolution prediction runtime `2.1.2-t14-r1` (operational predictions `UNAVAILABLE`; research preview restricted to authorized synthetic demo use). |

---

## Verbatim Canonical Design & Architecture Specification (`design.md`)

# CIPHER — Design & Architecture Document

**Product:** CIPHER (*Criminal Intelligence, Processing, Handling & Evidence Response*)
**Tagline:** *Justice begins with being heard.*
**Scope:** Interactive frontend prototype covering the public storytelling landing page, multilingual Citizen Portal, and Officer Command Centre with an integrated 9-module Intelligence Workspace.

---

## 1. Product Philosophy & Core Invariants

CIPHER is designed for the Indian public-service ecosystem as a calm, restrained, high-trust **AI-assisted grievance intelligence and workflow platform**. Every screen follows these non-negotiable architectural invariants:

1. **Human Authority Over Consequential Decisions:** Officers retain authority over category confirmation, desk/officer assignment, escalation, and status transitions.
2. **No Autonomous Enforcement:** The system never performs autonomous grievance rejection, closure, duplicate merging, FIR registration, or legal determination.
3. **Strict Information Provenance:** Citizen-provided statements, AI-generated inferences (simulated), historical/contextual precedents, officer-reviewed notes, and verified facts are visually and structurally separated.
4. **Abstention & Out-of-Scope Safety:** Unsupported offence categories (e.g., physical mobile theft in V1 cybercrime scope) abstain from forced classification and remain eligible for human review under `GENERAL_GRIEVANCES`.
5. **Contextual Case Memory:** Historical cases are surfaced as contextual evidence only—never as legal or policy authority.
6. **Financial Separation:** Citizen-reported loss (`reportedLossInr`) is stored and displayed separately from bank-confirmed recovery (`verifiedRecoveryInr`).
7. **Transparent Simulation Boundaries:** Synthetic fixtures (`isSynthetic: true`) and simulated intelligence/notifications (`isSimulated: true`, `SIMULATED_LOCAL_ONLY`) are explicitly labelled and never presented as live integrations.

---

## 2. Visual Design System

The interface is **light-mode-first**, pairing institutional restraint with warm Indian sandstone/ivory tones and crisp typography. All theme tokens are defined in [src/index.css](src/index.css).

### 2.1 Color Tokens

| Token | Hex | Usage |
| --- | --- | --- |
| `--color-ivory` | `#F8F7F3` | Primary page canvas |
| `--color-surface` | `#FFFFFF` | Cards, panels, tables, workspace containers |
| `--color-navy` | `#17283E` | Primary headings, primary actions, active navigation |
| `--color-navy-hover` | `#1F3552` | Primary hover states (`#293D53` secondary navy) |
| `--color-slate-muted` | `#697586` | Secondary copy, timestamps, metadata labels |
| `--color-brass` | `#B38B52` | Subtle Indian architectural accents, focus highlights |
| `--color-brass-soft` | `#F6F1E7` | Advisory / simulated AI callouts |
| `--color-stone-warm` | `#EAE6DE` | Neutral dividers, subtle tags |
| `--color-border-warm` | `#E8E4DC` | Hairline 1px borders across cards and tables |
| `--color-teal-deep` | `#287B69` | Verified/confirmed states, success feedback (`#EDF6F4` tint) |
| `--color-amber-muted` | `#C58A25` | Human-review, abstention, SLA-at-risk (`#FBF5EA` tint) |
| `--color-red-signal` | `#B94B47` | High priority, SLA breach, validation errors (`#FCF3F2` tint) |

### 2.2 Typography

- **Headings (`--font-heading`):** `Manrope` (with `Noto Sans Devanagari` fallback, `-0.015em` tracking)
- **Body (`--font-sans`):** `Inter` (with `Noto Sans Devanagari` fallback)
- **Multilingual Devanagari (`.devanagari-safe`):** `Noto Sans Devanagari` with `line-height: 1.72` and `letter-spacing: 0` for English (`en`), Hindi (`hi`), and Marathi (`mr`)
- **Identifiers & Timestamps (`--font-mono`):** `IBM Plex Mono` for grievance reference IDs (`CIP-2026-...`), evidence IDs (`EV-SYN-...`), and audit timestamps

---

## 3. Technology Stack

Defined in [package.json](package.json) and [vite.config.ts](vite.config.ts):

- **UI Runtime:** React 19 + React DOM 19 + TypeScript 5.7
- **Styling:** Tailwind CSS v4 (`@tailwindcss/vite`)
- **Motion & 3D Storytelling:** `motion` (Framer Motion) + `three` / `@react-three/fiber` / `@react-three/drei` (used in landing chapters)
- **Icons:** `lucide-react`
- **Build & Formatting:** Vite 8 + `oxfmt`

---

## 4. Application Architecture & Routing

[src/App.tsx](src/App.tsx) coordinates three distinct hash-routed experiences without duplicating underlying grievance data:

| Route Hash | Experience | Entry Point |
| --- | --- | --- |
| `#` (default) | Public Storytelling Landing Page | [src/landing/LandingPage.tsx](src/landing/LandingPage.tsx) |
| `#/portal` | Citizen Grievance & Tracking Portal | [src/App.tsx](src/App.tsx) (`Header` + `WorkflowBar` + `src/components/screens/*`) |
| `#/officer` | Officer Command Centre (Demo Mode) | [src/components/officer/OfficerConsoleApp.tsx](src/components/officer/OfficerConsoleApp.tsx) |

### 4.1 Landing Page (`src/landing/`)
- 8 narrative chapters (`HeroChapter`, `ProblemChapter`, `IntakeChapter`, `IntelligenceChapter`, `EvidenceChapter`, `RoutingChapter`, `TrackingChapter`, `OutcomeChapter`) with lazy-loaded 3D scenes (`src/landing/three/*`) and static WebP assets in `src/assets/landing/` (stored as direct Git blobs via `src/assets/landing/.gitattributes` for reliable Vercel builds).
- Navigation ([LandingNav.tsx](src/landing/LandingNav.tsx)) provides multilingual switching (`en`, `hi`, `mr`), Citizen Portal entry (`Report an Incident`), and a restrained `Officer (Demo)` entry point.

### 4.2 Citizen Portal (`src/components/screens/`)
- **Guided Intake Workflow:** `ChannelSelectionScreen` → `ConversationalIntakeScreen` / `VoiceReportingScreen` → `EvidenceUploadScreen` → `ReviewReportScreen` → `SubmissionSuccessScreen`.
- **Tracking & Follow-up:** [CaseWorkspaceView.tsx](src/components/screens/CaseWorkspaceView.tsx) and [PortalSecondaryViews.tsx](src/components/screens/PortalSecondaryViews.tsx) (`HomeView`, `NotificationsView`, `HelpView`, `ProfileView`).
- Clicking the CIPHER brand mark in [Header.tsx](src/components/Header.tsx) returns to the landing page (`#`).

### 4.3 Officer Command Centre (`src/components/officer/`)
Designed around a collapsible left sidebar and clean top header with 7 views:

1. **Overview ([OfficerDashboardView.tsx](src/components/officer/OfficerDashboardView.tsx)):** 5 operational KPIs (`Total Grievances`, `Pending Review`, `Unassigned`, `High Priority`, `SLA At Risk`), `Priority Attention`, `Recent Grievances`, `Recent Activity`, and `Status Distribution` (including Reported Loss vs. Verified Recovery).
2. **Grievances ([OfficerQueueView.tsx](src/components/officer/OfficerQueueView.tsx)):** 7-column operational table (`Grievance ID`, `Complaint Summary`, `Category`, `Priority`, `Assigned Officer`, `Status`, `Submitted`) with search, status/category/priority/department/date filters, sorting, and pagination.
3. **Intelligence ([OfficerIntelligenceWorkspace.tsx](src/components/officer/OfficerIntelligenceWorkspace.tsx)):** 3-column coordinated workspace:
   - **Left:** Immutable citizen narrative, confirmed fields, extracted signals, and evidence inventory.
   - **Centre (Modules A–H):** `Intake`, `Classification`, `Duplicates`, `Grouping` (visual candidate link diagram), `Case Memory`, `Policy` (with source document & section traceability), `Evidence` (with `EV-SYN-xxx` badges), and `Report` (Consolidated Intelligence Report).
   - **Right (Module I):** Officer Review & Actions (`Confirm AI` / `Correct` category, department & officer assignment, priority, allowed workflow status transitions, communication visibility, mandatory audit note, `Mark for Specialist Review`, and case timeline).
4. **Assignments (`OfficerAssignmentsView` in [OfficerSecondaryViews.tsx](src/components/officer/OfficerSecondaryViews.tsx)):** Pending assignments, assigned cases, officer workload, and department distribution.
5. **SLA & Escalations (`OfficerSlaView`):** Breached, at-risk, and on-track cases plus escalation/human-review history.
6. **Notifications (`OfficerNotificationsView`):** Simulated citizen updates and officer alerts (`SIMULATED_LOCAL_ONLY`).
7. **Audit ([OfficerActivityLogView.tsx](src/components/officer/OfficerActivityLogView.tsx)):** Chronological cross-case workflow audit log.

---

## 5. Shared Data, Provenance & Access Boundaries

All officer and shared lifecycle state is centralized in [src/services/cipherDataService.ts](src/services/cipherDataService.ts) using types from [src/types/cipher-intelligence.ts](src/types/cipher-intelligence.ts) and deterministic fixtures in [src/data/seedGrievances.ts](src/data/seedGrievances.ts).

### 5.1 Persistence Isolation
- **Citizen Portal state:** `localStorage` key `cipher_portal_state_v1` (drafts, chat messages, local submissions).
- **Shared Prototype Queue & Intelligence state:** `localStorage` key `cipher_prototype_data_service_v1`.
- `cipherDataService.resetDemoState()` restores the 3 synthetic seed scenarios (`CIP-2026-SYN-001` Financial Fraud, `CIP-2026-SYN-002` Mobile Theft abstention, `CIP-2026-SYN-003` Related Duplicate Candidate) without deleting `cipher_portal_state_v1`.

### 5.2 Citizen-to-Officer Lifecycle & Visibility Boundary
1. Citizen submission calls `cipherDataService.syncCitizenSubmission(reportRecord)` idempotently, creating one shared `GrievanceRecord` (`isSynthetic: false`, `workflowStatus: 'SUBMITTED'`).
2. Officer workflow actions call `cipherDataService.recordWorkflowAction(grievanceId, request)`, which validates state transitions against `ALLOWED_STATUS_TRANSITIONS` (`DRAFT` → `SUBMITTED` → `TRIAGED` / `HUMAN_REVIEW` / `ASSIGNED` → `IN_PROGRESS` → `RESOLUTION_PROPOSED` → `VERIFIED` → `CLOSED` / `REOPENED`), requires a non-empty audit note, and enqueues an idempotent simulated notification.
3. Finding-level intelligence reviews call `cipherDataService.recordIntelligenceReview()`, logging `OFFICER_ONLY` audit events without altering `workflowStatus` or `citizenNarrative`.
4. The Citizen Portal reads only `cipherDataService.getCitizenSafeView(referenceId)` and `listNotifications({ visibility: 'CITIZEN_VISIBLE' })`, ensuring `OFFICER_ONLY` notes, AI internal reasoning, duplicate candidates, Case Memory, and Policy Assistant analysis never leak to citizens.

---

## 6. Prototype Boundaries & Non-Goals

This repository is a frontend demonstration prototype. It intentionally does **not** include:
- Production backend APIs, relational databases, or cloud object storage
- Production authentication or server-enforced RBAC (`Demo Mode` presentation separation only)
- Live ML/LLM inference or live OPA policy evaluation
- External agency, banking, or messaging integrations (CCTNS, ICJS, I4C, NCRP, CFCFRMS, CEIR, SMS/WhatsApp/Email gateways)

---

## 7. DS02 Editorial Workspace Architecture (Production React Frontend)

Implemented in `frontend/src/**` on top of the canonical DS01 token set (`shared/design-tokens/cipher-tokens.v1.json`) and approved Template 01 reference (`docs/design/references/cipher-editorial-prototype.html`).

### 7.1 Token & Shell Grammar
- **Color Palette (DS01 + Editorial Extensions in `tokens.css`):** Warm Ivory canvas (`--cipher-bg: #f8f7f3`), Crisp White main reading surface (`--cipher-surface: #ffffff`), Deep Navy rail (`--cipher-rail-bg: #17283e`, active `--cipher-rail-active-bg: #293d53`, accent icon `--cipher-rail-active-icon: #e1c28f`), Antique Brass (`--cipher-brass: #b38b52`, soft focus `#f6f1e7`), Deep Teal success (`#287b69`), Amber notice (`#8a5d12`), Signal Red critical (`#b94b47`). Literal hex values remain strictly confined to `tokens.css` and `tokens.ts` (`npm run lint:design`).
- **Editorial Shell (`AppShell.tsx` + `editorial.css`):** Fixed `60px` desktop (`48px` mobile `<= 800px`) solid Navy navigation rail with `44×44px` hit targets, `58px` white top navigation bar with case breadcrumb (`← All grievances`) and right-hand Connectivity + Profile/Dev Tools controls (`import.meta.env.DEV`-gated). `/login` renders centered without shell chrome when unauthenticated.

### 7.2 Case Workspace & Time Intelligence
- **Two-Column Case Grid (`CaseDetailPage.tsx`):** Sticky `244px` (`210px` at `<= 1100px`, drawer trigger at `<= 800px`) Ivory `CitizenProfileSidebar` paired with the max-`1180px` White `.cipher-main-col`.
- **7 Editorial Tabs (`caseTabsMeta.ts` / `CaseTabPanels.tsx`):** `Overview`, `Evidence`, `Intelligence`, `Investigation`, `Timeline & SLA`, `Communication`, and `Reports & Audit` with underline `.cipher-editorial-tab` styling and URL alias normalization (`workflow`, `investigation`, `prediction`, `sla`, `timeline`, `communication`, `reports`, `audit`).
- **Unsaved Changes Guard (`useUnsavedChangesGuard.tsx`):** Tracks dirty `DynamicFormRenderer` edits and prompts `<ConfirmationDialog>` before tab switching or `beforeunload`.
- **Timeline & Four-Concept Governance Separation (`CaseTimelineSlaTab.tsx`):** Unifies persistent case age, active investigation elapsed hours, interval-merged stage durations (rendering `0%` width for `< 1m` / `0.0h` stages), chronological consolidated timeline (`M18` with sort, date groups, category/visibility filters, pagination, deep links), B06 SLA controls (`M12`), and isolated Research Prediction Preview (`2.1.2-t14-r1`) while preserving operational ML `UNAVAILABLE` / `CASE-M12-04` `BLOCKED`.

### 7.3 Shared-Owner Admin Dashboard Boundaries
- `frontend/src/features/admin-dashboard/**` carries shared ownership with **Swaroop Maluskar**. DS02 refines desktop table width to 5 compact columns (`AdminQueueTable.tsx`), switches cleanly to `AdminQueueMobileCards` on `<768px` viewports, adds `UnitWorkloadDrawer.tsx`, and preserves all URL filter synchronization, KPI toggles, `DepartmentAnalytics`, and `QuickTriageDrawer` contracts. Coordinate PR review with Swaroop before merging to `main`.

