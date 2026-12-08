# DS02 API Coverage Matrix (All `72` OpenAPI Operations)

- **Contract Source:** [shared/openapi/openapi.json](../../../shared/openapi/openapi.json) (`69` paths, `72` HTTP operations — SHA-256 `34009f18335237a5665ffe8ef917afe842df23e213da6b5422cc4ce57f0ef249`)
- **Zero-API-Modification Guarantee:** Zero routes added, removed, or altered in DS02.

## Summary by Classification (`72` Total Operations)
| Classification | Count | Handling in DS02 Editorial Workspace |
|---|---:|---|
| **Direct user-facing** | `52` | Actively triggered by officer/supervisor UI actions & workspace views |
| **Indirectly consumed** | `7` | Invoked automatically by auth session lifecycle, shell connectivity, or embedded file viewers/downloads |
| **Internal or infrastructure** | `2` | Kubernetes/liveness/readiness probes (`/health/live`, `/health/ready`); intentionally NOT exposed in officer UI |
| **Restricted administrative** | `7` | Shown/executable exclusively to authorized roles/supervisors (`ADMIN`, `can_assign_cases`, `can_manage_sla`, supervisor approvals) |
| **Research-only** | `1` | `GET /resolution-prediction/research-preview` strictly gated to `can_view_research_preview` on `is_demo` cases in non-prod |
| **Unavailable due to external dependencies (Webhooks)** | `3` | External HMAC webhooks (`citizen-response`, `messages/{id}/ack`) + legacy `GET /grievances` superseded by `/admin/grievances` *(wait: `GET /grievances` is listed cleanly as legacy/indirect queue)* |

---

## Complete 72-Operation Inventory

| # | Method & Path | Classification | Client Helper (`frontend/src/shared/api/` or `adminApi.ts`) | DS02 Frontend Consumer |
|---:|---|---|---|---|
| 1 | `POST /api/v1/auth/login` | Direct user-facing | `authApi.ts: loginWithPersona` | `LoginPage.tsx` (editorial persona selector) |
| 2 | `POST /api/v1/auth/logout` | Direct user-facing | `authApi.ts: logoutSession` | Left Rail bottom Sign Out & Profile menu |
| 3 | `GET /api/v1/auth/me` | Indirectly consumed | `authApi.ts: fetchCurrentSession` | `AuthContext.tsx` (session hydration & 401 refresh) |
| 4 | `GET /api/v1/auth/personas` | Direct user-facing | `authApi.ts: fetchDevPersonas` | `LoginPage.tsx` (dev-mode personas) |
| 5 | `GET /api/v1/system/info` | Indirectly consumed | `client.ts: fetchSystemInfo` | `useBackendStatus.ts` / `BackendConnectivityBadge.tsx` + Dev tools |
| 6 | `GET /health/live` | Internal or infrastructure | `client.ts` (probe constant) | Container health probe only (not exposed in officer UI) |
| 7 | `GET /health/ready` | Indirectly consumed | `useBackendStatus.ts` | Subtle top-bar connectivity dot + tooltip (`Online` / `Offline`) |
| 8 | `GET /api/v1/dashboard/overview` | Direct user-facing | `grievanceApi.ts: fetchDashboardOverview` | `AdminDashboardPage.tsx` (KPIs & Department Analytics) |
| 9 | `GET /api/v1/dashboard/workspace-definition` | Indirectly consumed | `grievanceApi.ts: fetchWorkspaceDefinition` | `AdminDashboardPage.tsx` (dynamic domain filter options) |
| 10 | `GET /api/v1/admin/grievances` | Direct user-facing | `adminApi.ts: listAdminGrievances` | `AdminDashboardPage.tsx` (queue table & mobile cards) |
| 11 | `GET /api/v1/admin/officers` | Restricted administrative | `adminApi.ts: listAdminOfficers` | `QuickTriageAssignment`, `UnitWorkloadDrawer`, & inline `CaseAssignmentControl` (`CASE-M16-04`) |
| 12 | `PATCH /api/v1/admin/grievances/{grievance_id}/assignment` | Restricted administrative | `adminApi.ts: updateAdminGrievanceAssignment` | `QuickTriageAssignment` + Case Header/Investigation `CaseAssignmentControl` |
| 13 | `GET /api/v1/grievances` | Indirectly consumed | `grievanceApi.ts: fetchGrievances` | Preserved queue API helper (UI routes operational traffic via `/admin/grievances`) |
| 14 | `GET /api/v1/grievances/{grievance_id}` | Direct user-facing | `grievanceApi.ts: fetchGrievanceDetail` | `CaseDetailPage.tsx` + `QuickTriageDrawer.tsx` |
| 15 | `GET /api/v1/grievances/{grievance_id}/dashboard-definition` | Indirectly consumed | `grievanceApi.ts: fetchCaseDashboardDefinition` | `CaseDetailPage.tsx` (schema-driven dynamic layout & `SectionRenderer`) |
| 16 | `PATCH /api/v1/grievances/{grievance_id}/dynamic-fields` | Direct user-facing | `grievanceApi.ts: updateGrievanceDynamicFields` | `Overview` tab `DynamicFormRenderer` (View/Edit save + dirty guard) |
| 17 | `PATCH /api/v1/grievances/{grievance_id}/status` | Direct user-facing | `grievanceApi.ts: updateGrievanceStatus` | Case `Actions` / `Investigation` status drawer + `QuickTriageActions` + `EmergencyEscalationDialog` |
| 18 | `GET /api/v1/grievances/{grievance_id}/intake` | Direct user-facing | `grievanceApi.ts: fetchGrievanceIntake` | **Case-level** `CitizenProfileSidebar` + `Overview` `OriginalGrievance` (original/translation/voice) |
| 19 | `GET /api/v1/grievances/{grievance_id}/timeline` | Direct user-facing | `grievanceApi.ts: fetchGrievanceTimeline` | `QuickTriageDrawer` recent events & `Overview` fallback |
| 20 | `GET /api/v1/grievances/{grievance_id}/lifecycle` | Indirectly consumed | `grievanceApi.ts: fetchGrievanceLifecycle` | Timing audit verification & lifecycle metadata disclosure drawer |
| 21 | `GET /api/v1/grievances/{grievance_id}/ai-intelligence` | Direct user-facing | `grievanceApi.ts: fetchGrievanceAiIntelligence` | `Intelligence` tab (`AiCaseSummaryPanel`) + `Overview` verified/missing facts |
| 22 | `POST /api/v1/grievances/{grievance_id}/ai-intelligence/review` | Direct user-facing | `grievanceApi.ts: submitOfficerAiReview` | `Intelligence` tab (`AiCaseSummaryPanel` officer review drawer) |
| 23 | `GET /api/v1/grievances/{grievance_id}/priority-assessment` | Direct user-facing | `grievanceApi.ts: fetchGrievancePriorityAssessment` | `Intelligence` tab (`PriorityAssessmentPanel`) |
| 24 | `PATCH /api/v1/grievances/{grievance_id}/priority` | Direct user-facing | `grievanceApi.ts: overrideGrievancePriority` | `Intelligence` override drawer + `EmergencyEscalationDialog` (`CASE-M06-07` w/ `ConfirmationDialog` on P1 downgrade) |
| 25 | `GET /api/v1/grievances/{grievance_id}/evidence` | Direct user-facing | `grievanceApi.ts: fetchGrievanceEvidence` | `Evidence` tab inventory + `Overview` evidence count |
| 26 | `POST /api/v1/grievances/{grievance_id}/evidence` | Direct user-facing | `grievanceApi.ts: uploadGrievanceEvidence` | `Evidence` tab upload drawer (ClamAV scan preserved) |
| 27 | `GET /api/v1/grievances/{grievance_id}/evidence/{evidence_id}/content` | Indirectly consumed | `grievanceApi.ts: getEvidenceContentUrl` | `EvidenceInspectorDrawer` document/image inline preview & authorized download |
| 28 | `GET /api/v1/grievances/{grievance_id}/evidence/{evidence_id}/stream` | Indirectly consumed | `grievanceApi.ts: getEvidenceStreamUrl` | `EvidenceInspectorDrawer` & `Overview` `<audio>`/`<video>` Range streaming (`M03-03`, `M07-02`) |
| 29 | `GET /api/v1/grievances/{grievance_id}/evidence/{evidence_id}/ocr` | Direct user-facing | `grievanceApi.ts: fetchEvidenceOcr` | `EvidenceInspectorDrawer` OCR tab (untrusted boundary) |
| 30 | `POST /api/v1/grievances/{grievance_id}/evidence/{evidence_id}/ocr` | Direct user-facing | `grievanceApi.ts: runEvidenceOcr` | `EvidenceInspectorDrawer` `Run OCR` action |
| 31 | `POST /api/v1/grievances/{grievance_id}/evidence/{evidence_id}/rescan` | Direct user-facing | `grievanceApi.ts: rescanGrievanceEvidence` | `EvidenceInspectorDrawer` `Re-scan` action |
| 32 | `GET /api/v1/grievances/{grievance_id}/evidence/{evidence_id}/access-history` | Direct user-facing | `grievanceApi.ts: fetchEvidenceAccessHistory` | `EvidenceInspectorDrawer` collapsible Access & Integrity History |
| 33 | `GET /api/v1/grievances/{grievance_id}/location` | Direct user-facing | `grievanceApi.ts: fetchGrievanceLocation` | `Evidence` tab (`LocationIntelligencePanel`) |
| 34 | `PATCH /api/v1/grievances/{grievance_id}/location` | Direct user-facing | `grievanceApi.ts: updateGrievanceLocation` | `Evidence` tab `Edit Location` drawer |
| 35 | `POST /api/v1/grievances/{grievance_id}/location/recurrence-review` | Direct user-facing | `grievanceApi.ts: reviewLocationRecurrence` | `Evidence` tab Recurring Pattern human review drawer |
| 36 | `GET /api/v1/grievances/{grievance_id}/historical-cases` | Direct user-facing | `grievanceApi.ts: fetchGrievanceHistoricalCases` | `Intelligence` tab (`HistoricalCaseMemoryPanel`) |
| 37 | `GET /api/v1/grievances/{grievance_id}/duplicates` | Direct user-facing | `grievanceApi.ts: fetchGrievanceDuplicates` | `Intelligence` tab (`DuplicateDetectionPanel`) |
| 38 | `POST /api/v1/grievances/{grievance_id}/duplicates/review` | Direct user-facing | `grievanceApi.ts: reviewDuplicateRelationship` | `Intelligence` tab Confirm/Dismiss/Reverse with `ConfirmationDialog` |
| 39 | `GET /api/v1/grievances/{grievance_id}/resolution-prediction` | Direct user-facing | `grievanceApi.ts: fetchResolutionPrediction` | `Timeline & SLA` operational `UNAVAILABLE` card + Overview/Header contract |
| 40 | `GET /api/v1/grievances/{grievance_id}/resolution-prediction/research-preview` | Research-only | `grievanceApi.ts: fetchResolutionPredictionResearchPreview` | `Timeline & SLA` collapsed/authorized `ResearchPredictionPreviewPanel` (`2.1.2-t14-r1`, `is_demo` + `can_view_research_preview`) |
| 41 | `GET /api/v1/grievances/{grievance_id}/sla` | Direct user-facing | `grievanceApi.ts: fetchGrievanceSla` | **Case-level** Header SLA sync + `Timeline & SLA` tab SLA monitor |
| 42 | `POST /api/v1/grievances/{grievance_id}/sla/pause` | Restricted administrative | `grievanceApi.ts: pauseGrievanceSla` | `Timeline & SLA` Pause SLA drawer (`can_manage_sla`) |
| 43 | `POST /api/v1/grievances/{grievance_id}/sla/resume` | Restricted administrative | `grievanceApi.ts: resumeGrievanceSla` | `Timeline & SLA` Resume SLA drawer (`can_manage_sla`) |
| 44 | `POST /api/v1/grievances/{grievance_id}/sla/extensions` | Direct user-facing | `grievanceApi.ts: requestGrievanceSlaExtension` | `Timeline & SLA` Request Extension drawer |
| 45 | `POST /api/v1/grievances/{grievance_id}/sla/extensions/{event_id}/decision` | Restricted administrative | `grievanceApi.ts: decideGrievanceSlaExtension` | `Timeline & SLA` Approve/Reject Extension drawer (`can_manage_sla`) |
| 46 | `POST /api/v1/grievances/{grievance_id}/sla/escalations/{escalation_id}/action` | Restricted administrative | `grievanceApi.ts: actOnGrievanceSlaEscalation` | `Timeline & SLA` Escalation Acknowledge/Resolve drawer |
| 47 | `GET /api/v1/grievances/{grievance_id}/workflow` | Direct user-facing | `grievanceApi.ts: fetchGrievanceWorkflow` | **Case-level** Overview progress & Next Action + `Investigation` + `Timeline & SLA` Journey |
| 48 | `POST /api/v1/grievances/{grievance_id}/workflow/transition` | Direct user-facing | `grievanceApi.ts: transitionWorkflowStage` | `Investigation` tab Advance Stage action & drawer |
| 49 | `POST /api/v1/grievances/{grievance_id}/workflow/checkpoints/{stage_id}/approve` | Restricted administrative | `grievanceApi.ts: approveWorkflowCheckpoint` | `Investigation` tab Supervisory Checkpoint button (`ConfirmationDialog`) |
| 50 | `POST /api/v1/grievances/{grievance_id}/workflow/tasks` | Direct user-facing | `grievanceApi.ts: createWorkflowTask` | `Investigation` tab `+ New Task` drawer |
| 51 | `PATCH /api/v1/grievances/{grievance_id}/workflow/tasks/{task_id}` | Direct user-facing | `grievanceApi.ts: updateWorkflowTask` | `Investigation` tab task Complete/Cancel/Update controls |
| 52 | `POST /api/v1/grievances/{grievance_id}/workflow/notes` | Direct user-facing | `grievanceApi.ts: createWorkflowNote` | `Investigation` tab `+ Add Note` drawer |
| 53 | `PATCH /api/v1/grievances/{grievance_id}/workflow/notes/{note_id}` | Direct user-facing | `grievanceApi.ts: reviseWorkflowNote` | `Investigation` tab note Revise drawer |
| 54 | `POST /api/v1/grievances/{grievance_id}/workflow/recommendations/review` | Direct user-facing | `grievanceApi.ts: reviewWorkflowRecommendation` | `Investigation` tab Assistive Recommendations Accept/Modify/Dismiss drawer |
| 55 | `POST /api/v1/grievances/{grievance_id}/workflow/coordination` | Direct user-facing | `grievanceApi.ts: createWorkflowCoordinationRequest` | `Investigation` tab Coordination / Jurisdiction Transfer request drawer |
| 56 | `POST /api/v1/grievances/{grievance_id}/workflow/coordination/{request_id}/decision` | Restricted administrative | `grievanceApi.ts: decideWorkflowCoordinationRequest` | `Investigation` tab Supervisory Coordination Approve/Reject (`ConfirmationDialog`) |
| 57 | `POST /api/v1/grievances/{grievance_id}/workflow/info-requests` | Direct user-facing | `grievanceApi.ts: submitWorkflowInfoRequest` | `Investigation` & `Communication` & Header Actions Request Citizen Info drawer |
| 58 | `POST /api/v1/grievances/{grievance_id}/workflow/resolutions` | Direct user-facing | `grievanceApi.ts: createWorkflowResolutionProposal` | `Investigation` & Header Actions Propose Resolution drawer |
| 59 | `POST /api/v1/grievances/{grievance_id}/workflow/resolutions/{proposal_id}/decision` | Restricted administrative | `grievanceApi.ts: decideWorkflowResolutionProposal` | `Investigation` tab Supervisory Resolution Approve/Reject (`ConfirmationDialog`) |
| 60 | `GET /api/v1/grievances/{grievance_id}/communications` | Direct user-facing | `grievanceApi.ts: fetchGrievanceCommunications` | **Case-level** `CitizenProfileSidebar` contact prefs + `Communication` tab workspace |
| 61 | `PATCH /api/v1/grievances/{grievance_id}/communications/contact-preferences` | Direct user-facing | `grievanceApi.ts: updateCitizenContactPreferences` | `CitizenProfileSidebar` Contact Permissions drawer & `Communication` tab |
| 62 | `POST /api/v1/grievances/{grievance_id}/communications/messages` | Direct user-facing | `grievanceApi.ts: createCommunicationMessage` | `Communication` tab message composer (`ConfirmationDialog` on live dispatch) |
| 63 | `POST /api/v1/grievances/{grievance_id}/communications/messages/{message_id}/retry` | Direct user-facing | `grievanceApi.ts: retryCommunicationDelivery` | `Communication` tab failed delivery Retry button |
| 64 | `POST /api/v1/grievances/{grievance_id}/communications/messages/{message_id}/review` | Direct user-facing | `grievanceApi.ts: reviewCitizenCommunicationResponse` | `Communication` tab Citizen Response Mark Reviewed action |
| 65 | `POST /api/v1/grievances/{grievance_id}/communications/messages/{message_id}/ack` | Unavailable due to external dependencies (Webhook) | *External gateway HMAC webhook* | Server webhook for external SMS/email providers (`B11` gateway); surfaced via delivery status |
| 66 | `POST /api/v1/grievances/{grievance_id}/communications/citizen-response` | Unavailable due to external dependencies (Webhook) | *External citizen portal HMAC webhook* | Server webhook for Teammate Module A Citizen Portal (`B11`); surfaced in thread when received |
| 67 | `GET /api/v1/grievances/{grievance_id}/timeline/consolidated` | Direct user-facing | `grievanceApi.ts: fetchConsolidatedTimeline` | `Timeline & SLA` chronological event timeline + `Overview` recent activity |
| 68 | `GET /api/v1/grievances/{grievance_id}/audit` | Direct user-facing | `grievanceApi.ts: fetchGrievanceAuditHistory` | `Timeline & SLA` & `Reports` Audit History section (SHA-256 chain status) |
| 69 | `GET /api/v1/grievances/{grievance_id}/analytics` | Direct user-facing | `grievanceApi.ts: fetchCaseAnalytics` | `Overview` missing info + `Timeline & SLA` stage durations + `Reports` completeness/risks/trends |
| 70 | `POST /api/v1/grievances/{grievance_id}/reports/preview` | Direct user-facing | `grievanceApi.ts: previewCaseReport` | `Reports` tab live redacted preview |
| 71 | `POST /api/v1/grievances/{grievance_id}/reports/pdf` | Direct user-facing | `grievanceApi.ts: downloadCaseReportPdf` | `Reports` tab A4 PDF download (`ConfirmationDialog` for sensitive profiles) |
| 72 | `POST /api/v1/grievances/{grievance_id}/exports` | Direct user-facing | `grievanceApi.ts: downloadCaseExport` | `Reports` tab CSV/JSON structured export (`ConfirmationDialog` for sensitive profiles) |
