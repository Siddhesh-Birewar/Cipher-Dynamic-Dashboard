# DS02 Timeline, Investigation Progress & Time-Intelligence Verification Report

- **Primary Component:** [CaseTimelineSlaTab.tsx](../../../frontend/src/features/case-dashboard/components/CaseTimelineSlaTab.tsx) (`prediction` / `Timeline & SLA` tab) + [CaseDetailPage.tsx](../../../frontend/src/features/case-dashboard/CaseDetailPage.tsx) + [CaseAnalyticsReportsPanel.tsx](../../../frontend/src/features/case-dashboard/components/CaseAnalyticsReportsPanel.tsx)
- **Live Verification Target:** `CIP-DEMO-2026-0042` on `http://127.0.0.1:4177` (PostgreSQL-backed `http://127.0.0.1:8097`)

## 1. Persistent Time Intelligence (`EditorialFacts` Bar)
Live values observed directly on `CIP-DEMO-2026-0042`:
- **Case Age:** `7d 5h ago` (UTC baseline `2026-12-01T09:00:00Z`)
- **Active Investigation:** `173.6h`
- **SLA Posture:** `Breached · 149.6h overdue` (synchronized live with `CasePersistentHeader` via case-level `caseSlaQuery`)
- **Timeline Scope Telemetry:** `197` events visible in `Officer internal` view (`142` in `Citizen-Safe` view)

## 2. Dynamic Workflow Journey & Deterministic Stage Duration Fix (`M13` + `M20`)
- Paired `Dynamic Workflow Journey` (5 deterministic stages, current stage `STAGE_NODAL_FREEZE` highlighted) with `Measured Time Per Stage`.
- Verified **DS02-05 bar bug fix** in both Vitest (`ds02-editorial-workspace.test.tsx`) and live browser (`CIP-DEMO-2026-0042`):
  - `Submitted / Intake Queue` rendered as **`< 1m (0.0h)`** with suppressed `0%` track bar instead of misrendering `0.00h` as a 100% full width bar.
  - `Initial Review & Assignment` (`151.1h`), `Awaiting Citizen Clarification (Active)` (`22.5h`) rendered proportionally.

## 3. Consolidated Chronological Event Spine (`M18`)
Verified interactive controls in live browser & unit tests:
- **Sort Toggle:** Switched `Newest first` ↔ `Oldest first`.
- **Visibility Scope Selector:** Switched `Officer View` (`197`) ↔ `Citizen-Safe` (`142`).
- **Category Filter Chips:** Filtered to `EVIDENCE` and reset to `All Events`.
- **Date Grouping & Deep Links:** Events grouped under `08 DEC 2026`, with cross-tab deep link (`Open Evidence Vault`) verified in `ds02-editorial-workspace.test.tsx` (`onJumpTab('evidence')`) and live UI.
- **Metadata Expansion & E2E Round-Trip:** Newly uploaded live file `ds02-e2e-evidence.txt` (`evd_070b4d10a41e42`, `Officer uploaded 'ds02-e2e-evidence.txt' (text/plain, 71 bytes); scan status=CLEAN`) appeared at the top of the spine (`08 Dec 2026, 20:06:05 GMT+5:30`); expanding `Details (3)` displayed `EVIDENCE ID`, `SCAN STATUS: CLEAN`, `QUARANTINE STATE: RELEASED`.
- **Note Scope Observation:** Officer investigation notes (`POST /workflow/notes`) persist in the Investigation Workspace (`Officer Investigation Notes (1)`) and M19 Audit ledger; backend `/timeline/consolidated` indexes lifecycle, stage transitions, evidence, assignment, SLA, and communication events.

## 4. SLA Monitoring (`B06`), Resolution Time Governance (`M11`) & `M19` Audit Accuracy
- **B06 SLA Monitor:** Rendered `BREACHED`, `Overdue by 149.6h`, policy provenance badge, pause/resume/extension/escalation controls & confirmation dialogs.
- **Four-Concept Separation Enforced:** UI explicitly distinguishes (1) `CASE-M11` Operational ML (`UNAVAILABLE` per `CASE-M12-04` gate), (2) `B06` Rule-Based SLA Deadlines, (3) `M20` Deterministic Risk Indicators (`4/10` active on `0042`), and (4) `T13/T14-R1` Synthetic Research Preview (`2.1.2-t14-r1`, `LIMITED` — strictly visible to authorized supervisor/admin on `is_demo` fixtures).
- **M19 Audit Subtitle Fix (`CaseCommunicationAuditPanel.tsx`):** Verified on Tab 7 (`Reports`) that `CaseAuditHistorySection` accurately displays `"Verified 5 hash-linked application audit entries..."` (`205` total audit entries, `SHA-256 Chain: VERIFIED`) instead of the prior stale placeholder `"No chained audit entries recorded yet."`.
