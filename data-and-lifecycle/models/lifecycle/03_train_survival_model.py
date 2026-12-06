"""View C Modeling — Step 3: Right-Censored Time-to-Resolution (Survival Analysis) Model.

Strictly READ-ONLY on `datasets/training/lifecycle_prediction/lifecycle_calibrated_v1.parquet`.
Generates:
- models/lifecycle/artifacts/survival_model.joblib
- models/lifecycle/artifacts/survival_metadata.json
- reports/view_c_step3_survival_model.md
"""

from __future__ import annotations

import json
import re
from pathlib import Path
import joblib
import lifelines
from lifelines import CoxPHFitter, LogLogisticAFTFitter, LogNormalAFTFitter, WeibullAFTFitter
from lifelines.utils import concordance_index
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

ROOT = Path(__file__).resolve().parent.parent.parent
VIEW_C_PQ = ROOT / "datasets" / "training" / "lifecycle_prediction" / "lifecycle_calibrated_v1.parquet"
STEP2_MODEL_PATH = ROOT / "models" / "lifecycle" / "artifacts" / "sla_breach_model.joblib"
ARTIFACTS_DIR = ROOT / "models" / "lifecycle" / "artifacts"
REPORT_MD = ROOT / "reports" / "view_c_step3_survival_model.md"

CAT_FEATURES = ["domain_id", "workspace_id", "jurisdiction_tier", "state_or_city", "severity_tier"]
NUM_FEATURES = ["statutory_sla_hours", "pendency_rate_prior", "recovery_rate_prior"]
ALL_FEATURES = CAT_FEATURES + NUM_FEATURES
FORBIDDEN_FEATURES = {"elapsed_hours", "resolution_hours", "is_right_censored", "sla_breached", "case_id", "split", "source_type"}


def sanitize_names(names: list[str]) -> list[str]:
    out = []
    seen: dict[str, int] = {}
    for n in names:
        clean = re.sub(r"[^a-zA-Z0-9_]+", "_", str(n)).strip("_") or "feat"
        if clean in seen:
            seen[clean] += 1
            clean = f"{clean}_{seen[clean]}"
        else:
            seen[clean] = 1
        out.append(clean)
    return out


def safe_predict_quantile(model, X_df: pd.DataFrame, p: float, max_cap: float) -> tuple[np.ndarray, int]:
    """Predict time at survival S(t)=p, capping inf/nan at max_cap."""
    if p == 0.5:
        raw = np.asarray(model.predict_median(X_df), dtype=float).ravel()
    else:
        raw = np.asarray(model.predict_percentile(X_df, p=p), dtype=float).ravel()
    bad_mask = ~np.isfinite(raw)
    n_capped = int(bad_mask.sum())
    capped = np.where(bad_mask, max_cap, np.clip(raw, 1e-3, max_cap))
    return capped, n_capped


def predict_survival_at_sla(model, X_df: pd.DataFrame, sla_hours: np.ndarray) -> np.ndarray:
    unique_slas = sorted(set(float(x) for x in sla_hours))
    sf = model.predict_survival_function(X_df, times=unique_slas)
    # sf has index = unique_slas, columns = X_df.index
    probs = np.empty(len(X_df), dtype=float)
    for i, (idx, sla) in enumerate(zip(X_df.index, sla_hours)):
        probs[i] = float(sf.loc[float(sla), idx])
    return np.clip(probs, 0.0, 1.0)


def main() -> None:
    ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
    REPORT_MD.parent.mkdir(parents=True, exist_ok=True)

    df = pd.read_parquet(VIEW_C_PQ)
    assert set(ALL_FEATURES).isdisjoint(FORBIDDEN_FEATURES)

    train_df = df[df["split"] == "train"].reset_index(drop=True)
    val_df = df[df["split"] == "val"].reset_index(drop=True)
    test_df = df[df["split"] == "test"].reset_index(drop=True)

    preprocessor = ColumnTransformer(
        transformers=[
            ("cat", OneHotEncoder(handle_unknown="ignore", drop="first", sparse_output=False), CAT_FEATURES),
            (
                "num",
                Pipeline([
                    ("imputer", SimpleImputer(strategy="constant", fill_value=-1.0, add_indicator=True)),
                    ("scaler", StandardScaler()),
                ]),
                NUM_FEATURES,
            ),
        ],
        remainder="drop",
    )

    X_train_arr = preprocessor.fit_transform(train_df[ALL_FEATURES])
    X_val_arr = preprocessor.transform(val_df[ALL_FEATURES])
    X_test_arr = preprocessor.transform(test_df[ALL_FEATURES])

    feature_names = sanitize_names(list(preprocessor.get_feature_names_out()))

    def make_surv_df(arr: np.ndarray, src: pd.DataFrame, include_targets: bool = True) -> pd.DataFrame:
        out = pd.DataFrame(arr, columns=feature_names)
        if include_targets:
            out["duration"] = np.clip(src["elapsed_hours"].to_numpy(dtype=float), 1e-3, None)
            out["event_observed"] = (~src["is_right_censored"]).astype(int).to_numpy()
        return out

    surv_train = make_surv_df(X_train_arr, train_df, include_targets=True)
    surv_val_X = make_surv_df(X_val_arr, val_df, include_targets=False)
    surv_test_X = make_surv_df(X_test_arr, test_df, include_targets=False)

    val_T = np.clip(val_df["elapsed_hours"].to_numpy(dtype=float), 1e-3, None)
    val_E = (~val_df["is_right_censored"]).astype(int).to_numpy()
    test_T = np.clip(test_df["elapsed_hours"].to_numpy(dtype=float), 1e-3, None)
    test_E = (~test_df["is_right_censored"]).astype(int).to_numpy()

    max_cap = float(surv_train["duration"].max() * 2.0)

    candidates = {
        "WeibullAFTFitter": WeibullAFTFitter(penalizer=0.05),
        "LogNormalAFTFitter": LogNormalAFTFitter(penalizer=0.05),
        "LogLogisticAFTFitter": LogLogisticAFTFitter(penalizer=0.05),
        "CoxPHFitter": CoxPHFitter(penalizer=0.05),
    }

    val_results = []
    fitted_models = {}

    for name, model in candidates.items():
        model.fit(surv_train, duration_col="duration", event_col="event_observed")
        pred_med, n_capped = safe_predict_quantile(model, surv_val_X, p=0.5, max_cap=max_cap)
        c_idx = float(concordance_index(val_T, pred_med, val_E))
        resolved_mask = val_E == 1
        mae_resolved = float(np.mean(np.abs(val_T[resolved_mask] - pred_med[resolved_mask])))
        log_lik = float(model.log_likelihood_)
        aic = float(model.AIC_partial_) if name == "CoxPHFitter" else float(model.AIC_)

        val_results.append({
            "model": name,
            "val_c_index": round(c_idx, 4),
            "val_mae_hours": round(mae_resolved, 2),
            "log_likelihood": round(log_lik, 2),
            "aic": round(aic, 2),
            "inf_medians_capped": n_capped,
        })
        fitted_models[name] = model

    # Select winner: highest Validation C-index, tie-breaker lowest Median-Time MAE
    val_sorted = sorted(val_results, key=lambda r: (-r["val_c_index"], r["val_mae_hours"]))
    best_name = val_sorted[0]["model"]
    best_model = fitted_models[best_name]

    # Final evaluation ONCE on test
    pred_test_med, test_cap_med = safe_predict_quantile(best_model, surv_test_X, p=0.5, max_cap=max_cap)
    pred_test_p75, test_cap_p75 = safe_predict_quantile(best_model, surv_test_X, p=0.25, max_cap=max_cap)

    test_c_idx = float(concordance_index(test_T, pred_test_med, test_E))
    test_res_mask = test_E == 1
    test_mae = float(np.mean(np.abs(test_T[test_res_mask] - pred_test_med[test_res_mask])))

    # Survival-derived SLA breach probability S(statutory_sla_hours) vs Step 2 classifier
    surv_breach_prob = predict_survival_at_sla(
        best_model, surv_test_X, test_df["statutory_sla_hours"].to_numpy()
    )
    step2_corr = None
    if STEP2_MODEL_PATH.exists():
        step2_model = joblib.load(STEP2_MODEL_PATH)
        step2_prob = step2_model.predict_proba(test_df[ALL_FEATURES])[:, 1]
        step2_corr = round(float(np.corrcoef(surv_breach_prob, step2_prob)[0, 1]), 4)

    # Per-domain test breakdown
    test_eval = test_df[["domain_id", "resolution_hours"]].copy()
    test_eval["T"] = test_T
    test_eval["E"] = test_E
    test_eval["pred_med"] = pred_test_med
    test_eval["pred_p75"] = pred_test_p75

    domain_rows = []
    for dom, grp in test_eval.groupby("domain_id", sort=False):
        g_T = grp["T"].to_numpy()
        g_E = grp["E"].to_numpy()
        g_med = grp["pred_med"].to_numpy()
        res_pct = round(100.0 * g_E.mean(), 2)
        d_c = round(float(concordance_index(g_T, g_med, g_E)), 4)
        act_med = round(float(grp.loc[grp["E"] == 1, "resolution_hours"].median()), 2)
        pr_med = round(float(np.median(g_med)), 2)
        pr_p75 = round(float(np.median(grp["pred_p75"])), 2)
        domain_rows.append({
            "domain_id": dom,
            "n": len(grp),
            "resolved_pct": res_pct,
            "c_index": d_c,
            "actual_median_res_hrs": act_med,
            "pred_median_hrs": pr_med,
            "pred_p75_hrs": pr_p75,
        })

    # Save bundle & metadata
    bundle = {
        "preprocessor": preprocessor,
        "feature_names": feature_names,
        "model": best_model,
        "model_name": best_name,
        "max_duration_cap": max_cap,
    }
    joblib.dump(bundle, ARTIFACTS_DIR / "survival_model.joblib")

    metadata = {
        "model_name": best_name,
        "penalizer": 0.05,
        "categorical_features": CAT_FEATURES,
        "numeric_features": NUM_FEATURES,
        "max_duration_cap": max_cap,
        "val_comparison": val_sorted,
        "test_c_index": round(test_c_idx, 4),
        "test_mae_resolved_hours": round(test_mae, 2),
        "test_inf_capped_median": test_cap_med,
        "test_inf_capped_p75": test_cap_p75,
        "step2_breach_prob_correlation": step2_corr,
        "lifelines_version": lifelines.__version__,
    }
    (ARTIFACTS_DIR / "survival_metadata.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")

    # Write markdown report
    lines = [
        "# View C Step 3: Right-Censored Time-to-Resolution (Survival Model) Report",
        "",
        "## 1. Setup & Guardrails",
        f"- **Dataset:** `lifecycle_calibrated_v1.parquet` (`train={len(train_df):,}`, `val={len(val_df):,}`, `test={len(test_df):,}`)",
        f"- **Covariates (8 legal intake features):** `{', '.join(ALL_FEATURES)}`",
        f"- **Targets:** `duration = clip(elapsed_hours, 1e-3, None)`, `event_observed = ~is_right_censored`",
        f"- **Duration Cap (`max(train_T) * 2`):** `{max_cap:.2f}` hours",
        "",
        "## 2. Validation Model Comparison (`penalizer=0.05`)",
        "",
        "| Model | Val C-Index | Val Resolved MAE (hrs) | Log-Likelihood | AIC / Partial AIC | Capped `inf` Medians |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for r in val_sorted:
        lines.append(
            f"| `{r['model']}` | {r['val_c_index']:.4f} | {r['val_mae_hours']:.2f} | {r['log_likelihood']:.2f} | {r['aic']:.2f} | {r['inf_medians_capped']} |"
        )
    lines.append(f"\n**Selected Winning Model:** `{best_name}`")

    lines.extend([
        "",
        "## 3. Final Test Set Evaluation (`test`, n=3,750)",
        f"- **Test Concordance Index (C-index):** {test_c_idx:.4f}",
        f"- **Test Resolved-Cases MAE (hours):** {test_mae:.2f}",
        f"- **Capped `inf` predictions on `test`:** median={test_cap_med}, p75={test_cap_p75}",
        f"- **Sanity Cross-Check (`corr(S(statutory_sla_hours), Step2_pred_prob)`):** `{step2_corr}`",
        "",
        "### Per-Domain Test Summary",
        "",
        "| Domain | N | Resolved % | Test C-Index | Actual Median Resolution (hrs) | Pred Median `p=0.5` (hrs) | Pred 75th-Pct `p=0.25` (hrs) |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ])
    for d in domain_rows:
        lines.append(
            f"| `{d['domain_id']}` | {d['n']} | {d['resolved_pct']:.2f}% | {d['c_index']:.4f} | {d['actual_median_res_hrs']:.2f} | {d['pred_median_hrs']:.2f} | {d['pred_p75_hrs']:.2f} |"
        )

    REPORT_MD.write_text("\n".join(lines), encoding="utf-8")
    print(REPORT_MD.read_text(encoding="utf-8"))


if __name__ == "__main__":
    main()
