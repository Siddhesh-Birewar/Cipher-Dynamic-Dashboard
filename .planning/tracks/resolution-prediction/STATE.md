# Resolution Prediction Research Track State (`feature/resolution-prediction-v2`)

- **Base Source Branch & Commit:** `origin/cipher-data-and-lifecycle` at `8cec4991828104ae927b84d942c6cc86f49671b1` *(Merge of subtree split commit `14829bec1817753147ca976c6e06b149d65ca561` from upstream source `af38ca07ff2dfc94db4717517f314bab463c5304` into `data-and-lifecycle/` onto `v0.1.0-foundation` `02f4cf7bd2097b56ff6ad4197e7895c1ceb72877`)*.
- **Active Research Branch & Worktree:** `feature/resolution-prediction-v2` (isolated git worktree; leaves `main`, `feature/case-dashboard`, `feature/admin-dashboard`, `feature/resolution-prediction`, and `cipher-data-and-lifecycle` untouched).
- **Current Milestone:** **T00 — Existing Lifecycle Dataset and Prediction Model Audit** (`Complete`)
- **V1 Dataset Status:** `data-and-lifecycle/datasets/` is gitignored and absent locally (not present under `~/Downloads/CIPHER/datasets/` either; team handoff bundle hosted on Google Drive `handoff_packages/`). Complete V1 code, config, report, and artifact inspection performed without downloading unrelated master data.
- **V1 Execution Reproduction Status:**
  - `pytest data-and-lifecycle/models/lifecycle/test_api.py -v` on host Python 3.13 (`/opt/anaconda3/bin/python3`): **`8 failed, 1 passed`** (`test_invalid_domain_returns_422` passed; `/health` and `/predict*` returned HTTP `503`: `Models not loaded: No module named 'lifelines'`).
  - Direct `sla_breach_model.joblib` unpickling raised `InconsistentVersionWarning` (`1.9.1` -> host `1.7.2`) and `SimpleImputer` transform failed (`dtype('O') cannot be cast to dtype('float64')`).
  - `_resolve_priors` execution confirmed silent training-vs-inference SLA mismatches (`24h` vs `1440h`), `"Mumbai"` vs `"Mumbai (Maharashtra)"` fallback miss, `"CYBERCRIME_CORE"` workspace mismatch, and dirty `"Manipur *"` prior key.
- **Critical Scientific Audit Blockers Identified (`14` Points):**
  1. Right-censored open cases with `elapsed_hours <= statutory_sla_hours` deterministically mislabeled `sla_breached = False`.
  2. NCRB cross-sectional pendency misused as Bernoulli censoring probability `p_open`, plus `~1.82x` artificial censoring dependence violating AFT non-informative censoring.
  3. Police disposal vs court disposal (`CHILD_PROTECTION` `STATE_UT` `91.1%`) conflated under one scalar `pendency_rate_prior`.
  4. Intermediate triage/takedown SLAs (`24h` CFCFRMS / MeitY NCII / CWC production) conflated with end-to-end case resolution deadlines.
  5. Synthetic `lognormal` duration generator hardcodes linear dependence on `pendency_rate_prior` and `sla_hours`, causing `98%+` permutation-importance shortcutting and `3.5x–4.6x` median survival overprediction (`1707h` vs `488h` in `CHILD_PROTECTION`).
  6. Isotonic calibration fit & selected on the same `val` split (`test` log-loss degraded `0.5670 -> 0.6044`).
  7. Missing lifecycle timestamps (`registered_at`, `observation_at`, `C_i`), missing conditional mid-case survival ($t > 0$), and incompatible schema/taxonomy (`PROPERTY_CRIME` vs `PROPERTY_THEFT`, `CYBERCRIME_CORE` vs `CYBERCRIME_WORKSPACE`, custom payload vs [`ResolutionPredictionContract`](../../../backend/app/schemas/config_engine.py#L267-L281)).
- **Planning Track Deliverables (`.planning/tracks/resolution-prediction/`):**
  - `STATE.md`
  - `ROADMAP_T00_T14.md`
  - `T00_EXISTING_MODEL_AUDIT.md`
  - `V1_DATASET_CARD.md`
  - `V1_MODEL_CARD.md`
  - `V2_DATASET_DESIGN_PROPOSAL.md`
  - `T01-PLAN.md`
- **Next Authorized Milestone:** **`T01`** — View C Dataset Discovery, Independent Schema Audit & Target/Calibration Specification Review (do **not** begin T01 or retrain models until approved).
