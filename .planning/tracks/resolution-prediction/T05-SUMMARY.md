# T05 Summary — Consistent Train/Inference Feature Engineering

- **Branch & Environment:** `feature/resolution-prediction-v2` in `~/Projects/Cipher-Dynamic-Dashboard-respred-v2` (`ml/resolution_prediction/`, `uv` isolated Python `3.12`, zero model-training libraries installed, zero modifications to V1/`data-and-lifecycle/`, frozen taxonomy, `ci.yml`, or dashboard branches).
- **Source Dataset Used (Read-Only):** `ml/artifacts/resolution_prediction/v2_1/baseline/` (`25,000` unique cases, `25,000` intake snapshots, `16,949` prospective checkpoint snapshots, `41,949` total snapshots, `113,622` events).

## Delivered Code & CI

1. **Unified Feature Module ([`ml/resolution_prediction/features.py`](../../../ml/resolution_prediction/features.py), schema/transformer version `2.1.0-t05`):**
   - `build_feature_registry()`: audits all `21` candidate columns (`16` included: `12` intake+checkpoint, `4` checkpoint-only; `5` excluded: `snapshot_index`, `has_conditional_mid_lifecycle_features`, `is_restricted`, `court_pendency_prior_pct`, `normalized_location_key`).
   - `LifecycleFeatureTransformer`: deterministic `TRAIN`-only `.fit()`, `.transform_single()`, `.transform_batch()`, `.ablation_indices()` (`full`, `no_geography`, `no_severity`, `no_pendency_priors`, `minimal_taxonomy_only`), top-`12` `resolved_state` capping, explicit `__UNKNOWN__` / `__MISSING__` / `_is_missing` handling, canonical channel alias normalization, strict target/latent/future-field `LeakageViolationError` & numeric `FeatureValidationError` checks, and tamper-checked JSON-only serialization (`save_json` / `load_json` verifying `metadata_sha256` and pinned versions).
   - `build_and_export_feature_matrices()`: exports split `TRAIN` / `CAL` / `VAL` / `TEST` feature & joined target Parquets for `intake` (`72` features) and `checkpoint` (`77` features), computing true landmark-conditional residual IPCW ratios (`CONDITIONAL_LANDMARK_RESIDUAL_G_RATIO`) and residual horizon support flags (`residual_{24,72,168,720}h_horizon_supported`).
2. **CLI & CI Integration:**
   - Added `features` subcommand in [`ml/resolution_prediction/cli.py`](../../../ml/resolution_prediction/cli.py).
   - Extended [`.github/workflows/ml-resolution-prediction.yml`](../../../.github/workflows/ml-resolution-prediction.yml) to exercise `cli features` on `/tmp/cipher_v2_1_ci_cohort`.
3. **Verification Suite ([`ml/resolution_prediction/tests/test_t05_features_and_parity.py`](../../../ml/resolution_prediction/tests/test_t05_features_and_parity.py)):**
   - Added `5` tests covering registry exclusions, `TRAIN`-only fit & `is_restricted` invariance, batch/single/alias parity ($\le 10^{-12}$), unsupported safeguarding/unknown category flags, invalid numeric/target/future-checkpoint rejection, JSON reload/tamper/version checks, and split Parquet join & conditional IPCW scope verification.

## Verification Metrics (`v2_1/features/`)

- **Static & Unit Checks:** `uv lock --check`, `uv run ruff check .`, `uv run ruff format --check .`, and `uv run pytest -v` (`29 passed in 2.76s`).
- **Feature Dimensions & Splits:** `intake` (`15,000` TRAIN / `3,750` CAL / `2,500` VAL / `3,750` TEST $\times$ `72` features); `checkpoint` (`10,197` TRAIN / `2,566` CAL / `1,667` VAL / `2,519` TEST $\times$ `77` features).
- **Parity Checks:** `batch_vs_single_max_abs_diff = 0.0`, `json_reload_max_abs_diff = 0.0`, `within_1e_12_tolerance = true`.
- **Documentation Written:** [`FEATURE_ENGINEERING_REPORT.md`](./FEATURE_ENGINEERING_REPORT.md), [`FEATURE_INTEGRATION_CONTRACT.md`](./FEATURE_INTEGRATION_CONTRACT.md), [`T06-PLAN.md`](./T06-PLAN.md), and updated `STATE.md` / `ROADMAP_T00_T14.md`.

**Stop Status:** T05 complete; no prediction models trained (`T06` awaits authorization).
