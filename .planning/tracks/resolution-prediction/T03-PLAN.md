# CIPHER View C V2 — T03 Plan: Decoupled Simulator Generation & Structural Benchmark Ingestion

**Prerequisite Gate:** `T02` accepted on `feature/resolution-prediction-v2`.  
**Scope Rule:** **T03** builds the clean V2 data generation, structural benchmark ingestion (e.g., sampled public `NYC_311` structural benchmark if needed strictly under `EXTERNAL_STRUCTURAL_BENCHMARKING`), and target/censoring preprocessing pipelines. **Do not fit or train prediction models in T03** (`T06+`).

---

## 1. Planned Modules under `ml/resolution_prediction/`

1. **`ml/resolution_prediction/generator.py`**:
   - Deterministic `seed=20261206` generator driven strictly by [`V2SimulatorConfig`](../../../ml/resolution_prediction/simulator_config.py#L117-L160).
   - Supports all 4 hazard families (`LOGNORMAL`, `WEIBULL`, `PIECEWISE_EXPONENTIAL`, `MIXTURE_LOGNORMAL`) with true closure time $T_i$ generated independently from SLA targets (`prohibit_sla_derived_duration=True`).
   - Generates independent administrative censoring $C_i$ (`NON_INFORMATIVE_ADMINISTRATIVE_CUTOFF`), competing risks (`DUPLICATE_CLOSURE`, `CITIZEN_WITHDRAWAL`, `JURISDICTION_TRANSFER`), intermediate `MilestoneEventRecord` trajectories, duplicate cluster IDs (`case_group_id`), and causal observation snapshots (`snapshot_index=0, 1, ...`).
   - Validates every generated cohort through `LifecycleSnapshotRecord`, `validate_snapshot_partition_isolation()`, and `assert_dataset_eligible(..., "SYNTHETIC_EXPERIMENTAL_TRAINING")`.

2. **`ml/resolution_prediction/preprocessing.py`**:
   - Builds decoupled modeling views:
     - **Intake ($t=0$) Cohort View**
     - **Conditional Checkpoint ($t_0 > 0$) Cohort View**
   - Generates IPCW censoring-aware target tables via `evaluate_sla_status()` (`UNKNOWN` left uncensored / IPCW-weighted rather than false `False`).
   - Exports versioned parquet/JSONL outputs exclusively to gitignored artifact paths (`ml/artifacts/resolution_prediction/v2/`).

3. **`ml/resolution_prediction/structural_benchmarks.py`** *(optional bounded external check)*:
   - Loads bounded public `NYC_311` right-censored structural test slice strictly gated by `assert_dataset_eligible("NYC_311", "EXTERNAL_STRUCTURAL_BENCHMARKING")` to validate timestamp parsing, IPCW weighting, and right-censoring pipelines.

---

## 2. T03 Acceptance Verification Gates

1. Zero `UNKNOWN` SLA labels corrupted to `False` (`binary_breach_label` strictly `None` when censored before deadline).
2. Latent true $T_i$ empirically independent of statutory SLA thresholds and $C_i$ under `BASELINE_NON_INFORMATIVE`.
3. Zero `case_id` / `case_group_id` overlap across `TRAIN` / `CAL` / `VAL` / `TEST` and strict chronological ordering via `TemporalSplitBoundaries`.
4. All 4 [`StressTestScenarioSpec`](../../../ml/resolution_prediction/simulator_config.py#L105-L115) configurations reproducible by seed and validated via pytest.
