# CIPHER Resolution Prediction V2 — T00–T14 Research & Engineering Roadmap

**Branch:** `feature/resolution-prediction-v2` (branched from `origin/cipher-data-and-lifecycle` `8cec499`)
**Foundation Contract Target:** [`ResolutionPredictionContract`](../../../backend/app/schemas/config_engine.py#L267-L281) & [`docs/resolution-prediction-strategy.md`](../../../docs/resolution-prediction-strategy.md)
**Rule:** V1 (`data-and-lifecycle/`) artifacts remain frozen and unmodified as an immutable reference baseline; V2 code and datasets will live in isolated versioned modules (`ml/resolution_prediction/` / V2 artifact paths) until `T13` coordinated API integration.

| Phase | Title | Scope & Gate Criteria | Status |
|---|---|---|---|
| **T00** | Existing Lifecycle Dataset & Model Audit | Audit V1 pipeline, artifacts, runtime compatibility, 14 scientific validity questions, and author V2 design proposal | **Complete** |
| **T01** | Empirical & Prior Discovery + Benchmark Cleanup | Reconcile NCRB police vs court vs recovery tables cleanly, normalize city/state keys, reproduce V1 metrics in isolated matching env, catalog genuine lifecycle datasets (`T01_DATASET_DISCOVERY.md`, `T01_BENCHMARK_TAXONOMY_AND_TELEMETRY_SPEC.md`, `T01_V2_SIMULATOR_SPEC.md`) | **Complete** |
| **T02** | Dataset Licensing, Provenance & Schema Audit | Isolated `uv` package (`ml/resolution_prediction/`), verified `VersionedBenchmarkRegistry`, taxonomy v1.0.0 & geo disambiguation, 7-source dataset eligibility gates, 12-block `LifecycleSnapshotRecord`, leakage guards, and `V2SimulatorConfig` | **Complete** |
| **T03** | Decoupled Target & Censoring Preprocessing | Hardened T02 gaps, deterministic V2 generator (`generator.py`, `25k` baseline + 4 stress cohorts, 4 hazard families, independent `SeedSequence` streams), TRAIN-only KM IPCW preprocessing (`preprocessing.py`), causal snapshots, isolated truth Parquet artifacts & signed manifest | **Complete** |
| **T04** | Stratified & Bias-Audited Exploratory Analysis | Audited T03 `v2` & eliminated checkpoint selection bias, clamped assignment latencies, cross-split outcome cutoff overlap (`3,646 -> 0`), added left-limit IPCW + horizon support gates in `v2_1` (`2.1.0-t04`), and built survival/Aalen-Johansen EDA (`eda.py`) | **Complete** |
| **T05** | Consistent Train/Inference Feature Engineering | Build unified feature transformer shared identically between training and FastAPI inference (`domain_id`, `category_id`, `workspace_id`, clean normalized priors, SLA milestone registry, conditional elapsed time) | **Complete** |
| **T06** | Empirical & Statistical Baseline Models | Implement Kaplan-Meier per-domain/category medians + Ridge/Logit IPCW breach baselines without same-split calibration leakage | **Complete** |
| **T07** | Gradient Boosted & Censored Regression Experiments | Compare regularizers, LightGBM/HistGradientBoosting with IPCW sample weights, and quantile/conformal duration baselines | **Complete** |
| **T08** | Parametric & Semi-Parametric Survival Modeling | Fit LogNormal/LogLogistic/Weibull/Cox/Spline/GBSA survival models supporting both intake ($t=0$) and conditional $S(t_0 + \Delta \mid T > t_0)$ horizons | **Complete** |
| **T09** | Multi-Metric & Sensitivity Model Comparison | Evaluate Uno's IPCW C-index, Integrated Brier Score (`IBS`), IPCW Brier/AUROC at fixed horizons, and generator-assumption sensitivity sweeps | **Complete** |
| **T10** | Out-of-Sample Calibration & Uncertainty Intervals | Fit OOF/separate calibration split for milestone/closure probabilities and split-conformal survival intervals (`p25–p75`, `p10–p90`) | **Complete** |
| **T11** | Domain Applicability & Honest Abstention Gate | Enforce strict empirical support thresholds per domain/subgroup; gate unvalidated domains cleanly to `availability_status: "UNAVAILABLE"` | **Complete** |
| **T12** | Hybrid Prediction Engine & Serialization Safety | Export portable, version-pinned model parameters/JSON/ONNX alongside pure-Python prior resolver with explicit `is_demo` / `source_type` provenance | **Complete** |
| **T13** | Platform `ResolutionPredictionContract` Integration | Wire V2 inference engine behind `/api/v1/grievances/{id}/resolution-prediction` on `feature/resolution-prediction` coordinate PR (no silent schema drift) | Pending |
| **T14** | Independent Validation & Final Research Documentation | Freeze V2 dataset/model cards, subgroup fairness/calibration reports, and explicit synthetic-vs-real-world limitations | Pending |
