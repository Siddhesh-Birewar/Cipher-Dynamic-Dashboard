# T11 Execution Summary — Domain Applicability & Honest Prediction Abstention

- **Branch & Baseline:** `feature/resolution-prediction-v2` from `1065c52eb0896efbe0215c8d6cfdb719ae3b1138` (CI Run `47668192672 — SUCCESS`)
- **Status:** **Complete** (`CAL` & `VAL` audited; `TEST` remained 100% sealed; operational predictions remain `UNAVAILABLE`)
- **Environment:** `22` locked packages unchanged in `ml/resolution_prediction/uv.lock`.

---

## 1. Key Deliverables & Policy Decisions

1. **Deterministic Gate Engine (`ml/resolution_prediction/applicability.py`, CLI `applicability`):**
   - Implemented [`evaluate_applicability`](file:///Users/siddheshbirewar/Projects/Cipher-Dynamic-Dashboard-respred-v2/ml/resolution_prediction/applicability.py#L314-L684) enforcing terminal-case, numeric-range, checkpoint-causal, canonical-taxonomy, safeguarding (`CHILD_PROTECTION`, `WOMEN_SAFETY`, `RESTRICTED_*`), domain-horizon (`2160h` blocked globally; `CYBERCRIME` capped at `168h`), missing-prior (`t06_aalen_johansen_stratum_prior` `HISTORICAL_MEDIAN` fallback), `T10` subgroup (`ESS < 50` checkpoint interval suppression & `ECE > 0.05` `LIMITED` flags), and landmark support (`<= 252h` static conditional vs `(252h, 336h]` dedicated `LogLogistic` vs `> 336h` `UNAVAILABLE`).
   - Enforced operational circuit breaker (`operational_predictions_enabled = False`) preserving **`UNAVAILABLE`** operational status while preparing explicit [`T12RuntimeContractPreview`](file:///Users/siddheshbirewar/Projects/Cipher-Dynamic-Dashboard-respred-v2/ml/resolution_prediction/applicability.py#L229-L246) mapping 1-to-1 onto [`ResolutionPredictionContract`](file:///Users/siddheshbirewar/Projects/Cipher-Dynamic-Dashboard-respred-v2/backend/app/schemas/config_engine.py#L267-L282).
2. **Resolved Runtime Bug Caught During `T11` Audit:**
   - Initial audit execution exposed a `LeakageViolationError` on `intake` records when `ApplicabilityInput.model_dump()` forwarded `None`-valued checkpoint keys into `LifecycleFeatureTransformer.transform_batch(..., strict_input_only=True)`. Fixed by projecting strictly onto `SELECTED_INTAKE_INPUT_FIELDS` / `SELECTED_CHECKPOINT_INPUT_FIELDS` while explicitly raising rejection if checkpoint values are non-None in `intake` mode.
3. **`CAL` & `VAL` Audit Outcomes (`v2_1/t11_applicability/`):**
   - Verified `0` safeguarding mismatches across `3,750` (`CAL` intake), `2,566` (`CAL` checkpoint), `2,500` (`VAL` intake), and `1,667` (`VAL` checkpoint) rows, `100%` effective operational `UNAVAILABLE`, exact domain/horizon routing, and hash-locked manifest integrity (`applicability_policy_v2_1_t11.json`, `t11_gate_audit_report.json`, `t11_applicability_manifest.json`).
4. **Tests & CI Integration:**
   - Added [`tests/test_t11_applicability_gates.py`](file:///Users/siddheshbirewar/Projects/Cipher-Dynamic-Dashboard-respred-v2/ml/resolution_prediction/tests/test_t11_applicability_gates.py) and wired `cli applicability` into [`.github/workflows/ml-resolution-prediction.yml`](file:///Users/siddheshbirewar/Projects/Cipher-Dynamic-Dashboard-respred-v2/.github/workflows/ml-resolution-prediction.yml).
