# CIPHER View C V2 — Lifecycle Dataset Schema Contract

**Version:** `2.1.0-t04`  
**Implementation:** [`ml/resolution_prediction/schemas.py`](../../../ml/resolution_prediction/schemas.py), [`ml/resolution_prediction/sla_targets.py`](../../../ml/resolution_prediction/sla_targets.py), [`ml/resolution_prediction/leakage.py`](../../../ml/resolution_prediction/leakage.py), [`ml/resolution_prediction/taxonomy.py`](../../../ml/resolution_prediction/taxonomy.py), [`ml/resolution_prediction/generator.py`](../../../ml/resolution_prediction/generator.py), [`ml/resolution_prediction/preprocessing.py`](../../../ml/resolution_prediction/preprocessing.py), [`ml/resolution_prediction/eda.py`](../../../ml/resolution_prediction/eda.py)

---

## 1. Core Statistical Estimands (`EstimandSpecification`)

All V2 modeling pipelines must declare one explicit statistical target in [`EstimandSpecification`](../../../ml/resolution_prediction/schemas.py#L35-L56):

1. `CAUSE_SPECIFIC_SUBSTANTIVE_CLOSURE_SURVIVAL`: Time from `registered_at (UTC)` until `SUBSTANTIVE_VERIFIED_RESOLUTION`, treating informative competing exits separately.
2. `CUMULATIVE_INCIDENCE_SUBSTANTIVE_CLOSURE`: Subdistribution cumulative incidence accounting for competing closure risks.
3. `INTERMEDIATE_MILESTONE_COMPLETION`: Time to an independent operational or statutory milestone (`MilestoneEventRecord`), never conflated with final resolution.

Conditional checkpoint predictions follow:
$$S(t_0 + \Delta \mid T > t_0, X(t_0))$$
using **only** covariates whose `feature_available_at <= observation_at`.

---

## 2. Canonical Snapshot Structure (`LifecycleSnapshotRecord`)

Every row in V2 training, calibration, validation, test, and operational shadow exports conforms strictly (`extra="forbid"`) to [`LifecycleSnapshotRecord`](../../../ml/resolution_prediction/schemas.py#L313-L373):

| Block | Schema Model | Purpose & Causal / Leakage Invariant |
|---|---|---|
| `identity` | [`CaseIdentityRecord`](../../../ml/resolution_prediction/schemas.py#L59-L70) | `case_id`, `case_group_id` (duplicate/shared-incident cluster), `snapshot_id`. Cross-split leakage checks enforce that neither `case_id` nor `case_group_id` crosses split boundaries. |
| `taxonomy` | [`CanonicalTaxonomyDescriptor`](../../../ml/resolution_prediction/schemas.py#L73-L83) | Validated canonical `domain_id`, `workspace_id`, `category_id`, `sub_cohort_tag`, `is_restricted`, and `taxonomy_version` (`1.0.0-frozen`). |
| `intake_covariates` | [`IntakeTimeCovariates`](../../../ml/resolution_prediction/schemas.py#L86-L99) | Strict $t=0$ features: `jurisdiction_tier`, disambiguated `normalized_location_key`, `resolved_state`, `severity_tier`, `intake_channel`, `has_initial_evidence`, and separated priors (`police_pendency_prior_pct`, `court_pendency_prior_pct`, `recovery_rate_prior_pct`). |
| `window` | [`ObservationTimestampWindow`](../../../ml/resolution_prediction/schemas.py#L102-L122) | Timezone-aware UTC `registered_at <= observation_at`, finite non-negative `elapsed_at_observation_hours`, `snapshot_index`. |
| `closure` | [`ClosureEventRecord`](../../../ml/resolution_prediction/schemas.py#L125-L178) | Distinguishes `SUBSTANTIVE_VERIFIED_RESOLUTION` from competing closures (`DUPLICATE_CLOSURE`, `CITIZEN_WITHDRAWAL`, `JURISDICTION_TRANSFER`, `ADMINISTRATIVE_DISPOSAL`), `REOPENED_AFTER_CLOSURE` (requires `reopened_at`), and `UNRESOLVED_OBSERVATION` (must not set `event_at`). |
| `milestones` | [`MilestoneEventRecord`](../../../ml/resolution_prediction/schemas.py#L181-L210) | Independent milestone records with `state` in `TRIGGERED_MET \| TRIGGERED_BREACHED \| MISSED_PAST_DEADLINE \| PENDING_WITHIN_DEADLINE \| CANCELLED_BY_COMPETING_EVENT \| NOT_APPLICABLE`. |
| `censoring` | [`CensoringRecord`](../../../ml/resolution_prediction/schemas.py#L209-L237) | Explicit `censor_time_hours`, `observed_duration_hours`, `event_observed`, and `censoring_mechanism` (`NON_INFORMATIVE_ADMINISTRATIVE_CUTOFF`, `INFORMATIVE_COMPETING_RISK`, `NOT_CENSORED_EVENT_OBSERVED`). |
| `provenance` | [`DataProvenanceDescriptor`](../../../ml/resolution_prediction/schemas.py#L240-L274) | `source_id`, `source_type` (`OPERATIONAL \| SYNTHETIC_V2 \| EXTERNAL_BENCHMARK \| DEMO_FIXTURE`), `is_demo`, `is_training_eligible_operational`. Demo/synthetic rows cannot set `is_training_eligible_operational=True`. |
| `split_assignment` | [`DatasetSplitAssignment`](../../../ml/resolution_prediction/schemas.py#L277-L292) | `TRAIN \| CAL \| VAL \| TEST`, `split_cohort_label`, `is_reserved_final_eval` (`True` required when `split == "TEST"`). |
| `feature_availability` | [`FeatureAvailabilityFlags`](../../../ml/resolution_prediction/schemas.py#L295-L310) | `feature_available_at <= observation_at`, explicit `prior_resolution_basis` (`EXACT_CITY \| EXACT_STATE \| TIER_AGGREGATE_FALLBACK \| MISSING`), separated pendency flags, conditional stage count. |
| `estimand` | [`EstimandSpecification`](../../../ml/resolution_prediction/schemas.py#L35-L56) | Explicit target, time origin, and competing-risk treatment. |

---

## 3. SLA & Milestone Evaluation Semantics (`evaluate_sla_status`)

Implemented in [`ml/resolution_prediction/sla_targets.py`](../../../ml/resolution_prediction/sla_targets.py#L21-L128):

- **Exact Boundary Rule:** `event_elapsed_hours <= sla_hours` yields `MET` (`binary_breach_label=False`); strictly `> sla_hours` yields `BREACHED` (`binary_breach_label=True`).
- **Right-Censoring Before Deadline (Eliminates V1 Corruption):** Open uncensored cases with `event_observed=False` and `observation_elapsed_hours <= sla_hours` return `UNKNOWN` (`binary_breach_label=None`) rather than `False`.
- **Right-Censoring Past Deadline:** Still-open cases with `observation_elapsed_hours > sla_hours` are guaranteed `BREACHED` (`binary_breach_label=True`).
- **Competing-Event Pre-emption:** Cancelled/competing rows before the deadline return `NOT_APPLICABLE` (`binary_breach_label=None`); if they had already missed `sla_hours`, they return `BREACHED`.

---

## 4. Forbidden Features, Temporal Splits & Censor-Aware Uncertainty

Implemented in [`ml/resolution_prediction/leakage.py`](../../../ml/resolution_prediction/leakage.py):

- `FORBIDDEN_TRAINING_FEATURE_NAMES` blocks `case_id`, `case_group_id`, `snapshot_id`, `observed_duration_hours`, `censor_time_hours`, `event_observed`, `latent_true_duration_hours`, `resolution_hours`, `elapsed_hours`, `verified_resolved_at`, `sla_breached`, `sla_status`, `binary_breach_label`, `split`, and `source_type` via `assert_clean_feature_columns()`.
- `TemporalSplitBoundaries` enforces strict chronological separation: `train_end_utc < cal_end_utc < val_end_utc < test_end_utc`.
- `validate_snapshot_partition_isolation()` rejects any duplicate `case_id` or `case_group_id` spanning two splits and checks temporal order when split boundaries are supplied.
- `CensorAwareUncertaintyPlan` sets `ordinary_conformal_valid_under_censoring = False`, requiring IPCW-weighted conformalized survival intervals on `CAL` with subgroup coverage diagnostics across `STATE_UT` vs `METRO_CITY`.

---

## 5. Frozen Taxonomy Alignment Summary (`map_canonical_taxonomy`)

Validated in [`ml/resolution_prediction/taxonomy.py`](../../../ml/resolution_prediction/taxonomy.py) against frozen [`CIPHER_V1_TAXONOMY.json`](../../../shared/configs/taxonomy/v1/CIPHER_V1_TAXONOMY.json) (`taxonomy_version="1.0.0-frozen"`) without mutating frozen shared configs:

- `PROPERTY_CRIME` aliases cleanly to canonical `PROPERTY_THEFT` (`workspace_id="GENERAL_GRIEVANCES"`).
- `CYBERCRIME` (`CYBERCRIME_CORE` -> `CYBERCRIME_WORKSPACE`) accepts only platform cybercrime categories and blocks restricted categories.
- `WOMEN_SAFETY` / `CHILD_PROTECTION` permit only matching restricted categories (`RESTRICTED_CSAM` -> `CHILD_PROTECTION`, online women abuse/NCII -> `SENSITIVE_CONTENT_REVIEW`, etc.).
- `SENIOR_CITIZENS` maps canonically to `domain_id="GENERAL_GRIEVANCES"`, `workspace_id="GENERAL_GRIEVANCES"`, `category_id="SENIOR_CITIZENS"`, `sub_cohort_tag="SENIOR_CITIZENS"`.
## 6. Generated Parquet Dataset Tables (`T03`, `ml/artifacts/resolution_prediction/v2/baseline/`)

| File | Grain & Primary Role | Security / Leakage Boundary |
|---|---|---|
| `baseline_cases.parquet` | `25,000` unique synthetic cases (`case_id`), intake covariates, observed exit time $Y_i$, $C_i$, `outcome_type`, provenance flags | Zero latent times; operational eligibility strictly `False`. |
| `intake_snapshots.parquet` | `25,000` $t_0=0$ causal snapshots matching `INTAKE_FEATURE_COLUMNS` | Strictly causal registration covariates (`stage_count_at_observation=1`). |
| `checkpoint_snapshots.parquet` | `18,707` $t_0 > 0$ causal mid-lifecycle snapshots (`0 < t_0 < Y_i`) | Masks all events/milestones/closures after `t_0`. |
| `milestone_targets.parquet` | `50,000` intermediate policy milestone evaluations (`2` per case) | Preserves `UNKNOWN` (`None`) on early censoring & completed milestones pre-interruption; separates `POLICY_UNKNOWN` vs `POLICY_NOT_APPLICABLE`. |
| `censor_aware_targets.parquet` | `25,000` closure targets across `24h, 72h, 168h, 720h, 2160h` with `TRAIN`-only KM IPCW weights $\hat{G}_{\text{TRAIN}}(t)$ | Competing exit indicators preserved; `VAL`/`TEST` never used to fit $\hat{G}_{\text{TRAIN}}$. |
| `lifecycle_events.parquet` | `113,547` chronological progression & outcome events (`event_at`, `elapsed_hours`) | Synthesized observable event log strictly bounded by `Y_i`. |
| `diagnostic_latent_truth.parquet` | `25,000` isolated simulation truth (`latent_substantive_hours`, `latent_competing_hours`, `latent_censor_hours`, $\eta_i$) | Diagnostic audit only — never joined into model feature tables. |
| `schema_and_columns.json` / `dataset_manifest.json` | Schema inventory, `config_hash`, dependency versions, split/domain/outcome counts & SHA-256 digests | Tamper-checked by `verify_artifact_manifest()`. |

