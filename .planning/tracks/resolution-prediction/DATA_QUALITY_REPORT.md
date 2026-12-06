# CIPHER View C V2 (`2.1.0-t04`) — Data Quality & Temporal Integrity Report

**Audit Target Comparison:** `v2` (`2.0.0-t03`, preserved) vs `v2_1` (`2.1.0-t04`, corrected)  
**Audit Engine:** [`ml/resolution_prediction/eda.py`](../../../ml/resolution_prediction/eda.py) (`audit_exported_cohort`)  
**Result:** **PASS** — all identified T03 temporal & checkpoint selection defects eliminated in `v2_1`.

---

## 1. Before vs After Structural & Leakage Audit (`25,000` Cases Each)

| Check Metric | T03 (`v2` Preserved) | T04 (`v2_1` Corrected) | Fix Applied |
|---|---|---|---|
| **Manifest SHA-256 & Parquet Row Counts** | Pass | Pass | Verified `verify_artifact_manifest()` |
| **Operational Training Eligible Rows** | `0` (`False`) | `0` (`False`) | Strictly quarantined experimental synthetic |
| **Duplicate Case / Snapshot IDs** | `0` / `0` / `0` | `0` / `0` / `0` | Unique deterministic sequences |
| **Non-Finite Floats (`NaN`/`Inf`)** | `0` | `0` | `allow_inf_nan=False` everywhere |
| **Cross-Split `case_id` / `case_group_id` Overlaps** | `0` / `0` | `0` / `0` | Duplicate clusters bounded within one split |
| **Latent Columns in Training Feature Sets** | `[]` (`0`) | `[]` (`0`) | Enforced via `assert_clean_feature_columns` |
| **Unknown Early-Censoring False Negatives** | `0` | `0` | Preserved `binary_breach_label = None` |
| **Outcome Overlap Past Subsequent Split Start** | **`3,646`** (`1,285` TRAIN, `1,227` CAL, `1,134` VAL) | **`0`** (`0%`) | Added strict split ascertainment cutoffs (`2026-08-31`, `2026-12-31`, `2027-04-15`, `2027-09-15`) |
| **Lifecycle Event Past Ascertainment Cutoff** | Checked `N/A` (`has_explicit_ascertainment=False`) | **`0 / 113,622`** | Type-I administrative cap at split cutoff |
| **Checkpoint Timing Mechanism** | Outcome-bounded `Uniform(1.0, 0.85 * Y_i)` -> `corr(t0, Y) = 0.77199` | Prospective landmarks `{6, 24, 72, 168, 336}h` (`Y > t0`) -> `corr(t0, Y) = 0.37344` | Removed `0.85 * Y_i` dependency (`16,949` eligible open checkpoints) |
| **`OFFICER_ASSIGNED` Latency Mechanism** | Clamped `min(0.4 * Y_i, Uniform(0.25, 6.0))` | Independent `Uniform(0.25, 6.0)` censored at `Y_i` | Removed `0.4 * Y_i` clamping (`corr = -0.00749` on `Y > 6h`) |
| **Unsupported Domain-Horizon Guard** | Silent `0.05` floor (`20x` weight) at `2160h` | Explicit `horizon_supported = False` (`0` weights used at `2160h`) | Domain-stratified left-limit KM support gate |

---

## 2. Missingness Matrix (`baseline_cases.parquet`, `v2_1`, `N = 25,000`)

Structured structural missingness mirrors verified benchmark gaps rather than random corruption:
- `police_pendency_prior_pct`: `1,632` nulls (`6.53%`) — concentrated strictly in `CHILD_PROTECTION` `STATE_UT` (`63.88%` missing in dev) where court Table 4A.61 must never replace missing police priors.
- `court_pendency_prior_pct`: `21,957` nulls (`87.83%`) — populated only for `WOMEN_SAFETY METRO_CITY` and `CHILD_PROTECTION STATE_UT`.
- `recovery_rate_prior_pct`: `10,048` nulls (`40.19%`) — populated for `CYBERCRIME` & `PROPERTY_THEFT` where recovery statistics exist.
- `resolved_state`: `1,597` nulls (`6.39%`) — `TIER_AGGREGATE_FALLBACK` metro cases without city-state key.
- `sub_cohort_tag`: `21,212` nulls (`84.85%`) — populated for `GENERAL_GRIEVANCES` (`SENIOR_CITIZENS` / `STANDARD`).
- Core identifiers, timestamps, taxonomy keys, outcomes, durations, and provenance have **`0` missing values**.

---

## 3. External Structural Benchmark Check (`NYC_311`)

Re-tested under standard verified TLS (zero certificate bypass permitted):
- Local Python TLS verification against `https://data.cityofnewyork.us/resource/erm2-nwe9.json` failed with `SSL: CERTIFICATE_VERIFY_FAILED: unable to get local issuer certificate` even with macOS `/etc/ssl/cert.pem`, confirming an upstream proxy/CA issuer constraint in this environment. Status recorded cleanly as `NETWORK_UNAVAILABLE_OR_BLOCKED` (`0` rows).
