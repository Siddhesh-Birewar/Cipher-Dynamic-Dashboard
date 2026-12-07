# CIPHER — T13 Developer & CI Runtime Packaging Setup (`feature/case-prediction-integration`)

---

## 1. Backend Environment & Minimal Dependencies

`backend/pyproject.toml` (`backend/uv.lock`) installs **44 locked packages**, adding only minimal `numpy>=2.0,<3.0` (`2.5.5`) for vectorized pure-JSON survival inference. Offline libraries (`pyarrow`, `scipy`, `scikit-learn`, `xgboost`, `joblib`, `dill`) remain strictly isolated inside `ml/resolution_prediction/`.

```bash
cd backend
uv lock --check
uv sync --frozen --dev
```

---

## 2. Reproducible Development Runtime Artifact Installation

Runtime bundles under `ml/artifacts/resolution_prediction/v2_1/` are **gitignored**. Without retraining models (`T00`–`T11`), install & verify an approved release bundle against the committed trusted release pin ([`scripts/resolution_prediction_release_pin.json`](../../../scripts/resolution_prediction_release_pin.json)):

```bash
# Install from an approved local/shared v2_1 artifact directory and verify digest:
./backend/.venv/bin/python scripts/install_resolution_prediction_bundle.py \
  --source-v2-1-dir /path/to/approved/v2_1

# Or verify existing installed local runtime bundle:
./backend/.venv/bin/python scripts/install_resolution_prediction_bundle.py --verify-only
```

If runtime artifacts are not present on a developer or CI machine, CIPHER FastAPI continues functioning cleanly (`dependencies["resolution_prediction"].status == "unavailable"`, all case routes operational).

---

## 3. Backend Environment Variables (`CIPHER_*`)

- `CIPHER_RESOLUTION_PREDICTION_ENABLED=true` *(default `true`; disables cleanly when `false`)*
- `CIPHER_RESOLUTION_PREDICTION_BUNDLE_DIR` *(default `ml/artifacts/resolution_prediction/v2_1/t12_runtime_bundle`)*
- `CIPHER_RESOLUTION_PREDICTION_ALLOWED_ROOT` *(default `ml/artifacts/resolution_prediction/v2_1`)*
- `CIPHER_RESOLUTION_PREDICTION_TRUSTED_RELEASE_PATH` *(default `.../t13_release/trusted_release_v2_1_t13.json`, outside `bundle_dir`)*
- `CIPHER_RESOLUTION_PREDICTION_RELEASE_PIN_PATH` *(default `scripts/resolution_prediction_release_pin.json`, independent trust anchor)*
- `CIPHER_RESOLUTION_PREDICTION_EXPECTED_RELEASE_SHA256` *(optional env override; defaults to pin `6db2b0f0ce841d3105214cb41fa83226655cc4bcd59aa1b1177475fcef35bf8c`)*
- `CIPHER_RESOLUTION_PREDICTION_TIMEOUT_SECONDS=2.0`
- `CIPHER_RESEARCH_PREVIEW_ENABLED=false` *(strictly prohibited in `staging`/`production`; set `true` in local `development` only when intentionally reviewing synthetic research preview curves)*
- `CIPHER_RESEARCH_PREVIEW_HMAC_SECRET` *(server-only non-prod secret; never exposed to browser/logs)*
