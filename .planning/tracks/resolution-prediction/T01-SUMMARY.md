# T01 Completion Summary — Dataset Discovery, V1 Reproduction & V2 Simulator Specification

**Branch:** `feature/resolution-prediction-v2` (from `T00` commit `569bcdc13247e1450fec65fd879b7ade01295974`)
**T01 Status:** **Complete (All 7 Priorities Executed; V1 Artifacts Frozen; Zero V2 Data or Models Generated)**

---

## 1. Key Executed Verification Results
1. **Google Drive Handoff (`1NX-uI_fzvH3tH4_z0T7gMwGTIoMetSkp`):** Confirmed gated behind `Google Drive: Sign-in` with no connected Drive plugins; stopped without bypassing auth. Remote binary checksum of `lifecycle_calibrated_v1.parquet` stays marked pending credentialed access.
2. **Isolated V1 Environment (`/tmp/cipher_v1_repro_venv`, Python `3.12.16`, `scikit-learn==1.9.1`, `lifelines==0.30.3`):**
   - **`pytest models/lifecycle/test_api.py -v`:** **`9 passed, 5 warnings in 18.34s`** (observed `OneHotEncoder` unknown category warnings on `"Mumbai"` vs `"Mumbai (Maharashtra)"`).
   - **In-Memory Deterministic Seed-42 V1 Test Reproduction (`test` `n=3,750`, zero files written):** Reproduced Step 2 `ROC-AUC=0.7478`, `PR-AUC=0.6447` (`0.6445` reported), `Brier=0.1999`, `LogLoss=0.6044`; Step 3 `C-index=0.8573`, `Resolved MAE=607.85 hrs`.
   - **Quantified V1 Early-Censoring Target Corruption (`25,000` rows):** **`4,177` right-censored rows (`16.71%` total, `34.05%` of censored cases)** with `elapsed_hours <= statutory_sla_hours` were wrongly labeled `sla_breached = False`, plus **`0` `METRO_CITY` cases (`0.0%`)** in `SENIOR_CITIZENS`.
   - **Measured Live Inference Anomalies:** Confirmed `CYBERCRIME LOW` predicts `306.27h` vs `HIGH` `174.92h`, `"Mumbai"` vs `"Mumbai (Maharashtra)"` flips `87.97h (MEDIUM)` to `177.38h (HIGH)`, and `WOMEN_SAFETY LOW` diverges by `48.13` pp (`0.4554` vs `0.9367`) between Step 2 and Step 3 due to `24h` default SLA vs `1440h` training SLA.

---

## 2. Deliverables Authored (`4` New / `2` Updated)
- [`T01_DATASET_DISCOVERY.md`](./T01_DATASET_DISCOVERY.md): Handoff gate status, isolated V1 reproduction tables, and genuine public lifecycle datasets audit (`NYC 311` Public Domain, `CFPB` Public Domain, `CPGRAMS` `GODL` aggregate only, `grievance_lifecycle_events` internal operational path, strict `T11` domain transfer boundaries).
- [`T01_BENCHMARK_TAXONOMY_AND_TELEMETRY_SPEC.md`](./T01_BENCHMARK_TAXONOMY_AND_TELEMETRY_SPEC.md): Separated police/court/recovery prior schema, dirty-key normalization, milestone-vs-closure decoupling, frozen taxonomy `1.0.0-frozen` (`PROPERTY_THEFT`, `CYBERCRIME_WORKSPACE`, `GENERAL_GRIEVANCES`) alignment, and `grievance_lifecycle_events` + `ResolutionPredictionContract` telemetry spec.
- [`T01_V2_SIMULATOR_SPEC.md`](./T01_V2_SIMULATOR_SPEC.md): Mathematical & schema spec for independent censoring ($Y_i = \min(T_i, C_i)$, $\Delta_i$), 3-state SLA targets (`MET` / `BREACHED` / `RIGHT_CENSORED_BEFORE_SLA`), non-circular hazards, separate `cal` split (`60/15/10/15`), and `T09` sensitivity regimes.
- Updated [`STATE.md`](./STATE.md) and [`ROADMAP_T00_T14.md`](./ROADMAP_T00_T14.md).
- Stopped cleanly after **T01**; awaiting authorization for **T02** (`Dataset Licensing, Provenance & Schema Verification` / V2 prior builder implementation).
