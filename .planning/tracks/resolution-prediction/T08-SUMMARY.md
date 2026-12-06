# T08 Summary — Survival Analysis and Competing-Risk Prediction Models

- **Branch & Environment:** `feature/resolution-prediction-v2` (`ml/resolution_prediction/`, isolated `uv`, Python `3.12`, pinned `scipy==1.18.1`, `numpy==2.5.5`, `xgboost==3.0.5`, `scikit-learn==1.7.2`, `22` locked packages; `lifelines`/`scikit-survival` audited cleanly and skipped to prevent `scikit-learn` conflict / `pandas` bloat).
- **Split & Storage Integrity:** Trained strictly on `TRAIN`, evaluated strictly on `VAL` (`CAL` & `TEST` sealed); saved `6` portable JSON/XGBoost-JSON files totaling `9,294,602` B under `ml/artifacts/resolution_prediction/v2_1/t08_survival_models/` (**zero `.pkl` / `.joblib`**).

## Delivered Code, CLI, CI & Tests

1. **Survival & Competing-Risk Module ([`ml/resolution_prediction/survival.py`](../../../ml/resolution_prediction/survival.py), `2.1.0-t08`):**
   - Parametric censored MLE AFT models (`LogNormal`, `Weibull`, `LogLogistic`) with analytical gradients (`check_grad < 1e-4`), semi-parametric regularized `Cox PH (Efron ties)` + Efron baseline cumulative hazard + Schoenfeld PH tests, `XGBoost survival:cox` + Breslow baseline hazard, and `4`-cause `Competing-Risk Cause-Specific Cox` (`SUBSTANTIVE_VERIFIED_RESOLUTION`, `DUPLICATE_CLOSURE`, `CITIZEN_WITHDRAWAL`, `JURISDICTION_TRANSFER`, plus censoring).
   - Evaluates both intake ($t_0 = 0$) + fixed-covariate conditional survival $S(t_0+u \mid X_{\text{in}})/S(t_0 \mid X_{\text{in}})$ and dedicated landmark residual survival models, plus `200`-cluster bootstrap vs T06, ablations, forward-chaining check, subgroups, and `4` stress cohorts.
2. **CLI, CI & Verification ([`cli.py`](../../../ml/resolution_prediction/cli.py), [`ml-resolution-prediction.yml`](../../../.github/workflows/ml-resolution-prediction.yml), [`test_t08_survival_models.py`](../../../ml/resolution_prediction/tests/test_t08_survival_models.py)):**
   - Added `survival` CLI command (`--quick` CI smoke test) and `4` comprehensive T08 test suites verifying exact gradients, AFT quantile inversion, Efron ties, undefined `NaN` quantiles, competing-risk conservation (`<= 1e-10`), monotonicity, conditional survival, reload parity, and safeguarding abstention (**`40 passed in 16.35s`**).

## Key `VAL` Evaluation Takeaways

- **Coherent Zero-Violation Survival:** All T08 survival & competing-risk models achieved `0` monotonicity violations, `0` `[0,1]` bounds errors, and max conservation error `<= 7.77e-15`.
- **Strongest Candidates:** `LogNormal AFT` achieved the lowest intake `IBS (24–168h)` (`0.1206`, `72h` AUROC `0.7685`, `720h` AUROC `0.7620`, `0.49 ms` inference); `Weibull`/`LogLogistic AFT` and `Cox PH` excelled in conditional checkpoint (`ibs 0.1551–0.1558`, `168h` AUROC `0.6831–0.6853`); `Competing-Risk Cox` tracked empirical `VAL` Aalen-Johansen CIF within `<= 1.87 pp` (`cif_ibs 0.1192` intake / `0.1531` checkpoint) while proving `17.7%` (`intake`) / `13.3%` (`checkpoint`) `p75` CIF unavailability due to competing exits.
- **Documentation Written:** [`T08_SURVIVAL_REPORT.md`](./T08_SURVIVAL_REPORT.md), [`T08_MODEL_COMPARISON.md`](./T08_MODEL_COMPARISON.md), [`T09-PLAN.md`](./T09-PLAN.md), and updated `STATE.md` / `ROADMAP_T00_T14.md`.

**Stop Status:** T08 complete; `T09` awaits authorization.
