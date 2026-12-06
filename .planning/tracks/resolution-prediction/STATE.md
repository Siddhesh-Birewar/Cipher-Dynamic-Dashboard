# Resolution Prediction Research Track State (`feature/resolution-prediction-v2`)

- **Base Source Branch & Commit:** `origin/cipher-data-and-lifecycle` at `8cec4991828104ae927b84d942c6cc86f49671b1` *(Merge of subtree split commit `14829bec1817753147ca976c6e06b149d65ca561` from upstream source `af38ca07ff2dfc94db4717517f314bab463c5304` into `data-and-lifecycle/` onto `v0.1.0-foundation` `02f4cf7bd2097b56ff6ad4197e7895c1ceb72877`)*.
- **Active Research Branch & Worktree:** `feature/resolution-prediction-v2` (isolated git worktree; leaves `main`, `feature/case-dashboard`, `feature/admin-dashboard`, `feature/resolution-prediction`, and `cipher-data-and-lifecycle` untouched).
- **T00 Audit Commit:** `569bcdc13247e1450fec65fd879b7ade01295974`
- **Current Milestone:** **T01 — Dataset Discovery, V1 Reproduction, Benchmark/Taxonomy Reconciliation & V2 Simulator Spec** (`Complete`)
- **V1 Handoff & Reproduction Status:**
  - Google Drive handoff (`1NX-uI_fzvH3tH4_z0T7gMwGTIoMetSkp`) requires `Google Drive: Sign-in`; remote binary checksum stays pending authenticated fetch.
  - Isolated matching environment (`/tmp/cipher_v1_repro_venv`, Python `3.12.16`, `scikit-learn==1.9.1`, `lifelines==0.30.3`) executed **`pytest models/lifecycle/test_api.py -v` -> `9 passed, 5 warnings in 18.34s`**.
  - In-memory deterministic `seed=42` reproduction reproduced V1 test metrics (`ROC-AUC=0.7478`, `PR-AUC=0.6447`, `Brier=0.1999`, `LogLoss=0.6044`, `C-index=0.8573`, `Resolved MAE=607.85 hrs`) and quantified **`4,177` early-censored false non-breach rows (`16.71%` total, `34.05%` of censored cases)** plus **`0` `METRO_CITY` rows** in `SENIOR_CITIZENS`.
  - Live `LifecyclePredictor` tests confirmed `CYBERCRIME LOW` `306.27h` vs `HIGH` `174.92h`, `"Mumbai"` vs `"Mumbai (Maharashtra)"` `87.97h (MEDIUM)` -> `177.38h (HIGH)`, and `WOMEN_SAFETY LOW` `48.13` pp Step 2 vs Step 3 discrepancy (`0.4554` vs `0.9367`).
- **Genuine Lifecycle Dataset Audit Complete:** Documented licensing, schemas, and `T11` domain transfer barriers for `grievance_lifecycle_events` (authoritative operational target), `NYC 311` (Public Domain, structural benchmark only), `CFPB` (Public Domain, 15-day response milestone benchmark only), and `CPGRAMS` (`GODL`, aggregate summaries only).
- **Planning Track Deliverables (`.planning/tracks/resolution-prediction/`):**
  - `STATE.md`, `ROADMAP_T00_T14.md`
  - `T00_EXISTING_MODEL_AUDIT.md`, `V1_DATASET_CARD.md`, `V1_MODEL_CARD.md`, `V2_DATASET_DESIGN_PROPOSAL.md`, `T01-PLAN.md`
  - `T01_DATASET_DISCOVERY.md`, `T01_BENCHMARK_TAXONOMY_AND_TELEMETRY_SPEC.md`, `T01_V2_SIMULATOR_SPEC.md`, `T01-SUMMARY.md`
- **Next Authorized Milestone:** **`T02`** — Benchmark/Simulator Config Implementation, Public Structural Benchmark Schema & Taxonomy Validation Contracts (do **not** generate V2 data or retrain models until approved).
