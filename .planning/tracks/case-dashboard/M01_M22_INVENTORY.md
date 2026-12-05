# CIPHER Individual Case Intelligence Dashboard — M01–M22 Implementation Inventory (B00 Audit)

**Branch:** `feature/case-dashboard` (based on `v0.1.0-foundation`)
**Total Approved Requirements:** **142** across **22** modules (`CASE-M01`–`CASE-M22`)

> [!IMPORTANT]
> Status counts strictly separate working code from placeholders (`CASE_WIDGET_EVIDENCE_VAULT`, `CASE_WIDGET_HISTORICAL_SIMILAR` and B00 tab placeholders are counted as **Placeholder** or **Not implemented**, never **Implemented**).

## 1. Summary Breakdown Across 142 Requirements

| Classification | Count | Definition |
|---|---:|---|
| **Implemented** | `50` | End-to-end implemented, verified in tests & live UI |
| **Partially implemented** | `28` | Persistent infrastructure, isolated service/security layer, validated contract, or UI slice exists; citizen submission, provider, or future workflow awaited |
| **Foundation available** | `18` | DTO, schema, lifecycle storage, provider interface, or UI primitive exists without live module workflow |
| **Placeholder** | `2` | Explicit placeholder/deferred notice rendered cleanly without backing backend/media service |
| **Not implemented** | `44` | Scheduled cleanly across `B06`–`B10` milestones |
| **Total** | **`142`** | Matches authoritative `.planning/REQUIREMENTS.md` count verbatim |

---

## 2. Per-Module Classification (`M01`–`M22`)

| Module | Req Count | Implemented | Partially Implemented | Foundation Available | Placeholder | Not Implemented | Target Milestone(s) |
|---|---:|---:|---:|---:|---:|---:|---|
| **M01 — Case Header** | 8 | 8 (`M01-01..08`) | 0 | 0 | 0 | 0 | **Done (`B01`)** |
| **M02 — Complainant Information** | 6 | 5 (`M02-01..04,06`) | 0 | 0 | 0 | 1 (`M02-05`) | **`B01` Done (`01..04,06`), `B08` (`05`)** |
| **M03 — Original Grievance** | 6 | 5 (`M03-01,02,04..06`) | 1 (`M03-03` citizen audio playback infra) | 0 | 0 | 0 | **`B01` Done (`01,02,04..06`); `B03` Range stream + `<audio>` ready (`03` stays Partial until real citizen recording stored)** |
| **M04 — AI-Generated Case Summary** | 6 | 1 (`M04-06`) | 5 (`M04-01..05` persistent/provider-dep.) | 0 | 0 | 0 | **`B02` Done (`06` review + persistent infra; `01..05` await live AI provider)** |
| **M05 — Dynamic Domain-Specific Info** | 6 | 6 (`M05-01..06`) | 0 | 0 | 0 | 0 | **Done (D05–D06, verified B02)** |
| **M06 — Priority & Severity Intelligence** | 7 | 3 (`M06-01,02,06`) | 4 (`M06-03..05` provider-dep., `07` `B07`) | 0 | 0 | 0 | **`B02` Done (`01,02,06` + persistent infra; `03..05` await policy/provider, `07` in `B07`)** |
| **M07 — Evidence Management** | 7 | 7 (`M07-01..07`) | 0 | 0 | 0 | 0 | **Done (`B03` `0005` + ClamAV + Range streaming + pypdf/GLM-OCR)** |
| **M08 — Location Intelligence** | 6 | 6 (`M08-01..06`) | 0 | 0 | 0 | 0 | **Done (`B04` `0006` + Haversine + coordinate plot + recurrence review; external tiles/geocoding disabled, B05 dupes noted)** |
| **M09 — Historical Case Memory** | 7 | 0 | 0 | 7 (`M09-01..07`) | 0 | 0 | **`B05` Checkpoint (Provider interfaces, validators & UI built; live View B RAG service & shared routes awaited)** |
| **M10 — Duplicate & Related Detection** | 6 | 0 | 0 | 6 (`M10-01..06`) | 0 | 0 | **`B05` Checkpoint (Provider interfaces, decoupled signals, human review UI & cluster design built; `0007` links & routes awaited)** |
| **M11 — Resolution Time Prediction** | 6 | 1 (`M11-06`) | 0 | 5 (`M11-01..05`) | 0 | 0 | `B06` (`D08` / `T13`) |
| **M12 — SLA Monitoring** | 7 | 0 | 3 (`M12-01..03`) | 0 | 0 | 4 (`M12-04..07`) | `B06` (D07-B) |
| **M13 — Dynamic Workflow** | 6 | 0 | 4 (`M13-01..04`) | 0 | 0 | 2 (`M13-05,06`) | `B07` (D07-B) |
| **M14 — AI Action Recommendations** | 7 | 0 | 0 | 0 | 0 | 7 (`M14-01..07`) | `B07` (D08) |
| **M15 — Department & Officer Assignment** | 6 | 0 | 2 (`M15-01,02`) | 0 | 0 | 4 (`M15-03..06`) | `B07` (D07-B) |
| **M16 — Case Actions** | 7 | 1 (`M16-01`) | 3 (`M16-02,06,07`) | 0 | 0 | 3 (`M16-03..05`) | `B07` (D07-B) |
| **M17 — Citizen Communication** | 6 | 0 | 0 | 0 | 0 | 6 (`M17-01..06`) | `B08` (D07-B) |
| **M18 — Case Timeline & Activity** | 8 | 1 (`M18-06`) | 2 (`M18-01,08`) | 0 | 0 | 5 (`M18-02..05,07`) | `B08` (D07-B) |
| **M19 — Audit & Accountability** | 6 | 1 (`M19-04`) | 2 (`M19-01,05`) | 1 (`M19-03`) | 0 | 2 (`M19-02,06`) | `B08` (D07-B) |
| **M20 — Case Analytics** | 5 | 0 | 1 (`M20-01`) | 0 | 0 | 4 (`M20-02..05`) | `B09` (D08) |
| **M21 — Reports & Export** | 5 | 0 | 0 | 0 | 0 | 5 (`M21-01..05`) | `B09` (D08) |
| **M22 — Security & UX** | 8 | 5 (`M22-01..04,06`) | 1 (`M22-05`) | 1 (`M22-07`) | 0 | 1 (`M22-08`) | `B10` (`D02`–`D08`) |

---

## 3. Existing Reusable Widgets, APIs, Schemas & Components

- **Registered Engine Widgets (`12` in `frontend/src/engine/registry/caseWidgets.tsx`):** `CASE_WIDGET_HEADER`, `CASE_WIDGET_PRIORITY_STATUS`, `CASE_WIDGET_ASSIGNMENT`, `CASE_WIDGET_ORIGINAL_SUMMARY`, `CASE_WIDGET_KEY_VALUE`, `CASE_WIDGET_SLA_STATUS`, `CASE_WIDGET_WORKFLOW_PROGRESS`, `CASE_WIDGET_TIMELINE`, `CASE_WIDGET_EVIDENCE_VAULT`, `CASE_WIDGET_PREDICTION`, `CASE_WIDGET_RESTRICTED_NOTICE`, `CASE_WIDGET_HISTORICAL_SIMILAR`.
- **Generic Dynamic Engine (`frontend/src/engine/`):** `DashboardRenderer`, `SectionRenderer`, `FieldRenderer` (`12` field types), `DynamicFormRenderer`, `WorkflowRenderer`, `WidgetRenderer`, `FeatureAvailabilityRenderer`, and `evaluateCondition`.
- **Shared UI Components (`frontend/src/shared/components/`):** `AppShell`, `PageContainer`, `PageHeader`, `SectionHeader`, `ContentGrid`, `InformationCard`, `KeyValueList`, `MetricCard`, `Tabs`/`TabsList`/`TabsTrigger`/`TabsContent`, `ConfirmationDialog`, `UnavailableState`, `ErrorState`, `LoadingSkeleton`, `EmptyState`, `PriorityBadge`, `SeverityBadge`, `StatusBadge`, `EmergencyIndicator`, `DomainBadge`, `SLAIndicator`, `PredictionAvailabilityIndicator`, `CaseReference`, `AssignmentIndicator`, `EvidenceFileCard`, `TimelineItem`, `WorkflowStep`, `ProgressIndicator`, `SensitiveDataPlaceholder`, `AIRecommendationCard`, `AuditEventCard`.
- **Implemented APIs (`shared/openapi/openapi.json`):** `GET /api/v1/grievances/{id}`, `GET /api/v1/grievances/{id}/intake`, `GET /api/v1/grievances/{id}/timeline`, `PATCH /api/v1/grievances/{id}/status`, `GET /api/v1/grievances/{id}/dashboard-definition`, `PATCH /api/v1/grievances/{id}/dynamic-fields`, `GET /api/v1/grievances/{id}/resolution-prediction`, `GET /api/v1/grievances/{id}/lifecycle`.
- **Validated Configs (`shared/configs/dashboards/cases/`):** `10` schema-v1.1.0 case configs + `widget_registry_v1_1.json` + frozen V1 taxonomy `1.0.0-frozen`.
