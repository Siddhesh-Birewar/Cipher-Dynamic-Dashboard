# T14-R1 End-to-End Runtime Parity Report (`VAL` & `CAL` Only)

- **Runtime Engine:** `HybridResolutionEngine` (`2.1.2-t14-r1`) over unchanged bundle `runtime_bundle_v2_1_t12.json` (`2.1.0-t12`, `sha256 = 0308984babf3edaa36b6ecf6476c64012696d422d9b60ea586e8901c22da3cdd`)
- **Trusted Release Pin:** `trusted_release_v2_1_t13.json` (`release_metadata_sha256 = 6db2b0f0ce841d3105214cb41fa83226655cc4bcd59aa1b1177475fcef35bf8c`)
- **Evaluation Scope:** `10,483` non-`TEST` records across `VAL` (`2,500` intake, `1,667` checkpoint) and `CAL` (`3,750` intake, `2,566` checkpoint). Sealed `TEST` was **not accessed**.

---

## 1. End-to-End Numerical Parity Against Offline Models

Comparison performed between `HybridResolutionEngine.predict_batch(..., include_research_diagnostics=True)` and independent offline execution (`LifecycleFeatureTransformer` + `T08` AFT / Competing-Risk Cox + `T10` frozen calibrators) on each owner model's native feature space:

| Split & Mode | Total (`N`) | Supported Model Rows | Safeguarded `UNAVAILABLE` Rows (`0` Leaks) | Survival Prob Max Abs Diff (Native Space) | Competing-Risk `S_all` Max Diff | Competing-Risk `CIF` Max Diff | Uncertainty Intervals (`p25-p75`, `p10-p90`) Max Diff | Single vs Batch Max Diff | Post-JSON Conservation Error `max |S + sum F_k - 1|` |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **`VAL intake`** | `2,500` | `1,852` | `648` | **`4.441e-16`** | **`0.0`** | **`0.0`** | **`0.0`** (`992` uncapped `50%` intervals) | **`4.441e-16`** | **`6.661e-15`** |
| **`VAL checkpoint`** | `1,667` | `1,227` | `440` | **`0.0`** dedicated / **`5.551e-16`** static cond. | **`0.0`** | **`0.0`** | **`0.0`** (`729` uncapped `50%` intervals) | **`5.551e-16`** | **`5.107e-15`** |
| **`CAL intake`** | `3,750` | `2,789` | `961` | **`4.441e-16`** | **`0.0`** | **`0.0`** | **`0.0`** (`1,498` uncapped `50%` intervals) | **`4.441e-16`** | **`6.661e-15`** |
| **`CAL checkpoint`** | `2,566` | `1,883` | `683` | **`0.0`** dedicated / **`5.551e-16`** static cond. | **`1.110e-16`** | **`1.998e-15`** | **`0.0`** (`1,108` uncapped `50%` intervals) | **`4.441e-16`** | **`4.885e-15`** |

### Structural Note on Static Conditional Reference Comparison (`calibration.py`)

When comparing runtime checkpoint static-conditional predictions (`t0 <= 252h`) specifically against `calibration.py`'s legacy offline helper `_apply_static_conditional_with_calibrator()`, a bounded **`1.333e-03`** (`VAL`) / **`1.359e-03`** (`CAL`) maximum survival difference occurs (`~0.136 pp`). Diagnostic inspection on row `1140` (`Uttar Pradesh`, `t0 = 6.0h`) confirmed the exact reason:

1. `HybridResolutionEngine` computes `intake_loglogistic` inputs using `in_tf.transform_batch(SELECTED_INTAKE_INPUT_FIELDS)` — matching the model's true `intake` training standardization (`police_pendency_prior_z` delta `0.0061`, `recovery_rate_prior_z` delta `0.1789`) and state indicator (`resolved_state__Madhya Pradesh`). When compared against true `in_tf` offline static-conditional evaluation, runtime agrees to **`5.551e-16`**.
2. `_apply_static_conditional_with_calibrator` in `calibration.py` approximated `intake` vectors directly from `cp_data.x` (`checkpoint`-standardized columns, zero-filling `resolved_state__Madhya Pradesh` absent from `cp_tf`). Per T14-R1 constraints (`do not modify T05 statistics, T08 parameters, or T10 calibrators`), both upstream `calibration.py` and `runtime_engine.py`'s `in_tf` intake-view transform are preserved unchanged and explicitly documented.

---

## 2. Invariant & CPU Latency Benchmark Summary

- **Operational Invariant (`100%`):** With `include_research_diagnostics=False`, all evaluated rows return `availability_status == "UNAVAILABLE"`, `sla_breach_probability = None`, and `research_diagnostics = None`.
- **Unsupported Horizon & Safeguarding Leaks:** `0` `2160h` leaks, `0` `CYBERCRIME 720h` leaks, and `0` safeguarding leaks (`CHILD_PROTECTION` / `WOMEN_SAFETY`) across all `10,483` evaluations.
- **CPU Runtime Latency (Apple Silicon local benchmark):**
  - `VAL intake`: `997.77 ms` batch (`0.3991 ms/rec`), single `p50 = 0.5508 ms` / `p95 = 0.6080 ms`
  - `VAL checkpoint`: `645.07 ms` batch (`0.3870 ms/rec`), single `p50 = 0.5391 ms` / `p95 = 0.5724 ms`
  - `CAL intake`: `1,572.52 ms` batch (`0.4193 ms/rec`), single `p50 = 0.5512 ms` / `p95 = 0.5981 ms`
  - `CAL checkpoint`: `994.21 ms` batch (`0.3875 ms/rec`), single `p50 = 0.5500 ms` / `p95 = 0.5890 ms`
