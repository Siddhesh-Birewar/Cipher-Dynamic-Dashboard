# CIPHER V1 — Data Integration Pipeline & Lifecycle / SLA Engine

Standardized ML data pipeline, leakage-audited learning views, and FastAPI resolution/SLA inference engine for **CIPHER V1** (`taxonomy_version: "1.0.0"`).

---

## Part 1 — CIPHER V1 Data Pipeline (Phases 1–6)

All raw sources (`datasets/raw/`, `docs/sops/`) are cataloged, taxonomy-locked, PII-redacted, and unified into `datasets/unified/cipher_master_v1.parquet` (**108,996 rows**), then exported into **three strictly isolated learning views**:

- **View A — Supervised Classification (`datasets/training/classification/`):**
  - `v1_train.parquet` (**67,644**), `v1_val.parquet` (**8,325**), `v1_test.parquet` (**8,149**), `other_cybercrime_rejection.parquet` (**15,112**).
- **View B — RAG Case Memory & SOP Policy Index (`datasets/training/case_memory/`):**
  - `case_memory_corpus.parquet` (**99,214** rows: Phase 0.1 `train`/`val` + filtered Safecity & Hinglish auxiliary records; **0** overlap with `v1_test` or `other_cybercrime` test rows).
  - `sop_policy_index.json` (**12** SOP PDFs under `docs/sops/`).
- **View C — Lifecycle & SLA Prediction (`datasets/training/lifecycle_prediction/`):**
  - `lifecycle_calibrated_v1.parquet` (**25,000** rows across 5 domains, `source_type = "SYNTHETIC_CALIBRATED"`, calibrated from NCRB 2024 disposal/recovery priors and statutory SLAs in `configs/calibration/domain_sla_benchmarks.json`).

**Audit & Handoff Reports:**
- **11 / 11** automated leakage, taxonomy, PII, and right-censoring checks passed:
  - [Leakage & Privacy Audit Report](reports/leakage_report.md)
  - [Dataset Quality Report](reports/dataset_quality_report.md)
  - [Team Handoff Guide](reports/TEAM_HANDOFF_README.md)

**Google Drive Dataset Handoff (Parquet Views & Role-Scoped Bundles):**
- Download `handoff_packages/` from: **https://drive.google.com/drive/folders/1NX-uI_fzvH3tH4_z0T7gMwGTIoMetSkp?usp=drive_link**

---

## Part 2 — View C Resolution & SLA Engine (Steps 1–4)

Intake-time ($t = 0$) SLA breach risk and right-censored survival prediction across 5 domains (`CYBERCRIME`, `WOMEN_SAFETY`, `PROPERTY_CRIME`, `SENIOR_CITIZENS`, `CHILD_PROTECTION`):

- **SLA Breach Classifier (`models/lifecycle/02_train_sla_breach_classifier.py`):**
  - `LogisticRegression` with `isotonic` calibration — **`0.7478` test ROC-AUC**, `0.1999` test Brier Score (`n = 3,750`).
- **Right-Censored Survival Model (`models/lifecycle/03_train_survival_model.py`):**
  - `LogNormalAFTFitter` (`penalizer=0.05`) — **`0.8573` test C-index**, `607.85` hrs resolved-cases MAE (`n = 3,750`).
- **FastAPI Serving Contract (`models/lifecycle/api.py`, `models/lifecycle/inference.py`):**
  - [View C Step 4 API Contract & Verification Report](reports/view_c_step4_api_contract.md)

### Quickstart

```bash
pip install -r requirements.txt

# Run automated API tests (9/9 passed)
pytest models/lifecycle/test_api.py -v

# Start FastAPI server
uvicorn models.lifecycle.api:app --host 0.0.0.0 --port 8000
```
