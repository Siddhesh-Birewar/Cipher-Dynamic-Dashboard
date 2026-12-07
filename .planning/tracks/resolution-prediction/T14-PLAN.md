# CIPHER — T14 Plan: Independent Sealed Validation & Final Research Documentation

**Prerequisite Status (`T13` Satisfied):** Shared-owner approval for [T13-SHARED-CONTRACT-PROPOSAL.md](./T13-SHARED-CONTRACT-PROPOSAL.md) (Siddhesh Birewar + Swaroop Maluskar) and full `feature/case-prediction-integration` verification completed. Do **NOT** begin **T14** or open sealed `TEST` outcomes without explicit T14 authorization.

---

## 1. Boundaries

- Preserve all frozen `T05`–`T13` models, transformers, calibrators, applicability policies, and runtime security controls.
- Access sealed `TEST` outcomes **once** during authorized T14 evaluation using frozen `runtime_bundle_v2_1_t12.json` verified against `scripts/resolution_prediction_release_pin.json` + `trusted_release_v2_1_t13.json`.
- Keep operational predictions strictly `UNAVAILABLE` unless and until genuine real-world prospective empirical validation requirements (`EMPIRICAL_VALIDATION_REQUIREMENTS.md`) are independently satisfied.

## 2. Planned T14 Execution Scope

- **Execution Status:** **COMPLETE** (`2.1.0-t14` single-shot sealed `TEST` evaluation completed under `T14_FINAL_EVALUATION_PROTOCOL.md` `66de04a`; Operational Stage B **`BLOCKED`**; Gate A = `FAIL` due to `RuntimeFeatureTransformer` sorted-key bug, Track A Gates B/C/D = `PASS`, Gate E = `PARTIAL`).

1. Execute single-shot sealed `TEST` benchmark (`intake` & `checkpoint`) measuring Uno C-index, IPCW Brier/IBS, Aalen-Johansen / competing-risk conservation error, out-of-sample calibration `ECE`, interval coverage (`p25-p75`, `p10-p90`), subgroup parity, and strict safeguarding abstention (`0` leakage). — **Done** (`T14_FINAL_METRICS.json`).
2. Freeze final V2.1 Dataset & Model Cards (`V2_1_DATASET_CARD.md`, `V2_1_MODEL_CARD.md`) documenting synthetic simulation assumptions, NYC 311 TLS network CA limitation, `CHILD_PROTECTION` / `WOMEN_SAFETY` exclusions, and real-world deployment prerequisites. — **Done**.
3. Produce `T14_TEST_EVALUATION_REPORT.md`, `T14_RUNTIME_VALIDATION_REPORT.md`, `RESOLUTION_PREDICTION_HANDOVER.md`, `T14-SUMMARY.md`, and final `STATE.md` + `ROADMAP_T00_T14.md`. — **Done**.
