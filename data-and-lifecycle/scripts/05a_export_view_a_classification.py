"""Phase 5a: Export View A — Supervised Classification Splits.

Strictly READ-ONLY on `datasets/raw/`, `docs/`, `configs/taxonomy/`, and `datasets/unified/`.
Generates:
- datasets/training/classification/v1_train.parquet (67,644 rows)
- datasets/training/classification/v1_val.parquet (8,325 rows)
- datasets/training/classification/v1_test.parquet (8,149 rows)
- datasets/training/classification/other_cybercrime_rejection.parquet (15,112 rows)
"""

from __future__ import annotations

import json
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
MASTER_PQ = ROOT / "datasets" / "unified" / "cipher_master_v1.parquet"
OUT_DIR = ROOT / "datasets" / "training" / "classification"

CLASSIFIER_COLS = [
    "record_id",
    "complaint_text",
    "language",
    "domain_id",
    "group_id",
    "subgroup_id",
    "near_dup_group_id",
    "split",
    "v1_supervised_eligible",
]


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    master = pd.read_parquet(MASTER_PQ)

    base = master[
        (master["source_dataset"] == "cipher_phase01_cybercrime")
        & (~master["quarantined_sensitive"])
    ].copy()

    sup = base[base["v1_supervised_eligible"]].copy()
    v1_train = sup[sup["split"] == "train"][CLASSIFIER_COLS].reset_index(drop=True)
    v1_val = sup[sup["split"] == "val"][CLASSIFIER_COLS].reset_index(drop=True)
    v1_test = sup[sup["split"] == "test"][CLASSIFIER_COLS].reset_index(drop=True)
    other_rej = base[base["group_id"] == "OTHER_CYBERCRIME"][CLASSIFIER_COLS].reset_index(drop=True)

    assert len(v1_train) == 67644, f"Expected 67644 train rows, got {len(v1_train)}"
    assert len(v1_val) == 8325, f"Expected 8325 val rows, got {len(v1_val)}"
    assert len(v1_test) == 8149, f"Expected 8149 test rows, got {len(v1_test)}"
    assert len(other_rej) == 15112, f"Expected 15112 OTHER_CYBERCRIME rows, got {len(other_rej)}"

    # Confirm zero near_dup_group_id leakage across supervised splits
    tr_ndg = set(v1_train["near_dup_group_id"])
    va_ndg = set(v1_val["near_dup_group_id"])
    te_ndg = set(v1_test["near_dup_group_id"])
    assert len(tr_ndg & va_ndg) == 0
    assert len(tr_ndg & te_ndg) == 0
    assert len(va_ndg & te_ndg) == 0

    v1_train.to_parquet(OUT_DIR / "v1_train.parquet", index=False)
    v1_val.to_parquet(OUT_DIR / "v1_val.parquet", index=False)
    v1_test.to_parquet(OUT_DIR / "v1_test.parquet", index=False)
    other_rej.to_parquet(OUT_DIR / "other_cybercrime_rejection.parquet", index=False)

    stats = {
        "v1_train": {"rows": len(v1_train), "by_group": v1_train["group_id"].value_counts().to_dict()},
        "v1_val": {"rows": len(v1_val), "by_group": v1_val["group_id"].value_counts().to_dict()},
        "v1_test": {"rows": len(v1_test), "by_group": v1_test["group_id"].value_counts().to_dict()},
        "other_cybercrime_rejection": {
            "rows": len(other_rej),
            "by_split": other_rej["split"].value_counts().to_dict(),
        },
    }
    (OUT_DIR / "_view_a_stats.json").write_text(json.dumps(stats, indent=2), encoding="utf-8")
    print(
        f"View A exported: train={len(v1_train):,}, val={len(v1_val):,}, "
        f"test={len(v1_test):,}, other_rejection={len(other_rej):,}"
    )


if __name__ == "__main__":
    main()
