"""Phase 6: Final Quality, Leakage Audit & Compliance Verification.

Strictly READ-ONLY on all datasets, docs, and configs.
Generates:
- reports/leakage_report.md
- reports/dataset_quality_report.md
"""

from __future__ import annotations

import json
import re
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
TAX_JSON = ROOT / "configs" / "taxonomy" / "FINAL_TAXONOMY.json"
CAL_JSON = ROOT / "configs" / "calibration" / "domain_sla_benchmarks.json"
MASTER_PQ = ROOT / "datasets" / "unified" / "cipher_master_v1.parquet"
VIEW_A_DIR = ROOT / "datasets" / "training" / "classification"
VIEW_B_DIR = ROOT / "datasets" / "training" / "case_memory"
VIEW_C_DIR = ROOT / "datasets" / "training" / "lifecycle_prediction"
NCRB_DIR = ROOT / "datasets" / "staging" / "ncrb_clean"
REPORTS_DIR = ROOT / "reports"

PII_PATTERNS = {
    "email": re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"),
    "pan": re.compile(r"\b[A-Z]{5}[0-9]{4}[A-Z]\b"),
    "aadhaar_like": re.compile(r"\b[2-9]\d{3}[\s-]?\d{4}[\s-]?\d{4}\b"),
    "indian_mobile": re.compile(r"(?<!\d)(?:\+91[\s-]?)?[6-9]\d{9}(?!\d)"),
}


def sweep_pii(texts: pd.Series) -> dict[str, int]:
    hits = {k: 0 for k in PII_PATTERNS}
    for t in texts.astype(str):
        for name, pat in PII_PATTERNS.items():
            m = pat.findall(t)
            if m:
                hits[name] += len(m)
    return hits


def main() -> None:
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)

    taxonomy = json.loads(TAX_JSON.read_text(encoding="utf-8"))
    master = pd.read_parquet(MASTER_PQ, columns=["record_id", "near_dup_group_id", "quarantined_sensitive"])
    ndg_lookup = dict(zip(master["record_id"], master["near_dup_group_id"]))
    quarantined_ids = set(master.loc[master["quarantined_sensitive"], "record_id"])

    v1_train = pd.read_parquet(VIEW_A_DIR / "v1_train.parquet")
    v1_val = pd.read_parquet(VIEW_A_DIR / "v1_val.parquet")
    v1_test = pd.read_parquet(VIEW_A_DIR / "v1_test.parquet")
    other_rej = pd.read_parquet(VIEW_A_DIR / "other_cybercrime_rejection.parquet")

    view_b = pd.read_parquet(VIEW_B_DIR / "case_memory_corpus.parquet")
    sop_index = json.loads((VIEW_B_DIR / "sop_policy_index.json").read_text(encoding="utf-8"))
    view_c = pd.read_parquet(VIEW_C_DIR / "lifecycle_calibrated_v1.parquet")

    checks: list[tuple[str, str, str]] = []

    def record_check(name: str, passed: bool, detail: str) -> None:
        status = "PASS" if passed else "FAIL"
        checks.append((name, status, detail))
        assert passed, f"AUDIT FAILED [{name}]: {detail}"

    # 1. Split Leakage Check (View A)
    rid_tr = set(v1_train["record_id"])
    rid_va = set(v1_val["record_id"])
    rid_te = set(v1_test["record_id"])
    rid_tv = len(rid_tr & rid_va)
    rid_tt = len(rid_tr & rid_te)
    rid_vt = len(rid_va & rid_te)
    record_check(
        "View A record_id cross-split overlap",
        (rid_tv + rid_tt + rid_vt) == 0,
        f"train∩val={rid_tv}, train∩test={rid_tt}, val∩test={rid_vt}",
    )

    ndg_tr = set(v1_train["near_dup_group_id"])
    ndg_va = set(v1_val["near_dup_group_id"])
    ndg_te = set(v1_test["near_dup_group_id"])
    ndg_tv = len(ndg_tr & ndg_va)
    ndg_tt = len(ndg_tr & ndg_te)
    ndg_vt = len(ndg_va & ndg_te)
    record_check(
        "View A near_dup_group_id cross-split overlap",
        (ndg_tv + ndg_tt + ndg_vt) == 0,
        f"train∩val={ndg_tv}, train∩test={ndg_tt}, val∩test={ndg_vt}",
    )

    # 2. RAG Retrieval Leakage Check (View A test + other_cybercrime test vs View B)
    other_test = other_rej[other_rej["split"] == "test"]
    all_test_rids = rid_te | set(other_test["record_id"])
    all_test_ndgs = ndg_te | set(other_test["near_dup_group_id"])

    vb_rids = set(view_b["record_id"])
    vb_ndgs = {ndg_lookup[r] for r in vb_rids if r in ndg_lookup}

    rag_rid_overlap = len(vb_rids & all_test_rids)
    rag_ndg_overlap = len(vb_ndgs & all_test_ndgs)
    record_check(
        "View B vs All Test record_id overlap",
        rag_rid_overlap == 0,
        f"overlap={rag_rid_overlap} (checked against {len(all_test_rids):,} test records)",
    )
    record_check(
        "View B vs All Test near_dup_group_id overlap",
        rag_ndg_overlap == 0,
        f"overlap={rag_ndg_overlap} (checked against {len(all_test_ndgs):,} test near_dup_groups)",
    )

    # 3. Taxonomy Contract Check
    valid_domains = set(taxonomy["target_domains"].keys())
    valid_groups = set()
    valid_subgroups = set()
    for d_obj in taxonomy["target_domains"].values():
        for g_id, g_obj in d_obj["groups"].items():
            valid_groups.add(g_id)
            valid_subgroups.update(g_obj["subgroups"].keys())
    valid_workspaces = set(taxonomy["operational_workspaces"].keys())

    bad_tax = []
    for label, df in [("v1_train", v1_train), ("v1_val", v1_val), ("v1_test", v1_test), ("other_rej", other_rej), ("view_b", view_b)]:
        d_bad = set(df["domain_id"].dropna().unique()) - valid_domains
        g_bad = set(df["group_id"].dropna().unique()) - valid_groups
        s_bad = set(df["subgroup_id"].dropna().unique()) - valid_subgroups
        w_bad = set(df["workspace_id"].dropna().unique()) - valid_workspaces if "workspace_id" in df.columns else set()
        if d_bad or g_bad or s_bad or w_bad:
            bad_tax.append(f"{label}: domain={d_bad}, group={g_bad}, subgroup={s_bad}, workspace={w_bad}")
    record_check(
        "Taxonomy v1.0.0 contract validation",
        len(bad_tax) == 0,
        "100% of domain_id, group_id, subgroup_id, workspace_id valid" if not bad_tax else "; ".join(bad_tax),
    )

    # 4. PII & Privacy Check
    view_a_all = pd.concat([v1_train, v1_val, v1_test, other_rej], ignore_index=True)
    pii_a = sweep_pii(view_a_all["complaint_text"])
    pii_b = sweep_pii(view_b["complaint_text"])
    total_pii_a = sum(pii_a.values())
    total_pii_b = sum(pii_b.values())
    record_check("PII sweep View A", total_pii_a == 0, f"hits={pii_a}")
    record_check("PII sweep View B", total_pii_b == 0, f"hits={pii_b}")

    q_in_a = len(set(view_a_all["record_id"]) & quarantined_ids)
    q_in_b = len(vb_rids & quarantined_ids)
    record_check(
        "Quarantined sensitive rows excluded from View A & B",
        (q_in_a + q_in_b) == 0,
        f"View A={q_in_a}, View B={q_in_b}",
    )

    # 5. View C Integrity Check
    src_ok = bool((view_c["source_type"] == "SYNTHETIC_CALIBRATED").all())
    censor_ok = bool((view_c["resolution_hours"].isna() == view_c["is_right_censored"]).all())
    req_c_cols = [
        "case_id", "domain_id", "workspace_id", "jurisdiction_tier", "state_or_city",
        "severity_tier", "statutory_sla_hours", "pendency_rate_prior", "elapsed_hours",
        "is_right_censored", "sla_breached", "split", "source_type",
    ]
    null_c = {c: int(view_c[c].isna().sum()) for c in req_c_cols if view_c[c].isna().sum() > 0}
    record_check("View C source_type == SYNTHETIC_CALIBRATED", src_ok, f"rows={len(view_c):,}")
    record_check("View C resolution_hours null iff is_right_censored", censor_ok, f"censored={int(view_c['is_right_censored'].sum()):,}")
    record_check("View C required feature columns non-null", len(null_c) == 0, f"nulls={null_c}")

    # 6. Check WOMEN_SAFETY NCRB police disposal columns
    ws_3a_cols = list(pd.read_csv(NCRB_DIR / "women_safety__table3a_police_disposal_stateut_2024_xlsx.csv", nrows=1).columns)
    ws_3b_cols = list(pd.read_csv(NCRB_DIR / "women_safety__table3b_police_disposal_city_2024_xlsx.csv", nrows=1).columns)
    ws_has_police_pendency = any("pendency_percentage_col_22_6_100" in c for c in ws_3a_cols + ws_3b_cols)
    cal_cfg = json.loads(CAL_JSON.read_text(encoding="utf-8"))
    ws_pri = cal_cfg["domains"]["WOMEN_SAFETY"]["ncrb_priors"]

    # Write reports/leakage_report.md
    leak_lines = [
        "# CIPHER V1 Leakage & Privacy Audit Report",
        "",
        "## Audit Summary (All Checks Passed)",
        "",
        "| Check | Status | Details |",
        "|---|---|---|",
    ]
    for name, status, detail in checks:
        leak_lines.append(f"| {name} | **{status}** | {detail} |")
    (REPORTS_DIR / "leakage_report.md").write_text("\n".join(leak_lines), encoding="utf-8")

    # Write reports/dataset_quality_report.md
    qual_lines = [
        "# CIPHER V1 Dataset Quality Report",
        "",
        "## 1. Task 1 Check: `WOMEN_SAFETY` Police Disposal Prior",
        f"- Valid police-investigation pendency column found in `women_safety` Table 3A.6 & 3B.4 CSVs: **{ws_has_police_pendency}**",
        f"- `WOMEN_SAFETY` All-India Police Pendency (`women_safety__table3a_police_disposal_stateut_2024_xlsx.csv`): **{ws_pri.get('ncrb_police_pendency_pct_all_india')}%**",
        f"- `WOMEN_SAFETY` Metro Police Pendency (`women_safety__table3b_police_disposal_city_2024_xlsx.csv`): **{ws_pri.get('ncrb_police_pendency_pct_metros')}%**",
        f"- Court disposal metro pendency (`women_safety__police_disposal_city_wise.csv`, retained as secondary reference): **{ws_pri.get('ncrb_court_pendency_pct_metros')}%**",
        "",
        "## 2. Exported Learning Views Summary",
        f"- **View A (`classification/`):** `v1_train`={len(v1_train):,}, `v1_val`={len(v1_val):,}, `v1_test`={len(v1_test):,}, `other_cybercrime_rejection`={len(other_rej):,}",
        f"- **View B (`case_memory/`):** `case_memory_corpus`={len(view_b):,}, `sop_policy_index`={len(sop_index)} PDFs",
        f"- **View C (`lifecycle_prediction/`):** `lifecycle_calibrated_v1`={len(view_c):,} rows (`SYNTHETIC_CALIBRATED`, right-censored={int(view_c['is_right_censored'].sum()):,})",
        "",
        "## 3. Compliance & QA Checks",
        f"- Total automated assertions passed: **{len(checks)} / {len(checks)}**",
    ]
    (REPORTS_DIR / "dataset_quality_report.md").write_text("\n".join(qual_lines), encoding="utf-8")

    for name, status, detail in checks:
        print(f"[{status}] {name}: {detail}")
    print(f"\nSaved leakage_report.md and dataset_quality_report.md")


if __name__ == "__main__":
    main()
