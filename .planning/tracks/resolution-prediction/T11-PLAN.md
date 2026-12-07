# T11 Execution Plan — Domain Applicability, Subgroup Support & Honest Abstention Gate

- **Prerequisite Milestone:** `T10` (`2.1.0-t10` calibrated bundle + frozen architecture)
- **Objective:** Codify deterministic runtime applicability gates that enforce domain, horizon, category, landmark, missingness, and out-of-distribution/prior-support checks before serving any V2 prediction, returning explicit structured `UNAVAILABLE` / partial-horizon abstentions whenever support criteria fail.
- **Boundary Constraints:**
  - Keep `TEST` strictly sealed until `T14`.
  - Keep operational prediction endpoints disabled/gated (`UNAVAILABLE` in API until `T13`/`T14`).
  - Preserve V1, `v2`, `v2_1` datasets, and all `T05`–`T10` artifacts without retraining or refitting.

---

## 1. Planned Scope & Policy Rules (`applicability.py`)

1. **Mandatory Hard Safeguarding & Taxonomy Abstentions:**
   - Unconditionally return `availability_status = "UNAVAILABLE"` with explicit `reason_codes` for `CHILD_PROTECTION`, `WOMEN_SAFETY`, `RESTRICTED_*` categories, or unrecognized taxonomy codes (`__UNKNOWN__` domain/category outside frozen vocabulary).
   - Reject missing statutory `prior_availability=MISSING` when safeguarding/required fields trigger `is_supported_for_prediction=False`.
2. **Horizon-Specific Support Matrix (`24h`, `72h`, `168h`, `720h`, `2160h`):**
   - Block `2160h` globally (`UNSUPPORTED_HORIZON`).
   - Block `720h` for `CYBERCRIME` (`ADMINISTRATIVE_FOLLOWUP_HORIZON_CEILING`), permitting `720h` strictly on verified supported domains (`PROPERTY_THEFT`, `GENERAL_GRIEVANCES`).
3. **Subgroup & Conditional Landmark Screening Carry-Forward from `T10`:**
   - Inspect `CAL` flagged strata (`CYBER_HARASSMENT_SOCIAL`, `CYBER_IDENTITY_THEFT`, `CYBER_OTHER`, `CYBER_SECURITY_ATTACKS`, `severity_tier=CRITICAL`, checkpoint `landmark_hours=336h`, `TIER_AGGREGATE_FALLBACK`, and `METRO_CITY`) under deterministic sample-support, `ESS >= 50`, and confidence/interval availability thresholds.
   - Surface explicit **caution badges** vs **hard horizon/interval abstentions** (e.g., suppress `p75`/`p90` intervals whenever `Q > 720h` or `F_1(720h) < q`; downgrade checkpoint `336h` conditional output or route to empirical Aalen-Johansen / abstention policy as frozen by the `T11` gate spec).
4. **Input Validation & Runtime Contract Checks:**
   - Reject negative elapsed time, corrupted/unknown numerical NaNs/Infs, inconsistent landmark state transitions (already terminal cases requesting open-case conditional prediction), and feature-vector/bundle hash mismatches.
5. **Verification & CI Integration:**
   - Add `tests/test_t11_applicability_gates.py` testing every hard abstention rule, partial-horizon suppression, competing CIF null-quantile handling, caution flags, and `TEST` split invariance.
   - Author `T11_APPLICABILITY_SPEC.md`, `T11_GATE_AUDIT_REPORT.md`, `T11-SUMMARY.md`, and `T12-PLAN.md`; keep `STATE.md` / `ROADMAP_T00_T14.md` synchronized.
