"""Phase 1: Raw Data Audit & Source Registry for CIPHER V1 Data Integration Pipeline.

Strictly READ-ONLY on `datasets/raw/` and `docs/`.
Generates:
- reports/source_registry.csv
- reports/phase1_audit_report.md
"""

from __future__ import annotations

import os
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "datasets" / "raw"
SOPS_DIR = ROOT / "docs" / "sops"
REPORTS_DIR = ROOT / "reports"

TEXT_CSVS = [
    RAW_DIR / "cybercrime" / "cipher_cybercrime_clean_all.csv",
    RAW_DIR / "cybercrime" / "Indian_Cyber_Scam_Hinglish_Dataset.csv",
    RAW_DIR / "women_safety" / "safecity" / "train.csv",
    RAW_DIR / "women_safety" / "safecity" / "dev.csv",
    RAW_DIR / "women_safety" / "safecity" / "test.csv",
]


def check_integrity(path: Path) -> tuple[str, str]:
    """Return (integrity_status, detail_message) for a CSV, XLSX, or PDF file."""
    if not path.exists():
        return "MISSING", "File does not exist"
    size = path.stat().st_size
    if size == 0:
        return "CORRUPTED", "Empty file (0 bytes)"

    ext = path.suffix.lower()
    try:
        if ext == ".csv":
            pd.read_csv(path, nrows=5)
            return "OK", ""
        if ext == ".xlsx":
            pd.read_excel(path, nrows=5, engine="openpyxl")
            return "OK", ""
        if ext == ".pdf":
            with path.open("rb") as f:
                header = f.read(4)
            if header == b"%PDF":
                return "OK", ""
            return "CORRUPTED", f"Invalid PDF magic bytes: {header!r}"
        return "UNKNOWN", f"Unsupported extension: {ext}"
    except Exception as exc:
        return "CORRUPTED", str(exc)


def classify_source(rel_path: Path) -> tuple[str, str, str]:
    """Return (domain, source_type, permitted_ml_use) for a file."""
    parts = rel_path.parts
    if parts[0] == "docs" and parts[1] == "sops":
        domain = parts[2]
        return domain, "POLICY_PDF", "RAG_ONLY"

    # datasets/raw/<domain>/...
    domain = parts[2]
    name = rel_path.name.lower()
    if rel_path.suffix.lower() == ".xlsx":
        return domain, "AGGREGATE_BENCHMARK", "DELAY_CALIBRATION"
    if name == "cipher_cybercrime_clean_all.csv":
        return domain, "REAL_COMPLAINT", "CLASSIFICATION"
    if "safecity" in parts:
        return domain, "CROWDSOURCED_AUX", "CASE_MEMORY"
    if name == "indian_cyber_scam_hinglish_dataset.csv":
        return domain, "SYNTHETIC_AUX", "CASE_MEMORY"
    return domain, "UNKNOWN", "UNKNOWN"


def main() -> None:
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Scan datasets/raw/ (.csv, .xlsx) and docs/sops/ (.pdf)
    raw_files = sorted(
        p for p in RAW_DIR.rglob("*")
        if p.is_file() and p.suffix.lower() in {".csv", ".xlsx"}
    )
    sop_files = sorted(
        p for p in SOPS_DIR.rglob("*")
        if p.is_file() and p.suffix.lower() == ".pdf"
    )
    all_files = raw_files + sop_files

    registry_rows = []
    corrupted_files = []

    for idx, path in enumerate(all_files, start=1):
        rel_path = path.relative_to(ROOT)
        domain, source_type, permitted_ml_use = classify_source(rel_path)
        size_kb = round(path.stat().st_size / 1024.0, 2)
        status, detail = check_integrity(path)
        if status != "OK":
            corrupted_files.append((rel_path.as_posix(), status, detail))

        registry_rows.append({
            "dataset_id": f"DS_{idx:03d}",
            "file_path": rel_path.as_posix(),
            "domain": domain,
            "file_type": path.suffix.lower().lstrip("."),
            "source_type": source_type,
            "permitted_ml_use": permitted_ml_use,
            "file_size_kb": size_kb,
            "integrity_status": status,
        })

    registry_df = pd.DataFrame(registry_rows)
    registry_path = REPORTS_DIR / "source_registry.csv"
    registry_df.to_csv(registry_path, index=False)

    # 2. Inspect the 5 text CSVs
    csv_inspections = []
    for csv_path in TEXT_CSVS:
        rel = csv_path.relative_to(ROOT).as_posix()
        df = pd.read_csv(csv_path, low_memory=False)
        nulls = df.isna().sum().to_dict()
        csv_inspections.append({
            "file": rel,
            "rows": len(df),
            "cols": list(df.columns),
            "nulls": nulls,
        })

    # 3. Audit cipher_cybercrime_clean_all.csv against V1 split targets
    cipher_path = RAW_DIR / "cybercrime" / "cipher_cybercrime_clean_all.csv"
    cipher_df = pd.read_csv(cipher_path, low_memory=False)

    split_col = "new_split" if "new_split" in cipher_df.columns else ("split" if "split" in cipher_df.columns else None)
    group_col = None
    for candidate in ("normalized_category", "group", "label_group", "category_group", "super_group", "sub_domain", "category"):
        if candidate in cipher_df.columns:
            group_col = candidate
            break

    split_group_counts = None
    if split_col and group_col:
        split_group_counts = pd.crosstab(cipher_df[group_col], cipher_df[split_col], margins=True)

    near_dup_col = "near_dup_group_id" if "near_dup_group_id" in cipher_df.columns else ("near_dup_group" if "near_dup_group" in cipher_df.columns else None)
    near_dup_info = {}
    if near_dup_col and split_col:
        splits = cipher_df[split_col].dropna().unique()
        split_sets = {
            s: set(cipher_df.loc[cipher_df[split_col] == s, near_dup_col].dropna().unique())
            for s in splits
        }
        near_dup_info["per_split_unique"] = {s: len(v) for s, v in split_sets.items()}
        overlaps = {}
        split_list = sorted(splits)
        for i in range(len(split_list)):
            for j in range(i + 1, len(split_list)):
                s1, s2 = split_list[i], split_list[j]
                overlaps[f"{s1} & {s2}"] = len(split_sets[s1] & split_sets[s2])
        near_dup_info["overlaps"] = overlaps

    # 4. Print console summary
    print(f"Total files audited: {len(all_files)} (CSV/XLSX: {len(raw_files)}, PDF: {len(sop_files)})")
    print(f"Corrupted/unreadable files: {len(corrupted_files)}")
    for c in corrupted_files:
        print("  CORRUPTED:", c)

    print("\n--- Text CSV Inspections ---")
    for info in csv_inspections:
        print(f"{info['file']}: {info['rows']} rows, {len(info['cols'])} cols")
        print(f"  Columns: {info['cols']}")
        print(f"  Nulls: {info['nulls']}")

    if split_group_counts is not None:
        print(f"\n--- CIPHER Cybercrime Split x {group_col} ---")
        print(split_group_counts.to_string())
    else:
        print(f"\nSplit/group columns not found. Columns: {list(cipher_df.columns)}")

    if near_dup_info:
        print("\n--- near_dup_group Audit ---")
        print("Unique per split:", near_dup_info["per_split_unique"])
        print("Cross-split overlaps:", near_dup_info["overlaps"])

    # 5. Write reports/phase1_audit_report.md
    md_lines = [
        "# Phase 1: Raw Data Audit & Source Registry Report",
        "",
        "## 1. File Integrity Summary",
        f"- **Total files audited:** {len(all_files)} (`datasets/raw/`: {len(raw_files)}, `docs/sops/`: {len(sop_files)})",
        f"- **Passed (`OK`):** {len(all_files) - len(corrupted_files)}",
        f"- **Corrupted / Unreadable:** {len(corrupted_files)}",
        "",
    ]
    if corrupted_files:
        md_lines.append("### Corrupted Files")
        for fpath, st, det in corrupted_files:
            md_lines.append(f"- `{fpath}` ({st}): {det}")
        md_lines.append("")

    md_lines.append("## 2. Text CSV Inspections")
    for info in csv_inspections:
        md_lines.append(f"### `{info['file']}`")
        md_lines.append(f"- **Rows:** {info['rows']:,}")
        md_lines.append(f"- **Columns ({len(info['cols'])}):** `{'`, `'.join(info['cols'])}`")
        null_str = ", ".join(f"`{k}`: {v}" for k, v in info["nulls"].items())
        md_lines.append(f"- **Null counts:** {null_str}")
        md_lines.append("")

    md_lines.append("## 3. CIPHER V1 Split & Leakage Audit (`cipher_cybercrime_clean_all.csv`)")
    if split_group_counts is not None:
        md_lines.append(f"Grouped by `{group_col}` x `{split_col}`:")
        md_lines.append("")
        md_lines.append("```text")
        md_lines.append(split_group_counts.to_string())
        md_lines.append("```")
        md_lines.append("")
    if near_dup_info:
        md_lines.append("### `near_dup_group` Cross-Split Overlap")
        md_lines.append(f"- **Unique per split:** {near_dup_info['per_split_unique']}")
        md_lines.append(f"- **Cross-split overlaps:** {near_dup_info['overlaps']}")
        md_lines.append("")

    report_path = REPORTS_DIR / "phase1_audit_report.md"
    report_path.write_text("\n".join(md_lines), encoding="utf-8")
    print(f"\nSaved registry to {registry_path}")
    print(f"Saved report to {report_path}")


if __name__ == "__main__":
    main()
