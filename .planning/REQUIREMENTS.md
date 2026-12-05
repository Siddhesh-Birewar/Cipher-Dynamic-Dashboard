# Requirements: CIPHER Dynamic Dashboard

**Defined:** 2026-12-04
**Core Value:** Enable authorized officials to inspect, triage, investigate, and resolve multi-domain grievances with strict server-side access control, schema-driven UI adaptability, and honest, human-verified AI assistance.

> [!NOTE]
> This file is the **single authoritative requirement ID registry** for CIPHER. Summary architecture and prerequisite recommendations live in [docs/dashboard-requirements.md](../docs/dashboard-requirements.md).
> **Calculated Counts:**
> - **Individual Case Intelligence Dashboard (M01–M22):** **142** approved features across **22** modules
> - **Shared Foundation (`FOUND-01`–`FOUND-21`):** **21** approved requirements
> - **Administrator Dashboard (`ADMIN-01`–`ADMIN-07`):** **7** approved capabilities
> - **Total Approved Scope:** **170** requirements (`142 + 21 + 7`)
> - **Proposed Engineering Requirements (`PROP-01`–`PROP-15`):** **15** items (**Pending Approval** — not counted in approved scope)

---

## 1. Approved Individual Case Intelligence Dashboard Requirements (M01–M22: 142 Features)

### M01 — Case Header (8 features)
- [x] **CASE-M01-01**: Display unique grievance ID (and tracking code)
- [x] **CASE-M01-02**: Display case title and short description
- [x] **CASE-M01-03**: Display domain and subdomain
- [x] **CASE-M01-04**: Display current grievance status
- [x] **CASE-M01-05**: Display priority and severity
- [x] **CASE-M01-06**: Display registration date and time
- [x] **CASE-M01-07**: Display assigned department and officer
- [x] **CASE-M01-08**: Display emergency indicator

### M02 — Complainant Information (6 features)
- [x] **CASE-M02-01**: Display citizen name or anonymized identity
- [x] **CASE-M02-02**: Display contact information with permission controls
- [x] **CASE-M02-03**: Display preferred language
- [x] **CASE-M02-04**: Display location and jurisdiction
- [ ] **CASE-M02-05**: Display communication history
- [x] **CASE-M02-06**: Enforce sensitive information masking

### M03 — Original Grievance (6 features)
- [x] **CASE-M03-01**: Display original complaint text
- [x] **CASE-M03-02**: Display translated complaint
- [ ] **CASE-M03-03**: Play/access original voice recording, if available
- [x] **CASE-M03-04**: Display voice transcription
- [x] **CASE-M03-05**: Display complaint source or submission channel
- [x] **CASE-M03-06**: Display original submission timestamp

### M04 — AI-Generated Case Summary (6 features)
- [ ] **CASE-M04-01**: Display short case overview
- [ ] **CASE-M04-02**: Display important facts extracted from the complaint
- [ ] **CASE-M04-03**: Display key entities and events
- [ ] **CASE-M04-04**: Display missing information identification
- [ ] **CASE-M04-05**: Display AI classification confidence
- [ ] **CASE-M04-06**: Support officer correction of AI-generated information

### M05 — Dynamic Domain-Specific Information (6 features)
- [x] **CASE-M05-01**: Automatic selection of case fields based on domain
- [x] **CASE-M05-02**: Render category-specific information cards
- [x] **CASE-M05-03**: Render conditional fields based on case details
- [x] **CASE-M05-04**: Distinguish required and optional information
- [x] **CASE-M05-05**: Enforce domain-specific input validation
- [x] **CASE-M05-06**: Support unknown or ambiguous classifications (generic fallback)

### M06 — Priority and Severity Intelligence (7 features)
- [x] **CASE-M06-01**: Display priority level
- [x] **CASE-M06-02**: Display severity assessment
- [ ] **CASE-M06-03**: Display urgency assessment
- [ ] **CASE-M06-04**: Display affected population assessment
- [ ] **CASE-M06-05**: Display explanation of priority assignment
- [ ] **CASE-M06-06**: Support authorized manual priority override
- [ ] **CASE-M06-07**: Support emergency escalation

### M07 — Evidence Management (7 features)
- [ ] **CASE-M07-01**: Manage document and image attachments
- [ ] **CASE-M07-02**: Manage audio and video attachments
- [ ] **CASE-M07-03**: Provide authorized evidence preview
- [ ] **CASE-M07-04**: Support authorized evidence upload
- [ ] **CASE-M07-05**: Integrate OCR-extracted text
- [ ] **CASE-M07-06**: Display evidence metadata and timestamps
- [ ] **CASE-M07-07**: Enforce access restrictions and track evidence history

### M08 — Location Intelligence (6 features)
- [ ] **CASE-M08-01**: Display incident location
- [ ] **CASE-M08-02**: Display geographic coordinates when available
- [ ] **CASE-M08-03**: Display jurisdiction identification
- [ ] **CASE-M08-04**: Render interactive map when applicable
- [ ] **CASE-M08-05**: Display nearby related incidents when authorized
- [ ] **CASE-M08-06**: Support location-based recurring incident detection

### M09 — Historical Case Memory (7 features)
- [ ] **CASE-M09-01**: Retrieve similar historical grievances
- [ ] **CASE-M09-02**: Display semantic similarity indicators
- [ ] **CASE-M09-03**: Display verified historical resolutions where available
- [ ] **CASE-M09-04**: Display relevant investigation precedents
- [ ] **CASE-M09-05**: Support side-by-side case comparison
- [ ] **CASE-M09-06**: Provide historical case retrieval filters
- [ ] **CASE-M09-07**: Link references to original case records (when authorized)

### M10 — Duplicate and Related Case Detection (6 features)
- [ ] **CASE-M10-01**: Flag potential duplicate complaints
- [ ] **CASE-M10-02**: Identify related incidents
- [ ] **CASE-M10-03**: Support semantic, temporal and geographic matching
- [ ] **CASE-M10-04**: Require human confirmation of duplicates
- [ ] **CASE-M10-05**: Link related grievances
- [ ] **CASE-M10-06**: Preserve original grievance records

### M11 — Resolution Time Prediction (6 features)
- [ ] **CASE-M11-01**: Display estimated resolution time
- [ ] **CASE-M11-02**: Display prediction range and uncertainty
- [ ] **CASE-M11-03**: Display factors affecting predicted duration
- [ ] **CASE-M11-04**: Update predictions as case progresses
- [ ] **CASE-M11-05**: Compare with similar resolved cases
- [ ] **CASE-M11-06**: Display prediction model availability indicator (honest unavailable state)

### M12 — SLA Monitoring (7 features)
- [ ] **CASE-M12-01**: Display applicable service-level deadline
- [ ] **CASE-M12-02**: Display time remaining before deadline
- [ ] **CASE-M12-03**: Display overdue indicator
- [ ] **CASE-M12-04**: Display SLA breach risk
- [ ] **CASE-M12-05**: Display stage-specific deadlines where applicable
- [ ] **CASE-M12-06**: Surface escalation alerts
- [ ] **CASE-M12-07**: Track authorized deadline extension history

### M13 — Dynamic Workflow (6 features)
- [ ] **CASE-M13-01**: Render category-specific processing stages
- [ ] **CASE-M13-02**: Display case progress indicator
- [ ] **CASE-M13-03**: Display completed and pending tasks
- [ ] **CASE-M13-04**: Evaluate conditional workflow steps
- [ ] **CASE-M13-05**: Enforce officer approval checkpoints
- [ ] **CASE-M13-06**: Suggest next recommended workflow action

### M14 — AI Action Recommendations (7 features)
- [ ] **CASE-M14-01**: Suggest investigation steps
- [ ] **CASE-M14-02**: Suggest missing evidence to collect
- [ ] **CASE-M14-03**: Recommend departmental coordination
- [ ] **CASE-M14-04**: Surface relevant authorized resources
- [ ] **CASE-M14-05**: Display explanation behind recommendations
- [ ] **CASE-M14-06**: Allow officer to accept, modify or dismiss suggestions
- [ ] **CASE-M14-07**: Prevent unauthorized autonomous actions

### M15 — Department and Officer Assignment (6 features)
- [ ] **CASE-M15-01**: Display and update responsible department
- [ ] **CASE-M15-02**: Display and update assigned officer
- [ ] **CASE-M15-03**: Display assignment history
- [ ] **CASE-M15-04**: Support reassignment request
- [ ] **CASE-M15-05**: Support interdepartmental coordination
- [ ] **CASE-M15-06**: Support authorized transfer of jurisdiction

### M16 — Case Actions (7 features)
- [ ] **CASE-M16-01**: Update case status
- [ ] **CASE-M16-02**: Request additional information
- [ ] **CASE-M16-03**: Add investigation notes
- [ ] **CASE-M16-04**: Assign or escalate case
- [ ] **CASE-M16-05**: Submit resolution proposal
- [ ] **CASE-M16-06**: Resolve or close case with authorization
- [ ] **CASE-M16-07**: Reopen disputed grievance

### M17 — Citizen Communication (6 features)
- [ ] **CASE-M17-01**: Request additional documents from citizen
- [ ] **CASE-M17-02**: Send authorized status updates
- [ ] **CASE-M17-03**: Display communication history
- [ ] **CASE-M17-04**: Provide multilingual message templates
- [ ] **CASE-M17-05**: Track citizen responses
- [ ] **CASE-M17-06**: Track resolution confirmation or dispute

### M18 — Case Timeline and Activity (8 features)
- [ ] **CASE-M18-01**: Record registration event
- [ ] **CASE-M18-02**: Record classification event
- [ ] **CASE-M18-03**: Record priority changes
- [ ] **CASE-M18-04**: Record officer assignments
- [ ] **CASE-M18-05**: Record evidence additions
- [ ] **CASE-M18-06**: Record status changes
- [ ] **CASE-M18-07**: Record communication events
- [ ] **CASE-M18-08**: Record resolution and reopening history

### M19 — Audit and Accountability (6 features)
- [ ] **CASE-M19-01**: Maintain human action logs
- [ ] **CASE-M19-02**: Maintain AI recommendation logs
- [ ] **CASE-M19-03**: Record previous and updated field values
- [ ] **CASE-M19-04**: Record action timestamps and actor identity
- [ ] **CASE-M19-05**: Require and record reason for sensitive overrides
- [ ] **CASE-M19-06**: Enforce tamper-resistant (append-only) audit design

### M20 — Case Analytics (5 features)
- [ ] **CASE-M20-01**: Display case completeness indicator
- [ ] **CASE-M20-02**: Display time spent in each processing stage
- [ ] **CASE-M20-03**: Display case risk indicators
- [ ] **CASE-M20-04**: Display related grievance trends where applicable
- [ ] **CASE-M20-05**: Display progress towards resolution

### M21 — Reports and Export (5 features)
- [ ] **CASE-M21-01**: Generate case summary report
- [ ] **CASE-M21-02**: Generate authorized PDF export
- [ ] **CASE-M21-03**: Generate investigation history report
- [ ] **CASE-M21-04**: Generate evidence inventory
- [ ] **CASE-M21-05**: Enforce sensitive data redaction for exports

### M22 — Security and User Experience (8 features)
- [x] **CASE-M22-01**: Enforce role-based feature visibility
- [x] **CASE-M22-02**: Enforce server-side case authorization
- [x] **CASE-M22-03**: Provide responsive interface
- [x] **CASE-M22-04**: Provide loading and empty states
- [ ] **CASE-M22-05**: Provide error handling and retry
- [x] **CASE-M22-06**: Ensure keyboard accessibility
- [ ] **CASE-M22-07**: Require confirmation for sensitive actions
- [ ] **CASE-M22-08**: Protect against unsaved changes

---

## 2. Approved Shared Foundation Requirements (21 Requirements)

- [x] **FOUND-01**: Shared frontend and backend project structure
- [x] **FOUND-02**: Common design tokens and reusable UI components
- [x] **FOUND-03**: Shared navigation and layouts
- [ ] **FOUND-04**: Administrator authentication *(In Progress: isolated dev cookie+CSRF auth & fail-closed prod boundary complete in D04; production OIDC/JWT pending)*
- [ ] **FOUND-05**: Domain and department-based authorization *(In Progress: RBAC+ABAC policy & restricted `404` masking pushed down to PostgreSQL SQL queries in D05; production identity claims pending)*
- [x] **FOUND-06**: Protected routes
- [x] **FOUND-07**: Shared grievance schemas
- [x] **FOUND-08**: Common priority and status definitions
- [x] **FOUND-09**: Common grievance lifecycle
- [x] **FOUND-10**: Shared API contracts
- [x] **FOUND-11**: Mock services using explicitly fictional fixtures
- [ ] **FOUND-12**: Shared database schema *(In Progress: `D05` promotes 6 core PostgreSQL+JSONB tables & Alembic `0002`; remaining D07/D08 domain tables deferred)*
- [x] **FOUND-13**: Database migration discipline
- [x] **FOUND-14**: Shared TypeScript API types
- [x] **FOUND-15**: Centralized API client
- [x] **FOUND-16**: Centralized error handling
- [x] **FOUND-17**: Structured logging
- [x] **FOUND-18**: Automated testing
- [x] **FOUND-19**: Installation and contribution documentation
- [x] **FOUND-20**: Return navigation preserving queue filters
- [ ] **FOUND-21**: Synchronization of grievance changes across both dashboards *(Foundation Available / In Progress: shared TanStack Query cache invalidation + persisted PG writes complete; SSE push stream deferred to `D08`)*

---

## 3. Approved Administrator Dashboard Capabilities (7 Capabilities)

- [ ] **ADMIN-01**: Department-level grievance queues
- [ ] **ADMIN-02**: Multi-criteria queue filtering (preserving filters across navigation)
- [ ] **ADMIN-03**: Emergency highlighting
- [ ] **ADMIN-04**: Officer and department assignments
- [ ] **ADMIN-05**: Department and workspace analytics
- [ ] **ADMIN-06**: SLA monitoring across queues
- [ ] **ADMIN-07**: Case navigation to Individual Case Intelligence Dashboard

---

## 4. Proposed Engineering Requirements — PENDING APPROVAL (15 Items)

> [!IMPORTANT]
> None of the items below are approved yet. They are tracked separately pending user sign-off. See [docs/dashboard-requirements.md](../docs/dashboard-requirements.md) for prerequisite rationale.

| ID | Proposed Requirement | Approval Status | Recommended Mandatory Prerequisite? |
|---|---|---|---|
| **PROP-01** | Configuration versioning | Pending Approval | Yes (Engineering — prevents config drift across live cases) |
| **PROP-02** | Concurrent editing protection | Pending Approval | Yes (Safety/Integrity — optimistic locking avoids lost updates) |
| **PROP-03** | Draft autosaving | Pending Approval | Recommended UX |
| **PROP-04** | AI output provenance | Pending Approval | Yes (Safety — required for accountability & M19 audit) |
| **PROP-05** | Graceful AI service degradation | Pending Approval | Yes (Engineering — dashboards must work when AI is offline) |
| **PROP-06** | Evidence integrity verification | Pending Approval | Yes (Security — SHA-256 chain of custody) |
| **PROP-07** | Data retention and deletion policies | Pending Approval | Recommended Compliance |
| **PROP-08** | Secure file upload validation | Pending Approval | Yes (Security — MIME/size/scan gate before preview) |
| **PROP-09** | Idempotent case actions | Pending Approval | Yes (Integrity — prevents duplicate transitions/notifications) |
| **PROP-10** | Generic fallback dashboard | Pending Approval | Yes (Engineering — satisfies `CASE-M05-06` for unknown domains) |
| **PROP-11** | Reclassification handling | Pending Approval | Yes (Engineering — re-evaluates fields/workflow/SLA on domain change) |
| **PROP-12** | Timezone management | Pending Approval | Yes (Engineering — UTC storage + IST/local display for SLAs) |
| **PROP-13** | Accessibility validation | Pending Approval | Recommended Quality Gate |
| **PROP-14** | Database backup and recovery | Pending Approval | Recommended Operations |
| **PROP-15** | Demo and production separation | Pending Approval | Yes (Security — isolates fictional fixtures & mock auth) |

---

## 5. Requirement-to-Phase & Requirement-to-Test Traceability

| Requirement Range | Count | Target Phase(s) | Target Test / Verification Suite | Current Status |
|---|---|---|---|---|
| `FOUND-01`, `FOUND-13`, `FOUND-16`, `FOUND-17`, `FOUND-18`, `FOUND-19` | 6 | `D03` | `backend/tests/test_foundation.py`, `test_database_and_migrations.py`, `frontend/tests/api-client-and-health.test.tsx`, `.github/workflows/ci.yml` | Complete (`D03`) |
| `FOUND-12` | 1 | `D03` (baseline), `D05` (core PG), `D07`/`D08` (extensions) | `backend/alembic/versions/0002_core_grievance_persistence.py`, `backend/tests/test_postgres_persistence.py` | In Progress (`D05` 6 core tables active; D07/D08 extensions deferred) |
| `FOUND-02` | 1 | `D02` | `frontend/tests/grievance-badges.test.tsx`, `states-and-cards.test.tsx`, `navigation-and-dialogs.test.tsx` | Complete (`D02`) |
| `FOUND-03`, `FOUND-06`, `FOUND-11`, `FOUND-15`, `FOUND-20` | 5 | `D04` | `backend/tests/test_auth_and_authz.py`, `backend/tests/test_grievance_api.py`, `frontend/tests/auth-and-dashboards.test.tsx` | Complete (`D04`) |
| `FOUND-04`, `FOUND-05` | 2 | `D04` (dev auth + mock policy), `D05` (DB SQL pushdown), `D08` (prod OIDC) | `backend/tests/test_auth_and_authz.py`, `backend/tests/test_postgres_persistence.py`, `frontend/tests/auth-and-dashboards.test.tsx` | In Progress (`D04`+`D05` dev/PG policy complete; prod OIDC deferred) |
| `FOUND-07`, `FOUND-08`, `FOUND-09`, `FOUND-10`, `FOUND-14` | 5 | `D05` | `backend/tests/test_config_engine.py`, `backend/tests/test_postgres_persistence.py`, `scripts/generate_api_types.sh` | Complete (`D05`) |
| `FOUND-01`..`21`, `CASE-M05-01`..`06`, `CASE-M22-01`..`04`, `CASE-M22-06` (`D01`–`D06` Acceptance) | 28 | `D06` | `backend/tests/test_d06_acceptance.py`, `frontend/tests/d06-acceptance.test.tsx`, `shared/test-vectors/condition-evaluator-parity.json`, isolated fresh install, live browser Scenarios 1–14 | Audited: `24` Fully Implemented, `3` Foundation Available (`FOUND-04`, `FOUND-05`, `FOUND-12`), `1` Deferred/Partial (`FOUND-21` SSE) |
| `ADMIN-01`..`ADMIN-07` | 7 | `D07-A` | `tests/frontend/admin-dashboard.test.tsx`, `tests/e2e/admin-queue.spec.ts` | Deferred (`D07-A`; basic shell queue active at `/dashboard/admin`, full filtering/assignments/analytics/SLA monitors pending `D07-A`) |
| `CASE-M05-01`..`CASE-M05-06` | 6 | `D05`–`D06` | `frontend/tests/dynamic-engine.test.tsx`, `frontend/tests/d06-acceptance.test.tsx`, `backend/tests/test_config_engine.py`, `backend/tests/test_d06_acceptance.py` | Complete (`D05` + `D06` Scenario G & parity verified) |
| `CASE-M22-03`, `CASE-M22-04`, `CASE-M22-06` | 3 | `D02` + `D06` | `frontend/tests/states-and-cards.test.tsx`, `navigation-and-dialogs.test.tsx`, `d06-acceptance.test.tsx` (`axe-core`) | Complete (`D02` + `D06` responsive & structural audit) |
| `CASE-M22-01`, `CASE-M22-02` | 2 | `D04` | `backend/tests/test_auth_and_authz.py`, `backend/tests/test_grievance_api.py`, `frontend/tests/auth-and-dashboards.test.tsx` | Complete (`D04`) |
| `CASE-M01-01`..`08`, `M02-01`..`06`, `M03-01`..`06`, `M04-01`..`06`, `M06-01`..`07`, `M12-01`..`07`, `M13-01`..`06`, `M15-01`..`06`, `M16-01`..`07`, `M17-01`..`06`, `M18-01`..`08`, `M19-01`..`06`, `M22-05`, `M22-07`, `M22-08` | 83 | `D07-B` | `tests/frontend/case-dashboard/*.test.tsx`, `tests/backend/test_case_workflows.py`, `tests/e2e/case-intel.spec.ts` | Pending (`D07-B`; basic header/timeline/workflow/SLA shell placeholders only) |
| `CASE-M07-01`..`07`, `M08-01`..`06`, `M09-01`..`07`, `M10-01`..`06`, `M11-01`..`06`, `M14-01`..`07`, `M20-01`..`05`, `M21-01`..`05` | 48 | `D08` (prediction also `T13`) | `tests/backend/test_evidence.py`, `test_intelligence.py`, `test_exports.py`, `test_prediction_api.py`, `tests/e2e/case-advanced.spec.ts` | Pending (`D08`; `CASE_WIDGET_*` placeholder cards & honest `UNAVAILABLE` prediction contract active) |

**D06 Maturity Breakdown Across All 170 Approved + 15 Proposed Requirements:**
- **Fully Implemented (`28`)**: `17` `FOUND-*` (`01`–`03`, `06`–`11`, `13`–`20`) + `6` `CASE-M05-01`..`06` + `5` `CASE-M22-01`..`04`, `06`.
- **Partially Implemented / Foundation Available (`4`)**: `FOUND-04` (dev auth complete, prod OIDC deferred), `FOUND-05` (PG/dev RBAC+ABAC complete, prod OIDC claims deferred), `FOUND-12` (`6` core tables complete, `20` deferred), `FOUND-21` (query cache sync complete, SSE stream deferred).
- **Placeholder Only / Deferred (`138`)**: `ADMIN-01`–`07` (`7`) + `131` remaining `CASE-*` (`M01`–`M04`, `M06`–`M21`, `M22-05/07/08`).
- **Pending Approval (`15`)**: `PROP-01`–`PROP-15` (unchanged).
- **Unmapped approved requirements:** **0**

---
*Requirements defined: 2026-12-04*
*Last updated: 2026-12-05 after D06 foundation acceptance audit*
