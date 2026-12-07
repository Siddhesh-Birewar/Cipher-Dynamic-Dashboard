# Proposed Root `AGENTS.md` Data-Integrity & AI Boundary Amendment

**Status:** **PROPOSED FOR COORDINATED TEAM REVIEW** *(Not applied silently to root `AGENTS.md`; governs Case Intelligence Dashboard track via [CASE_TRACK_RULES.md](./CASE_TRACK_RULES.md) until merged via coordinated PR across all branches.)*

## Proposed Additions to Root `AGENTS.md` (Section 3: Security, Privacy & AI Safety)

1. **Zero Hardcoded Case Fixtures in Components:** Never embed grievance-specific records, narratives, amounts, or mock AI assessments inside functional React components; keep demo fixtures cleanly separated from runtime operational code.
2. **Schema-Validated Responses & Honest Unavailability:** Consume strictly validated backend/OpenAPI contracts and render explicit `Unavailable` / `Not Assessed` states whenever no validated policy, model, or inference provider exists — never fabricate confidence scores, entities, explanations, urgency tiers, affected population counts, or predictions.
3. **Explicit Data Provenance & ML Isolation:** Label every intelligence/prediction payload with explicit provenance (`NONE`, `DEMONSTRATION`, `SYNTHETIC`, `VERIFIED_REAL`), document confidence calibration status (`CALIBRATED`, `UNCALIBRATED`, `UNAVAILABLE`) without inventing bands, and exclude demonstration/synthetic fixtures from ML training pipelines (`is_training_eligible=false`).
4. **Immutable Citizen Intake & Raw AI Output Separation:** Preserve citizen original complaints and original AI summaries immutably; store officer edits as append-only review events referencing exact assessment versions.
5. **External AI Opt-In & Non-Restricted PII Protection:** Disable external third-party AI transmission by default (`CIPHER_EXTERNAL_AI_ENABLED=false`) and evaluate PII sensitivity independently of `is_restricted`.
6. **Privilege Separation for Operational Priority & Officer Verification:** Do not equate generic case write capability (`can_update_status`) with manual operational priority override authority (`can_escalate_cases`), and never permit AI providers or auto-accepted summaries to grant `OFFICER_VERIFIED` status to extracted claims.
