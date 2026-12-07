# CIPHER Resolution Prediction V2.1 — Track B Runtime Validation Report (`T14`)

- **Runtime Engine Evaluated:** `HybridResolutionEngine` (`ml/resolution_prediction/runtime_engine.py`, `2.1.1-t13-sec`) + frozen bundle `runtime_bundle_v2_1_t12.json` (`2.1.0-t12`, `sha256 = 0308984babf3edaa36b6ecf6476c64012696d422d9b60ea586e8901c22da3cdd`)
- **Trusted Release Pin:** `trusted_release_v2_1_t13.json` & `scripts/resolution_prediction_release_pin.json` (`release_metadata_sha256 = 6db2b0f0ce841d3105214cb41fa83226655cc4bcd59aa1b1177475fcef35bf8c`)
- **Source Metrics:** [`T14_FINAL_METRICS.json`](./T14_FINAL_METRICS.json)

---

## 1. Critical Runtime Parity Finding (**Gate A = `FAIL`**)

**Track B End-to-End Runtime Parity Failed (`offline_vs_runtime_parity_ok = False`)**, exposing a genuine shipped bug in frozen `T12`/`T13` (`ml/resolution_prediction/runtime_transforms.py`, lines `293–298`):

- **Observed Offline-vs-Runtime Discrepancy on Sealed `TEST`:**
  - **Intake (`n=2,789` supported):** max survival difference **`0.532347`** (`53.23 pp`), max competing-risk difference **`0.473440`**.
  - **Checkpoint (`n=1,874` supported):** max survival difference **`0.544817`** (`54.48 pp`), max competing-risk difference **`0.466216`**.
- **Consequence on Track B End-to-End Utility:**
  - Intake `168h AUROC`: degraded from **`0.732324`** (Track A) to **`0.572165`** (`ECE = 0.080120`, `BSS = -0.027599`).
  - Checkpoint `168h AUROC`: degraded from **`0.723084`/`0.723357`** (Track A) to **`0.580836`** (`ECE = 0.098093`, `BSS = -0.028172`).
  - Interval IPCW coverage degraded from `0.5008` / `0.5015` (Track A `p25–p75`) to `0.4088` (intake) / `0.3844` (checkpoint).
- **Exact Root Cause (Independently Confirmed Pre-TEST on `VAL`):**
  1. During `T12` bundle packaging (`runtime_engine.py`), `json.dumps(..., sort_keys=True, ...)` sorted the keys of `categorical_vocabularies` alphabetically (`['category_id', 'domain_id', 'intake_channel', 'jurisdiction_tier', 'prior_resolution_basis', 'resolved_state', 'severity_tier', 'sub_cohort_tag', 'workspace_id']`), whereas `output_feature_names` kept canonical insertion order (`domain_id__...`, `workspace_id__...`, `category_id__...`, ...).
  2. `RuntimeFeatureTransformer.transform_batch()` (`runtime_transforms.py`, `L295–297`) constructed `col_offsets` by iterating `self.metadata.categorical_vocabularies.items()` rather than locating column positions from `self.feature_names`.
  3. Consequently, one-hot categorical indicators were written into scrambled feature columns (`1.0` L-inf feature matrix mismatch vs `*_val_features.parquet` & `*_test_features.parquet`), while `T12`'s internal single-vs-batch parity test checked `predict_single` vs `predict_batch` against each other rather than against reference feature matrices.
- **Why Not Patched During T14:** Under `T14_FINAL_EVALUATION_PROTOCOL.md`, frozen `T12`/`T13` runtime modules and hashes were evaluated strictly as shipped without post-hoc modification. **Fixing `RuntimeFeatureTransformer` to derive `col_offsets` from `self.feature_names` (`T13-patch` + `VAL` matrix parity test) is mandatory before any future experimental milestone.**

---

## 2. Passing Security, Contract, Guardrail & Serialization Checks

All non-transform runtime contracts across **`3,750` intake + `2,519` checkpoint** `TEST` payloads passed with **zero failures**:

| Runtime Guardrail / Metric | Intake (`n = 3,750`) | Checkpoint (`n = 2,519`) |
|---|---|---|
| Operational `availability_status == "UNAVAILABLE"` (`include_research_diagnostics=False`) | **`3,750 / 3,750` (`100%`)** | **`2,519 / 2,519` (`100%`)** |
| Operational `sla_breach_probability = null`, `research_diagnostics = null` | `100%` verified | `100%` verified |
| `allow_operational_override=True` rejected (`OperationalAuthorizationError`) | Blocked | Blocked |
| Missing `ResearchPreviewAuthorization` rejected | Blocked | Blocked |
| Forged HMAC `ResearchPreviewAuthorization` rejected | Blocked | Blocked |
| `record_provenance="OPERATIONAL"` on research path rejected | Blocked | Blocked |
| Safeguarding exclusions (`CHILD_PROTECTION` / `WOMEN_SAFETY`) | `961 / 961` (`0` leaks) | `645 / 645` (`0` leaks) |
| Research gate breakdown (`AVAILABLE` / `LIMITED` / `UNAVAILABLE`) | `1,181 / 1,608 / 961` | `819 / 1,055 / 645` |
| Unsupported `2160h` leaks (`!= null`) | **`0`** | **`0`** |
| `CYBERCRIME 720h` leaks (`!= null`) | **`0`** | **`0`** |
| Checkpoint `252h` ownership switch (`<=252h` static vs `>252h` dedicated) | `—` | **`1,874 / 1,874` (`100%`)** |
| Checkpoint `ESS < 50` interval suppressions (`CYBER_HARASSMENT_SOCIAL`, `CYBER_SECURITY_ATTACKS`) | N/A (caution only in intake) | **`121 / 121` (`100%`)** |
| Single-vs-batch max difference (`n = 120` stratified sample/mode) | **`4.44e-16`** | **`0.0`** |
| Post-JSON conservation error `max |S + sum F_k - 1.0|` | **`7.216e-15`** | **`5.995e-15`** |
| Non-finite / `NaN` / `Inf` JSON serialization errors | **`0`** | **`0`** |
| Latency — single-record `p50` / `p95` (ms) | `0.569 ms` / `0.766 ms` | `0.561 ms` / `1.015 ms` |
| Latency — full-split batch / per-record mean (ms) | `1,796.91 ms` (`0.479 ms/rec`) | `1,125.01 ms` (`0.447 ms/rec`) |
