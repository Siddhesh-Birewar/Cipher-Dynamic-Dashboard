# View C V2 Dataset, Target & Serving Architecture Design Proposal

**Milestone:** `T00` Design Deliverable (Implementation begins only after `T01+` authorization; V1 files untouched).
**Alignment:** [`docs/resolution-prediction-strategy.md`](../../../docs/resolution-prediction-strategy.md), [`ResolutionPredictionContract`](../../../backend/app/schemas/config_engine.py#L267-L281), and `grievance_lifecycle_events` (`T00`–`T14`).

---

## 1. Precise Event, Milestone & Survival Targets

Instead of conflating intermediate statutory triage steps with final grievance disposal or mislabeling open cases, V2 separates targets cleanly:

1. **Primary Event Definition ($T_{\text{close}}$):**
   - Continuous elapsed hours from canonical intake registration (`registered_at`, UTC) to **Verified Administrative Resolution / Substantive Closure** (`verified_resolved_at`, UTC) — excluding trivial duplicate-close without triage or court post-chargesheet trial pendency unless predicting judicial disposal separately (`track_stage`: `POLICE_INVESTIGATION` vs `JUDICIAL_COURT`).
2. **Decoupled Intermediate SLA Milestone Targets ($M_k$):**
   - Separate binary/time-to-event targets for statutory intermediate actions rather than collapsing into one `statutory_sla_hours`:
     - `CYBERCRIME`: `M_lien_24h` (CFCFRMS freeze window `24h`), `M_efir_72h` (`72h`), separate from full investigation closure $T_{\text{close}}$.
     - `WOMEN_SAFETY`: `M_ncii_takedown_24h` (`24h`), distinct from `M_bnss_investigation_1440h` (`60d`).
     - `CHILD_PROTECTION`: `M_cwc_production_24h` (`24h`), distinct from `M_bnss_investigation_1440h` (`60d`).
     - `PROPERTY_THEFT` (`PROPERTY_CRIME`): `M_scene_video_24h` (`24h`), `M_disposal_720h` (`30d`).
     - `GENERAL_GRIEVANCES` / `SENIOR_CITIZENS`: `M_beat_check_168h` (`7d`), `M_tribunal_2160h` (`90d`).
3. **Clean Survival Variables:**
   - **Latent Event Time ($T_i > 0$):** True hours to `verified_resolved_at` (independent of administrative snapshot time conditional on $X_i$).
   - **Independent Censoring Time ($C_i > 0$):** Hours from `registered_at` to administrative observation snapshot cutoff (`observation_at`), generated via an **independent** intake arrival window (`C_i ~ Uniform/Empirical observation horizon`) rather than conditioning `C_i` on longer durations or Bernoulli post-hoc coin flips.
   - **Observed Duration ($Y_i = \min(T_i, C_i)$):** Exposed **only** as training target (`duration_hours`), **never** as an intake feature (`t = 0`), and strictly bounded at `observation_at` (`elapsed_at_observation`) during `t > 0` checkpoint prediction.
   - **Event Indicator ($\Delta_i = \mathbb{I}(T_i \le C_i) \in \{0, 1\}$):** `1` if resolved by snapshot cutoff (`~is_right_censored`), `0` if still open (`is_right_censored == True`).

---

## 2. Censor-Aware Binary SLA Breach Labels (`sla_breached_observed_or_ipcw`)

V2 eliminates V1's critical bug (`if is_right_censored: breached = elapsed > sla`):
- Define **three mutually exclusive observed states** at horizon $\tau$ (where $\tau$ is the domain/milestone SLA deadline):
  1. `BREACHED` ($Y_i > \tau$, whether resolved after $\tau$ or still open past $\tau$: $\min(T_i, C_i) > \tau \implies T_i > \tau$ is **certain**).
  2. `MET` ($T_i \le \tau$ and $\Delta_i = 1$: resolved within deadline is **certain**).
  3. `RIGHT_CENSORED_BEFORE_SLA` ($\Delta_i = 0$ and $C_i \le \tau$): True breach state $\mathbb{I}(T_i > \tau)$ is **UNKNOWN / MISSING due to early censoring** (`breach_at_horizon = None`, NOT `False`!).
- **Modeling Consequence:** Binary risk classifiers MUST evaluate/train on fixed horizon $\tau$ using **Inverse Probability of Censoring Weighting (`IPCW`)** (or derive $P(T > \tau \mid X) = S(\tau \mid X)$ directly from a calibrated survival model), ensuring Stage 2 and Stage 3 **never contradict each other on identical inputs**!

---

## 3. Clean Calibration Sources & Domain/Taxonomy Alignment

1. **Separated Priors Registry (`domain_sla_benchmarks_v2.json`):**
   - Separate `police_investigation_pendency_pct`, `court_disposal_pendency_pct`, and `recovery_rate_pct` cleanly — **zero silent substitution** of `91.1%` child court pendency where police pendency is unavailable.
   - Normalize dirty keys (`"Manipur *"` -> `"Manipur"`, split `"Mumbai (Maharashtra)"` into canonical `(city="Mumbai", state="Maharashtra")` with alias lookup so inference queries for `"Mumbai"` hit Mumbai's exact prior!).
   - Supply explicit missingness flags when city-level priors (e.g., Senior Citizens) or rural sub-district priors are absent.
2. **Taxonomy & Workspace Reconciliation (`taxonomy_version: "1.0.0-frozen"`):**
   - Map `PROPERTY_CRIME` -> `PROPERTY_THEFT` (`workspace_id = "GENERAL_GRIEVANCES"`), `CYBERCRIME` -> `CYBERCRIME_WORKSPACE`, and handle `SENIOR_CITIZENS` cleanly as an explicit policy workspace/sub-cohort tag under `GENERAL_GRIEVANCES` (`category_id`-aware).
3. **Real-Data Calibration Requirements (`grievance_lifecycle_events`):**
   - Synthetic V2 simulation (`SYNTHETIC_CALIBRATED_V2`) remains labeled `is_demo_or_synthetic = True`, `is_training_eligible = False` for production deployment until calibrated/replaced by genuine `grievance_lifecycle_events` operational rows (`T00`–`T14`, `provenance = "OPERATIONAL"`, minimum sample threshold per `(domain_id, jurisdiction_id)` verified in `T11`).
   - Any external public civic lifecycle dataset candidate evaluated in `T01`–`T02` (for structural distribution testing only, never misrepresenting civic 311 requests as Indian criminal investigations) must carry explicit domain transfer barriers (`T11`).

---

## 4. Consistent Train/Inference Feature Contract & Conditional Predictions

- **Shared Stateless Feature Builder (`ml/resolution_prediction/features.py`):** One pure function shared identically across training, batch evaluation, and API serving resolves:
  - Canonical taxonomy (`domain_id`, `category_id`, `workspace_id`), normalized `jurisdiction_tier` & `(state, city)`, separated `police_pendency_prior` / `court_pendency_prior` / `recovery_prior`, `intake_channel`, `has_evidence_attached` (`t=0`), `severity_tier`, and **explicitly keyed** `target_milestone_id` & `target_horizon_hours` (eliminating V1's `24h` vs `1440h` mismatch!).
- **Dual Serving Modes (`M11-04` Conditional Horizon Support):**
  - **Intake ($t_0 = 0$):** Predicts $S(t \mid X_0)$, median/IQR `[p25, p75]` & `[p10, p90]`, and $P(T > \tau_{\text{milestone}} \mid X_0)$.
  - **Active In-Progress ($t_0 > 0$, given survival $T > t_0$):** Predicts conditional remaining survival:
    $$S_{\text{rem}}(\Delta \mid T > t_0, X(t_0)) = \frac{S(t_0 + \Delta \mid X(t_0))}{S(t_0 \mid X(t_0))}$$
    along with milestone breach updates using only causal event-prefix features observed `<= observation_at` (`stage_id_at_obs`, `clarification_cycles`, `evidence_count_at_obs`, `is_reopened`).
- **Contract Compliance (`ResolutionPredictionContract`):** All V2 API responses populate `availability_status`, `prediction_source`, `supported_domain`, `estimated_remaining_duration_hours`, `prediction_range_hours`, `model_version`, `prediction_timestamp`, `uncertainty_info`, `sla_breach_probability`, `unavailable_reason`, and `is_demo` — defaulting to `"UNAVAILABLE"` whenever a domain lacks `T11` empirical validation!

---

## 5. Sensitivity Analysis, Validation & Real-World Limitations

- **Simulation Sensitivity Sweeps (`T09`):** Because V2 synthetic benchmarks initially calibrate priors from aggregate NCRB tables before real operational events accumulate, V2 will run structured sensitivity tests across:
  1. Varying hazard shapes (LogNormal vs Weibull vs piecewise-exponential competing risks) and $\sigma$ dispersion;
  2. Dependent vs independent administrative censoring windows ($C_i$ shifts);
  3. Severity-hazard effect sizes and state-population vs uniform sampling weights; ensuring model rankings hold without shortcut reliance on one scalar prior.
- **Independent Validation (`T09`–`T11`):**
  - Strict out-of-sample / temporal-origin splits (`observation_at` cutoffs); **zero** in-sample isotonic calibration (`cal.fit` on separate calibration fold `cal`, evaluated on held-out `test`).
  - Metrics reported **only** on censor-valid quantities: **Uno's IPCW C-index**, **Integrated Brier Score (`IBS`)**, **IPCW Brier Score & AUROC at fixed milestones (`24h`, `72h`, `720h`, `1440h`)**, and **split-conformal quantile coverage (`80%` / `50%` intervals)** across every `(domain_id, jurisdiction_tier)` subgroup.
- **Real-World Data Limitations (Mandatory Disclosure):**
  - No NCRB published table provides case-level timestamp distributions, intra-district backlog dynamics, complainant response delays, or bank-freeze latency. Therefore **all synthetic-calibrated priors establish structural survival & pipeline sanity only** and must trigger **`availability_status = "UNAVAILABLE"`** in live operational UI (`M11-06`) until real empirical CIPHER `grievance_lifecycle_events` pass `T11` validation.
