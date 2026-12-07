# V1 Model Card — View C SLA Breach Classifier & Right-Censored Survival Models

**Source Commit:** `8cec4991828104ae927b84d942c6cc86f49671b1` (`af38ca07ff2dfc94db4717517f314bab463c5304`)
**Artifacts Audited (Read-Only):**
- `data-and-lifecycle/models/lifecycle/artifacts/sla_breach_model.joblib` (`8,680` bytes, SHA-256 `72520f67a28fc79d41fdb354f16423bb945259879e4463a369fdc39b16b91b19`)
- `data-and-lifecycle/models/lifecycle/artifacts/survival_model.joblib` (`1,685,285` bytes, SHA-256 `e283048a111bc27ca2319f2301961508951bfc6feb66549e2dca91782cbec99a`)
- `sla_breach_metadata.json`, `survival_metadata.json`, `api.py`, `inference.py`

---

## 1. Model Architecture & Training Lineage (`[Code Inspection]` + `[Metadata]`)
1. **Model A — Step 2 SLA Breach Classifier (`LogisticRegression (isotonic)`):**
   - Pipeline: `OneHotEncoder(handle_unknown="ignore")` (`domain_id`, `workspace_id`, `jurisdiction_tier`, `state_or_city`, `severity_tier`) + `SimpleImputer(strategy="constant", fill_value=-1.0, add_indicator=True)` + `StandardScaler()` (`statutory_sla_hours`, `pendency_rate_prior`, `recovery_rate_prior`) -> `LogisticRegression(max_iter=1000, random_state=42)` -> `CalibratedClassifierCV(..., method="isotonic")` fit on `val`.
   - Trained with `scikit-learn==1.9.1`.
2. **Model B — Step 3 Right-Censored Survival Model (`LogNormalAFTFitter`):**
   - Preprocessor: `OneHotEncoder(drop="first", handle_unknown="ignore")` + `SimpleImputer` (`-1.0`, `add_indicator=True`) + `StandardScaler()`.
   - Survival Estimator: `lifelines.LogNormalAFTFitter(penalizer=0.05)` fit on `duration = clip(elapsed_hours, 1e-3, None)`, `event_observed = ~is_right_censored`, with quantile cap `max_duration_cap = 84614.76` hrs.
   - Trained with `lifelines==0.30.3`.

---

## 2. Author-Reported vs. Locally Verified Status

| Metric / Check | Author-Reported Value (`test`, `n=3,750`) | Local Execution Observation |
|---|---|---|
| API Health (`GET /health`) | `200 OK` (`models_loaded: true`) `[view_c_step4]` | **FAILED (`503`)**: `Models not loaded: No module named 'lifelines'` `[Execution]` |
| `pytest models/lifecycle/test_api.py -v` | `9 passed` `[view_c_step4]` | **`8 failed, 1 passed`** (`test_invalid_domain_returns_422` only pass) `[Execution]` |
| Classifier Direct Load (`sklearn 1.7.2`) | Trained `1.9.1` | Loads with `InconsistentVersionWarning`; `.predict_proba()` crashes in `SimpleImputer` (`dtype('O')` cast error) `[Execution]` |
| Step 2 ROC-AUC / Brier / LogLoss | `0.7478` / `0.1999` / `0.6044` `[view_c_step2]` | **Not reproduced** (parquet absent + `sklearn` `1.9.1` mismatch) |
| Step 3 Test C-index / Resolved MAE | `0.8573` / `607.85 hrs` `[view_c_step3]` | **Not reproduced** (parquet absent + `lifelines==0.30.3` absent) |
| Step 2 vs Step 3 Agreement (`corr`) | `0.8591` `[view_c_step3]` (`0.7244` vs `0.7809` in `test_api` sample) | **Not reproduced** (`5.65%` documented gap in contract example) |

---

## 3. Known Scientific, Calibration & Operational Limitations
1. **Corrupted Binary Breach Label (`05c` L308):** Classifier was trained treating still-open cases (`is_right_censored=True`, `elapsed <= sla_hours`) as confirmed non-breaches (`sla_breached=False`).
2. **Inflation Under Informative Censoring (`05c` L305–312):** Survival AFT overpredicts resolved medians by **`2.78x–4.60x`** (`CHILD_PROTECTION` pred `1707.08h` vs actual `488.02h`; `CYBERCRIME` pred `179.05h` vs actual `38.94h`) because censored rows were drawn from `~1.82x` larger lognormal means.
3. **Same-Split Isotonic Calibration Leakage (`02_train` L144–149):** Isotonic calibration was both fit on `val` and selected on `val`.
4. **Silent Training/Serving Skew (`inference.py` L76–77 & L97–102):** Omitted SLAs default to `[72, 24, 720, 2160, 24]` rather than training `sla_map`, and bare city names (`"Mumbai"`) miss `"City (State)"` keys.
5. **Single-Covariate Shortcut:** `pendency_rate_prior` accounts for `0.093977` permutation importance vs `<= 0.001435` for all other features due to circular formula inversion.
6. **Abstention & Provenance Absent (`M11-06` / `T11`):** V1 serving responses lack `availability_status`, `is_demo`, `source_type`, and out-of-scope domain gating (`ResolutionPredictionContract` requires explicit `"UNAVAILABLE"` when empirical validation is lacking).

## 4. Intended vs. Prohibited Use
- **Permitted (V1 Baseline Only):** Historical architectural artifact (`SYNTHETIC_CALIBRATED`) for unit benchmarking and contrast against V2 corrections once compatible pinned environment (`lifelines==0.30.3`, `scikit-learn==1.9.1`) is isolated.
- **Prohibited:** Do **not** deploy V1 models to live citizen or officer dashboards as empirical duration predictors or SLA escalation triggers (`FOUND-12`, `T11`).
