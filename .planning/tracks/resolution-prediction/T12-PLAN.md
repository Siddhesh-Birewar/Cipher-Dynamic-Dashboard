# T12 Execution Plan — Hybrid Prediction Engine, Serialization Safety & Runtime Packaging

- **Prerequisite Milestone:** `T11` (`2.1.0-t11` applicability & honest abstention gate)
- **Objective:** Implement the pure-JSON hybrid V2 runtime inference engine (`ml/resolution_prediction/runtime_engine.py`) combining `T05` feature transforms, `T11` deterministic applicability/ownership gates, `T08` survival/competing-risk inference, `T10` calibrated probabilities & IPCW-CQR `<=720h` quantiles, and `T06` Aalen-Johansen empirical fallback priors without `.pkl`/`.joblib` dependencies.
- **Boundary Constraints:**
  - Keep `TEST` strictly sealed until `T14`.
  - Keep operational prediction endpoints disabled/gated (`is_demo=True`, `operational_predictions_enabled=False`) until `T13`/`T14` coordinated integration & validation.
  - Preserve V1 (`data-and-lifecycle/`), frozen datasets, `T05`–`T11` artifacts, and protected dashboard branches.

---

## 1. Planned Scope & Deliverables (`T12`)

1. **Zero-Pickle Portable Serving Bundle Manifest (`v2_1/t12_runtime_bundle/`):**
   - Package exact SHA-256 verified references/weights across `T05` transformers, `T06` hierarchical Aalen-Johansen/KM empirical strata, `T08` `LogNormal`/`LogLogistic`/`Competing-Risk Cox` JSONs, `T10` `calibrator_v2_1_t10.json`, and `T11` `applicability_policy_v2_1_t11.json` (zero `.pkl`/`.joblib` runtime imports).
2. **Deterministic Inference Orchestrator (`HybridResolutionEngine`):**
   - Execute `evaluate_applicability -> transform_single -> route_owner` cleanly in single-record & batch paths (`< 1 ms` single prediction latency target on CPU).
   - Return structured estimand-separated outputs: cause-specific survival curve (`<=720h`), conditional checkpoint survival / dedicated `LogLogistic` intervals (`<=720h` or explicit `null`), competing-risk 4-cause CIFs (`|S + sum F_k - 1| < 1e-10` and `null` unattained CIF quantiles), `HISTORICAL_MEDIAN` Aalen-Johansen fallback on missing police priors, explicit `UNAVAILABLE` abstentions on safeguarding/`>336h`/invalid inputs, and `ResolutionPredictionContract`-compatible response payloads (`sla_breach_probability=None`).
3. **Serialization Safety, Tamper & Concurrency Verification:**
   - Reject corrupted checksums, version skew, NaN/Inf tokens, or pickle/joblib execution paths; benchmark end-to-end single & batch runtime latency without training or touching `TEST`.
   - Author `tests/test_t12_runtime_engine.py`, `T12_RUNTIME_ARCHITECTURE.md`, `T12-SUMMARY.md`, `T13-PLAN.md`, and update `STATE.md` / `ROADMAP_T00_T14.md`.
