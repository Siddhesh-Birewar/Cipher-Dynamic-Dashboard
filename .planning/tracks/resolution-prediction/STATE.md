# Resolution Prediction Research Track State (`feature/resolution-prediction-v2`)

- **Base Source Branch & Commit:** `origin/cipher-data-and-lifecycle` at `8cec4991828104ae927b84d942c6cc86f49671b1` *(Merge of subtree split commit `14829bec1817753147ca976c6e06b149d65ca561` from upstream source `af38ca07ff2dfc94db4717517f314bab463c5304` into `data-and-lifecycle/` onto `v0.1.0-foundation` `02f4cf7bd2097b56ff6ad4197e7895c1ceb72877`)*.
- **Active Research Branch & Worktree:** `feature/resolution-prediction-v2` (isolated git worktree; leaves `main`, `feature/case-dashboard`, `feature/admin-dashboard`, `feature/resolution-prediction`, and `cipher-data-and-lifecycle` untouched).
- **T00 Audit Commit:** `569bcdc13247e1450fec65fd879b7ade01295974`
- **T01 Planning Commit:** `d9dd8c3d863684de288de4100dd2f9318179f84f`
- **Current Milestone:** **T02 — Dataset Provenance, Licensing, Schema and Configuration Validation** (`Complete`)
- **Isolated V2 Package & CI Status:**
  - Established isolated `uv` workspace at `ml/resolution_prediction/` (Python `3.12`, `pydantic>=2.10,<3.0`, dev `pytest`, `ruff`, `13` locked packages in `uv.lock`, zero heavy training deps, zero edits to Conda/dashboard envs or `ci.yml`).
  - Added branch/path-scoped ML CI workflow `.github/workflows/ml-resolution-prediction.yml` verifying `uv lock --check`, `uv run ruff check .`, `uv run ruff format --check .`, and `uv run pytest`.
  - Validated `5 passed in 0.08s` (`tests/test_t02_validation.py`) with zero lint or format errors (`ruff`).
- **T02 Contracts & Provenance Established:**
  - Typed `14`-entry `VersionedBenchmarkRegistry` & separated `DomainPriorTables` (`POLICE_INVESTIGATION_PENDENCY` vs `COURT_DISPOSAL_PENDENCY` vs `RECOVERY_RATE`), confirming authoritative POCSO Sec. 19(6), IT Rules 2021 Rule 3(2)(b), MWPSC Sec. 5(4), RBI Circular `DBR.No.Leg.BC.78/09.07.005/2017-18`, and BNSS Sec. 193(3)(ii), while quarantine-labeling unverified SOP PDFs/V1 heuristics.
  - Enforced canonical mapping against frozen `CIPHER_V1_TAXONOMY.json` (`1.0.0-frozen`), geography alias resolution, multi-state `AmbiguousGeographyError` guards, `7`-source dataset eligibility isolation, full `LifecycleSnapshotRecord` causal/competing-risk invariants, `UNKNOWN` early-censoring SLA semantics, cross-split `case_id`/`case_group_id` leakage blocking, and reproducible `V2SimulatorConfig` (`seed=20261206`).
- **Planning Track Deliverables (`.planning/tracks/resolution-prediction/`):**
  - `STATE.md`, `ROADMAP_T00_T14.md`
  - `T00_EXISTING_MODEL_AUDIT.md`, `V1_DATASET_CARD.md`, `V1_MODEL_CARD.md`, `V2_DATASET_DESIGN_PROPOSAL.md`, `T01-PLAN.md`
  - `T01_DATASET_DISCOVERY.md`, `T01_BENCHMARK_TAXONOMY_AND_TELEMETRY_SPEC.md`, `T01_V2_SIMULATOR_SPEC.md`, `T01-SUMMARY.md`
  - `V2_DATASET_SCHEMA.md`, `BENCHMARK_SOURCE_REGISTRY.md`, `DATASET_ELIGIBILITY.md`, `T02-SUMMARY.md`, `T03-PLAN.md`
- **Next Authorized Milestone:** **`T03`** — Decoupled Simulator Generation, Optional Structural Benchmark Slice & Censoring Preprocessing (`T03-PLAN.md`; pending authorization — do **not** generate full V2 dataset or train models until approved).
