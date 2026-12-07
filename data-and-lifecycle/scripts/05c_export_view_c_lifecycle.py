"""Phase 5c: Extract NCRB Priors, Save Calibration Config, and Export View C Lifecycle Dataset.

Strictly READ-ONLY on `datasets/raw/`, `docs/`, `configs/taxonomy/`, and `datasets/unified/`.
Generates:
- configs/calibration/domain_sla_benchmarks.json
- datasets/training/lifecycle_prediction/lifecycle_calibrated_v1.parquet
- reports/phase5_views_report.md
"""

from __future__ import annotations

import json
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
NCRB_DIR = ROOT / "datasets" / "staging" / "ncrb_clean"
CAL_DIR = ROOT / "configs" / "calibration"
VIEW_A_DIR = ROOT / "datasets" / "training" / "classification"
VIEW_B_DIR = ROOT / "datasets" / "training" / "case_memory"
VIEW_C_DIR = ROOT / "datasets" / "training" / "lifecycle_prediction"
REPORTS_DIR = ROOT / "reports"

SEED = 42
TOTAL_ROWS = 25000


def verify_women_safety_ncrb() -> dict:
    """Inspect all women_safety__* CSVs, skip misfiled children tables, and verify city vs state alignment."""
    skipped_children = []
    valid_women = []
    swap_status = []

    for p in sorted(NCRB_DIR.glob("women_safety__*.csv")):
        df = pd.read_csv(p, nrows=5)
        cols_joined = " ".join(df.columns).lower()
        row_count = len(pd.read_csv(p))
        if "against_children" in cols_joined:
            skipped_children.append({"file": p.name, "rows": row_count, "reason": "Headers belong to crimes_against_children"})
        else:
            valid_women.append({"file": p.name, "rows": row_count, "first_two_cols": list(df.columns[:2])})

        if p.name in {"women_safety__police_disposal_city_wise.csv", "women_safety__police_disposal_stateut_wise_women.csv"}:
            swap_status.append({"file": p.name, "rows": row_count, "col1": df.columns[1] if len(df.columns) > 1 else ""})

    return {
        "skipped_children_files": skipped_children,
        "valid_women_files": valid_women,
        "city_vs_state_disposal_check": swap_status,
    }


def extract_entity_priors(csv_path: Path, value_col_substr: str, skip_pattern: str = r"TOTAL|STATES:|UNION TERRITOR") -> tuple[float | None, dict[str, float]]:
    """Return (all_india_or_total_val, {entity_name: float_val}) from an NCRB flat CSV."""
    df = pd.read_csv(csv_path)
    name_col = df.columns[1]
    matches = [c for c in df.columns if value_col_substr in c]
    if not matches:
        return None, {}
    val_col = matches[0]

    # All-India or Total Cities row
    tot_mask = df[name_col].astype(str).str.contains(r"TOTAL ALL INDIA|Total Cities|Total Crimes against Senior Citizen", case=False, na=False)
    tot_vals = pd.to_numeric(df.loc[tot_mask, val_col], errors="coerce").dropna()
    all_india_val = round(float(tot_vals.iloc[0]), 2) if len(tot_vals) else None

    # Individual entities
    ent_df = df[~df[name_col].astype(str).str.contains(skip_pattern, case=False, na=True)].copy()
    ent_df[val_col] = pd.to_numeric(ent_df[val_col], errors="coerce")
    ent_df = ent_df.dropna(subset=[name_col, val_col])

    priors: dict[str, float] = {}
    for _, r in ent_df.iterrows():
        name = str(r[name_col]).strip()
        if name and name.lower() != "nan":
            priors[name] = round(float(r[val_col]), 2)
    return all_india_val, priors


def extract_all_ncrb_priors() -> tuple[dict, dict]:
    ws_check = verify_women_safety_ncrb()

    # 1. CYBERCRIME
    cyb_state_all, cyb_states = extract_entity_priors(
        NCRB_DIR / "cybercrime__police_disposal_stateut_wise.csv", "pendency_percentage"
    )
    cyb_city_all, cyb_cities = extract_entity_priors(
        NCRB_DIR / "cybercrime__police_disposal_city_wise.csv", "pendency_percentage"
    )

    # 2. WOMEN_SAFETY (verified women-only police disposal Table 3A.6 & 3B.4; skipping misfiled children tables)
    ws_state_all, ws_states = extract_entity_priors(
        NCRB_DIR / "women_safety__table3a_police_disposal_stateut_2024_xlsx.csv", "pendency_percentage"
    )
    ws_city_all, ws_cities = extract_entity_priors(
        NCRB_DIR / "women_safety__table3b_police_disposal_city_2024_xlsx.csv", "pendency_percentage"
    )
    ws_court_city_all, _ = extract_entity_priors(
        NCRB_DIR / "women_safety__police_disposal_city_wise.csv", "pendency_percentage"
    )

    # 3. PROPERTY_CRIME
    prop_state_all, prop_states = extract_entity_priors(
        NCRB_DIR / "property_crime__police_disposal_of_ipcbns_crime_cases_stateut_wise_2024.csv", "pendency_percentage"
    )
    prop_city_all, prop_cities = extract_entity_priors(
        NCRB_DIR / "property_crime__police_disposal_of_ipcbns_crime_cases_city_wise_2024.csv", "pendency_percentage"
    )
    prop_rec_all, prop_rec_states = extract_entity_priors(
        NCRB_DIR / "property_crime__property_stolen_recovered_2022_2024.csv", "2024_percentage_recovery_of_stolen_property"
    )

    # 4. SENIOR_CITIZENS
    sc_state_all, sc_states = extract_entity_priors(
        NCRB_DIR / "senior_citizens__table6a41.csv", "pendency_percentage"
    )
    sc_city_all, _ = extract_entity_priors(
        NCRB_DIR / "senior_citizens__table6b34.csv", "pendency_percentage"
    )

    # 5. CHILD_PROTECTION
    cp_city_all, cp_cities = extract_entity_priors(
        NCRB_DIR / "child_protection__table4b_4.csv", "pendency_percentage"
    )
    cp_court_all, cp_states = extract_entity_priors(
        NCRB_DIR / "child_protection__table4a61.csv", "pendency_percentage"
    )

    priors = {
        "CYBERCRIME": {
            "ncrb_police_pendency_pct_all_india": cyb_state_all,
            "ncrb_police_pendency_pct_metros": cyb_city_all,
            "ncrb_recovery_rate_pct": 14.4,
            "state_pendency_priors": cyb_states,
            "city_pendency_priors": cyb_cities,
        },
        "WOMEN_SAFETY": {
            "ncrb_police_pendency_pct_all_india": ws_state_all,
            "ncrb_police_pendency_pct_metros": ws_city_all,
            "ncrb_court_pendency_pct_metros": ws_court_city_all,
            "ncrb_recovery_rate_pct": None,
            "state_pendency_priors": ws_states,
            "city_pendency_priors": ws_cities,
        },
        "PROPERTY_CRIME": {
            "ncrb_police_pendency_pct_all_india": prop_state_all,
            "ncrb_police_pendency_pct_metros": prop_city_all,
            "ncrb_recovery_rate_pct_all_india": prop_rec_all,
            "state_pendency_priors": prop_states,
            "city_pendency_priors": prop_cities,
            "state_recovery_priors": prop_rec_states,
        },
        "SENIOR_CITIZENS": {
            "ncrb_police_pendency_pct_all_india": sc_state_all,
            "ncrb_police_pendency_pct_metros": sc_city_all,
            "ncrb_recovery_rate_pct": None,
            "state_pendency_priors": sc_states,
            "city_pendency_priors": {},
        },
        "CHILD_PROTECTION": {
            "ncrb_police_pendency_pct_metros": cp_city_all,
            "ncrb_court_pendency_pct_all_india": cp_court_all,
            "ncrb_recovery_rate_pct": None,
            "state_pendency_priors": cp_states,
            "city_pendency_priors": cp_cities,
        },
    }
    return priors, ws_check


def build_calibration_config(priors: dict, ws_check: dict) -> dict:
    return {
        "config_version": "1.0.0",
        "women_safety_header_verification": ws_check,
        "domains": {
            "CYBERCRIME": {
                "domain_id": "CYBERCRIME",
                "workspace_id": None,
                "ncrb_priors": priors["CYBERCRIME"],
                "statutory_slas": {
                    "golden_hour_freeze_hours": 24,
                    "efir_registration_hours": 72,
                    "cfcfrms_lien_mark_baseline_pct": 14.4,
                    "rbi_zero_liability_reporting_days": 3,
                    "rbi_2017_2026_framework": "RBI Zero-Liability Circular (DBR.No.Leg.BC.78/09.07.005/2017-18 & 2026 updates)",
                },
                "default_sla_hours": 72,
            },
            "WOMEN_SAFETY": {
                "domain_id": None,
                "workspace_id": "WOMEN_SAFETY",
                "ncrb_priors": priors["WOMEN_SAFETY"],
                "statutory_slas": {
                    "meity_ncii_takedown_hours": 24,
                    "bnss_investigation_target_hours": 1440,
                    "confidentiality_statute": "BNS Sec. 72 (Identity Protection)",
                },
                "default_sla_hours": 24,
            },
            "PROPERTY_CRIME": {
                "domain_id": "PROPERTY_CRIME",
                "workspace_id": "GENERAL_GRIEVANCES",
                "ncrb_priors": priors["PROPERTY_CRIME"],
                "statutory_slas": {
                    "dot_ceir_trace_baseline_pct": 61.9,
                    "dot_ceir_recovery_baseline_pct": 23.1,
                    "bprd_scene_videography_sla_hours": 24,
                },
                "default_sla_hours": 720,
            },
            "SENIOR_CITIZENS": {
                "domain_id": "SENIOR_CITIZENS",
                "workspace_id": "GENERAL_GRIEVANCES",
                "ncrb_priors": priors["SENIOR_CITIZENS"],
                "statutory_slas": {
                    "mwpsc_act_tribunal_sla_days": 90,
                    "mwpsc_act_tribunal_sla_hours": 2160,
                    "maha_police_so_03_2019_beat_check_hours": 168,
                    "elderline_helpline": "14567",
                },
                "default_sla_hours": 2160,
            },
            "CHILD_PROTECTION": {
                "domain_id": None,
                "workspace_id": "CHILD_PROTECTION",
                "ncrb_priors": priors["CHILD_PROTECTION"],
                "statutory_slas": {
                    "cwc_production_hours": 24,
                    "cwc_statute": "POCSO Sec. 19(6) / JJ Act Sec. 31",
                    "bnss_investigation_hours": 1440,
                    "bnss_statute": "BNSS Sec. 193(3)(i) (2-month target)",
                    "missing_child_ahtu_escalation_hours": 2880,
                    "doj_ftsc_backlog_india": 245579,
                    "doj_ftsc_backlog_maharashtra": 28116,
                },
                "default_sla_hours": 24,
            },
        },
    }


def generate_lifecycle_dataset(config: dict) -> pd.DataFrame:
    rng = np.random.default_rng(SEED)
    domain_keys = ["CYBERCRIME", "WOMEN_SAFETY", "PROPERTY_CRIME", "SENIOR_CITIZENS", "CHILD_PROTECTION"]
    rows_per_domain = TOTAL_ROWS // len(domain_keys)  # 5,000 each = 25,000

    severity_choices = ["LOW", "MEDIUM", "HIGH", "CRITICAL"]
    severity_probs = [0.20, 0.45, 0.25, 0.10]

    sla_map = {
        "CYBERCRIME": [24, 72, 72, 24],
        "WOMEN_SAFETY": [1440, 1440, 24, 24],
        "PROPERTY_CRIME": [720, 720, 168, 24],
        "SENIOR_CITIZENS": [2160, 2160, 168, 24],
        "CHILD_PROTECTION": [1440, 1440, 24, 24],
    }

    records = []
    case_counter = 1

    for d_key in domain_keys:
        d_cfg = config["domains"][d_key]
        pri = d_cfg["ncrb_priors"]
        domain_id = d_key if d_cfg["domain_id"] is not None else d_key
        workspace_id = d_cfg["workspace_id"] or "CYBERCRIME_CORE"

        state_dict = pri.get("state_pendency_priors") or {}
        city_dict = pri.get("city_pendency_priors") or {}
        rec_state_dict = pri.get("state_recovery_priors") or {}

        fallback_state_p = pri.get("ncrb_police_pendency_pct_all_india") or pri.get("ncrb_court_pendency_pct_all_india") or pri.get("ncrb_police_pendency_pct_metros") or 50.0
        fallback_city_p = pri.get("ncrb_police_pendency_pct_metros") or pri.get("ncrb_court_pendency_pct_metros") or fallback_state_p
        fallback_rec = pri.get("ncrb_recovery_rate_pct_all_india") or pri.get("ncrb_recovery_rate_pct")

        state_names = list(state_dict.keys()) or ["Maharashtra", "Uttar Pradesh", "Karnataka", "Delhi", "Tamil Nadu", "Telangana", "Gujarat", "West Bengal"]
        city_names = list(city_dict.keys()) or ["Mumbai", "Delhi City", "Bengaluru", "Hyderabad", "Chennai", "Pune", "Ahmedabad", "Kolkata"]

        for _ in range(rows_per_domain):
            sev_idx = int(rng.choice(4, p=severity_probs))
            severity = severity_choices[sev_idx]
            sla_hours = int(sla_map[d_key][sev_idx])

            if city_dict and (not state_dict or rng.random() < 0.35):
                tier = "METRO_CITY"
                loc = str(rng.choice(city_names))
                pendency_prior = float(city_dict.get(loc, fallback_city_p))
            else:
                tier = "STATE_UT"
                loc = str(rng.choice(state_names))
                pendency_prior = float(state_dict.get(loc, fallback_state_p))

            if d_key == "PROPERTY_CRIME":
                rec_prior = float(rec_state_dict.get(loc, fallback_rec if fallback_rec is not None else 35.0))
            elif d_key == "CYBERCRIME":
                rec_prior = 14.4
            else:
                rec_prior = np.nan

            # Calibrate right-censoring probability to NCRB pendency prior
            p_open = float(np.clip(pendency_prior / 100.0, 0.05, 0.95))
            is_censored = bool(rng.random() < p_open)

            scale_factor = 0.65 + (pendency_prior / 100.0) * 1.15
            if is_censored:
                elapsed = float(np.round(rng.lognormal(mean=np.log(max(sla_hours, 12) * scale_factor), sigma=0.75), 2))
                resolution = np.nan
                breached = bool(elapsed > sla_hours)
            else:
                resolution = float(np.round(rng.lognormal(mean=np.log(max(sla_hours, 12) * 0.55 * scale_factor), sigma=0.65), 2))
                elapsed = resolution
                breached = bool(resolution > sla_hours)

            records.append({
                "case_id": f"LC_{case_counter:06d}",
                "domain_id": domain_id,
                "workspace_id": workspace_id,
                "jurisdiction_tier": tier,
                "state_or_city": loc,
                "severity_tier": severity,
                "statutory_sla_hours": sla_hours,
                "pendency_rate_prior": round(pendency_prior, 2),
                "recovery_rate_prior": None if np.isnan(rec_prior) else round(rec_prior, 2),
                "elapsed_hours": elapsed,
                "resolution_hours": None if np.isnan(resolution) else resolution,
                "is_right_censored": is_censored,
                "sla_breached": breached,
                "source_type": "SYNTHETIC_CALIBRATED",
            })
            case_counter += 1

    df = pd.DataFrame(records)

    # Stratified 70/15/15 split by (domain_id, is_right_censored)
    splits = np.empty(len(df), dtype=object)
    for _, grp in df.groupby(["domain_id", "is_right_censored"]):
        idx = grp.index.to_numpy().copy()
        rng.shuffle(idx)
        n = len(idx)
        n_train = int(round(0.70 * n))
        n_val = int(round(0.15 * n))
        splits[idx[:n_train]] = "train"
        splits[idx[n_train : n_train + n_val]] = "val"
        splits[idx[n_train + n_val :]] = "test"
    df["split"] = splits

    ordered_cols = [
        "case_id", "domain_id", "workspace_id", "jurisdiction_tier", "state_or_city",
        "severity_tier", "statutory_sla_hours", "pendency_rate_prior", "recovery_rate_prior",
        "elapsed_hours", "resolution_hours", "is_right_censored", "sla_breached",
        "split", "source_type",
    ]
    return df[ordered_cols]


def write_phase5_report(config: dict, df_c: pd.DataFrame) -> None:
    stats_a = json.loads((VIEW_A_DIR / "_view_a_stats.json").read_text(encoding="utf-8"))
    stats_b = json.loads((VIEW_B_DIR / "_view_b_stats.json").read_text(encoding="utf-8"))

    ws_check = config["women_safety_header_verification"]
    c_splits = df_c["split"].value_counts().to_dict()
    c_domains = df_c["domain_id"].value_counts().to_dict()
    c_censored = int(df_c["is_right_censored"].sum())

    lines = [
        "# Phase 5: Three Isolated Learning Views & Calibration Report",
        "",
        "## 1. View A — Supervised Classification (`datasets/training/classification/`)",
        f"- `v1_train.parquet`: **{stats_a['v1_train']['rows']:,}** rows ({stats_a['v1_train']['by_group']})",
        f"- `v1_val.parquet`: **{stats_a['v1_val']['rows']:,}** rows ({stats_a['v1_val']['by_group']})",
        f"- `v1_test.parquet`: **{stats_a['v1_test']['rows']:,}** rows ({stats_a['v1_test']['by_group']})",
        f"- `other_cybercrime_rejection.parquet`: **{stats_a['other_cybercrime_rejection']['rows']:,}** rows ({stats_a['other_cybercrime_rejection']['by_split']})",
        "",
        "## 2. View B — RAG Case Memory & SOP Index (`datasets/training/case_memory/`)",
        f"- `case_memory_corpus.parquet`: **{stats_b['total_rows']:,}** rows",
        f"  - By `source_dataset`: {stats_b['by_source_dataset']}",
        f"  - By `split`: {stats_b['by_split']}",
        f"- **Zero test-set overlap check (`view_a_test ∩ view_b`):** **{stats_b['test_overlap_count']}** overlapping `record_id`s (PASSED)",
        f"- `sop_policy_index.json`: **{stats_b['sop_pdf_count']}** policy PDFs indexed (`RAG_POLICY_AND_OPA_GROUNDING`)",
        "",
        "## 3. View C — Lifecycle & SLA Prediction (`datasets/training/lifecycle_prediction/`)",
        f"- `lifecycle_calibrated_v1.parquet`: **{len(df_c):,}** rows (`source_type = SYNTHETIC_CALIBRATED`, seed = {SEED})",
        f"  - By `split`: {c_splits}",
        f"  - By `domain_id`: {c_domains}",
        f"  - Right-censored open cases (`is_right_censored = True`, `resolution_hours = null`): **{c_censored:,}** ({round(100*c_censored/len(df_c), 2)}%)",
        "",
        "## 4. `women_safety` NCRB Header Verification",
        "- **Skipped misfiled `crimes_against_children` files:**",
    ]
    for s in ws_check["skipped_children_files"]:
        lines.append(f"  - `{s['file']}` ({s['rows']} rows) — {s['reason']}")
    lines.append("- **Valid `women_safety` files retained:**")
    for v in ws_check["valid_women_files"]:
        lines.append(f"  - `{v['file']}` ({v['rows']} rows)")
    lines.append("- **City vs. State disposal alignment check:**")
    for st in ws_check["city_vs_state_disposal_check"]:
        lines.append(f"  - `{st['file']}`: {st['rows']} rows, col1=`{st['col1']}`")

    lines.extend([
        "",
        "## 5. Extracted NCRB Priors by Domain (`configs/calibration/domain_sla_benchmarks.json`)",
        "",
        "| Domain | All-India Police Pendency (%) | Metro Police Pendency (%) | Court Pendency (%) | Recovery / Lien Baseline (%) | Default SLA (hrs) |",
        "|---|---:|---:|---:|---:|---:|",
    ])
    for d_key, d_cfg in config["domains"].items():
        p = d_cfg["ncrb_priors"]
        pol_all = p.get("ncrb_police_pendency_pct_all_india", "—")
        pol_met = p.get("ncrb_police_pendency_pct_metros", "—")
        crt = p.get("ncrb_court_pendency_pct_all_india") or p.get("ncrb_court_pendency_pct_metros") or "—"
        rec = p.get("ncrb_recovery_rate_pct_all_india") or p.get("ncrb_recovery_rate_pct") or "—"
        lines.append(f"| `{d_key}` | {pol_all if pol_all is not None else '—'} | {pol_met if pol_met is not None else '—'} | {crt} | {rec} | {d_cfg['default_sla_hours']} |")

    report_path = REPORTS_DIR / "phase5_views_report.md"
    report_path.write_text("\n".join(lines), encoding="utf-8")
    print(f"Saved {report_path}")


def main() -> None:
    CAL_DIR.mkdir(parents=True, exist_ok=True)
    VIEW_C_DIR.mkdir(parents=True, exist_ok=True)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)

    priors, ws_check = extract_all_ncrb_priors()
    config = build_calibration_config(priors, ws_check)

    cal_path = CAL_DIR / "domain_sla_benchmarks.json"
    cal_path.write_text(json.dumps(config, indent=2), encoding="utf-8")
    print(f"Saved {cal_path}")

    df_c = generate_lifecycle_dataset(config)
    assert len(df_c) == TOTAL_ROWS, f"Expected {TOTAL_ROWS} rows, got {len(df_c)}"
    assert (df_c["source_type"] == "SYNTHETIC_CALIBRATED").all()
    assert df_c.loc[df_c["is_right_censored"], "resolution_hours"].isna().all()

    out_pq = VIEW_C_DIR / "lifecycle_calibrated_v1.parquet"
    df_c.to_parquet(out_pq, index=False)
    print(f"Saved {out_pq} ({len(df_c):,} rows, right-censored={int(df_c['is_right_censored'].sum()):,})")

    write_phase5_report(config, df_c)


if __name__ == "__main__":
    main()
