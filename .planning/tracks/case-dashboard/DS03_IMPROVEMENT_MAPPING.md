# DS03 Approved Improvements Mapping (All 71 Items: `A01`–`J07`)

| ID | Group | Target Shared Components | Redesign Implementation Summary | Milestone |
|---|---|---|---|---|
| `A01` | A. Login | `LoginPage.tsx` | Move long persona summary into contextual `"Access scope"` disclosure | `DS03-01` |
| `A02` | A. Login | `LoginPage.tsx`, `grievance-presentation.ts` | Hide raw `DEV_*`, workspace codes, `DIST-01` by default; show humanized jurisdiction in default view & raw codes in `"Access scope"` | `DS03-01` |
| `A03` | A. Login | `LoginPage.tsx` | Replace repeated full-name CTA with concise `"Sign in"` button (`aria-label` preserved) | `DS03-01` |
| `A04` | A. Login | `LoginPage.tsx` | Compact scannable account cards showing name, role, department, jurisdiction, restricted/read-only badge only when applicable | `DS03-01` |
| `A05` | A. Login | `LoginPage.tsx` | Single short demo-mode notice with expandable details | `DS03-01` |
| `B01` | B. Admin | `AdminOverviewKpis.tsx` | Replace tall cards & `"Filter"` pills with compact clickable numerical metric strip | `DS03-02` |
| `B02` | B. Admin | `AdminQueueTable.tsx`, `AdminQueueMobileCards.tsx` | Consolidate repeated row emergency cues into one crisp emergency indicator per case | `DS03-02` |
| `B03` | B. Admin | `AdminQueueTable.tsx`, `AdminQueueMobileCards.tsx` | Reduce heavy bordered badges; use restrained typographic priority/status/SLA cues | `DS03-02` |
| `B04` | B. Admin | `AdminQueueTable.tsx` | Make title/reference directly navigable links with contextual quick-triage & Open actions | `DS03-02` |
| `B05` | B. Admin | `AdminQueueToolbar.tsx` | Keep search & sort primary; consolidate advanced filters into compact `"Filters"` popover + active count badge | `DS03-02` |
| `B06` | B. Admin | `AdminDashboardPage.tsx`, `DepartmentAnalytics.tsx` | Place department/status analytics inside an expandable section preserving click-to-filter | `DS03-02` |
| `B07` | B. Admin | `AdminDashboardPage.tsx`, `OperationalReadinessPanel.tsx` | Move deferred capability cards into `"System & workspace information"` disclosure/drawer | `DS03-02` |
| `B08` | B. Admin | `AdminDashboardPage.tsx`, `AdminQueueToolbar.tsx`, `WorkspaceSwitcher.tsx` | Remove raw `dashboard_id` code pill and developer queue prose from default queue view | `DS03-02` |
| `C01` | C. Header/Sidebar | `CasePersistentHeader.tsx` | Remove duplicate operational `detail.summary` from persistent header | `DS03-03` |
| `C02` | C. Header/Sidebar | `CitizenProfileSidebar.tsx`, `editorial.css` | Compact spacing & desktop collapse/expand toggle preserving masking controls | `DS03-03` |
| `C03` | C. Header/Sidebar | `CitizenProfileSidebar.tsx`, `CaseTabPanels.tsx` | Keep one authoritative citizen identity surface (remove duplicate Complainant block from Overview statement drawer) | `DS03-03` |
| `C04` | C. Header/Sidebar | `formatCaseDate.ts`, shared case panels | Display concise local date/time (`HH:mm`), keep full seconds/TZ/UTC ISO in `<time title>` & technical drawers | `DS03-03` |
| `C05` | C. Header/Sidebar | `CitizenProfileSidebar.tsx`, `CaseDetailPage.tsx` | Consolidate sidebar CTAs into contextual citizen actions (`Message citizen`, `Contact preferences`, `Identity details`) | `DS03-03` |
| `C06` | C. Header/Sidebar | `CasePersistentHeader.tsx` | Move `"Technical details"` to a quiet icon/menu trigger so main authorized action stands cleanly | `DS03-03` |
| `D01` | D. Overview | `HorizontalCaseJourney.tsx` | Simplify milestone labels, remove node chrome clutter, keep dynamic stages & real timestamps | `DS03-03` |
| `D02` | D. Overview | `CaseTabPanels.tsx` | Merge duplicate stage/progress/next-action summary into one focused Current Stage & Next Action strip | `DS03-03` |
| `D03` | D. Overview | `CaseTabPanels.tsx` | Display complaint narrative once with inline availability status & `"Original statement"` drawer | `DS03-03` |
| `D04` | D. Overview | `SectionRenderer.tsx`, `FieldRenderer.tsx` | Replace multi-card boxes with clean hairline-separated 2-column key-value layout | `DS03-03` |
| `D05` | D. Overview | `SectionRenderer.tsx` | Move category-specific edit form (`DynamicFormRenderer`) into `"Edit details"` contextual drawer | `DS03-03` |
| `D06` | D. Overview | `DynamicFormRenderer.tsx`, `FieldRenderer.tsx` | Keep required validation & verified badges cleanly without per-row `"REQUIRED/OPTIONAL"` noise | `DS03-03` |
| `D07` | D. Overview | `SectionRenderer.tsx` | Group empty optional fields into `"N optional fields not recorded"` expandable disclosure | `DS03-03` |
| `D08` | D. Overview | `CaseTabPanels.tsx`, `grievance-presentation.ts` | Humanize recent activity titles and internal enum descriptions | `DS03-03` |
| `E01` | E. Evidence | `EvidenceManagementPanel.tsx`, `EvidenceInspectorDrawer.tsx` | Move ClamAV engine version/hash/ref details into security details drawer; keep scan status visible per file | `DS03-04` |
| `E02` | E. Evidence | `EvidenceManagementPanel.tsx` | Replace permanently open upload dropzone with `"Upload evidence"` button opening contextual drawer | `DS03-04` |
| `E03` | E. Evidence | `EvidenceManagementPanel.tsx` | Compact meaningful empty state with direct upload trigger | `DS03-04` |
| `E04` | E. Evidence | `EvidenceManagementPanel.tsx`, `CaseTabPanels.tsx` | Single coherent Evidence toolbar (count, type/scan filter, Refresh, Upload) | `DS03-04` |
| `E05` | E. Evidence | `LocationIntelligencePanel.tsx` | Humanize coordinate precision/verification labels; move EPGS/raw enums to technical details & form to drawer | `DS03-04` |
| `E06` | E. Evidence | `LocationIntelligencePanel.tsx` | Omit oversized empty maps & unavailable recurrence panels when absent (distinguishing `null` from `0,0`) | `DS03-04` |
| `E07` | E. Evidence | `LocationIntelligencePanel.tsx` | Reveal nearby-incident radius/time-basis filters inside expandable `"Nearby incidents"` analysis | `DS03-04` |
| `F01` | F. Intelligence | `CaseTabPanels.tsx`, `AiCaseSummaryPanel.tsx`, `PriorityAssessmentPanel.tsx` | Consolidate dual unavailable AI panels into one concise availability notice | `DS03-04` |
| `F02` | F. Intelligence | `AiCaseSummaryPanel.tsx`, `PriorityAssessmentPanel.tsx` | Move model/provider/calibration technical metadata into contextual provenance disclosure | `DS03-04` |
| `F03` | F. Intelligence | `PriorityAssessmentPanel.tsx` | Remove repeated operational Priority & Severity badges stacked inside panel body | `DS03-04` |
| `F04` | F. Intelligence | `PriorityAssessmentPanel.tsx` | Move manual priority override form into `"Change priority"` contextual drawer | `DS03-04` |
| `F05` | F. Intelligence | `HistoricalCaseMemoryPanel.tsx` | Move provider metadata box into `"Source & corpus limitations"` disclosure | `DS03-04` |
| `F06` | F. Intelligence | `HistoricalCaseMemoryPanel.tsx` | Show top 3 relevant matches initially with explicit `"Show all & filter"` expansion | `DS03-04` |
| `F07` | F. Intelligence | `HistoricalCaseMemoryPanel.tsx`, `DuplicateDetectionPanel.tsx` | Humanize lexical similarity tiers without calling them probabilities; keep exact scores in details | `DS03-04` |
| `F08` | F. Intelligence | `HistoricalCaseMemoryPanel.tsx` | Consolidate comparison & navigation controls into clean `"Compare"` drawer & clickable ref link | `DS03-04` |
| `F09` | F. Intelligence | `CaseTabPanels.tsx`, `DuplicateDetectionPanel.tsx`, `HistoricalCaseMemoryPanel.tsx` | Group Duplicate & Historical panels under `"Related cases & precedents"` with `"Review relationship"` drawer | `DS03-04` |
| `G01` | G. Investigation | `CaseWorkflowWorkspacePanel.tsx` | Combine next-action guidance cleanly with active stage tasks | `DS03-05` |
| `G02` | G. Investigation | `CaseWorkflowWorkspacePanel.tsx` | Default task checklist to current stage with toggle for `"All stages"` | `DS03-05` |
| `G03` | G. Investigation | `CaseWorkflowWorkspacePanel.tsx` | Concise readable task rows without repetitive `"Required · Pending"` noise | `DS03-05` |
| `G04` | G. Investigation | `CaseWorkflowWorkspacePanel.tsx` | Quiet contextual task controls (`Complete` outline + contextual Cancel) | `DS03-05` |
| `G05` | G. Investigation | `CaseWorkflowWorkspacePanel.tsx`, `CaseDetailPage.tsx` | Clear primary `"Advance to <Stage>"` or prerequisite blocking note + status transition shortcut (`DEF-UAT-011`) | `DS03-05` |
| `G06` | G. Investigation | `CaseWorkflowWorkspacePanel.tsx` | Streamline entry points for Notes, Coordination, Advisory Guidance, Info Requests & Resolution drawers | `DS03-05` |
| `G07` | G. Investigation | `CaseWorkflowWorkspacePanel.tsx` | Render approval checkpoint actions clearly only when stage requires approval | `DS03-05` |
| `H01` | H. Timeline/SLA | `CaseTimelineSlaTab.tsx` | 5 essential category filters + `"More filters"` menu for all 15 categories | `DS03-06` |
| `H02` | H. Timeline/SLA | `CaseTimelineSlaTab.tsx` | Group consecutive task-init events into expandable summary rows (`"N tasks initialized"`) | `DS03-06` |
| `H03` | H. Timeline/SLA | `CaseTimelineSlaTab.tsx` | Losslessly cluster co-occurring same-actor action events (never hiding escalations/approvals/closures) | `DS03-06` |
| `H04` | H. Timeline/SLA | `CaseTimelineSlaTab.tsx`, `grievance-presentation.ts` | Humanize all raw `event_type` & lifecycle event codes into readable event titles | `DS03-06` |
| `H05` | H. Timeline/SLA | `CaseTimelineSlaTab.tsx` | Highlight detailed stage-duration bars & 9 distinct temporal metrics cleanly | `DS03-06` |
| `H06` | H. Timeline/SLA | `CaseTimelineSlaTab.tsx`, `CaseSlaPanel.tsx`, `ResearchPredictionPreviewPanel.tsx` | Coherent separation of Time/Durations, SLA Monitoring (drawer actions), Forecast, and Chronology | `DS03-06` |
| `H07` | H. Timeline/SLA | `CaseTimelineSlaTab.tsx` | Move `event_id`, `source_provenance`, UTC ISO, and raw metadata JSON into expandable `"Event details"` | `DS03-06` |
| `I01` | I. Communication | `CaseCommunicationAuditPanel.tsx` | Remove duplicate Citizen Contact & Permissions card | `DS03-07` |
| `I02` | I. Communication | `CaseCommunicationAuditPanel.tsx` | Replace 3 large provider cards with compact 1-line channel availability strip | `DS03-07` |
| `I03` | I. Communication | `CaseCommunicationAuditPanel.tsx` | Move config/provider notices into `"Channel diagnostics"` disclosure | `DS03-07` |
| `I04` | I. Communication | `CaseCommunicationAuditPanel.tsx` | Humanize message kinds, channels, and delivery statuses while marking simulated channels clearly | `DS03-07` |
| `I05` | I. Communication | `CaseCommunicationAuditPanel.tsx` | Move message composer form into `"Compose message"` contextual drawer | `DS03-07` |
| `I06` | I. Communication | `CaseCommunicationAuditPanel.tsx` | Clean chronological thread distinguishing portal messages, simulated SMS/Email, drafts, & replies | `DS03-07` |
| `I07` | I. Communication | `CaseCommunicationAuditPanel.tsx`, `CitizenProfileSidebar.tsx` | Consolidate language, channel & consent into single `"Contact preferences"` drawer | `DS03-07` |
| `J01` | J. Reports/Audit | `CaseAnalyticsReportsPanel.tsx` | Replace multi-line deterministic analytics block with concise 1-line provenance notice | `DS03-08` |
| `J02` | J. Reports/Audit | `CaseAnalyticsReportsPanel.tsx` | Move per-category completeness breakdown into expandable `"Completeness breakdown"` | `DS03-08` |
| `J03` | J. Reports/Audit | `CaseAnalyticsReportsPanel.tsx` | Show triggered risk indicators first; group non-triggered clear checks in disclosure | `DS03-08` |
| `J04` | J. Reports/Audit | `CaseAnalyticsReportsPanel.tsx` | Compact related-case count summary with `"Inspect in Intelligence"` link | `DS03-08` |
| `J05` | J. Reports/Audit | `CaseAnalyticsReportsPanel.tsx` | Move report type & redaction selector form into `"Generate report"` contextual drawer | `DS03-08` |
| `J06` | J. Reports/Audit | `CaseTabPanels.tsx`, `CaseCommunicationAuditPanel.tsx` | Separate Audit History ledger from default Reports analytics view into drawer | `DS03-08` |
| `J07` | J. Reports/Audit | `CaseCommunicationAuditPanel.tsx` | Clean tamper-evident integrity status (`SHA-256 chain verified`) with authorized hash/ID inspection in drawer | `DS03-08` |
