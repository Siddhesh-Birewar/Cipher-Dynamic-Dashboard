"""Build Role-Scoped Google Drive Handoff Packages under `handoff_packages/`.

Strictly READ-ONLY on `datasets/`, `docs/`, `configs/`, and `models/lifecycle/artifacts/`.
Copies role-scoped files and writes + run-tests quickstart scripts:
- handoff_packages/01_Teammate1_Classifier_API/
- handoff_packages/02_Teammate2_RAG_and_OPA/
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HANDOFF_DIR = ROOT / "handoff_packages"
PKG1_DIR = HANDOFF_DIR / "01_Teammate1_Classifier_API"
PKG2_DIR = HANDOFF_DIR / "02_Teammate2_RAG_and_OPA"


QUICKSTART_CLASSIFIER = '''"""Quickstart verification for Teammate 1 — Classification API (v1.0.0)."""

import json
from pathlib import Path
import pandas as pd

BASE = Path(__file__).resolve().parent
CLS_DIR = BASE / "classification"
TAX_PATH = BASE / "taxonomy" / "FINAL_TAXONOMY.json"


def main() -> None:
    taxonomy = json.loads(TAX_PATH.read_text(encoding="utf-8"))
    print(f"Taxonomy version: {taxonomy['taxonomy_version']}")

    for fname in [
        "v1_train.parquet",
        "v1_val.parquet",
        "v1_test.parquet",
        "other_cybercrime_rejection.parquet",
    ]:
        df = pd.read_parquet(CLS_DIR / fname)
        counts = df["group_id"].value_counts().to_dict()
        print(f"{fname}: shape={df.shape}, groups={counts}")


if __name__ == "__main__":
    main()
'''


QUICKSTART_RAG = '''"""Quickstart verification for Teammate 2 — RAG Case Memory & OPA/Rego."""

import json
from pathlib import Path
import pandas as pd

BASE = Path(__file__).resolve().parent
CM_DIR = BASE / "case_memory"


def main() -> None:
    corpus = pd.read_parquet(CM_DIR / "case_memory_corpus.parquet")
    sop_index = json.loads((CM_DIR / "sop_policy_index.json").read_text(encoding="utf-8"))

    print(f"case_memory_corpus.parquet: shape={corpus.shape}")
    print(f"By domain_id: {corpus['domain_id'].fillna('NONE').value_counts().to_dict()}")
    print(f"By workspace_id: {corpus['workspace_id'].fillna('NONE').value_counts().to_dict()}")
    print(f"Indexed SOP PDFs: {len(sop_index)}")


if __name__ == "__main__":
    main()
'''


def copy_tree_clean(src: Path, dst: Path) -> None:
    if dst.exists():
        shutil.rmtree(dst)
    shutil.copytree(src, dst)


def build_package_1() -> None:
    if PKG1_DIR.exists():
        shutil.rmtree(PKG1_DIR)
    (PKG1_DIR / "classification").mkdir(parents=True, exist_ok=True)
    (PKG1_DIR / "reports").mkdir(parents=True, exist_ok=True)

    for pq in sorted((ROOT / "datasets" / "training" / "classification").glob("*.parquet")):
        shutil.copy2(pq, PKG1_DIR / "classification" / pq.name)

    copy_tree_clean(ROOT / "configs" / "taxonomy", PKG1_DIR / "taxonomy")
    shutil.copy2(ROOT / "reports" / "TEAM_HANDOFF_README.md", PKG1_DIR / "reports" / "TEAM_HANDOFF_README.md")
    shutil.copy2(ROOT / "reports" / "leakage_report.md", PKG1_DIR / "reports" / "leakage_report.md")

    qs_path = PKG1_DIR / "quickstart_classifier.py"
    qs_path.write_text(QUICKSTART_CLASSIFIER, encoding="utf-8")

    print(f"\n--- Running {qs_path.relative_to(ROOT)} ---")
    subprocess.run([sys.executable, str(qs_path)], check=True)


def build_package_2() -> None:
    if PKG2_DIR.exists():
        shutil.rmtree(PKG2_DIR)
    (PKG2_DIR / "case_memory").mkdir(parents=True, exist_ok=True)
    (PKG2_DIR / "reports").mkdir(parents=True, exist_ok=True)

    for item in sorted((ROOT / "datasets" / "training" / "case_memory").iterdir()):
        if item.is_file():
            shutil.copy2(item, PKG2_DIR / "case_memory" / item.name)

    copy_tree_clean(ROOT / "docs" / "sops", PKG2_DIR / "sops")
    copy_tree_clean(ROOT / "configs" / "taxonomy", PKG2_DIR / "taxonomy")
    shutil.copy2(ROOT / "reports" / "TEAM_HANDOFF_README.md", PKG2_DIR / "reports" / "TEAM_HANDOFF_README.md")
    shutil.copy2(ROOT / "reports" / "leakage_report.md", PKG2_DIR / "reports" / "leakage_report.md")

    qs_path = PKG2_DIR / "quickstart_rag.py"
    qs_path.write_text(QUICKSTART_RAG, encoding="utf-8")

    print(f"\n--- Running {qs_path.relative_to(ROOT)} ---")
    subprocess.run([sys.executable, str(qs_path)], check=True)


def main() -> None:
    HANDOFF_DIR.mkdir(parents=True, exist_ok=True)
    build_package_1()
    build_package_2()
    print("\nSuccessfully assembled and verified both handoff packages.")


if __name__ == "__main__":
    main()
