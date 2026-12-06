# CIPHER View C V2 — Benchmark Source Registry & Verification Ledger

**Version:** `2.0.0-t02`  
**Implementation:** [`ml/resolution_prediction/benchmarks.py`](../../../ml/resolution_prediction/benchmarks.py) (`build_default_benchmark_registry`)  
**Principle:** Authoritative statutory timelines, macro statistical pendency tables, and unverified simulation assumptions are strictly typed, separated, and labeled.

---

## 1. Authoritative Statutory Milestones & Guidelines (`VERIFIED_FROM_AUTHORITATIVE_SOURCE`)

| Benchmark ID | Authority & Section | Value & Unit | Applicability | Verified Scope / Limitation |
|---|---|---|---|---|
| `BM_POCSO_19_6_CWC_24H` | Protection of Children from Sexual Offences (POCSO) Act, 2012 — **Section 19(6)** | `24.0` `HOURS` | `CHILD_PROTECTION` (`RESTRICTED_CSAM`) | Mandatory 24-hour SJPU/local police report to Child Welfare Committee / Special Court. Does **not** represent full investigation or trial duration. |
| `BM_MEITY_IT_RULES_NCII_24H` | IT (Intermediary Guidelines & Digital Media Ethics Code) Rules, 2021 — **Rule 3(2)(b)** & MeitY NCII SOP | `24.0` `HOURS` | `WOMEN_SAFETY` (`RESTRICTED_WOMEN_HARASSMENT_ONLINE`, `RESTRICTED_ONLINE_SEXUAL_ABUSE`, `RESTRICTED_SEXUALLY_EXPLICIT`) | Intermediary takedown window for non-consensual intimate imagery; distinct from criminal investigation closure. |
| `BM_MWPSC_5_4_TRIBUNAL_90D` | Maintenance and Welfare of Parents and Senior Citizens (MWPSC) Act, 2007 — **Section 5(4)** | `90.0` `DAYS` | `GENERAL_GRIEVANCES` (`SENIOR_CITIZENS`) | Maintenance Tribunal statutory disposal target from service of notice (extendable by 30 days in exceptional cases); does not govern police Beat Checks. |
| `BM_RBI_ZERO_LIABILITY_3D` | RBI Circular **DBR.No.Leg.BC.78/09.07.005/2017-18** | `3.0` `WORKING_DAYS` | `CYBERCRIME` (`CYBER_FINANCIAL_FRAUD`) | Citizen reporting window after bank communication for zero liability; **not** a law-enforcement case resolution SLA. |
| `BM_BNSS_193_3_II_PROGRESS_90D` | Bharatiya Nagarik Suraksha Sanhita (BNSS), 2023 — **Section 193(3)(ii)** | `90.0` `DAYS` | `WOMEN_SAFETY`, `CHILD_PROTECTION`, `CYBERCRIME`, `PROPERTY_THEFT` | Police investigation progress intimation to informant/victim within 90 days. Corrects V1's mis-citation of Sec. 193(3)(i) as 2-month investigation closure (60-day completion applies specifically to covered sexual/POCSO offences). |
| `BM_CPGRAMS_DARPG_GUIDELINE_21D` | DARPG CPGRAMS Redressal Timelines & OGD India (`data.gov.in`) | `21.0` `DAYS` | `GENERAL_GRIEVANCES` | Prescribed maximum administrative grievance redressal timeline on CPGRAMS (central average reported ~14–15 days); non-criminal administrative benchmark only. |

---

## 2. Macro Statistical Pendency & Disposal Priors (`VERIFIED_FROM_AUTHORITATIVE_SOURCE`)

| Benchmark ID | Source | Metric Kind & Value | Integrity Guard |
|---|---|---|---|
| `BM_NCRB_2024_CYBER_POLICE_PENDENCY` | NCRB Crime in India 2024 (Cybercrime Police Disposal State/UT & City tables) | `POLICE_INVESTIGATION_PENDENCY` (`60.0%` All-India) | Cross-sectional year-end inventory percentage, **not** an individual breach probability (`is_individual_case_probability=False`). |
| `BM_NCRB_2024_WOMEN_POLICE_PENDENCY` | NCRB Crime in India 2024 **Tables 3A.6 & 3B.4** | `POLICE_INVESTIGATION_PENDENCY` (`32.2%` All-India) | Kept strictly separate from metro judicial court pendency (`94.7%`). |
| `BM_NCRB_2024_CHILD_COURT_PENDENCY` | NCRB Crime in India 2024 **Table 4A.61 (Court Disposal)** | `COURT_DISPOSAL_PENDENCY` (`91.1%` All-India) | Judicial trial pendency only. `DomainPriorTables["CHILD_PROTECTION"].police_pendency_all_india_pct` is explicitly **`None`** (`MISSING`) — never substituted from court tables. |

*Note:* Raw V1 keys containing trailing `" *"` footnote markers (e.g., `"Manipur *"`, `"Sikkim *"`, `"A&N Islands *"`, `"D&N Haveli and Daman & Diu *"`) are normalized cleanly via `normalize_raw_prior_dict()`.

---

## 3. Unverified / Pending OCR Simulation Benchmarks

These V1 heuristics are retained **only** with explicit unverified status so they can never masquerade as binding law or verified empirical SLAs:

| Benchmark ID | Source Artifact | Value | Verification Status | Note |
|---|---|---|---|---|
| `BM_CYBER_GOLDEN_FREEZE_24H` | Local `CFCFRMS_SOP.pdf` / V1 heuristic | `24.0 HOURS` | `UNVERIFIED_SIMULATION_ASSUMPTION` | Full text OCR verification pending on scanned local PDF. |
| `BM_CYBER_EFIR_72H` | V1 config `default_sla_hours` | `72.0 HOURS` | `UNVERIFIED_SIMULATION_ASSUMPTION` | Heuristic operational target, not statutory closure law. |
| `BM_PROP_SCENE_VIDEO_24H` | Local `SOP of Audio Video Recording of Scene of Crime_pdf.pdf` | `24.0 HOURS` | `UNVERIFIED_SIMULATION_ASSUMPTION` | Timeline verification pending full PDF OCR; covers scene recording only. |
| `BM_PROP_DISPOSAL_720H` | V1 Property Crime `default_sla_hours` | `720.0 HOURS` | `UNVERIFIED_SIMULATION_ASSUMPTION` | Simulated 30-day administrative horizon only. |
| `BM_SENIOR_BEAT_CHECK_168H` | Local `StandingOrderYear19Jul2019.pdf` (Maharashtra Police SO 03/2019) | `168.0 HOURS` | `NEEDS_DOCUMENT_OCR_VERIFICATION` | Jurisdiction-specific (Maharashtra); requires full OCR verification. |
