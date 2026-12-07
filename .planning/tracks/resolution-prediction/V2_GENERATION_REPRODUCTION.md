# CIPHER View C V2 — Generation & Reproduction Guide

**Version:** `2.0.0-t03`  
**Isolated Environment:** `ml/resolution_prediction/` (`uv`, Python `3.12`, `numpy==2.5.5`, `pyarrow==20.0.0`, `pydantic==2.14.4`)

---

## 1. Exact Reproducible Generation Command

From `ml/resolution_prediction/`:

```bash
uv lock --check
uv sync --frozen --dev
PYTHONPATH=../.. uv run python -m ml.resolution_prediction.cli generate --stress-cases 500 --check-nyc311
```

This deterministically generates (to gitignored `ml/artifacts/resolution_prediction/v2/`):
1. **Baseline cohort (`25,000` cases):** `ml/artifacts/resolution_prediction/v2/baseline/`
2. **Stress verification cohorts (`500` cases each):** `ml/artifacts/resolution_prediction/v2/stress/{baseline_non_informative,heavy_tail_mixture,missing_priors_stress,surge_censoring_shift}/`
3. **Bounded external NYC 311 check (if reachable):** `ml/artifacts/resolution_prediction/v2/nyc311_structural_benchmark_check.json`

To generate a lightweight verification slice (as executed in CI):

```bash
PYTHONPATH=../.. uv run python -m ml.resolution_prediction.cli generate \
  --output-dir /tmp/cipher_v2_ci_cohort \
  --baseline-cases 250 \
  --stress-cases 100
```

---

## 2. Programmatic Manifest & Integrity Check

```python
from pathlib import Path
from ml.resolution_prediction.preprocessing import verify_artifact_manifest

manifest = verify_artifact_manifest(Path("ml/artifacts/resolution_prediction/v2/baseline"))
print(manifest["config_hash"], manifest["counts"]["unique_cases"])
```

Every `.parquet` table and `schema_and_columns.json` has its `SHA-256` checksum and exact Parquet row count verified against `dataset_manifest.json`.
