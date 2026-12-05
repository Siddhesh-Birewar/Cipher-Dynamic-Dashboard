"""View C Modeling — Step 1: Sanity & Distribution Check.

Strictly READ-ONLY on `datasets/training/lifecycle_prediction/lifecycle_calibrated_v1.parquet`
and `configs/calibration/domain_sla_benchmarks.json`.
Generates:
- reports/view_c_step1_eda.md
"""

from __future__ import annotations

from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent.parent
VIEW_C_PQ = ROOT / "datasets" / "training" / "lifecycle_prediction" / "lifecycle_calibrated_v1.parquet"
REPORT_MD = ROOT / "reports" / "view_c_step1_eda.md"


def df_to_md(frame: pd.DataFrame) -> str:
    cols = list(frame.columns)
    header = "| " + " | ".join(cols) + " |"
    sep = "| " + " | ".join(["---"] * len(cols)) + " |"
    rows = []
    for _, r in frame.iterrows():
        vals = ["null" if pd.isna(r[c]) else str(r[c]) for c in cols]
        rows.append("| " + " | ".join(vals) + " |")
    return "\n".join([header, sep] + rows)


def main() -> None:
    REPORT_MD.parent.mkdir(parents=True, exist_ok=True)
    df = pd.read_parquet(VIEW_C_PQ)

    # 1. Shape, columns, dtypes
    shape_str = f"{df.shape[0]:,} rows x {df.shape[1]} cols"
    dtypes_rows = [(col, str(dtype)) for col, dtype in df.dtypes.items()]

    # 2. Sample rows (1 per domain)
    samples = df.groupby("domain_id", sort=False).head(1).reset_index(drop=True)

    # 3. Per-domain summary
    domain_summary = []
    for dom, grp in df.groupby("domain_id", sort=False):
        non_cens = grp.loc[~grp["is_right_censored"], "resolution_hours"].dropna()
        slas = sorted(int(x) for x in grp["statutory_sla_hours"].unique())
        domain_summary.append({
            "domain_id": dom,
            "rows": len(grp),
            "right_censored_pct": round(100.0 * grp["is_right_censored"].mean(), 2),
            "sla_breached_pct": round(100.0 * grp["sla_breached"].mean(), 2),
            "median_elapsed_hours": round(float(grp["elapsed_hours"].median()), 2),
            "median_resolution_hours": round(float(non_cens.median()), 2) if len(non_cens) else None,
            "unique_sla_hours": slas,
        })

    # 4. Categorical distributions
    jur_counts = df["jurisdiction_tier"].value_counts().to_dict()
    sev_counts = df["severity_tier"].value_counts().to_dict()
    n_states_cities = int(df["state_or_city"].nunique())

    # 5. Leakage Check for Step 2: sla_breached vs (elapsed_hours > statutory_sla_hours)
    rule_match = (df["sla_breached"] == (df["elapsed_hours"] > df["statutory_sla_hours"]))
    match_count = int(rule_match.sum())
    match_pct = round(100.0 * match_count / len(df), 4)

    # Build markdown report
    lines = [
        "# View C Step 1: Sanity & Distribution Check (`lifecycle_calibrated_v1.parquet`)",
        "",
        "## 1. Shape & Schema",
        f"- **Shape:** {shape_str}",
        "",
        "| Column | Dtype |",
        "|---|---|",
    ]
    for col, dt in dtypes_rows:
        lines.append(f"| `{col}` | `{dt}` |")

    lines.extend([
        "",
        "## 2. Sample Rows (1 per Domain)",
        "",
        df_to_md(samples),
        "",
        "## 3. Per-Domain Summary",
        "",
        "| Domain | Rows | `is_right_censored` (%) | `sla_breached` (%) | Median `elapsed_hours` | Median `resolution_hours` (non-censored) | `statutory_sla_hours` |",
        "|---|---:|---:|---:|---:|---:|---|",
    ])
    for s in domain_summary:
        lines.append(
            f"| `{s['domain_id']}` | {s['rows']:,} | {s['right_censored_pct']:.2f}% | "
            f"{s['sla_breached_pct']:.2f}% | {s['median_elapsed_hours']:.2f} | "
            f"{s['median_resolution_hours']:.2f} | {s['unique_sla_hours']} |"
        )

    lines.extend([
        "",
        "## 4. Categorical Cardinality & Counts",
        f"- **`jurisdiction_tier`:** {jur_counts}",
        f"- **`severity_tier`:** {sev_counts}",
        f"- **Unique `state_or_city` values:** {n_states_cities}",
        "",
        "## 5. Step 2 Leakage Check (`elapsed_hours` vs `statutory_sla_hours` vs `sla_breached`)",
        f"- **`sla_breached == (elapsed_hours > statutory_sla_hours)`:** **{match_count:,} / {len(df):,}** rows (**{match_pct}%**)",
        "- **Modeling Implication:**",
        "  - `elapsed_hours` and `resolution_hours` **MUST NOT** be used as input features for intake-time ($t = 0$) SLA breach prediction, because `sla_breached` is deterministically defined by `elapsed_hours > statutory_sla_hours` (100% target leakage).",
        "  - **Legal intake-time ($t = 0$) features:** `domain_id`, `workspace_id`, `jurisdiction_tier`, `state_or_city`, `severity_tier`, `statutory_sla_hours`, `pendency_rate_prior`, `recovery_rate_prior`.",
        "  - **Mid-lifecycle ($t > 0$) / survival modeling:** `elapsed_hours` is the observed censoring/event time ($T$) and `is_right_censored` is the censoring indicator ($\\delta = 1 - \\text{is\\_right\\_censored}$).",
    ])

    REPORT_MD.write_text("\n".join(lines), encoding="utf-8")
    print(REPORT_MD.read_text(encoding="utf-8"))


if __name__ == "__main__":
    main()
