# T01 — Dataset Discovery, V1 Environment Reproduction & Genuine Lifecycle Sources

**Branch:** `feature/resolution-prediction-v2` (from `569bcdc13247e1450fec65fd879b7ade01295974`)
**Preserve Unchanged:** All `data-and-lifecycle/` V1 artifacts and all non-V2 branches remain unmodified.

---

## 1. Authorized Handoff Status (`lifecycle_calibrated_v1.parquet`)
- Checked authorized team handoff URL (`https://drive.google.com/drive/folders/1NX-uI_fzvH3tH4_z0T7gMwGTIoMetSkp?usp=drive_link`) via HTTP GET; it resolves to Google Sign-In (`https://accounts.google.com/v3/signin/...`, title `Google Drive: Sign-in`) with zero connected Drive plugins on host. Access control was **not** bypassed; the remote `.parquet` binary SHA-256 remains unverified until authenticated access is provided.
- No unrelated master or View A/B datasets were downloaded.

## 2. V1 Reproduction in Isolated Compatible Environment (`/tmp/cipher_v1_repro_venv`)
Installed exact pinned `data-and-lifecycle/requirements.txt` (`Python 3.12.16`, `scikit-learn==1.9.1`, `lifelines==0.30.3`, `pandas==2.3.3`, `pyarrow==25.0.1`, `fastapi==0.165.1`, `joblib==1.6.0`, `pytest==9.2.0`) inside isolated `/tmp/cipher_v1_repro_venv`:

### A. API Serving Contract (`pytest models/lifecycle/test_api.py -v`)
- **Result:** **`9 passed, 5 warnings in 18.34s`** (versus host Python `3.13.9` `8 failed, 1 passed` `503`).
- Observed `UserWarning: Found unknown categories in columns [3] during transform` on `"Mumbai"` because `domain_sla_benchmarks.json` stores `"Mumbai (Maharashtra)"`.

### B. Deterministic Seed-42 V1 Test Metrics Reproduction (In-Memory Only, Zero Disk Writes)
Executed frozen `scripts/05c_export_view_c_lifecycle.py:generate_lifecycle_dataset` strictly in memory with `SEED=42` against `domain_sla_benchmarks.json` and evaluated the committed V1 artifacts (`sla_breach_model.joblib`, `survival_model.joblib`) on `test` (`n=3,750`):
- **Dataset Shape & Splits Confirmed:** `(25000, 15)`, `train=17,500`, `val=3,750`, `test=3,750`, `is_right_censored=12,269`.
- **Step 2 (`sla_breach_model.joblib`):** `ROC-AUC = 0.7478` (matches `0.7478`), `PR-AUC = 0.6447` (reported `0.6445`), `Brier = 0.1999` (matches `0.1999`), `LogLoss = 0.6044` (matches `0.6044`).
- **Step 3 (`survival_model.joblib`):** `C-index = 0.8573` (matches `0.8573`), `Resolved MAE = 607.85 hrs` (matches `607.85`).
- **Measured V1 Early-Censoring Target Corruption (`elapsed_hours <= statutory_sla_hours` & `is_right_censored=True` wrongly labeled `sla_breached=False`):**
  - Total across `25,000` rows: **`4,177` rows (`16.71%` of dataset, `34.05%` of all right-censored cases)**:
    - `CYBERCRIME`: `1,008 / 5,000` (`20.16%`; `1,761` metro = `35.2%`)
    - `WOMEN_SAFETY`: `709 / 5,000` (`14.18%`; `1,705` metro = `34.1%`)
    - `PROPERTY_CRIME`: `726 / 5,000` (`14.52%`; `1,692` metro = `33.8%`)
    - `SENIOR_CITIZENS`: `765 / 5,000` (`15.30%`; **`0` metro = `0.0%`**)
    - `CHILD_PROTECTION`: `969 / 5,000` (`19.38%`; `1,751` metro = `35.0%`)

### C. Live Multi-Domain Inference Reproduction (`LifecyclePredictor.predict`)
| Input Case (`domain \| tier \| loc \| severity`) | Resolved `SLA` / `Pendency` | Step 2 `prob` (`tier`) | Step 3 `surv_p` | Pred Median (`p75`) | Observed Anomaly |
|---|---|---:|---:|---:|---|
| `CYBERCRIME \| STATE_UT \| Maharashtra \| HIGH` | `72h` / `79.3%` | `0.7244` (`HIGH`) | `0.7809` | `174.92h` (`378.61h`) | Matches Step 4 doc; `5.65` pp gap |
| `CYBERCRIME \| STATE_UT \| Maharashtra \| LOW` | `72h` / `79.3%` | `0.7244` (`HIGH`) | `0.8970` | `306.27h` (`662.93h`) | `LOW` SLA mismatch (`72h` vs train `24h`) -> `1.75x` slower than `HIGH` |
| `CYBERCRIME \| METRO_CITY \| Mumbai \| HIGH` | `72h` / `60.0%` | `0.4554` (`MEDIUM`) | `0.5695` | `87.97h` (`190.41h`) | Unmatched city -> fallback `60.0%` (`Unknown` OHE warning) |
| `CYBERCRIME \| METRO_CITY \| Mumbai (Maharashtra) \| HIGH` | `72h` / `83.9%` | `0.7244` (`HIGH`) | `0.7845` | `177.38h` (`383.95h`) | `2.02x` median jump & tier flip vs bare `"Mumbai"` |
| `WOMEN_SAFETY \| METRO_CITY \| Delhi City \| CRITICAL` | `24h` / `48.5%` | `0.4554` (`MEDIUM`) | `0.7376` | `49.70h` (`107.58h`) | `28.22` pp model contradiction |
| `WOMEN_SAFETY \| METRO_CITY \| Delhi City \| LOW` | `24h` / `48.5%` | `0.4554` (`MEDIUM`) | `0.9367` | `137.91h` (`298.51h`) | `48.13` pp contradiction (`24h` vs train `1440h`) |
| `PROPERTY_CRIME \| STATE_UT \| Karnataka \| MEDIUM` | `720h` / `22.6%` | `0.1832` (`LOW`) | `0.3134` | `412.57h` (`893.03h`) | Step 2 vs Step 3 `13.02` pp gap |
| `SENIOR_CITIZENS \| STATE_UT \| Kerala \| LOW` | `2160h` / `31.6%` | `0.2683` (`MEDIUM`) | `0.5216` | `2298.22h` (`4974.59h`) | `25.33` pp gap; zero metro training rows |
| `CHILD_PROTECTION \| STATE_UT \| UnknownState \| LOW` | `24h` / `91.1%` | `0.7244` (`HIGH`) | `0.9980` | `645.70h` (`1397.64h`) | Injects `91.1%` **court** pendency into `24h` SLA |

---

## 3. Genuine Public Lifecycle Datasets Research (`T11` Boundary Audited)

| Candidate Source | License & Origin | Key Temporal & Outcome Fields | Right-Censoring Support | Applicability & Strict `T11` Limits |
|---|---|---|---|---|
| **CIPHER Operational `grievance_lifecycle_events` (`D05`+)** | Internal Platform PostgreSQL (`provenance="OPERATIONAL"`, `is_training_eligible=True`) | `occurred_at`, `observed_at`, `case_status_at_observation`, `workflow_stage_id` | Full administrative censoring & stage milestones | **Sole valid production training source** for Indian police/cyber/women/child SLA prediction once real volume accrues (`T11`) |
| **NYC 311 Service Requests** | Public Domain / U.S. Gov Works (`opendata.cityofnewyork.us`) | `created_date`, `closed_date` (null when `Open`/`In Progress`), `status`, `agency`, `complaint_type`, `borough`, `open_data_channel_type` | Genuine open-ticket censoring (`closed_date IS NULL`) + true $\min(T,C)$ | **Structural & survival pipeline benchmark ONLY** (validates IPCW/conformal/Uno's C-index code; **strictly barred** from Indian criminal/cyber predictions) |
| **CFPB Consumer Complaint Database** | U.S. Public Domain (`consumerfinance.gov` API / BigQuery) | `Date received`, `Date sent to company`, `Company response` (`In progress` vs closed), `Timely response?` (`15`-day SLA), `Product`, `Submitted via` | Milestone censoring (`In progress`) without exact `closed_date` | **Milestone timeliness validation ONLY**; U.S. financial regulatory SLAs do not generalize to Indian NCRP 1930/CFCFRMS workflows |
| **India CPGRAMS / DARPG (`data.gov.in`)** | Government Open Data License – India (`GODL`) | Aggregate monthly/yearly receipts, disposals, pendency counts & ministry average disposal time (`14–15` days vs `21`-day guideline) | None at individual case level (aggregate summaries only) | **Benchmark prior calibration ONLY** (`GENERAL_GRIEVANCES` macro reference; zero case-level rows) |
| **Indian NCRP / Women Safety / POCSO Case Logs** | Confidential / Statutory Restricted (`BNS Sec. 72`, `POCSO`) | Not publicly released | N/A | Explains why no external public case-level Indian criminal grievance dataset exists |
