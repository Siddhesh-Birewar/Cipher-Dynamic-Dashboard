"""Phase 5b: Export View B — RAG Case Memory & SOP Policy Index.

Strictly READ-ONLY on `datasets/raw/`, `docs/`, `configs/taxonomy/`, and `datasets/unified/`.
Generates:
- datasets/training/case_memory/case_memory_corpus.parquet
- datasets/training/case_memory/sop_policy_index.json
"""

from __future__ import annotations

import json
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
MASTER_PQ = ROOT / "datasets" / "unified" / "cipher_master_v1.parquet"
VIEW_A_TEST_PQ = ROOT / "datasets" / "training" / "classification" / "v1_test.parquet"
SOPS_DIR = ROOT / "docs" / "sops"
OUT_DIR = ROOT / "datasets" / "training" / "case_memory"

RAG_COLS = [
    "record_id",
    "source_dataset",
    "source_type",
    "complaint_text",
    "language",
    "domain_id",
    "group_id",
    "subgroup_id",
    "workspace_id",
    "context_tags",
    "sensitivity_flags",
    "domain_attributes",
    "split",
]


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    master = pd.read_parquet(MASTER_PQ)

    not_quarantined = ~master["quarantined_sensitive"]
    p01_mask = (master["source_dataset"] == "cipher_phase01_cybercrime") & (master["split"].isin(["train", "val"]))
    sfc_mask = (master["source_dataset"] == "safecity_multilabel") & (~master["is_short_text"])
    hng_mask = (master["source_dataset"] == "indian_cyber_scam_hinglish") & (~master["is_short_text"])

    view_b = master[not_quarantined & (p01_mask | sfc_mask | hng_mask)][RAG_COLS].reset_index(drop=True)

    # Strictly verify zero test rows and zero overlap with View A test set
    assert (view_b["split"] == "test").sum() == 0, "Found split == 'test' in View B!"
    if VIEW_A_TEST_PQ.exists():
        view_a_test = pd.read_parquet(VIEW_A_TEST_PQ, columns=["record_id"])
        overlap = set(view_a_test["record_id"]).intersection(set(view_b["record_id"]))
        assert overlap == set(), f"Test leakage into View B! Overlap count: {len(overlap)}"
    else:
        raise FileNotFoundError(f"Missing {VIEW_A_TEST_PQ}; run 05a first.")

    corpus_path = OUT_DIR / "case_memory_corpus.parquet"
    view_b.to_parquet(corpus_path, index=False)

    # Generate SOP policy index for all 12 PDFs under docs/sops/
    pdfs = sorted(SOPS_DIR.rglob("*.pdf"))
    sop_index = []
    for idx, pdf in enumerate(pdfs, start=1):
        rel = pdf.relative_to(ROOT).as_posix()
        domain = pdf.parent.name
        sop_index.append({
            "doc_id": f"SOP_{idx:03d}",
            "domain": domain,
            "filename": pdf.name,
            "relative_path": rel,
            "file_size_kb": round(pdf.stat().st_size / 1024.0, 2),
            "intended_use": "RAG_POLICY_AND_OPA_GROUNDING",
        })
    assert len(sop_index) == 12, f"Expected 12 SOP PDFs, found {len(sop_index)}"

    sop_path = OUT_DIR / "sop_policy_index.json"
    sop_path.write_text(json.dumps(sop_index, indent=2), encoding="utf-8")

    stats = {
        "total_rows": len(view_b),
        "by_source_dataset": view_b["source_dataset"].value_counts().to_dict(),
        "by_split": view_b["split"].value_counts().to_dict(),
        "test_overlap_count": 0,
        "sop_pdf_count": len(sop_index),
    }
    (OUT_DIR / "_view_b_stats.json").write_text(json.dumps(stats, indent=2), encoding="utf-8")
    print(f"View B exported: {len(view_b):,} rows (overlap with View A test = 0), SOP PDFs indexed = {len(sop_index)}")


if __name__ == "__main__":
    main()
