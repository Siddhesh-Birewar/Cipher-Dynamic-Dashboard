# CIPHER Manual Evaluation & Demo Reset Plan (Isolated Dev Environment)

> **Status:** Backup created & Dry-Run verified. **NO demo records have been deleted** — awaiting explicit user approval before running `reset-demo`.

## 1. Environment & Database Inventory
- **Target Database:** PostgreSQL 16 (`cipher_postgres_dev` container at `127.0.0.1:5433/cipher_dev`)
- **Mode Guard:** Strictly restricted to `CIPHER_AUTH_MODE=development` / `CIPHER_ENV=test`.
- **Disposition Verification:** Currently contains **12** grievances — **100% disposable fictional fixtures (`is_demo = True`, `demo_provenance = CIPHER_D05_DEV_FIXTURE`)** and **0 non-demo operational cases**.
- **Intake Endpoint Check:** No public/admin HTTP `POST /api/v1/grievances` creation endpoint exists (Module A intake awaits teammate integration). Rather than inventing an unapproved production API or bypassing security, a guarded development CLI harness ([scripts/dev_testing_env.py](file:///Users/siddheshbirewar/Projects/Cipher-Dynamic-Dashboard-ds02/scripts/dev_testing_env.py)) uses existing SQLAlchemy models and `BackendConfigRegistry` validation.

## 2. Recoverable Backup Created
Captured via `uv run --directory backend python ../scripts/dev_testing_env.py backup`:
- **Directory:** `.backups/manual-testing/20261208T161137Z/` (excluded from Git via `.gitignore`)
- **PostgreSQL SQL Dump:** `cipher_dev_backup.sql` (`675,055` bytes, SHA-256 `09546cf9b19a5132cfb6fe0fd288cff5b7805ec0ea319c92b937c91877973607`)
- **Evidence Objects Archive:** `evidence_backup.tar.gz` (SHA-256 `2f723626c3c479b917ca0e54bc2479792c10aea12b65a4a79fd13b18f03a46e9`)
- **Restore Command:**
  ```bash
  docker exec -i cipher_postgres_dev psql -U cipher_dev -d cipher_dev < .backups/manual-testing/20261208T161137Z/cipher_dev_backup.sql
  ```

## 3. Dry-Run Deletion Scope Report (`scripts/dev_testing_env.py dry-run`)
If you approve resetting existing demo grievances before personal testing, the transactional reset (`DELETE ... WHERE is_demo = TRUE`) removes **only**:
- **Grievances (`grievances`):** `12` (`CIP-DEMO-2026-0042` through `CIP-DEMO-2026-0115`)
- **Dependent Demo Child Rows:**
  - `case_timeline_events`: `231`
  - `grievance_lifecycle_events`: `154`
  - `case_audit_entries`: `34`
  - `case_investigation_tasks`: `30`
  - `case_location_records`: `12`
  - `grievance_intake_records`: `11`
  - `case_workflow_states`: `10`
  - `case_sla_escalations`: `8`
  - `case_citizen_contact_profiles`: `7`
  - `evidence_attachments`: `4` (plus backing `evidence/objects/*` files on disk)
  - `evidence_ocr_records`: `2`
  - `case_communication_messages`: `1`
  - `case_investigation_notes`: `1`
  - `priority_override_logs`: `1`
- **Strictly Preserved (Untouched):**
  - `alembic_version`: `1`
  - `configuration_references`: `10`
  - `departments`: `7`
  - `audit_logs`: `1,945` (append-only operational access trail)
  - All dev personas (`DEV_CYBER_ADMIN`, `DEV_FIN_FRAUD_OFFICER`, `DEV_WOMEN_SAFETY_OFFICER`, etc.), ML bundle artifacts, Alembic migrations, automated test suites, and any non-demo rows (`is_demo = FALSE`).

## 4. How to Run Approved Reset & Import Personal Fictional Grievances
1. **Execute Transactional Demo Reset (only once approved):**
   ```bash
   uv run --directory backend python ../scripts/dev_testing_env.py reset-demo \
     --confirm-delete-demo \
     --backup-manifest .backups/manual-testing/20261208T161137Z/backup_manifest.json
   ```
2. **Generate Starter JSON Template from Live Registry Configs:**
   ```bash
   uv run --directory backend python ../scripts/dev_testing_env.py template > my_eval_cases.json
   ```
3. **Import Personal Fictional Grievances:**
   ```bash
   uv run --directory backend python ../scripts/dev_testing_env.py import-json my_eval_cases.json
   ```
   Imported cases use live `BackendConfigRegistry` validation (dynamic fields, initial stage, SLA/location/intake models) without hardcoding forecasts or fake outcomes, so you can personally exercise evidence upload/ClamAV/OCR, stage advancement, task checklists, SLA pause/extension, communications, and PDF/CSV exports directly in the UI.
