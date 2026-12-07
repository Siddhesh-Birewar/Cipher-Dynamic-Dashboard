# T14-R1 Summary — Critical Runtime Feature Transformation Remediation

- **Milestone:** `T14-R1` (`fix(ml): restore canonical runtime feature ordering and verify offline parity`)
- **Branch:** `feature/case-prediction-integration`
- **Status:** **`COMPLETE` (Runtime Parity Defect Remediated on `TRAIN`/`CAL`/`VAL`; Sealed `TEST` Untouched; Stage B Operational Rollout Remains `BLOCKED`)**

---

## 1. Summary of Changes & Verification

1. **Canonical Feature Indexing ([`runtime_transforms.py`](file:///Users/siddheshbirewar/Projects/Cipher-Dynamic-Dashboard-integration/ml/resolution_prediction/runtime_transforms.py)):**
   - Replaced dictionary-key-order `col_offsets` and sequential numeric cursor with explicit `output_feature_names`-backed `self._cat_feature_index` and `self._num_feature_index` validation (`RUNTIME_TRANSFORMER_IMPL_VERSION = "2.1.2-t14-r1"`).
   - Rejects duplicate/missing/unexpected columns, ambiguous column ownership, missing `__UNKNOWN__`/sentinel tokens, invalid numeric stats (`std <= 0` / non-finite), and non-finite outputs.
   - Achieved **`0.0` L-inf feature matrix error** against `LifecycleFeatureTransformer` and `*_features.parquet` across all `TRAIN`/`CAL`/`VAL` rows (`21,250` intake `72`-dim + `14,430` checkpoint `77`-dim) and all 5 ablations.
2. **Containment & Distinct Runtime Versioning ([`runtime_engine.py`](file:///Users/siddheshbirewar/Projects/Cipher-Dynamic-Dashboard-integration/ml/resolution_prediction/runtime_engine.py), [`resolution_prediction_service.py`](file:///Users/siddheshbirewar/Projects/Cipher-Dynamic-Dashboard-integration/backend/app/services/resolution_prediction_service.py), [`install_resolution_prediction_bundle.py`](file:///Users/siddheshbirewar/Projects/Cipher-Dynamic-Dashboard-integration/scripts/install_resolution_prediction_bundle.py)):**
   - Separated runtime implementation version (`2.1.2-t14-r1`) from untouched `2.1.0-t12` JSON bundle (`0308984babf3edaa36b6ecf6476c64012696d422d9b60ea586e8901c22da3cdd`) and `trusted_release_v2_1_t13.json` (`6db2b0f0ce841d3105214cb41fa83226655cc4bcd59aa1b1177475fcef35bf8c`).
   - Added fail-closed `feature_contract_verified` + `transformer_impl_version == "2.1.2-t14-r1"` containment gates while keeping operational endpoints strictly `UNAVAILABLE`.
3. **End-to-End Parity on Non-`TEST` Splits (`N = 10,483` rows):**
   - Survival curve max diff (owner native feature space): `4.441e-16` (`VAL`/`CAL` intake), `0.0` (checkpoint dedicated `>252h`), `5.551e-16` (checkpoint static-conditional `<=252h`).
   - Competing-risk overall survival & CIFs: `<= 1.998e-15`; post-JSON conservation error `<= 6.661e-15`; CQR intervals `0.0`; single-vs-batch `<= 5.551e-16`; CPU single `p50` `0.539–0.551 ms`.
4. **Live Browser & Multi-Suite Verification:**
   - Added regression tests in [`test_t14_r1_runtime_feature_parity.py`](file:///Users/siddheshbirewar/Projects/Cipher-Dynamic-Dashboard-integration/ml/resolution_prediction/tests/test_t14_r1_runtime_feature_parity.py) and [`test_resolution_prediction_research_preview.py`](file:///Users/siddheshbirewar/Projects/Cipher-Dynamic-Dashboard-integration/backend/tests/test_resolution_prediction_research_preview.py).
   - Verified `Prediction & SLA` live React + FastAPI stack (`1440x900` & `390x844`) displaying `2.1.2-t14-r1`, `UNAVAILABLE` operational SLA, `0` console/page errors, and `0px` horizontal overflow.

---

## 2. What Remains Blocked (Unchanged Governance Boundaries)

- **Original T14 `Gate A = FAIL` Standing Historically:** Original `T14_*` documents were NOT modified and continue to reflect the sealed `T14` evaluation prior to `T14-R1`. Sealed `TEST` was NOT re-accessed during `T14-R1`.
- **Stage B Real-World Validation (`BLOCKED`):** Operational resolution and SLA breach predictions remain **strictly `UNAVAILABLE` (`sla_breach_probability = null`)** until genuine empirical validation on real Indian policing operational grievances is authorized and completed per [`EMPIRICAL_VALIDATION_REQUIREMENTS.md`](./EMPIRICAL_VALIDATION_REQUIREMENTS.md).
