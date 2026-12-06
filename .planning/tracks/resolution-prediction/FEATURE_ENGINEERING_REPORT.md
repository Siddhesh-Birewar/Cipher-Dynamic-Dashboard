# CIPHER Resolution Prediction V2 — Feature Engineering Report (`T05`, `2.1.0-t05`)

- **Branch:** `feature/resolution-prediction-v2`
- **Source Dataset:** Corrected `v2_1` cohort (`config_hash`: `a23e0f2e78c2115c18f4abf4b7bbdd1270ace54e33205ab57cd9187106668de7`, `source_dataset_hash`: `0cbe9ddf729adda7f4872fd084a6dd2e308008be5fbe575650528da3cedf6d64`)
- **Feature Module:** [`ml/resolution_prediction/features.py`](../../../ml/resolution_prediction/features.py)
- **Feature Schema / Transformer Version:** `2.1.0-t05`
- **Training Eligibility Provenance:** `is_synthetic: true`, `source_type: SYNTHETIC_CALIBRATED_V2`, `is_training_eligible_experimental: true`, `is_training_eligible_operational: false`

## 1. Feature Registry & Inclusion/Exclusion Decisions

`build_feature_registry()` audits all `21` candidate snapshot columns in [`ml/resolution_prediction/preprocessing.py`](../../../ml/resolution_prediction/preprocessing.py): **`16` included** (`12` shared across `intake` & `checkpoint`, `4` `checkpoint`-only causal mid-lifecycle inputs) and **`5` explicitly excluded** governance/metadata/incompatible fields.

| Candidate Field | Modes | Decision | Encoding / Handling | Operational Status |
|---|---|---|---|---|
| `domain_id` | `intake`, `checkpoint` | **INCLUDED** | TRAIN-fitted non-ordinal OHE + `__UNKNOWN__` | `AVAILABLE (GrievanceModel.domain_id)` |
| `workspace_id` | `intake`, `checkpoint` | **INCLUDED** | TRAIN-fitted non-ordinal OHE + `__UNKNOWN__` | `AVAILABLE (GrievanceModel.workspace_id)` |
| `category_id` | `intake`, `checkpoint` | **INCLUDED** | TRAIN-fitted non-ordinal OHE + `__UNKNOWN__` | `AVAILABLE (GrievanceModel.category_id)` |
| `sub_cohort_tag` | `intake`, `checkpoint` | **INCLUDED** | OHE `{SENIOR_CITIZENS, STANDARD, __MISSING__, __UNKNOWN__}` + `sub_cohort_tag_is_missing` | `REQUIRES_ADAPTER (derive from taxonomy/category config)` |
| `severity_tier` | `intake`, `checkpoint` | **INCLUDED** | Non-ordinal OHE `{LOW, MEDIUM, HIGH, CRITICAL, UNKNOWN, __UNKNOWN__}` + `severity_is_unknown` | `AVAILABLE (GrievanceModel.severity)` |
| `jurisdiction_tier` | `intake`, `checkpoint` | **INCLUDED** | Non-ordinal OHE `{METRO_CITY, STATE_UT, __UNKNOWN__}` | `REQUIRES_ADAPTER (CaseLocationRecord.jurisdiction_type)` |
| `resolved_state` | `intake`, `checkpoint` | **INCLUDED** | Frequency-capped TRAIN top-12 states + `__OTHER_STATE__`, `__MISSING__`, `__UNKNOWN__` + `resolved_state_is_missing` | `AVAILABLE_WITH_ADAPTER (CaseLocationRecord.state_or_ut)` |
| `prior_resolution_basis` | `intake`, `checkpoint` | **INCLUDED** | OHE `{EXACT_CITY, EXACT_STATE, TIER_AGGREGATE_FALLBACK, MISSING, __UNKNOWN__}` | `REQUIRES_SERVER_LOOKUP (taxonomy.resolve_location_and_priors)` |
| `intake_channel` | `intake`, `checkpoint` | **INCLUDED** | Canonical alias normalization (`Web Portal` $\to$ `PORTAL`, etc.) + TRAIN OHE + `__UNKNOWN__` | `AVAILABLE (GrievanceModel.intake_channel normalized)` |
| `has_initial_evidence` | `intake`, `checkpoint` | **INCLUDED** | Binary float `0.0` / `1.0` | `REQUIRES_CAUSAL_QUERY (EvidenceAttachment.created_at <= submitted_at)` |
| `police_pendency_prior_pct` | `intake`, `checkpoint` | **INCLUDED** | TRAIN z-score (mean-imputed only when paired with `police_pendency_prior_is_missing=1.0`) | `REQUIRES_SERVER_LOOKUP (taxonomy.resolve_location_and_priors)` |
| `recovery_rate_prior_pct` | `intake`, `checkpoint` | **INCLUDED** | TRAIN z-score paired with explicit `recovery_rate_prior_is_missing` | `REQUIRES_SERVER_LOOKUP` |
| `elapsed_at_observation_hours` | `checkpoint` | **INCLUDED** | `log1p(hours)` standardized on TRAIN landmarks (`elapsed_log1p_z`) | `AVAILABLE (now_utc - GrievanceModel.submitted_at)` |
| `stage_count_at_observation` | `checkpoint` | **INCLUDED** | TRAIN z-score (`stage_count_z`) | `AVAILABLE (COUNT GrievanceLifecycleEvent WHERE occurred_at <= t0)` |
| `evidence_supplemented_by_t0` | `checkpoint` | **INCLUDED** | Binary float `0.0` / `1.0` | `REQUIRES_CAUSAL_QUERY (EvidenceAttachment WHERE created_at <= t0)` |
| `clarifications_requested_by_t0` | `checkpoint` | **INCLUDED** | TRAIN z-score (`clarifications_count_z`) + `clarifications_has_any` | `AVAILABLE (CaseTimelineEvent WHERE created_at <= t0)` |
| `snapshot_index` | `—` | **EXCLUDED** | Dropped (`mode` is separate) | Pure mode metadata (`intake=0`, `checkpoint=1`) |
| `has_conditional_mid_lifecycle_features` | `—` | **EXCLUDED** | Dropped | Mode availability flag metadata |
| `is_restricted` | `—` | **EXCLUDED** | Dropped | Access-control RBAC metadata; redundant with domain/workspace |
| `court_pendency_prior_pct` | `—` | **EXCLUDED** | Dropped (`EXCLUDED_BY_DESIGN`) | Judicial trial delays, not police/grievance disposal times |
| `normalized_location_key` | `—` | **EXCLUDED** | Dropped (`Mapped upstream before transformer`) | High-cardinality city OHE overfitting & instability prevention |

## 2. Fit-on-TRAIN Normalization, Missingness & Cardinality Control

All statistics and vocabularies are fitted strictly on `TRAIN` rows (`15,000` intake cases; `10,197` landmark checkpoints) via `LifecycleFeatureTransformer.fit()`:
- Passing any row with `"split" != "TRAIN"`, target/censoring/latent keys (`observed_duration_hours`, `event_observed`, `latent_*`, `outcome_type`, `censoring_mechanism`, `split`, IDs), or `checkpoint`-only fields in `intake` mode raises `LeakageViolationError`.
- Non-finite (`NaN`/`Inf`), negative counts/elapsed durations, `stage_count < 1` at checkpoint, or out-of-range `[0, 100]` percentages raise `FeatureValidationError`.
- **Numeric `TRAIN` Parameters:**
  - `intake` (`n=15,000`):
    - `police_pendency_prior_pct`: `mean = 49.3218592071`, `std = 27.1539640707`, `count = 14049.0` (`951` structural missing rows flagged via `police_pendency_prior_is_missing = 1.0`).
    - `recovery_rate_prior_pct`: `mean = 25.4950200535`, `std = 17.5675727727`, `count = 8976.0` (`6,024` structural missing rows flagged via `recovery_rate_prior_is_missing = 1.0`).
  - `checkpoint` (`n=10,197`):
    - `police_pendency_prior_pct`: `mean = 49.4456358839`, `std = 27.1257417336`, `count = 9475.0`.
    - `recovery_rate_prior_pct`: `mean = 26.9786093509`, `std = 18.3160853463`, `count = 5839.0`.
    - `elapsed_log1p`: `mean = 3.5093537198`, `std = 1.2455499962`, `count = 10197.0`.
    - `stage_count`: `mean = 2.900657056`, `std = 0.9893205166`, `count = 10197.0`.
    - `clarifications_count`: `mean = 0.094439541`, `std = 0.2924392486`, `count = 10197.0`.
- **State Cardinality Capping (`top_state_cap = 12`):** `intake` and `checkpoint` cap `resolved_state` to the `12` most frequent `TRAIN` states plus `__OTHER_STATE__`, `__MISSING__`, and `__UNKNOWN__` (`15` dims total).

## 3. Output Dimensions, Ablation Masks & Conditional Landmark IPCW

| Mode | Full Dim | `no_geography` | `no_severity` | `no_pendency_priors` | `minimal_taxonomy_only` |
|---|---:|---:|---:|---:|---:|
| **`intake`** | `72` | `48` | `65` | `63` | `31` |
| **`checkpoint`** | `77` | `53` | `70` | `68` | `32` |

### Split Matrix Shapes, Target Tables & Unsupported Prediction Gate (`feature_matrix_manifest.json`)

| Mode & Split | Feature Rows | Feature Cols (`X` Dim + `3` IDs) | Target Rows | Target Cols | `is_supported_for_prediction=False` |
|---|---:|---:|---:|---:|---:|
| `intake` `TRAIN` | `15,000` | `75` (`72` + `3`) | `15,000` | `44` | `3,690` |
| `intake` `CAL` | `3,750` | `75` (`72` + `3`) | `3,750` | `44` | `961` |
| `intake` `VAL` | `2,500` | `75` (`72` + `3`) | `2,500` | `44` | `648` |
| `intake` `TEST` | `3,750` | `75` (`72` + `3`) | `3,750` | `44` | `961` |
| `checkpoint` `TRAIN` | `10,197` | `81` (`77` + `4`) | `10,197` | `33` | `2,604` |
| `checkpoint` `CAL` | `2,566` | `81` (`77` + `4`) | `2,566` | `33` | `683` |
| `checkpoint` `VAL` | `1,667` | `81` (`77` + `4`) | `1,667` | `33` | `440` |
| `checkpoint` `TEST` | `2,519` | `81` (`77` + `4`) | `2,519` | `33` | `645` |

- **Landmark-Conditional Residual IPCW (`checkpoint_*_targets.parquet`):** Residual targets do **not** reuse intake $t=0$ IPCW weights. Instead, `build_and_export_feature_matrices()` computes landmark-conditional ratios (`ipcw_estimand_scope = "CONDITIONAL_LANDMARK_RESIDUAL_G_RATIO"`, `landmark_cond_ipcw_event_weight` mean `0.8965`, max capped `20.0`) and gates residual milestone horizons (`residual_24h`, `residual_72h`, `residual_168h`: `10,197 / 10,197` supported in `TRAIN`; `residual_720h`: `7,020 / 10,197` supported in `TRAIN`, explicitly marking the remaining `3,177` high-$t_0$ rows `False`).
- **Unsupported Safeguarding & Unseen Categories:** `CHILD_PROTECTION` safeguarding rows trigger `SAFEGUARDING_UNVALIDATED_PENDING_T11` (`is_supported_for_prediction = False`), explaining all `3,690` / `961` / `648` / `961` (`intake`) and `2,604` / `683` / `440` / `645` (`checkpoint`) unsupported gates cleanly alongside unseen domain/workspace/category checks.

## 4. Serialization Safety & Train/Inference Parity

- Transformers persist strictly via deterministic **JSON-only** schemas (`intake_transformer.json`, SHA-256 `f87c704e6619e9a97668cdf5ff7261b3c12c90200787336f9beef38d33cc8a01`; `checkpoint_transformer.json`, SHA-256 `2aa3d4915b214c206fc32e5ec1a4b4075ef0c142e52238ea9a62a7a2369af846`) verified with internal `metadata_sha256` integrity checks and strict `TRANSFORMER_VERSION == "2.1.0-t05"` / `FEATURE_SCHEMA_VERSION == "2.1.0-t05"` validation (zero `pickle` or `joblib`).
- Parity verification across batch Parquet transforms, online single-payload inference, and JSON-reloaded transformers yielded:
  - `batch_vs_single_max_abs_diff = 0.0`
  - `json_reload_max_abs_diff = 0.0`
  - `within_1e_12_tolerance = true`
