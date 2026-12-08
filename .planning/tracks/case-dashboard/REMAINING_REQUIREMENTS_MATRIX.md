# Remaining Case Dashboard Requirements Matrix (`M01`–`M22` Post-B10-A)

- **Baseline Preserved (`142` Approved Requirements):** `121 IMPLEMENTED` + `12 PARTIAL` + `2 FOUNDATION_AVAILABLE` + `1 BLOCKED` + `6 NOT_IMPLEMENTED` = **`142`**
- **Honesty Principle:** Counts are intentionally preserved without inflation. All unfinished external integrations, generative LLM/RAG extractors, `DS02` UX protections, and blocked operational ML outputs remain clearly recorded with their owning target milestone.

## 1. Accounting Audit Note (Historical B00–B09 Delta Ledger)
Cross-checking `REQUIREMENTS.md` (`142` unique IDs) against `B00`–`B09` incremental deltas surfaces one minor historical bookkeeping overlap from prior phases that is preserved transparently here:
- `CASE-M16-01` ("Update case status") was originally counted in the B00 baseline (`50 -> 52`) and included again inside B07's `+22` graduation summary (`CASE-M16-01..03,05..07`).
- Conversely, deterministic recommendation review (`ACCEPT`/`MODIFY`/`DISMISS`) and autonomous-action prevention (`CASE-M14-06`, `CASE-M14-07` semantics) were implemented deterministically in B07 (`CaseRecommendationReviewModel` / `POST /workflow/recommendations/review`), while B07 kept Generative LLM/RAG recommendation scope deferred (`M14-06..07` excluded from B07's `+22` count).
- Therefore, rather than altering historical totals prematurely in `B10-A`, the table below accounts explicitly for every non-completed requirement (`12 PARTIAL`, `2 FOUNDATION_AVAILABLE`, `1 BLOCKED`, `6 NOT_IMPLEMENTED` ledger slots plus noted cross-phase deferred sub-items).

## 2. Detailed Non-Implemented & Partial Requirements Matrix

### A. `PARTIAL` (`12` Requirements)
| Req ID | Module | Requirement | What Is Already Built (Verified) | Remaining Gap / Blocker | Owner / Phase |
|---|---|---|---|---|---|
| `CASE-M03-03` | `M03` | Play/access original voice recording, if available | Byte-range audio/video streaming (`GET /evidence/{id}/stream`, `Range` HTTP `206`), SHA-256 verification, `<audio>` preview UI (`B03`) | Real citizen voice binary ingestion from Module A citizen intake | `B11` (Module A + Case Backend) |
| `CASE-M04-01` | `M04` | Display short case overview (AI summary) | `ai_intelligence_records`, PII redaction, review endpoints (`B02`), `UNAVAILABLE` UI panel | Live LLM/NLP summarization provider integration (`CaseIntelligenceProvider`) | `B11` / `D08` AI Team |
| `CASE-M04-02` | `M04` | Display important facts extracted from complaint | Versioned AI intelligence schema, review flow, and redaction | Live fact-extraction AI provider output | `B11` / `D08` AI Team |
| `CASE-M04-03` | `M04` | Display key entities and events | Versioned AI intelligence schema, claim-status labeling (`AI_SUGGESTED` vs `OFFICER_VERIFIED`) | Live NER / event-extraction AI provider | `B11` / `D08` AI Team |
| `CASE-M04-04` | `M04` | Display missing information identification | Deterministic missing-field completeness (`M20-01`), missing-info schema slots | Semantic AI missing-evidence/narrative detector | `B11` / `D08` AI Team |
| `CASE-M04-05` | `M04` | Display AI classification confidence | Classifier confidence fields (`UNAVAILABLE` when unbacked), calibration enum | Live grievance classifier confidence output | `B11` / `D08` AI Team |
| `CASE-M06-03` | `M06` | Display urgency assessment | Canonical `P1`–`P4` / severity model & `CasePriorityAssessmentResponse` | Automated AI urgency inference provider | `B11` / `D08` AI Team |
| `CASE-M06-04` | `M06` | Display affected population assessment | `AffectedPopulationItem` schema & assessment UI cards (`UNAVAILABLE` default) | Live entity/population extraction provider | `B11` / `D08` AI Team |
| `CASE-M06-05` | `M06` | Display explanation of priority assignment | Officer override rationale (`>= 15` chars for `P1`), audit history | Automated AI priority rationale generator | `B11` / `D08` AI Team |
| `CASE-M06-07` | `M06` | Support emergency escalation | `is_emergency`, `ESCALATED` status, `RISK_EMERGENCY_PRIORITY` (`P1`/`P2`), escalation APIs | Full DS02 emergency escalation modal + ratified policy routing | `B10-B` (`DS02`) & Policy Owner |
| `CASE-M17-05` | `M17` | Track citizen responses | `POST /communications/citizen-response` HMAC contract, timeline integration (`B08`) | Live external Citizen Portal response UI + SMS/email gateway credentials | `B11` (Module A + DevOps) |
| `CASE-M22-05` | `M22` | Provide error handling and retry | `409 VERSION_CONFLICT` detection, query invalidation, outbox retry API | Unified DS02 global retry/recovery UX (`PROP-09`) | `B10-B` (`DS02`) |

### B. `FOUNDATION_AVAILABLE` (`2` Requirements)
| Req ID | Module | Requirement | Foundation Already Built | Remaining Work | Owner / Phase |
|---|---|---|---|---|---|
| `CASE-M15-06` | `M15` | Support authorized transfer of jurisdiction | `TRANSFER_JURISDICTION` coordination request & supervisory decision workflow (`B07`) | Automated cross-jurisdiction reassignment execution + ratified multi-district transfer UI (`DS02`) | `B10-B` / `B11` |
| `CASE-M22-07` | `M22` | Require confirmation for sensitive actions | Accessible `ConfirmationDialog` component (`frontend/src/shared/components/`) | Wire `ConfirmationDialog` across all destructive/critical mutations (`P1` downgrade, resolution approval, reopening) | `B10-B` (`DS02`) |

### C. `BLOCKED` (`1` Requirement)
| Req ID | Module | Requirement | Why Blocked (Strict Governance Boundary) | Unblock Condition | Owner |
|---|---|---|---|---|---|
| `CASE-M12-04` | `M12` | Probabilistic SLA breach risk indicator (ML) | Synthetic ML bundle (`2.1.2-t14-r1`) MUST NOT run operationally (`operational_predictions_enabled=false`; sealed `TEST` off-limits). Rule-based SLA breach thresholds (`M12-01..03,05..07`) are active and verified separately. | Real operational outcomes collected with explicit governance & prospective empirical validation sign-off | ML Governance + Project Lead |

### D. `NOT_IMPLEMENTED` (`6` Requirements Ledger Slots + Cross-Phase Notes)
| Req ID | Module | Requirement | Current State | Required Action | Owner / Phase |
|---|---|---|---|---|---|
| `CASE-M11-01` | `M11` | Display estimated resolution time (operational) | Operational route pinned to `UNAVAILABLE`; admin `T14-R1` research preview exists | Requires validated operational model governance sign-off before enabling | Post-Empirical ML Governance |
| `CASE-M11-02` | `M11` | Display prediction range and uncertainty (operational) | Same fail-closed operational guard (`UNAVAILABLE`) | Same as `M11-01` | Post-Empirical ML Governance |
| `CASE-M11-03` | `M11` | Display factors affecting predicted duration (operational) | Same fail-closed operational guard (`UNAVAILABLE`) | Same as `M11-01` | Post-Empirical ML Governance |
| `CASE-M11-04` | `M11` | Update predictions as case progresses (operational) | Causal checkpoint preview exists strictly inside Admin Research Preview | Same as `M11-01` | Post-Empirical ML Governance |
| `CASE-M11-05` | `M11` | Compare with similar resolved cases (ML empirical) | Deterministic B05 historical similarity & B09 related trends exist; ML empirical comparator deferred | Same as `M11-01` | Post-Empirical ML Governance |
| `CASE-M22-08` | `M22` | Protect against unsaved changes | Individual tabs warn manually on inline forms in places, no global route/tab blocker | Implement React Router / tab dirty-state navigation blocker | `B10-B` (`DS02`) |

*Additional Tracked Sub-Gaps (Accounted Within Historical Overlap):*
- `CASE-M14-06` / `CASE-M14-07`: Deterministic rule recommendations, `ACCEPTED`/`MODIFIED`/`DISMISSED` officer review, and zero autonomous execution are implemented (`B07`); LLM/RAG-backed dynamic recommendation synthesis awaits View B / D08 integration (`B11`).
- `CASE-M16-04`: `QuickTriageAssignment` (Admin Dashboard) and escalation actions exist; inline officer assignment dropdown directly inside `CaseDetailPage` (`Workflow & Actions` tab) will land in `B10-B` (`DS02`).
