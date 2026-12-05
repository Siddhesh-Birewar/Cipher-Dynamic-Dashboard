# CIPHER Individual Case Intelligence Dashboard — B00–B11 Development Roadmap

**Branch:** `feature/case-dashboard` (branched from `v0.1.0-foundation`)
**Scope:** Delivery plan for `142` approved Case Intelligence features (`CASE-M01`–`CASE-M22`). This track file supplements shared [.planning/ROADMAP.md](../../ROADMAP.md) without modifying shared milestone definitions or conflicting with `feature/admin-dashboard`.

## Authoritative Phase Mapping

| Case Milestone | Title | Modules Covered | Maps To Shared Phase | Target Status |
|---|---|---|---|---|
| **B00** | Audit and Dashboard Layout | All 22 modules inventory + tabbed multi-domain shell (`Overview`, `Evidence & Location`, `AI & Intelligence`, `Workflow & Actions`, `Prediction & SLA`, `Comms & Timeline`, `Analytics & Reports`) | `D07-B` Entry | **Complete (`0d61a7c`)** |
| **B01** | Case Header, Complainant & Original Grievance | `M01` (`01..08`), `M02` (`01..04,06`), `M03` (`01,02,04..06`); `M03-03` audio playback deferred to `M07` (`B03`); `M02-05` in `B08` | `D07-B` | **Complete (`0003` + `/intake`)** |
| **B02** | AI Summary, Dynamic Fields & Priority Intelligence | `M04` (`06` + `0004` persistence; `01..05` await provider), `M05` (`01..06`), `M06` (`01,02,06`; `03..05` await provider, `07` `B07`) | `D07-B` + AI `D08` | **Complete (`0004` + APIs; AI provider `UNAVAILABLE`)** |
| **B03** | Evidence Management | `M07` (`01..07`: attachments, upload validation `PROP-08`, previews, OCR integration, evidence audit) + `M03-03` media infra | `D08` | **Complete (`0005` + ClamAV + pypdf/GLM-OCR; `M03-03` Partial awaiting stored citizen audio)** |
| **B04** | Location Intelligence | `M08` (`01..06`: coordinates, interactive coordinate plot, authorized nearby/recurring pattern review) | `D08` | **Complete (`0006` + Haversine + `/location` APIs)** |
| **B05** | Historical Cases & Duplicate Detection | `M09` (`01..07`), `M10` (`01..06`: candidate clustering, side-by-side compare, human link confirmation) | `D08` | **Checkpoint Ready (Provider Interfaces & UI Built; RAG Service & `0007` Routes Pending Approval)** |
| **B06** | Resolution Prediction & SLA | `M11` (`01..06` integration w/ `T13`), `M12` (`01..07` stage SLAs, breach risk, extensions w/ reason) | `D07-B` (`M12`) + `D08`/`T13` (`M11`) | Pending |
| **B07** | Workflow, Recommendations, Assignment & Actions | `M13` (`01..06`), `M14` (`01..07`), `M15` (`01..06`), `M16` (`01..07` notes, assign, escalate, resolve, reopen) | `D07-B` + `D08` (`M14`) | Pending |
| **B08** | Communication, Timeline & Audit | `M02-05`, `M17` (`01..06` clarification requests & templates), `M18` (`01..08`), `M19` (`01..06` immutable audit UI) | `D07-B` | Pending |
| **B09** | Analytics & Reporting | `M20` (`01..05` stage dwell/risk analytics), `M21` (`01..05` summary & PII-redacted PDF exports) | `D08` | Pending |
| **B10** | Security, Accessibility & UX Hardening | `M22` (`05`, `07` ConfirmationDialog, `08` unsaved-changes guard), WCAG/VoiceOver review, cross-dashboard sync (`FOUND-21`) | `D07-B` / `D08` | Pending |
| **B11** | Final Integration & Verification | Full Case Intelligence end-to-end integration, regression suite, coordinated PR to `main` | `D08+` | Pending |
