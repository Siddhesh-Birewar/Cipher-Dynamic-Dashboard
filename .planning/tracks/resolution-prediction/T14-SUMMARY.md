# CIPHER Resolution Prediction — T14 Summary: Independent Sealed TEST Evaluation & Handover

- **Phase Executed:** **T14 ONLY** (`2.1.0-t14`) on integration branch `feature/case-prediction-integration`
- **Pre-Registered Protocol Commit:** `66de04a` (`docs(ml): freeze independent T14 evaluation protocol`)
- **Metrics Bundle:** [`T14_FINAL_METRICS.json`](./T14_FINAL_METRICS.json) (`sha256 = 664b40456ad3bdc32043d7b20ceb45f84ae4737b35997b91ef405f9854c9279c`)
- **Authorization & Anti-Leakage:** Explicit `--authorize-sealed-test` gate; all `12` frozen `v2_1` artifacts + `trusted_release_v2_1_t13.json` matched pre-TEST SHA-256 locks; `0` pairwise `case_group_id` overlaps (`TRAIN`/`CAL`/`VAL`/`TEST`); `val_ascertainment_utc` preceded `min(TEST)` by `+1,967.81s`; `0` prohibited columns in features; `test_refit_performed = False`; `latent_truth_opened = False`; `operational_predictions_enabled = False`.

---

## Key T14 Results

| Acceptance Gate | Verdict | Highlights |
|---|---|---|
| **A. Engineering Verification** | **`FAIL`** | Security, anti-leakage, `100%` operational `UNAVAILABLE`, `0` safeguarding leaks, and single-vs-batch parity (`<= 4.44e-16`) passed; **offline-vs-runtime parity failed (`0.5323` intake, `0.5448` checkpoint)** due to shipped `T12`/`T13` `RuntimeFeatureTransformer` bug iterating sorted JSON `categorical_vocabularies` keys. |
| **B. Synthetic Predictive Performance (Track A)** | **`PASS`** | Intake `LogNormal AFT`: `Uno C = 0.695079`, `IBS_[24,168] = 0.125977`, `168h AUROC = 0.732324`, `ECE = 0.019505`, `BSS = 0.161267`. Checkpoint `Dedicated LogLogistic`: `Uno C = 0.678485`, `IBS_3 = 0.157630`, `168h AUROC = 0.723084`, `ECE = 0.032497`, `BSS = 0.151240`. `Static Conditional` `IBS_3 = 0.156780` (`<=252h AUROC = 0.727262`). |
| **C. Mathematical Probability Consistency** | **`PASS`** | `Competing Cox`: pre-JSON conservation error `8.33e-15` (intake) / `6.22e-15` (checkpoint); post-JSON `7.22e-15` / `6.00e-15`; `0` monotonicity/bounds violations; `Wolbers C (720h) = 0.64584` / `0.65363`, `CIF_1 IBS_3 = 0.11963` / `0.15193`. |
| **D. Uncertainty Limitations** | **`PASS`** | `formal_finite_sample_guarantee = False` preserved; IPCW coverage gaps within `±5 pp` (`intake p25-p75`: `0.5008`, `p10-p90`: `0.7917`; `checkpoint p25-p75`: `0.5015`, `p10-p90`: `0.7638`); honest abstention past `720h` and on unattained `F_1` medians (`21` intake / `5` checkpoint `null`). |
| **E. Subgroup Applicability** | **`PARTIAL`** | `100%` exact `252h` routing (`1,874/1,874`) and checkpoint `ESS < 50` suppressions (`121/121`), while `6` pre-flagged slices still had `ECE > 0.05` on `TEST`. |
| **F. Empirical Operational Validation** | **`BLOCKED`** | Stage B real-world validation (`>= 500` genuine operational cases/domain) remains strictly unstarted/required before any operational serving. |

---

## Added Files & Reports

- **Code & Tests:** [`ml/resolution_prediction/final_evaluation.py`](../../ml/resolution_prediction/final_evaluation.py), [`ml/resolution_prediction/cli.py`](../../ml/resolution_prediction/cli.py) (`t14-eval`), [`ml/resolution_prediction/tests/test_t14_final_evaluation.py`](../../ml/resolution_prediction/tests/test_t14_final_evaluation.py). *(Zero existing `T05`–`T13` models, bundles, backend, or frontend files modified; OpenAPI remains `31` paths / `34` operations.)*
- **Reports:** [`T14_TEST_EVALUATION_REPORT.md`](./T14_TEST_EVALUATION_REPORT.md), [`T14_RUNTIME_VALIDATION_REPORT.md`](./T14_RUNTIME_VALIDATION_REPORT.md), [`V2_1_DATASET_CARD.md`](./V2_1_DATASET_CARD.md), [`V2_1_MODEL_CARD.md`](./V2_1_MODEL_CARD.md), [`RESOLUTION_PREDICTION_HANDOVER.md`](./RESOLUTION_PREDICTION_HANDOVER.md).
