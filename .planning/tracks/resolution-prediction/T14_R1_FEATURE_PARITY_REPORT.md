# T14-R1 Feature Transformation Parity Report

- **Target Component:** `RuntimeFeatureTransformer` ([`runtime_transforms.py`](file:///Users/siddheshbirewar/Projects/Cipher-Dynamic-Dashboard-integration/ml/resolution_prediction/runtime_transforms.py))
- **Transformer Implementation Version:** `2.1.2-t14-r1` (`RUNTIME_TRANSFORMER_IMPL_VERSION`)
- **Feature Schema Version:** `2.1.0-t05` (`intake`: `72` dims; `checkpoint`: `77` dims)

---

## 1. Root Cause Analysis Confirmed

During `T12` JSON packaging (`runtime_engine.py`), canonical JSON serialization (`json.dumps(..., sort_keys=True)`) sorted the keys of `categorical_vocabularies` alphabetically:

`['category_id', 'domain_id', 'intake_channel', 'jurisdiction_tier', 'prior_resolution_basis', 'resolved_state', 'severity_tier', 'sub_cohort_tag', 'workspace_id']`

Meanwhile, `output_feature_names` preserved canonical `T05` column order (`domain_id__...`, `workspace_id__...`, `category_id__...`, etc.). The prior `RuntimeFeatureTransformer` implementation built `col_offsets` by iterating `metadata.categorical_vocabularies.items()` sequentially and incremented a sequential `idx += 1` numeric cursor, silently misrouting one-hot categorical indicators across scrambled feature coordinates whenever metadata keys were alphabetically sorted (`1.0` L-inf matrix error).

---

## 2. Canonical Indexing Fix (`2.1.2-t14-r1`)

`RuntimeFeatureTransformer.__init__` now enforces `verify_canonical_feature_contract()`:

1. Indexes `output_feature_names` explicitly into `name_to_idx`, rejecting empty names, non-string names, or duplicate feature columns (`IncompatibleTransformerError`).
2. Validates every required categorical column (`_REQUIRED_CATEGORICAL_COLUMNS`: `domain_id`, `workspace_id`, `category_id`, `sub_cohort_tag`, `severity_tier`, `jurisdiction_tier`, `prior_resolution_basis`, `intake_channel`, `resolved_state`), checks sentinel tokens (`__UNKNOWN__`, plus `__MISSING__`/`__OTHER_STATE__` where applicable), and binds each `(col, token)` strictly to `name_to_idx[f"{col}__{token}"]` via `self._cat_feature_index[col][token]`.
3. Binds each canonical numerical/missingness indicator (`_BASE_NUMERIC_AND_INDICATOR_FEATURES` + mode-conditional `_CHECKPOINT_EXTRA_FEATURES`) explicitly via `self._num_feature_index[num_col]`, enforcing unique non-overlapping column ownership (`claimed_indices`) covering 100% of `output_feature_names`.
4. Validates all required `numeric_stats` entries (`mean` finite float, `std` finite and strictly `> 0.0`) and guards transformed float64 arrays against any non-finite output (`np.isfinite`).

---

## 3. Observed Non-`TEST` Feature Parity Verification (`0.0` Error)

| Split | Mode | Sample Size (`N`) | Feature Dims | Categorical Diff vs Parquet (`max |diff|`) | Numeric/Indicator Diff vs Parquet (`max |diff|`) | Runtime vs `LifecycleFeatureTransformer` (`max |diff|`) |
|---|---|---:|---:|---:|---:|---:|
| `TRAIN` | `intake` | `15,000` | `72` | **`0.0`** | **`0.0`** | **`0.0`** |
| `CAL` | `intake` | `3,750` | `72` | **`0.0`** | **`0.0`** | **`0.0`** |
| `VAL` | `intake` | `2,500` | `72` | **`0.0`** | **`0.0`** | **`0.0`** |
| `TRAIN` | `checkpoint` | `10,197` | `77` | **`0.0`** | **`0.0`** | **`0.0`** |
| `CAL` | `checkpoint` | `2,566` | `77` | **`0.0`** | **`0.0`** | **`0.0`** |
| `VAL` | `checkpoint` | `1,667` | `77` | **`0.0`** | **`0.0`** | **`0.0`** |

- **Ablation Parity:** All 5 ablations (`full`, `no_geography`, `no_severity`, `no_pendency_priors`, `minimal_taxonomy_only`) matched `0.0` index and slice equality across `intake` and `checkpoint`.
- **Key-Order Permutation & Corruption Suite ([`test_t14_r1_runtime_feature_parity.py`](file:///Users/siddheshbirewar/Projects/Cipher-Dynamic-Dashboard-integration/ml/resolution_prediction/tests/test_t14_r1_runtime_feature_parity.py)):** Verified invariance across original order, `sort_keys=True` alphabetical order, reversed order, and 5 deterministic seeded shuffles (inner vocabulary lists reversed + JSON roundtrip), while proving `_legacy_buggy_dict_order_encode` fails on the `sort_keys=True` representation. Also verified fail-closed rejection on duplicate columns, missing required columns, unexpected extra columns, `std <= 0`, and missing `__UNKNOWN__` sentinels.
- **Sealed `TEST` Isolation:** `*_test_*.parquet` was **never read or touched**.
