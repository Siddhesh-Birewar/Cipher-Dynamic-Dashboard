"""Phase 3a: Independent Cleaning & Staging of Text Sources into Parquet.

Strictly READ-ONLY on `datasets/raw/`, `docs/`, and `configs/`.
Generates:
- datasets/staging/cybercrime_phase01.parquet
- datasets/staging/cybercrime_hinglish.parquet
- datasets/staging/women_safety_safecity.parquet
- datasets/staging/_text_staging_stats.json
"""

from __future__ import annotations

import json
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "datasets" / "raw"
MAPPING_CSV = ROOT / "configs" / "taxonomy" / "source_label_mapping.csv"
STAGING_DIR = ROOT / "datasets" / "staging"


def stage_cipher_phase01(mapping_df: pd.DataFrame) -> dict:
    src = RAW_DIR / "cybercrime" / "cipher_cybercrime_clean_all.csv"
    df = pd.read_csv(src, low_memory=False)
    input_rows = len(df)

    m = mapping_df[mapping_df["source_dataset"] == "cipher_cybercrime_clean_all.csv"].copy()
    m["_join_cat"] = m["raw_category"].astype(str)
    m["_join_sub"] = m["raw_sub_category"].astype(str)
    m = m[["_join_cat", "_join_sub", "domain_id", "group_id", "subgroup_id", "workspace_id"]]

    df["_join_cat"] = df["normalized_category"].astype(str) + " | " + df["category"].astype(str)
    df["_join_sub"] = df["sub_category"].astype(str)

    merged = df.merge(m, on=["_join_cat", "_join_sub"], how="left", validate="many_to_one")
    unjoined = int(merged["domain_id"].isna().sum())
    assert unjoined == 0, f"Unjoined rows in cipher_cybercrime_clean_all.csv: {unjoined}"
    assert len(merged) == 99230, f"Expected 99230 rows, got {len(merged)}"

    merged = merged.drop(columns=["_join_cat", "_join_sub"])
    merged["subgroup_id"] = merged["subgroup_id"].fillna("").replace({"": None})
    merged["workspace_id"] = merged["workspace_id"].fillna("").replace({"": None})
    merged["source_dataset"] = "cipher_phase01_cybercrime"
    merged["source_type"] = "REAL_COMPLAINT"

    out_path = STAGING_DIR / "cybercrime_phase01.parquet"
    merged.to_parquet(out_path, index=False)

    split_counts = merged["new_split"].value_counts().to_dict()
    return {
        "file": out_path.relative_to(ROOT).as_posix(),
        "input_rows": input_rows,
        "output_rows": len(merged),
        "dropped_duplicates": 0,
        "unjoined_rows": unjoined,
        "split_counts": {str(k): int(v) for k, v in split_counts.items()},
        "columns": list(merged.columns),
    }


def stage_hinglish(mapping_df: pd.DataFrame) -> dict:
    src = RAW_DIR / "cybercrime" / "Indian_Cyber_Scam_Hinglish_Dataset.csv"
    df = pd.read_csv(src, low_memory=False)
    input_rows = len(df)

    m = mapping_df[mapping_df["source_dataset"] == "Indian_Cyber_Scam_Hinglish_Dataset.csv"].copy()
    m["_join_cat"] = m["raw_category"].astype(str)
    m["_join_sub"] = m["raw_sub_category"].astype(str)
    m = m[["_join_cat", "_join_sub", "domain_id", "group_id", "subgroup_id", "workspace_id"]]

    df["text"] = df["text"].astype(str).str.strip()
    before_dedup = len(df)
    df = df.drop_duplicates(subset=["text"], keep="first").reset_index(drop=True)
    dropped_dups = before_dedup - len(df)

    df["is_short_text"] = df["text"].str.len() < 15
    short_count = int(df["is_short_text"].sum())
    empty_count = int((df["text"].str.len() == 0).sum())

    df["_join_cat"] = "label=" + df["label"].astype(str)
    df["_join_sub"] = df["scam_category"].astype(str)
    merged = df.merge(m, on=["_join_cat", "_join_sub"], how="left", validate="many_to_one")
    unjoined = int(merged["domain_id"].isna().sum())
    assert unjoined == 0, f"Unjoined rows in Hinglish dataset: {unjoined}"

    merged = merged.drop(columns=["_join_cat", "_join_sub"])
    merged["source_dataset"] = "indian_cyber_scam_hinglish"
    merged["source_type"] = "SYNTHETIC_AUX"
    merged["v1_supervised_eligible"] = False

    out_path = STAGING_DIR / "cybercrime_hinglish.parquet"
    merged.to_parquet(out_path, index=False)

    return {
        "file": out_path.relative_to(ROOT).as_posix(),
        "input_rows": input_rows,
        "output_rows": len(merged),
        "dropped_duplicates": dropped_dups,
        "short_texts_lt_15": short_count,
        "empty_texts": empty_count,
        "unjoined_rows": unjoined,
        "columns": list(merged.columns),
    }


def stage_safecity() -> dict:
    parts = []
    for split_name in ("train", "dev", "test"):
        p = RAW_DIR / "women_safety" / "safecity" / f"{split_name}.csv"
        sub = pd.read_csv(p, low_memory=False)
        sub["original_split"] = split_name
        parts.append(sub)

    df = pd.concat(parts, ignore_index=True)
    input_rows = len(df)

    df = df.rename(columns={
        "Description": "complaint_text",
        "Commenting": "label_commenting",
        "Ogling/Facial Expressions/Staring": "label_ogling",
        "Touching /Groping": "label_groping",
    })
    df["complaint_text"] = df["complaint_text"].astype(str).str.strip()
    before_dedup = len(df)
    df = df.drop_duplicates(subset=["complaint_text"], keep="first").reset_index(drop=True)
    dropped_dups = before_dedup - len(df)

    df["is_short_text"] = df["complaint_text"].str.len() < 15
    short_count = int(df["is_short_text"].sum())

    df["source_dataset"] = "safecity_multilabel"
    df["source_type"] = "CROWDSOURCED_AUX"
    df["workspace_id"] = "WOMEN_SAFETY"
    df["v1_supervised_eligible"] = False

    out_path = STAGING_DIR / "women_safety_safecity.parquet"
    df.to_parquet(out_path, index=False)

    return {
        "file": out_path.relative_to(ROOT).as_posix(),
        "input_rows": input_rows,
        "output_rows": len(df),
        "dropped_duplicates": dropped_dups,
        "short_texts_lt_15": short_count,
        "columns": list(df.columns),
    }


def main() -> None:
    STAGING_DIR.mkdir(parents=True, exist_ok=True)
    mapping_df = pd.read_csv(MAPPING_CSV, keep_default_na=False)

    stats = [
        stage_cipher_phase01(mapping_df),
        stage_hinglish(mapping_df),
        stage_safecity(),
    ]

    stats_path = STAGING_DIR / "_text_staging_stats.json"
    stats_path.write_text(json.dumps(stats, indent=2), encoding="utf-8")

    for s in stats:
        print(f"Staged {s['file']}: {s['input_rows']:,} -> {s['output_rows']:,} rows (dropped dups: {s['dropped_duplicates']})")


if __name__ == "__main__":
    main()
