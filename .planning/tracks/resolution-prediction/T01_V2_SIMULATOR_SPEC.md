# T01 — Corrected View C V2 Synthetic Simulator Specification

**Scope:** Design & mathematical specification only (`T01` deliverable). V2 datasets and models are **NOT** generated or trained in `T01`.
**Provenance Mandatory Tag:** All outputs generated under this spec MUST carry `source_type = "SYNTHETIC_CALIBRATED_V2"`, `is_demo_or_synthetic = True`, and `is_training_eligible = False`.

---

## 1. Structural Corrections Over V1 (`05c_export_view_c_lifecycle.py`)

| Failure Mode in V1 (`05c`) | V2 Corrective Specification |
|---|---|
| Single scalar `pendency_rate_prior` mixing police & court pendency | Separate nullable covariates: `police_pendency_prior`, `court_pendency_prior`, `recovery_prior`, plus `prior_resolution_basis` |
| Duration scaled deterministically to `statutory_sla_hours` (`05c` L306, L310) | Structural baseline hazards parameterized by `(domain_id, jurisdiction_tier, severity_tier, intake_channel, police_pendency_prior, has_evidence)` — **independent of `statutory_sla_hours`** so policy changes do not alter simulated investigation speed! |
| Informative censoring (`1.82x` longer scale for censored rows) | Independent latent resolution time $T_i$ and independent administrative censoring horizon $C_i$, observing $Y_i = \min(T_i, C_i)$ and $\Delta_i = \mathbb{I}(T_i \le C_i)$ |
| Censored early rows (`elapsed <= SLA`) mislabeled `sla_breached = False` | Exact 3-state milestone & closure outcome: `MET`, `BREACHED`, or `RIGHT_CENSORED_BEFORE_SLA` (`breach_observed = NaN`, paired with IPCW weight support) |
| Identical severity mix `[0.20, 0.45, 0.25, 0.10]` & zero severity effect | Domain-specific severity priors (e.g., higher `CRITICAL`/`HIGH` concentration in `CHILD_PROTECTION` & `WOMEN_SAFETY`) AND severity-modulated proportional hazard / AFT acceleration factors |
| Zero `METRO_CITY` rows in `SENIOR_CITIZENS` + `"Mumbai"` lookup misses | Normalized `(city, state)` table + explicit `METRO_CITY` sampling with aggregate prior fallback flagged cleanly |
| Static `t=0` row without observation checkpoints | Emits paired `intake_snapshot` ($t_0 = 0$) and optional conditional `mid_lifecycle_snapshot` ($t_0 \in (0, Y_i)$) views sharing one clean feature contract |

---

## 2. Generative Statistical Process (Independent Censoring DAG)

For each simulated synthetic case $i \in \{1, \dots, N\}$ (supporting both balanced sensitivity cohorts and realistic weighted domain/population mixes):

1. **Structural Covariates $X_i$:**
   - Sample canonical `(domain_id, category_id, workspace_id)` matching frozen taxonomy (`CYBERCRIME` / `CYBERCRIME_WORKSPACE`, `PROPERTY_THEFT` / `GENERAL_GRIEVANCES`, `WOMEN_SAFETY`, `CHILD_PROTECTION`, `GENERAL_GRIEVANCES[SENIOR_CITIZENS]`).
   - Sample normalized `jurisdiction_tier` (`STATE_UT` vs `METRO_CITY`), canonical `state_name`, optional `city_name`, domain-conditioned `severity_tier`, `intake_channel` (`PORTAL`, `HELPLINE_1930`, `HELPLINE_112`, `STATION_DESK`), and `has_initial_evidence` $\in \{0, 1\}$.
   - Resolve clean priors (`police_pendency_prior`, `court_pendency_prior`, `recovery_prior`, `prior_resolution_basis`) without substituting court pendency for missing police pendency.
2. **Latent Closure Time $T_{\text{close}, i}$ & Milestone Time $T_{\text{mile}, i}$:**
   - Define domain baseline median $m_0(d)$ anchored to statutory/empirical scales **without referencing `statutory_sla_hours` as a feature multiplier**:
     $$\log T_{\text{close}, i} = \mu_d + \beta_{\text{sev}} \cdot \text{sev}_i + \beta_{\text{pend}} \cdot \tilde{p}_{\text{pol}, i} + \beta_{\text{tier}} \cdot \mathbb{I}(\text{metro}_i) + \beta_{\text{evid}} \cdot \text{has\_evid}_i + \epsilon_i$$
     where noise $\epsilon_i$ supports configurable hazard family (`LogNormal`, `Weibull`, or heavier-tail mixture for `T09` sensitivity sweeps) cleanly separated from single-covariate deterministic inversion.
   - Sample intermediate statutory milestone completion time $T_{\text{mile}, i} \le T_{\text{close}, i}$ separately (`T_freeze`, `T_ncii_takedown`, `T_cwc`, `T_beat_check`) with milestone-specific covariates.
3. **Independent Administrative Censoring Time $C_i$:**
   - Draw follow-up observation window from case intake (`registered_at`) to cohort snapshot cutoff (`snapshot_at`):
     $$C_i \sim \text{Uniform}(C_{\min}(d), C_{\max}(d)) \quad \text{independent of } \epsilon_i \text{ given intake cohort}$$
   - Observed duration:
     $$Y_i = \min(T_{\text{close}, i}, C_i), \qquad \Delta_i = \mathbb{I}(T_{\text{close}, i} \le C_i)$$
   - Notice: $Y_i$ and $\Delta_i$ automatically produce empirical right-censoring rates aligned in aggregate with pendency regimes while strictly preserving conditional non-informative censoring $T_i \perp C_i \mid X_i$!

---

## 3. Target Columns & V2 Simulator Schema

| Column | Role / Formula | Leakage & Training Guardrail |
|---|---|---|
| `case_id`, `source_type`, `is_demo_or_synthetic`, `is_training_eligible` | Metadata (`SYNTHETIC_CALIBRATED_V2`, `True`, `False`) | Excluded from features; blocked from production training |
| `domain_id`, `category_id`, `workspace_id`, `jurisdiction_tier`, `state_name`, `city_name`, `severity_tier`, `intake_channel`, `has_initial_evidence` | Legal `t = 0` covariates | Shared identically across trainer & inference API |
| `police_pendency_prior`, `court_pendency_prior`, `recovery_prior`, `prior_resolution_basis` | Separated cleaned NCRB priors | Explicit missingness; zero silent police/court swap |
| `milestone_id`, `milestone_sla_hours`, `closure_sla_hours` | Policy benchmark horizons | Prediction thresholds ONLY (zero hazard leakage) |
| `censor_window_hours` ($C_i$), `observed_duration_hours` ($Y_i$), `event_observed` ($\Delta_i$) | Survival target fields | Forbidden as `t = 0` features; `latent_true_duration_hours` optional diagnostic column NEVER passed to any model |
| `milestone_sla_status`, `closure_sla_status` | `'MET' | 'BREACHED' | 'RIGHT_CENSORED_BEFORE_SLA'` | Binary classification filters/weights via IPCW; early-censored rows mapped to `NaN` (`None`) binary label |
| `split`, `cohort_index` | Temporal/cohort-ordered `train` / `cal` / `val` / `test` (`60 / 15 / 10 / 15`) | Separate `cal` fold strictly isolates out-of-sample calibration (`T10`) from model selection `val` |

---

## 4. Sensitivity Regimes Planned for `T09`
1. **Regime A (Baseline LogNormal Non-Informative Censoring):** Matches standard parametric assumptions cleanly.
2. **Regime B (Weibull / Heavy-Tail Mixture):** Stress-tests AFT misspecification under skewed judicial/financial delays.
3. **Regime C (Non-Zero Missing Priors & Alias Noise):** Stress-tests `UNAVAILABLE` / fallback handling (`SENIOR_CITIZENS` missing city priors, missing `CHILD_PROTECTION` state police priors).
4. **Regime D (Cohort Intake Surge / Administrative Censoring Shift):** Stress-tests IPCW reweighting under changing censoring intensity without degrading calibration.
