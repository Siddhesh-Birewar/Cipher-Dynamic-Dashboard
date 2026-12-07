# CIPHER View C V2 — T05 Plan: Consistent Train/Inference Feature Engineering

**Prerequisite Gate:** `T04` accepted on `feature/resolution-prediction-v2` (on clean `v2_1` cohorts).  
**Scope Rule:** Build one pure-Python/NumPy deterministic feature transformation pipeline shared identically by V2 training and future FastAPI inference (`T12`/`T13`). **Do not fit final tuned prediction models yet (`T06+`).**

---

## 1. Planned Scope (`ml/resolution_prediction/features.py`)

1. **Unified Feature Transformer (`LifecycleFeatureTransformer`):**
   - Accepts strictly `INTAKE_FEATURE_COLUMNS` (at $t_0=0$) or `CHECKPOINT_FEATURE_COLUMNS` (at prospective landmark $t_0 > 0$).
   - Fits one-hot / ordinal / cyclical encoders and missingness indicators **exclusively on `TRAIN` rows** (`fit(train_rows)`) and transforms `CAL`, `VAL`, `TEST`, and single online request payloads identically without `train`-`serve` skew.
   - Enforces `assert_clean_feature_columns()` before every `.fit()` and `.transform()`.
2. **Separated Prior & Missingness Encoding:**
   - Encodes `police_pendency_prior_pct`, `court_pendency_prior_pct`, `recovery_rate_prior_pct` with explicit `is_missing` binary indicators and `prior_resolution_basis`, NEVER coalescing `court` into `police`.
3. **Checkpoint Landmark Feature Parity:**
   - Supports prospective landmark offset $t_0$, `stage_count_at_observation`, `evidence_supplemented_by_t0`, and `clarifications_requested_by_t0` cleanly.

---

## 2. T05 Acceptance Gates

- Train vs single-row inference feature vector parity verified to `< 1e-12` numerical equivalence.
- Zero leakage columns accepted; `DataProvenanceDescriptor` & operational gates intact.
- Dedicated `pytest` tests + `T05-SUMMARY.md` committed cleanly.
