"""Phase 4b: Build Canonical Master Dataset (cipher_master_v1.parquet) & Privacy Gate.

Strictly READ-ONLY on `datasets/raw/`, `docs/`, and `configs/`.
Generates:
- datasets/unified/cipher_master_v1.parquet
- reports/phase4_master_report.md
"""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
STAGING_DIR = ROOT / "datasets" / "staging"
UNIFIED_DIR = ROOT / "datasets" / "unified"
REPORTS_DIR = ROOT / "reports"

PHASE01_PQ = STAGING_DIR / "cybercrime_phase01.parquet"
HINGLISH_PQ = STAGING_DIR / "cybercrime_hinglish.parquet"
SAFECITY_PQ = STAGING_DIR / "women_safety_safecity.parquet"

# Order matters: longer/more specific patterns before shorter ones
PII_PATTERNS = [
    ("email", re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"), "[EMAIL]"),
    ("pan", re.compile(r"\b[A-Z]{5}[0-9]{4}[A-Z]\b"), "[PAN]"),
    ("card_or_account", re.compile(r"(?<!\d)(?:\d{4}[\s-]){3}\d{1,4}(?!\d)|\b\d{13,16}\b"), "[ACCOUNT_OR_CARD]"),
    ("aadhaar_like", re.compile(r"\b[2-9]\d{3}[\s-]?\d{4}[\s-]?\d{4}\b"), "[ID_NUM]"),
    ("indian_mobile", re.compile(r"(?<!\d)(?:\+91[\s-]?)?[6-9]\d{9}(?!\d)"), "[PHONE]"),
]


def redact_pii(text: str) -> tuple[str, int, dict[str, int]]:
    total = 0
    counts: dict[str, int] = {}
    out = text
    for name, pat, repl in PII_PATTERNS:
        out, n = pat.subn(repl, out)
        if n > 0:
            total += n
            counts[name] = n
    return out, total, counts


def det_ndg_id(prefix: str, text: str) -> str:
    h = hashlib.sha256(text.strip().lower().encode("utf-8")).hexdigest()[:12]
    return f"{prefix}_NDG_{h}"


def parse_secondary_domains(val) -> str:
    if val is None or (isinstance(val, float) and pd.isna(val)) or str(val).strip() == "":
        return "[]"
    items = [x.strip() for x in re.split(r"[,;|]", str(val)) if x.strip()]
    return json.dumps(items)


def is_quarantined(workspace_id, sensitivity_flags) -> bool:
    ws = "" if workspace_id is None or pd.isna(workspace_id) else str(workspace_id).upper()
    sf = "" if sensitivity_flags is None or pd.isna(sensitivity_flags) else str(sensitivity_flags).upper()
    targets = ("RESTRICTED_SEXUAL_CONTENT", "CHILD_PROTECTION")
    return any(t in ws or t in sf for t in targets)


def build_phase01(df: pd.DataFrame) -> pd.DataFrame:
    attrs = df[["category", "sub_category", "normalized_category", "secondary_domains", "original_split"]].fillna("").to_dict(orient="records")
    return pd.DataFrame({
        "record_id": df["record_uid"].astype(str),
        "source_dataset": df["source_dataset"].astype(str),
        "source_type": df["source_type"].astype(str),
        "complaint_text": df["anonymized_text"].astype(str),
        "language": "en_or_hinglish",
        "domain_id": df["domain_id"].fillna("").replace({"": None}),
        "group_id": df["group_id"].fillna("").replace({"": None}),
        "subgroup_id": df["subgroup_id"].fillna("").replace({"": None}),
        "workspace_id": df["workspace_id"].fillna("").replace({"": None}),
        "context_tags": [parse_secondary_domains(v) for v in df["secondary_domains"]],
        "sensitivity_flags": df["sensitivity_flags"].fillna("").astype(str),
        "near_dup_group_id": df["near_dup_group_id"].astype(str),
        "split": df["new_split"].astype(str),
        "v1_supervised_eligible": df["v1_classifier_eligible"].astype(bool),
        "quarantined_sensitive": [
            is_quarantined(w, s) for w, s in zip(df["workspace_id"], df["sensitivity_flags"])
        ],
        "domain_attributes": [json.dumps(a) for a in attrs],
    })


def build_hinglish(df: pd.DataFrame) -> pd.DataFrame:
    attr_cols = ["label", "scam_category", "caller_type", "audio_duration", "urgency_level", "contains_blackmail", "language_style"]
    attrs = df[attr_cols].fillna("").to_dict(orient="records")
    return pd.DataFrame({
        "record_id": [f"HINGLISH_{i:05d}" for i in range(1, len(df) + 1)],
        "source_dataset": df["source_dataset"].astype(str),
        "source_type": df["source_type"].astype(str),
        "complaint_text": df["text"].astype(str),
        "language": "hinglish",
        "domain_id": df["domain_id"].fillna("").replace({"": None}),
        "group_id": None,
        "subgroup_id": None,
        "workspace_id": None,
        "context_tags": json.dumps(["scam_call", "hinglish"]),
        "sensitivity_flags": "",
        "near_dup_group_id": [det_ndg_id("HINGLISH", t) for t in df["text"]],
        "split": "aux_only",
        "v1_supervised_eligible": False,
        "quarantined_sensitive": False,
        "domain_attributes": [json.dumps(a) for a in attrs],
    })


def build_safecity(df: pd.DataFrame) -> pd.DataFrame:
    attr_cols = ["label_commenting", "label_ogling", "label_groping", "original_split"]
    attrs = df[attr_cols].fillna("").to_dict(orient="records")
    return pd.DataFrame({
        "record_id": [f"SAFECITY_{i:05d}" for i in range(1, len(df) + 1)],
        "source_dataset": df["source_dataset"].astype(str),
        "source_type": df["source_type"].astype(str),
        "complaint_text": df["complaint_text"].astype(str),
        "language": "en",
        "domain_id": None,
        "group_id": None,
        "subgroup_id": None,
        "workspace_id": df["workspace_id"].astype(str),
        "context_tags": json.dumps(["women_safety", "public_harassment"]),
        "sensitivity_flags": "WOMEN_SAFETY_CONFIDENTIAL",
        "near_dup_group_id": [det_ndg_id("SAFECITY", t) for t in df["complaint_text"]],
        "split": "aux_only",
        "v1_supervised_eligible": False,
        "quarantined_sensitive": False,
        "domain_attributes": [json.dumps(a) for a in attrs],
    })


def main() -> None:
    UNIFIED_DIR.mkdir(parents=True, exist_ok=True)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)

    df_p01 = build_phase01(pd.read_parquet(PHASE01_PQ))
    df_hng = build_hinglish(pd.read_parquet(HINGLISH_PQ))
    df_sfc = build_safecity(pd.read_parquet(SAFECITY_PQ))

    master = pd.concat([df_p01, df_hng, df_sfc], ignore_index=True)

    # Privacy Gate: Regex PII pass
    redacted_texts = []
    redacted_counts = []
    pii_by_source_pattern: dict[str, dict[str, int]] = {}

    for src, txt in zip(master["source_dataset"], master["complaint_text"]):
        new_txt, cnt, pat_counts = redact_pii(txt)
        redacted_texts.append(new_txt)
        redacted_counts.append(cnt)
        if pat_counts:
            bucket = pii_by_source_pattern.setdefault(src, {})
            for k, v in pat_counts.items():
                bucket[k] = bucket.get(k, 0) + v

    master["complaint_text"] = redacted_texts
    master["pii_redacted_count"] = redacted_counts
    master["is_short_text"] = master["complaint_text"].str.strip().str.len() < 15

    # Reorder Layer A + Layer B cleanly
    cols = [
        "record_id", "source_dataset", "source_type", "complaint_text", "language",
        "domain_id", "group_id", "subgroup_id", "workspace_id",
        "context_tags", "sensitivity_flags", "near_dup_group_id",
        "split", "v1_supervised_eligible", "is_short_text", "pii_redacted_count",
        "quarantined_sensitive", "domain_attributes",
    ]
    master = master[cols]

    # Validation
    assert len(master) == 108996, f"Expected 108996 rows, got {len(master)}"
    for req_col in ("record_id", "source_dataset", "source_type", "complaint_text", "split", "v1_supervised_eligible"):
        nulls = int(master[req_col].isna().sum())
        assert nulls == 0, f"Nulls found in {req_col}: {nulls}"

    out_path = UNIFIED_DIR / "cipher_master_v1.parquet"
    master.to_parquet(out_path, index=False)

    # Generate Phase 4 report
    ncrb_fix_path = STAGING_DIR / "_ncrb_filename_fix.json"
    ncrb_fix = json.loads(ncrb_fix_path.read_text(encoding="utf-8")) if ncrb_fix_path.exists() else {}

    by_source = master["source_dataset"].value_counts().to_dict()
    by_domain = master["domain_id"].fillna("NONE").value_counts().to_dict()
    by_ws = master["workspace_id"].fillna("NONE").value_counts().to_dict()
    by_split = master["split"].value_counts().to_dict()
    quarantined_cnt = int(master["quarantined_sensitive"].sum())
    short_cnt = int(master["is_short_text"].sum())
    total_pii = int(master["pii_redacted_count"].sum())

    md = [
        "# Phase 4: Canonical Master Integration & Privacy Gate Report",
        "",
        "## 1. Staged `women_safety` NCRB Filename Check/Fix",
    ]
    if ncrb_fix.get("renames"):
        for r in ncrb_fix["renames"]:
            md.append(f"- **Swapped:** `{r['swapped'][0]}` <-> `{r['swapped'][1]}` ({r['reason']})")
    else:
        md.append("- No swaps recorded (already aligned).")

    md.extend([
        "",
        "## 2. Master Dataset Summary (`datasets/unified/cipher_master_v1.parquet`)",
        f"- **Total rows:** {len(master):,} (verified `99,230 + 743 + 9,023 = 108,996`)",
        f"- **By `source_dataset`:** {by_source}",
        f"- **By `domain_id`:** {by_domain}",
        f"- **By `workspace_id`:** {by_ws}",
        f"- **By `split`:** {by_split}",
        f"- **Quarantined (`quarantined_sensitive = True`):** {quarantined_cnt:,}",
        f"- **Short texts (`is_short_text = True`, <15 chars):** {short_cnt:,}",
        "",
        "## 3. Privacy Gate (PII Redaction Summary)",
        f"- **Total PII hits masked:** {total_pii:,}",
        f"- **Breakdown by `source_dataset` and pattern:** {pii_by_source_pattern}",
    ])

    report_path = REPORTS_DIR / "phase4_master_report.md"
    report_path.write_text("\n".join(md), encoding="utf-8")

    print(f"Saved {out_path} ({len(master):,} rows)")
    print(f"Quarantined: {quarantined_cnt:,}, Short texts: {short_cnt:,}, Total PII masked: {total_pii:,}")
    print(f"PII breakdown: {pii_by_source_pattern}")
    print(f"Saved {report_path}")


if __name__ == "__main__":
    main()
