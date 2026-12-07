# T01 — Benchmark Reconciliation, Canonical Taxonomy & Operational Telemetry Spec

---

## 1. Reconciled NCRB Benchmark & SLA Registry Specification (`V2`)

To eliminate V1's silent fallback errors, police-vs-court conflation, and milestone/closure ambiguity, V2 splits calibration metadata into explicit separated schemas (preserving `data-and-lifecycle/configs/calibration/domain_sla_benchmarks.json` untouched):

### A. Prior Type Separation (`police_pendency` vs `court_pendency` vs `recovery_prior`)
| Domain (`V2 Canonical`) | Police Investigation Pendency Source | Court Disposal Pendency Source (Kept Separate!) | Recovery / Lien Baseline |
|---|---|---|---|
| `CYBERCRIME` | NCRB State/UT (`61.6%`) & Metro (`60.0%`) Cybercrime Police Disposal | Not present (`None`, never fabricated) | `14.4%` NCRP/CFCFRMS lien baseline |
| `WOMEN_SAFETY` | NCRB Table 3A.6 (`29.8%` State/UT) & Table 3B.4 (`44.9%` Metro); misfiled children files remain excluded | Metro court disposal (`94.7%`) kept strictly in `court_pendency_pct` (`None` in police inference) | `None` |
| `CHILD_PROTECTION` | Metro Police Table 4B.4 (`50.4%`); **All-India/State police pendency marked `MISSING`** (do **not** substitute `91.1%` court pendency!) | Table 4A.61 All-India Court Pendency (`91.1%`) stored strictly in `court_pendency_pct` | `None` |
| `PROPERTY_THEFT` | NCRB IPC/BNS State/UT (`31.2%`) & Metro (`35.1%`) Police Disposal | `None` | State recovery table (`35.0%` All-India) + DoT CEIR trace (`61.9%`) / recovery (`23.1%`) |
| `GENERAL_GRIEVANCES` (`SENIOR_CITIZENS` sub-cohort) | Senior Citizen Table 6A.41 (`44.7%` State/UT) & Table 6B.34 (`73.5%` Metro **aggregate only** — per-city dict empty, so metro fallback uses explicit `is_city_aggregate_fallback=True`) | `None` | `None` |

### B. Location & Dirty-Key Normalization Rules
1. Strip footnote markers from prior keys (`"Manipur *"` -> `"Manipur"`, retaining raw source footnote note).
2. Index city priors under **both** canonical keys: `city_state_key = "Mumbai (Maharashtra)"`, `normalized_city_alias = "mumbai"` (resolving `"Mumbai"` -> `83.9%` in Cybercrime and `80.6%` in Child Protection instead of failing `OneHotEncoder` with `all zeros` + `60.0%`/`50.4%` fallback!).
3. Explicitly emit `prior_resolution_basis` (`"EXACT_CITY" | "EXACT_STATE" | "TIER_AGGREGATE_FALLBACK" | "MISSING"`) as a model visibility/abstention indicator.

### C. Decoupled Statutory Milestones vs. Full Disposal Horizon
Every prediction request specifies a concrete `target_kind`:
- **`MILESTONE_CHECK` (Intermediate Statutory SLA):**
  - `M_CYBER_GOLDEN_FREEZE_24H` (`24h`), `M_CYBER_EFIR_72H` (`72h`)
  - `M_WOMEN_NCII_TAKEDOWN_24H` (`24h`)
  - `M_CHILD_CWC_PRODUCTION_24H` (`24h`)
  - `M_PROP_SCENE_VIDEO_24H` (`24h`)
  - `M_SENIOR_BEAT_CHECK_168H` (`168h`)
- **`SUBSTANTIVE_DISPOSAL` (Investigation / Tribunal Closure Target):**
  - `D_WOMEN_BNSS_1440H` (`1440h` / 60d), `D_CHILD_BNSS_1440H` (`1440h`), `D_PROP_DISPOSAL_720H` (`720h`), `D_SENIOR_TRIBUNAL_2160H` (`2160h`), `D_CYBER_INVESTIGATION_CLOSURE` (empirical closure horizon; distinct from `24h`/`72h` intake freeze/e-FIR milestones!).

---

## 2. Canonical Taxonomy & Workspace Mapping (`1.0.0-frozen` Alignment)

Aligned to [`shared/configs/taxonomy/v1/CIPHER_V1_TAXONOMY.json`](../../../shared/configs/taxonomy/v1/CIPHER_V1_TAXONOMY.json) and [`shared/configs/dashboards/cases/*.v1_1.json`](../../../shared/configs/dashboards/cases/):

| V1 Lifecycle Label (`05c` / `domain_sla_benchmarks.json`) | Canonical Platform `domain_id` | Canonical `workspace_id` | Canonical Category Scope & `T11` Notes |
|---|---|---|---|
| `CYBERCRIME` / `CYBERCRIME_CORE` | `CYBERCRIME` | `CYBERCRIME_WORKSPACE` | Supports `CYBER_FINANCIAL_FRAUD`, `CYBER_IDENTITY_THEFT`, `CYBER_SECURITY_ATTACKS`, `CYBER_HARASSMENT_SOCIAL`, `CYBER_OTHER` |
| `WOMEN_SAFETY` / `WOMEN_SAFETY` | `WOMEN_SAFETY` | `WOMEN_SAFETY` or `SENSITIVE_CONTENT_REVIEW` | Restricted safeguarding categories (`RESTRICTED_WOMEN_HARASSMENT_ONLINE`, `RESTRICTED_ONLINE_SEXUAL_ABUSE`, `_SEXUALLY_OBSCENE`, `_SEXUALLY_EXPLICIT`) |
| `CHILD_PROTECTION` / `CHILD_PROTECTION` | `CHILD_PROTECTION` | `CHILD_PROTECTION` | `RESTRICTED_CSAM` (restricted safeguarding clearance required) |
| `PROPERTY_CRIME` / `GENERAL_GRIEVANCES` | `PROPERTY_THEFT` | `GENERAL_GRIEVANCES` | Mapped from legacy `PROPERTY_CRIME` to canonical `PROPERTY_THEFT` (`PROPERTY_THEFT_OTHER`) |
| `SENIOR_CITIZENS` / `GENERAL_GRIEVANCES` | `GENERAL_GRIEVANCES` (`sub_domain_tag = "SENIOR_CITIZENS"`) | `GENERAL_GRIEVANCES` | Not an independent top-level domain in frozen V1 taxonomy; routes via `GENERAL_GRIEVANCES` and returns `UNAVAILABLE` unless validated (`T11`) |

---

## 3. Operational Telemetry Requirements (`grievance_lifecycle_events` -> `T02`–`T13`)

Verified against existing SQLAlchemy model [`GrievanceLifecycleEventModel`](../../../backend/app/models/grievance.py#L162-L183) and API contract [`ResolutionPredictionContract`](../../../backend/app/schemas/config_engine.py#L267-L281):

### A. Required Causal Lifecycle Event Kinds (`occurred_at` UTC & `observed_at` UTC)
1. **`INTAKE_REGISTERED`** ($t_0 = 0$): Anchor registration timestamp (`grievances.submitted_at`); records initial `domain_id`, `category_id`, `workspace_id`, `jurisdiction_id`, `intake_channel`, `severity_tier`, and `has_initial_evidence`.
2. **`TRIAGE_COMPLETED`** & **`FIRST_ASSIGNED`**: Causal pre-observation progression timestamps (`occurred_at <= observation_at`).
3. **`MILESTONE_MET` / `MILESTONE_MISSED`**: Explicit completion events for intermediate milestones (`CFCFRMS_LIEN_24H`, `NCII_TAKEDOWN_24H`, `CWC_PRODUCED_24H`, `BEAT_CHECK_168H`) — never overwriting $T_{\text{close}}$.
4. **`CLARIFICATION_REQUESTED` / `CLARIFICATION_RECEIVED`**, **`EVIDENCE_RELEASED`**, **`ESCALATED`**, **`REOPENED`**: Countable up to `observation_at` for conditional `t > 0` updates (`M11-04`).
5. **`SUBSTANTIVE_RESOLVED`** ($\Delta_i = 1$, $T_i = \text{hours}(\text{verified\_resolved\_at} - \text{registered\_at})$): Requires substantive resolution confirmation; duplicate-link closures (`CONFIRMED_DUPLICATE` administrative deduplication) must emit **`CLOSED_AS_DUPLICATE`** and be censored or modeled as competing event rather than genuine investigative resolution speed!
6. **`SNAPSHOT_CENSORED`** ($\Delta_i = 0$, $C_i = \text{hours}(\text{observation\_at} - \text{registered\_at})$): Recorded at evaluation snapshot cutoff for open cases.

### B. Training Eligibility & Contract Safety Rules
- **Zero Demo Leakage (`FOUND-12` / `CASE_TRACK_RULES`):** Training queries MUST filter `WHERE provenance = 'OPERATIONAL' AND is_training_eligible IS TRUE` (excluding all `DEMO_SIMULATION` and `SYNTHETIC_*` records).
- **Contract Projection (`ResolutionPredictionContract`):**
  - `availability_status`: `"UNAVAILABLE"` whenever operational validated domain sample gate (`T11`) fails (zero silent fallback to unvalidated synthetic priors in production mode);
  - `estimated_remaining_duration_hours` & `prediction_range_hours` (`[p25, p75]`): conditional remaining hours from `observation_at` ($S(t_0 + \Delta \mid T > t_0)$);
  - `sla_breach_probability`: derived consistently from calibrated survival horizon `S(milestone_hours | X_obs)` (or `null` when uncalibrated);
  - `is_demo`: strictly `True` when served in synthetic/demo mode, `False` only on `T11`-validated operational inference.
