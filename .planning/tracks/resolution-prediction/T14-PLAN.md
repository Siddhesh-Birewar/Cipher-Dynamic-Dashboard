# CIPHER — T14 Plan: Independent Sealed Validation & Final Research Documentation

**Prerequisite Gate (Mandatory):** Do **NOT** begin **T14** until the **T13** cross-branch merge (`origin/feature/case-dashboard` `bf4be17` + `feature/resolution-prediction-v2`), shared contract approval, Alembic `0007+` alignment, and coordinated FastAPI/frontend/browser end-to-end checks are verified complete.

---

## 1. Boundaries

- Preserve all frozen T05–T13 models, transformers, calibrators, applicability policies, and security controls.
- Access `TEST` outcomes **once** during authorized T14 evaluation using the frozen runtime bundle (`runtime_bundle_v2_1_t12.json` + `trusted_release_v2_1_t13.json`).
- Keep operational status strictly `UNAVAILABLE` unless and until genuine real-world prospective validation requirements (`EMPIRICAL_VALIDATION_REQUIREMENTS.md`) are satisfied externally.

## 2. T14 Deliverables

1. Single-shot sealed `TEST` evaluation report (`T14_TEST_EVALUATION_REPORT.md`) across intake, checkpoint, competing-risk conservation, uncertainty interval coverage, and subgroup calibration.
2. Final frozen V2.1 Dataset & Model Cards (`V2_1_DATASET_CARD.md`, `V2_1_MODEL_CARD.md`) documenting synthetic simulation provenance, NYC 311 TLS limitation, safeguarding exclusions (`CHILD_PROTECTION`, `WOMEN_SAFETY`), and real-world transfer caveats.
3. Final milestone closure summary (`T14-SUMMARY.md`) and updated `STATE.md` + `ROADMAP_T00_T14.md`.
