"""View C Modeling — Step 2: Intake-Time (t=0) SLA Breach Risk Classifier.

Strictly READ-ONLY on `datasets/training/lifecycle_prediction/lifecycle_calibrated_v1.parquet`.
Generates:
- models/lifecycle/artifacts/sla_breach_model.joblib
- models/lifecycle/artifacts/sla_breach_metadata.json
- reports/view_c_step2_sla_classifier.md
"""

from __future__ import annotations

import json
from pathlib import Path
import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.calibration import CalibratedClassifierCV
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    brier_score_loss,
    f1_score,
    log_loss,
    roc_auc_score,
)
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

try:
    from sklearn.frozen import FrozenEstimator
    HAS_FROZEN = True
except ImportError:
    HAS_FROZEN = False

ROOT = Path(__file__).resolve().parent.parent.parent
VIEW_C_PQ = ROOT / "datasets" / "training" / "lifecycle_prediction" / "lifecycle_calibrated_v1.parquet"
ARTIFACTS_DIR = ROOT / "models" / "lifecycle" / "artifacts"
REPORT_MD = ROOT / "reports" / "view_c_step2_sla_classifier.md"

CAT_FEATURES = ["domain_id", "workspace_id", "jurisdiction_tier", "state_or_city", "severity_tier"]
NUM_FEATURES = ["statutory_sla_hours", "pendency_rate_prior", "recovery_rate_prior"]
ALL_FEATURES = CAT_FEATURES + NUM_FEATURES
FORBIDDEN_FEATURES = {"elapsed_hours", "resolution_hours", "is_right_censored", "case_id", "split", "source_type"}
TARGET_COL = "sla_breached"


def eval_binary(y_true: np.ndarray, y_prob: np.ndarray) -> dict[str, float]:
    y_pred = (y_prob >= 0.5).astype(int)
    return {
        "roc_auc": round(float(roc_auc_score(y_true, y_prob)), 4),
        "pr_auc": round(float(average_precision_score(y_true, y_prob)), 4),
        "brier_score": round(float(brier_score_loss(y_true, y_prob)), 4),
        "log_loss": round(float(log_loss(y_true, y_prob)), 4),
        "f1": round(float(f1_score(y_true, y_pred)), 4),
        "accuracy": round(float(accuracy_score(y_true, y_pred)), 4),
    }


def assign_risk_tier(p: float) -> str:
    if p < 0.25:
        return "LOW"
    if p < 0.50:
        return "MEDIUM"
    if p < 0.75:
        return "HIGH"
    return "CRITICAL"


def main() -> None:
    ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
    REPORT_MD.parent.mkdir(parents=True, exist_ok=True)

    df = pd.read_parquet(VIEW_C_PQ)

    # Guardrail assertions
    assert set(ALL_FEATURES).isdisjoint(FORBIDDEN_FEATURES), "Forbidden feature detected in ALL_FEATURES!"

    train_df = df[df["split"] == "train"].reset_index(drop=True)
    val_df = df[df["split"] == "val"].reset_index(drop=True)
    test_df = df[df["split"] == "test"].reset_index(drop=True)

    assert len(train_df) == 17500 and len(val_df) == 3750 and len(test_df) == 3750

    X_train, y_train = train_df[ALL_FEATURES].copy(), train_df[TARGET_COL].astype(int).to_numpy()
    X_val, y_val = val_df[ALL_FEATURES].copy(), val_df[TARGET_COL].astype(int).to_numpy()
    X_test, y_test = test_df[ALL_FEATURES].copy(), test_df[TARGET_COL].astype(int).to_numpy()

    assert set(X_train.columns).isdisjoint(FORBIDDEN_FEATURES)

    preprocessor = ColumnTransformer(
        transformers=[
            ("cat", OneHotEncoder(handle_unknown="ignore", sparse_output=False), CAT_FEATURES),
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

    candidates = {
        "LogisticRegression": LogisticRegression(max_iter=1000, random_state=42),
        "RandomForestClassifier": RandomForestClassifier(
            n_estimators=200, max_depth=12, min_samples_leaf=10, random_state=42, n_jobs=-1
        ),
        "HistGradientBoostingClassifier": HistGradientBoostingClassifier(
            max_iter=200, max_depth=6, learning_rate=0.05, random_state=42
        ),
    }

    val_results = []
    fitted_pipes: dict[str, Pipeline] = {}

    for name, clf in candidates.items():
        pipe = Pipeline([("prep", preprocessor), ("clf", clf)])
        pipe.fit(X_train, y_train)
        prob_val = pipe.predict_proba(X_val)[:, 1]
        metrics = eval_binary(y_val, prob_val)
        val_results.append({"model": name, **metrics})
        fitted_pipes[name] = pipe

    # Select best base model by lowest Brier Score, tie-breaker highest ROC-AUC
    val_results_sorted = sorted(val_results, key=lambda r: (r["brier_score"], -r["roc_auc"]))
    best_base_name = val_results_sorted[0]["model"]
    best_base_pipe = fitted_pipes[best_base_name]

    # Calibration comparison on val
    cal_variants = [("uncalibrated", best_base_pipe, eval_binary(y_val, best_base_pipe.predict_proba(X_val)[:, 1]))]
    for method in ("sigmoid", "isotonic"):
        if HAS_FROZEN:
            cal = CalibratedClassifierCV(FrozenEstimator(best_base_pipe), method=method)
        else:
            cal = CalibratedClassifierCV(best_base_pipe, method=method, cv="prefit")
        cal.fit(X_val, y_val)
        cal_metrics = eval_binary(y_val, cal.predict_proba(X_val)[:, 1])
        cal_variants.append((method, cal, cal_metrics))

    cal_variants_sorted = sorted(cal_variants, key=lambda x: (x[2]["brier_score"], -x[2]["roc_auc"]))
    best_cal_method, final_model, best_val_metrics = cal_variants_sorted[0]

    # Permutation importance on val (using raw 8 columns of best_base_pipe)
    perm = permutation_importance(
        best_base_pipe, X_val, y_val, n_repeats=5, random_state=42, scoring="neg_brier_score", n_jobs=-1
    )
    feat_imp = sorted(
        [
            {"feature": col, "importance_mean": round(float(m), 6), "importance_std": round(float(s), 6)}
            for col, m, s in zip(ALL_FEATURES, perm.importances_mean, perm.importances_std)
        ],
        key=lambda x: -x["importance_mean"],
    )

    # Final evaluation ONCE on test
    prob_test = final_model.predict_proba(X_test)[:, 1]
    test_metrics = eval_binary(y_test, prob_test)

    test_eval_df = test_df[["domain_id", TARGET_COL]].copy()
    test_eval_df["pred_prob"] = prob_test
    test_eval_df["risk_tier"] = [assign_risk_tier(p) for p in prob_test]

    per_domain_rows = []
    for dom, grp in test_eval_df.groupby("domain_id", sort=False):
        yt = grp[TARGET_COL].astype(int).to_numpy()
        yp = grp["pred_prob"].to_numpy()
        per_domain_rows.append({
            "domain_id": dom,
            "n": len(grp),
            "actual_breach_rate": round(float(yt.mean()), 4),
            "mean_pred_prob": round(float(yp.mean()), 4),
            "roc_auc": round(float(roc_auc_score(yt, yp)), 4),
            "brier_score": round(float(brier_score_loss(yt, yp)), 4),
        })

    tier_order = ["LOW", "MEDIUM", "HIGH", "CRITICAL"]
    tier_counts = {t: int((test_eval_df["risk_tier"] == t).sum()) for t in tier_order}

    # Save artifacts
    model_path = ARTIFACTS_DIR / "sla_breach_model.joblib"
    joblib.dump(final_model, model_path)

    metadata = {
        "model_name": f"{best_base_name} ({best_cal_method})",
        "base_model": best_base_name,
        "calibration_method": best_cal_method,
        "categorical_features": CAT_FEATURES,
        "numeric_features": NUM_FEATURES,
        "forbidden_features_excluded": sorted(FORBIDDEN_FEATURES),
        "risk_tier_thresholds": {
            "LOW": "< 0.25",
            "MEDIUM": "0.25 - 0.50",
            "HIGH": "0.50 - 0.75",
            "CRITICAL": ">= 0.75",
        },
        "val_metrics_final": best_val_metrics,
        "test_metrics": test_metrics,
        "test_risk_tier_distribution": tier_counts,
        "sklearn_version": sklearn.__version__,
    }
    meta_path = ARTIFACTS_DIR / "sla_breach_metadata.json"
    meta_path.write_text(json.dumps(metadata, indent=2), encoding="utf-8")

    # Write report
    lines = [
        "# View C Step 2: Intake-Time (t=0) SLA Breach Risk Classifier Report",
        "",
        "## 1. Setup & Leakage Guardrails",
        f"- **Dataset:** `lifecycle_calibrated_v1.parquet` (`train={len(train_df):,}`, `val={len(val_df):,}`, `test={len(test_df):,}`)",
        f"- **Legal Intake Features (8):** `{', '.join(ALL_FEATURES)}`",
        f"- **Excluded Leakage Features:** `{', '.join(sorted(FORBIDDEN_FEATURES))}`",
        "",
        "## 2. Validation Model Comparison",
        "",
        "| Model | ROC-AUC | PR-AUC | Brier Score | Log Loss | F1 (0.5) |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for r in val_results_sorted:
        lines.append(
            f"| `{r['model']}` | {r['roc_auc']:.4f} | {r['pr_auc']:.4f} | {r['brier_score']:.4f} | {r['log_loss']:.4f} | {r['f1']:.4f} |"
        )

    lines.extend([
        "",
        f"## 3. Probability Calibration (`{best_base_name}` on `val`)",
        "",
        "| Variant | ROC-AUC | PR-AUC | Brier Score | Log Loss |",
        "|---|---:|---:|---:|---:|",
    ])
    for m_name, _, m_dict in cal_variants_sorted:
        lines.append(
            f"| `{m_name}` | {m_dict['roc_auc']:.4f} | {m_dict['pr_auc']:.4f} | {m_dict['brier_score']:.4f} | {m_dict['log_loss']:.4f} |"
        )
    lines.append(f"\n**Selected Final Model:** `{best_base_name}` (`{best_cal_method}`)")

    lines.extend([
        "",
        "## 4. Final Test Set Evaluation (`test`, n=3,750)",
        f"- **ROC-AUC:** {test_metrics['roc_auc']:.4f}",
        f"- **PR-AUC:** {test_metrics['pr_auc']:.4f}",
        f"- **Brier Score:** {test_metrics['brier_score']:.4f}",
        f"- **Log Loss:** {test_metrics['log_loss']:.4f}",
        f"- **F1 (threshold=0.5):** {test_metrics['f1']:.4f}",
        f"- **Accuracy:** {test_metrics['accuracy']:.4f}",
        "",
        "### Per-Domain Test Breakdown",
        "",
        "| Domain | N | Actual Breach Rate | Mean Pred Prob | ROC-AUC | Brier Score |",
        "|---|---:|---:|---:|---:|---:|",
    ])
    for d in per_domain_rows:
        lines.append(
            f"| `{d['domain_id']}` | {d['n']} | {d['actual_breach_rate']:.4f} | {d['mean_pred_prob']:.4f} | {d['roc_auc']:.4f} | {d['brier_score']:.4f} |"
        )

    lines.extend([
        "",
        "## 5. Feature Importance (Permutation on `val`, `neg_brier_score`)",
        "",
        "| Rank | Feature | Mean Importance | Std |",
        "|---:|---|---:|---:|",
    ])
    for idx, f in enumerate(feat_imp[:10], start=1):
        lines.append(f"| {idx} | `{f['feature']}` | {f['importance_mean']:.6f} | {f['importance_std']:.6f} |")

    lines.extend([
        "",
        "## 6. Operational Risk Tier Distribution (`test`)",
        "",
        "| Risk Tier | Threshold | Test Count | Test % |",
        "|---|---|---:|---:|",
    ])
    thresh_labels = {"LOW": "< 0.25", "MEDIUM": "0.25 - 0.50", "HIGH": "0.50 - 0.75", "CRITICAL": ">= 0.75"}
    for t in tier_order:
        cnt = tier_counts[t]
        pct = round(100.0 * cnt / len(test_df), 2)
        lines.append(f"| `{t}` | `{thresh_labels[t]}` | {cnt:,} | {pct:.2f}% |")

    REPORT_MD.write_text("\n".join(lines), encoding="utf-8")
    print(REPORT_MD.read_text(encoding="utf-8"))


if __name__ == "__main__":
    main()
