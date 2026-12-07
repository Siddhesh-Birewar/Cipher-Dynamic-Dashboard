# T08 Plan — Parametric & Semi-Parametric Survival Modeling

- **Prerequisite:** T07 accepted (`2.1.0-t07` manifest, `T07_MODEL_COMPARISON.md`, `CAL` and `TEST` still sealed).
- **Goal:** Implement unified time-to-event and competing-risk survival models supporting continuous hazard estimation $S(t \mid X)$ and conditional landmark prediction $S(t_0 + \Delta \mid T > t_0, X)$ across all supported horizons simultaneously without cross-horizon monotonicity violations or disjoint per-horizon binary classifiers.

## Scope & Tasks

1. **Dependencies & Environment Audit:**
   - Evaluate lightweight survival packages compatible with macOS ARM64 / Python 3.12 (`scikit-survival` and/or `lifelines`, OR exact native scipy/numpy Cox PH, Accelerated Failure Time LogNormal/Weibull/LogLogistic, and Fine-Gray/cause-specific survival solvers); pin cleanly in `uv.lock` with portable JSON/safe coefficient persistence where feasible.
2. **Intake & Conditional Landmark Survival Models (`TRAIN` Only; `VAL` Holdout):**
   - Fit **Parametric AFT Models** (Weibull / LogNormal / LogLogistic supporting direct conditional survival $S(t_0 + \Delta \mid X) / S(t_0 \mid X)$ and analytical quantiles `p25, p50, p75`).
   - Fit **Semi-Parametric Cox Proportional Hazards** (with Breslow baseline hazard for intake & landmark-conditional evaluation) and **Gradient-Boosted Survival / Cause-Specific Competing-Risk Models**.
   - Explicitly model substantive resolution (`J=1`) alongside competing risks (`J=2`) vs censoring (`0`) to produce both cause-specific survival and cumulative incidence $F_1(h \mid X)$.
3. **Evaluation & Guarantees (`VAL` Only):**
   - Verify exact zero (`0.0%`) cross-horizon monotonicity violations by mathematical construction.
   - Evaluate continuous Integrated Brier Score (IPCW `IBS`), Uno IPCW C-index (`168h`, `720h`, uncapped), time-dependent AUROC (`24h, 72h, 168h, 720h`), and conditional landmark accuracy on `VAL` against T06 & T07 benchmarks (`CAL` and `TEST` remain sealed).
   - Preserve `2160h` unsupported gate and safeguarding (`CHILD_PROTECTION`, `WOMEN_SAFETY`) `UNAVAILABLE` abstention.
4. **Gates & Deliverables:**
   - Add unit/integration survival tests (`ml/resolution_prediction/tests/test_t08_survival_models.py`), `cli.py survival`, CI smoke check, `T08_SURVIVAL_REPORT.md`, and `T08-SUMMARY.md` stopping cleanly before `T09`.
