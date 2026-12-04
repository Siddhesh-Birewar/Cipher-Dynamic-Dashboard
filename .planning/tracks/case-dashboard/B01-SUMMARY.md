# B01 Completion Summary — Case Header, Complainant Information & Original Grievance

**Branch:** `feature/case-dashboard`
**Base Tag / Commit:** `v0.1.0-foundation` / `0d61a7cf236a7e86fde0cb75ad89ae399ab6b147` (CIPHER CI Run `#10` `47405124886` verified `success`)
**B01 Overall Status:** **PARTIAL** *(Independent frontend slice implemented and verified; backend intake endpoint & Alembic schema extension paused at Shared Contract Coordination Approval checkpoint — see [B01-SHARED-CONTRACT-PROPOSAL.md](./B01-SHARED-CONTRACT-PROPOSAL.md))*

---

## 1. Requirement Delivery Status (`19` Target Requirements)

- **Completed (`11`):**
  - **M01 (`CASE-M01-01`..`08`):** Unique grievance ID/tracking code, title + short description, domain + subdomain, current status, priority + severity, dual local/UTC registration & update timestamps, department + officer assignment (with honest `Unassigned` state), and active/standard emergency indicator.
  - **M02 (`CASE-M02-04`):** Location and jurisdiction display with explicit coarse-privacy scope indicator on restricted records.
  - **M03 (`CASE-M03-05`, `CASE-M03-06`):** Submission intake channel and dual local/UTC original submission timestamp.
- **Partial — UI Ready / Backend Shared Contract Pending (`7`):**
  - **M02 (`CASE-M02-01`, `02`, `03` via UI unavailable, `06`):** `ComplainantInformation` renders anonymized citizen references, server-masked contact placeholders (`SensitiveDataPlaceholder`) without unrestricted reveal buttons, and optional authorized projection slots cleanly while awaiting approved `/api/v1/grievances/{grievance_id}/intake` (`M02-03` preferred language currently renders honest unavailable state).
  - **M03 (`CASE-M03-01`, `02`, `03`, `04`):** `OriginalGrievance` renders immutable summary projection narrative (`M03-01`), accessible `Original` / `Translation` / `Side-by-Side` switcher when translation metadata arrives (`M03-02`), gated `<audio>` playback only when authorized stream URL exists (`M03-03`), voice transcript view (`M03-04`), and honest unavailable notices whenever backend data or media infrastructure is absent.
- **Deferred Beyond B01 (`1` target + underlying audio service):**
  - `CASE-M02-05` citizen communication history -> scheduled in **B08** (`Comms & Timeline`).
  - Backend intake persistence/endpoint (`grievance_intake_records`, `GET /api/v1/grievances/{id}/intake`) -> blocked at **Task 2 Shared Contract Approval Checkpoint**.
  - Audio media storage/streaming service (`CASE-M03-03` backend) -> deferred until authorized media infrastructure (`M07`/`D08`).

## 2. Implemented Case UI Components (`frontend/src/features/case-dashboard/`)

- `components/CasePersistentHeader.tsx`: Completed `M01-01`..`M01-08` header & status/assignment strip with `sr-only` heading hierarchy preservation (`h1 -> h2 -> h3`).
- `components/ComplainantInformation.tsx`: Permission-aware complainant identity, masking policy badge, jurisdiction/location, preferred language unavailable state, and B08 deferral note.
- `components/OriginalGrievance.tsx`: Immutable complaint narrative, language/channel/timestamp provenance, accessible translation toggle (when provided), honest unavailable states for missing translation/audio/transcript, and explicit B02 AI summary separation.
- `components/formatCaseDate.ts` & `components/caseIntakeTypes.ts`: Dual local timezone + UTC formatter and optional intake view-model types.
- `components/CaseTabPanels.tsx` & `CaseDetailPage.tsx`: Responsive `12`-column intake layout inside the `Overview & Intake` tab, preserving dynamic `SectionRenderer` forms, category widgets, fallback mode, and workflow actions.
