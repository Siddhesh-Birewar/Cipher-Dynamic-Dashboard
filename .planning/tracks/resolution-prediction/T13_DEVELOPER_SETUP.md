# CIPHER — T13 Developer & CI Runtime Packaging Setup

**Target Audience:** Engineers integrating `ml/resolution_prediction/` runtime inference into the merged backend after cross-branch approval.

---

## 1. Repository State of Generated Runtime Bundles

All artifacts under `ml/artifacts/resolution_prediction/v2_1/` (including `t12_runtime_bundle/` and `t13_release/`) are **gitignored** locally and are **not** committed to git history.
CI tests (`tests/test_t12_runtime_engine.py`, `tests/test_t13_runtime_security.py`) synthesize isolated temporary bundles in `pytest` `tmp_path` so ML CI runs cleanly without large git binaries.

---

## 2. Local & Staging Bundle Build / Packaging Workflow

To build or refresh the full local `v2_1` runtime bundle (`runtime_bundle_v2_1_t12.json` = `1,568,679` B) and external trusted release metadata (`trusted_release_v2_1_t13.json`):

```bash
cd ml/resolution_prediction
PYTHONPATH=../.. uv run python -m ml.resolution_prediction.cli runtime
```

This command verifies upstream `T05`/`T06`/`T08`/`T10`/`T11` hashes (never touching `TEST`) and emits:
- `ml/artifacts/resolution_prediction/v2_1/t12_runtime_bundle/runtime_bundle_v2_1_t12.json`
- `ml/artifacts/resolution_prediction/v2_1/t12_runtime_bundle/t12_runtime_manifest.json`
- `ml/artifacts/resolution_prediction/v2_1/t13_release/trusted_release_v2_1_t13.json` *(strictly outside `bundle_dir`)*
- `ml/artifacts/resolution_prediction/v2_1/t12_runtime_bundle/t12_benchmark_report.json`

---

## 3. Production / Staging Environment Separation & Configuration

1. **Bundle Directory vs External Release Metadata:**
   - Mount/deploy `t12_runtime_bundle/` read-only into the backend container (e.g. `CIPHER_RUNTIME_BUNDLE_DIR`).
   - Store `trusted_release_v2_1_t13.json` separately (e.g., signed release metadata config / secret mount `CIPHER_TRUSTED_RELEASE_PATH`), strictly **outside** `bundle_dir`.
   - Load exclusively with:
     ```python
     engine = HybridResolutionEngine.from_bundle_dir(
         bundle_dir,
         trusted_release_path=trusted_release_path,
         require_trusted_release=True,
         allowed_root=bundle_root,
     )
     ```
2. **Research-Preview Server HMAC Secret:**
   - Set `CIPHER_RESEARCH_PREVIEW_HMAC_SECRET` in `dev` / `research_sandbox` environments (`>= 32` bytes random entropy).
   - Leave research-preview routes disabled in `prod`.
3. **Offline vs Online Python Dependency Separation:**
   - Online FastAPI runtime requires only `pydantic` + standard library (+ `numpy` vector helpers in `runtime_engine.py` / `runtime_transforms.py`).
   - Do **not** install `pyarrow`, `scipy`, `scikit-learn`, `xgboost`, or `joblib` into `backend/pyproject.toml`; keep offline training packages isolated in `ml/resolution_prediction/pyproject.toml`.
   - Before adding lightweight `numpy` (or porting final NumPy dot products to stdlib lists) in `backend/pyproject.toml`, confirm deployment image constraint during post-merge integration.
