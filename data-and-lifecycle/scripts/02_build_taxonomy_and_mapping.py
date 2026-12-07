"""Phase 2: Taxonomy Lock & Label Mapping for CIPHER V1 Data Integration Pipeline.

Strictly READ-ONLY on `datasets/raw/` and `docs/`.
Generates:
- configs/taxonomy/FINAL_TAXONOMY.json
- configs/taxonomy/source_label_mapping.csv
- reports/phase2_taxonomy_report.md
"""

from __future__ import annotations

import json
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "datasets" / "raw"
TAX_DIR = ROOT / "configs" / "taxonomy"
REPORTS_DIR = ROOT / "reports"

CIPHER_CSV = RAW_DIR / "cybercrime" / "cipher_cybercrime_clean_all.csv"
HINGLISH_CSV = RAW_DIR / "cybercrime" / "Indian_Cyber_Scam_Hinglish_Dataset.csv"
SAFECITY_FILES = [
    RAW_DIR / "women_safety" / "safecity" / "train.csv",
    RAW_DIR / "women_safety" / "safecity" / "dev.csv",
    RAW_DIR / "women_safety" / "safecity" / "test.csv",
]


def build_final_taxonomy() -> dict:
    """Return the locked CIPHER V1 taxonomy dictionary."""
    return {
        "taxonomy_version": "1.0.0",
        "target_domains": {
            "CYBERCRIME": {
                "display_name": "Cybercrime",
                "implementation_mode": "SUPERVISED_CLASSIFIER",
                "groups": {
                    "ONLINE_FINANCIAL_FRAUD": {
                        "display_name": "Online Financial Fraud",
                        "implementation_mode": "SUPERVISED_CLASSIFIER",
                        "subgroups": {
                            "UPI_FRAUD": {"display_name": "UPI Related Frauds"},
                            "BANKING_FRAUD": {"display_name": "Internet Banking Related Fraud"},
                            "CARD_SIM_FRAUD": {"display_name": "Debit/Credit Card & SIM Swap Fraud"},
                            "WALLET_FRAUD": {"display_name": "E-Wallet Related Fraud"},
                            "VISHING": {"display_name": "Fraud Call / Vishing"},
                            "JOB_FRAUD": {"display_name": "Online Job Fraud"},
                            "MATRIMONIAL_FRAUD": {"display_name": "Online Matrimonial Fraud"},
                            "CRYPTO_FRAUD": {"display_name": "Cryptocurrency Fraud"},
                        },
                    },
                    "IDENTITY_THEFT_IMPERSONATION": {
                        "display_name": "Identity Theft and Impersonation",
                        "implementation_mode": "SUPERVISED_CLASSIFIER",
                        "subgroups": {
                            "PROFILE_IDENTITY_THEFT": {"display_name": "Profile Hacking / Identity Theft"},
                            "FAKE_PROFILE": {"display_name": "Fake / Impersonating Profile"},
                            "IMPERSONATION_FRAUD": {"display_name": "Cheating by Impersonation / Impersonating Email"},
                        },
                    },
                    "CYBERSECURITY_ACCOUNT_ATTACKS": {
                        "display_name": "Cybersecurity and Account Attacks",
                        "implementation_mode": "SUPERVISED_CLASSIFIER",
                        "subgroups": {
                            "UNAUTHORIZED_ACCESS": {"display_name": "Unauthorized Access"},
                            "DATA_BREACH": {"display_name": "Data Breach / Theft"},
                            "MALWARE_ATTACK": {"display_name": "Malware Attack"},
                            "RANSOMWARE_ATTACK": {"display_name": "Ransomware Attack"},
                            "HACKING_DEFACEMENT": {"display_name": "Hacking / Website Defacement"},
                            "DOS_DDOS_ATTACK": {"display_name": "DoS / DDoS Attack"},
                            "SOURCE_TAMPERING": {"display_name": "Tampering with Computer Source Documents"},
                        },
                    },
                    "ONLINE_HARASSMENT_SOCIAL_MEDIA": {
                        "display_name": "Online Harassment and Social Media Crime",
                        "implementation_mode": "SUPERVISED_CLASSIFIER",
                        "subgroups": {
                            "CYBER_HARASSMENT_COMBINED": {"display_name": "Cyber Bullying / Stalking / Sexting (Combined)"},
                            "SOCIAL_MEDIA_OTHER": {"display_name": "Other Social Media Harassment / Provocative Speech"},
                        },
                    },
                    "OTHER_CYBERCRIME": {
                        "display_name": "Other Cybercrime",
                        "implementation_mode": "REJECTION_OR_HUMAN_REVIEW",
                        "subgroups": {
                            "ONLINE_GAMBLING": {"display_name": "Online Gambling / Betting"},
                            "OTHER_CYBER_OFFENCES": {"display_name": "Other Cyber Offences"},
                        },
                    },
                },
            }
        },
        "operational_workspaces": {
            "WOMEN_SAFETY": {"display_name": "Women Safety", "implementation_mode": "RAG_AND_CASE_MEMORY_ONLY"},
            "CHILD_PROTECTION": {"display_name": "Child Protection", "implementation_mode": "RAG_ONLY"},
            "RESTRICTED_SEXUAL_CONTENT": {"display_name": "Restricted Sexual Content", "implementation_mode": "HUMAN_ESCALATION_ONLY"},
            "GENERAL_GRIEVANCES": {"display_name": "General Grievances", "implementation_mode": "HUMAN_ROUTING_ONLY"},
        },
    }


CIPHER_GROUP_MAP = {
    "Online Financial Fraud": "ONLINE_FINANCIAL_FRAUD",
    "Identity Theft and Impersonation": "IDENTITY_THEFT_IMPERSONATION",
    "Cybersecurity and Account Attacks": "CYBERSECURITY_ACCOUNT_ATTACKS",
    "Online Harassment and Social Media Crime": "ONLINE_HARASSMENT_SOCIAL_MEDIA",
    "Other Cybercrime": "OTHER_CYBERCRIME",
}

# Exact (normalized_category, sub_category) -> (subgroup_id or None, note)
CIPHER_SUBGROUP_MAP = {
    # ONLINE_FINANCIAL_FRAUD
    ("Online Financial Fraud", "UPI Related Frauds"): ("UPI_FRAUD", "Exact match"),
    ("Online Financial Fraud", "Internet Banking Related Fraud"): ("BANKING_FRAUD", "Exact match"),
    ("Online Financial Fraud", "DebitCredit Card FraudSim Swap Fraud"): ("CARD_SIM_FRAUD", "Exact match"),
    ("Online Financial Fraud", "EWallet Related Fraud"): ("WALLET_FRAUD", "Exact match"),
    ("Online Financial Fraud", "Fraud CallVishing"): ("VISHING", "Exact match"),
    ("Online Financial Fraud", "Online Job Fraud"): ("JOB_FRAUD", "Exact match"),
    ("Online Financial Fraud", "Online Matrimonial Fraud"): ("MATRIMONIAL_FRAUD", "Exact match"),
    ("Online Financial Fraud", "Cryptocurrency Fraud"): ("CRYPTO_FRAUD", "Exact match"),
    ("Online Financial Fraud", "Business Email CompromiseEmail Takeover"): (None, "Unmapped in V1 subgroups; flagged for review"),
    ("Online Financial Fraud", "DematDepository Fraud"): (None, "Unmapped in V1 subgroups; flagged for review"),
    # IDENTITY_THEFT_IMPERSONATION
    ("Identity Theft and Impersonation", "Profile Hacking Identity Theft"): ("PROFILE_IDENTITY_THEFT", "Exact match"),
    ("Identity Theft and Impersonation", "FakeImpersonating Profile"): ("FAKE_PROFILE", "Exact match"),
    ("Identity Theft and Impersonation", "Cheating by Impersonation"): ("IMPERSONATION_FRAUD", "Exact match"),
    ("Identity Theft and Impersonation", "Impersonating Email"): ("IMPERSONATION_FRAUD", "Merged into IMPERSONATION_FRAUD"),
    ("Identity Theft and Impersonation", "EMail Phishing"): (None, "Unmapped in V1 subgroups; flagged for review"),
    # CYBERSECURITY_ACCOUNT_ATTACKS
    ("Cybersecurity and Account Attacks", "Data Breach/Theft"): ("DATA_BREACH", "Exact match"),
    ("Cybersecurity and Account Attacks", "Malware Attack"): ("MALWARE_ATTACK", "Exact match"),
    ("Cybersecurity and Account Attacks", "Ransomware Attack"): ("RANSOMWARE_ATTACK", "Exact match"),
    ("Cybersecurity and Account Attacks", "Ransomware"): ("RANSOMWARE_ATTACK", "Merged into RANSOMWARE_ATTACK"),
    ("Cybersecurity and Account Attacks", "Hacking/Defacement"): ("HACKING_DEFACEMENT", "Exact match"),
    ("Cybersecurity and Account Attacks", "Website DefacementHacking"): ("HACKING_DEFACEMENT", "Exact match"),
    ("Cybersecurity and Account Attacks", "Denial of Service (DoS)/Distributed Denial of Service (DDOS) attacks"): ("DOS_DDOS_ATTACK", "Exact match"),
    ("Cybersecurity and Account Attacks", "Tampering with computer source documents"): ("SOURCE_TAMPERING", "Exact match"),
    ("Cybersecurity and Account Attacks", "Unauthorised AccessData Breach"): (None, "Combined raw label (UNAUTHORIZED_ACCESS + DATA_BREACH); mapped to null for review"),
    ("Cybersecurity and Account Attacks", "SQL Injection"): (None, "Unmapped in V1 subgroups; flagged for review"),
    ("Cybersecurity and Account Attacks", "Email Hacking"): (None, "Unmapped in V1 subgroups; flagged for review"),
    ("Cybersecurity and Account Attacks", "Damage to computer computer systems etc"): (None, "Unmapped in V1 subgroups; flagged for review"),
    # ONLINE_HARASSMENT_SOCIAL_MEDIA
    ("Online Harassment and Social Media Crime", "Cyber Bullying  Stalking  Sexting"): ("CYBER_HARASSMENT_COMBINED", "Preserved as combined label per V1 spec"),
    ("Online Harassment and Social Media Crime", "Provocative Speech for unlawful acts"): ("SOCIAL_MEDIA_OTHER", "Mapped to SOCIAL_MEDIA_OTHER"),
    ("Online Harassment and Social Media Crime", "Intimidating Email"): ("SOCIAL_MEDIA_OTHER", "Mapped to SOCIAL_MEDIA_OTHER"),
    ("Online Harassment and Social Media Crime", "Cyber Blackmailing & Threatening"): ("SOCIAL_MEDIA_OTHER", "Mapped to SOCIAL_MEDIA_OTHER"),
    # OTHER_CYBERCRIME
    ("Other Cybercrime", "Online Gambling  Betting"): ("ONLINE_GAMBLING", "Exact match"),
    ("Other Cybercrime", "Other"): ("OTHER_CYBER_OFFENCES", "Mapped to OTHER_CYBER_OFFENCES"),
    ("Other Cybercrime", "Cyber Terrorism"): ("OTHER_CYBER_OFFENCES", "Mapped to OTHER_CYBER_OFFENCES"),
    ("Other Cybercrime", "Online Trafficking"): ("OTHER_CYBER_OFFENCES", "Mapped to OTHER_CYBER_OFFENCES"),
    ("Other Cybercrime", "Against Interest of sovereignty or integrity of India"): ("OTHER_CYBER_OFFENCES", "Mapped to OTHER_CYBER_OFFENCES"),
}


def main() -> None:
    TAX_DIR.mkdir(parents=True, exist_ok=True)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Write FINAL_TAXONOMY.json
    taxonomy = build_final_taxonomy()
    tax_path = TAX_DIR / "FINAL_TAXONOMY.json"
    tax_path.write_text(json.dumps(taxonomy, indent=2), encoding="utf-8")

    mapping_rows = []

    # 2. Inspect cipher_cybercrime_clean_all.csv
    cipher_df = pd.read_csv(
        CIPHER_CSV,
        usecols=["normalized_category", "category", "sub_category", "v1_classifier_eligible"],
        low_memory=False,
    )
    cipher_grouped = (
        cipher_df.groupby(["normalized_category", "category", "sub_category", "v1_classifier_eligible"], dropna=False)
        .size()
        .reset_index(name="record_count")
    )
    for _, row in cipher_grouped.iterrows():
        norm_cat = str(row["normalized_category"])
        raw_cat = str(row["category"])
        raw_sub = str(row["sub_category"])
        eligible = bool(row["v1_classifier_eligible"])
        group_id = CIPHER_GROUP_MAP[norm_cat]
        subgroup_id, note = CIPHER_SUBGROUP_MAP[(norm_cat, raw_sub)]
        mapping_rows.append({
            "source_dataset": "cipher_cybercrime_clean_all.csv",
            "raw_category": f"{norm_cat} | {raw_cat}",
            "raw_sub_category": raw_sub,
            "record_count": int(row["record_count"]),
            "domain_id": "CYBERCRIME",
            "group_id": group_id,
            "subgroup_id": "" if subgroup_id is None else subgroup_id,
            "workspace_id": "",
            "v1_supervised_eligible": eligible,
            "mapping_notes": note,
        })

    # 3. Inspect Indian_Cyber_Scam_Hinglish_Dataset.csv
    hinglish_df = pd.read_csv(HINGLISH_CSV, usecols=["label", "scam_category"], low_memory=False)
    hinglish_grouped = (
        hinglish_df.groupby(["label", "scam_category"], dropna=False)
        .size()
        .reset_index(name="record_count")
    )
    for _, row in hinglish_grouped.iterrows():
        lbl = str(row["label"])
        scam_cat = str(row["scam_category"])
        mapping_rows.append({
            "source_dataset": "Indian_Cyber_Scam_Hinglish_Dataset.csv",
            "raw_category": f"label={lbl}",
            "raw_sub_category": scam_cat,
            "record_count": int(row["record_count"]),
            "domain_id": "CYBERCRIME",
            "group_id": "",
            "subgroup_id": "",
            "workspace_id": "",
            "v1_supervised_eligible": False,
            "mapping_notes": "Synthetic auxiliary dataset; CASE_MEMORY only, excluded from V1 supervised splits",
        })

    # 4. Inspect safecity/{train,dev,test}.csv
    safecity_cols = ["Commenting", "Ogling/Facial Expressions/Staring", "Touching /Groping"]
    safecity_dfs = [pd.read_csv(p, usecols=safecity_cols) for p in SAFECITY_FILES]
    safecity_all = pd.concat(safecity_dfs, ignore_index=True)
    safecity_total = len(safecity_all)
    safecity_label_counts = {col: int(safecity_all[col].sum()) for col in safecity_cols}
    safecity_none = int((safecity_all[safecity_cols].sum(axis=1) == 0).sum())

    mapping_rows.append({
        "source_dataset": "safecity/{train,dev,test}.csv",
        "raw_category": "multi_label_harassment",
        "raw_sub_category": "Commenting | Ogling/Facial Expressions/Staring | Touching /Groping",
        "record_count": safecity_total,
        "domain_id": "",
        "group_id": "",
        "subgroup_id": "",
        "workspace_id": "WOMEN_SAFETY",
        "v1_supervised_eligible": False,
        "mapping_notes": (
            f"Crowdsourced auxiliary dataset (CASE_MEMORY only). Multi-label positives: "
            f"Commenting={safecity_label_counts['Commenting']}, "
            f"Ogling={safecity_label_counts['Ogling/Facial Expressions/Staring']}, "
            f"Touching={safecity_label_counts['Touching /Groping']}, "
            f"None={safecity_none}"
        ),
    })

    mapping_df = pd.DataFrame(mapping_rows)
    mapping_path = TAX_DIR / "source_label_mapping.csv"
    mapping_df.to_csv(mapping_path, index=False)

    # 5. Verify 100% row accountability
    cipher_mapped_total = int(mapping_df.loc[mapping_df["source_dataset"] == "cipher_cybercrime_clean_all.csv", "record_count"].sum())
    hinglish_mapped_total = int(mapping_df.loc[mapping_df["source_dataset"] == "Indian_Cyber_Scam_Hinglish_Dataset.csv", "record_count"].sum())
    safecity_mapped_total = int(mapping_df.loc[mapping_df["source_dataset"] == "safecity/{train,dev,test}.csv", "record_count"].sum())

    assert cipher_mapped_total == len(cipher_df), f"CIPHER mismatch: {cipher_mapped_total} != {len(cipher_df)}"
    assert hinglish_mapped_total == len(hinglish_df), f"Hinglish mismatch: {hinglish_mapped_total} != {len(hinglish_df)}"
    assert safecity_mapped_total == safecity_total, f"Safecity mismatch: {safecity_mapped_total} != {safecity_total}"

    # 6. Write reports/phase2_taxonomy_report.md
    unmapped_df = mapping_df[(mapping_df["source_dataset"] == "cipher_cybercrime_clean_all.csv") & (mapping_df["subgroup_id"] == "")]
    combined_df = mapping_df[mapping_df["subgroup_id"] == "CYBER_HARASSMENT_COMBINED"]

    md_lines = [
        "# Phase 2: Taxonomy Lock & Label Mapping Report",
        "",
        "## 1. 100% Row Accountability Verification",
        f"- `cipher_cybercrime_clean_all.csv`: **{cipher_mapped_total:,} / {len(cipher_df):,}** rows accounted for (100%)",
        f"- `Indian_Cyber_Scam_Hinglish_Dataset.csv`: **{hinglish_mapped_total:,} / {len(hinglish_df):,}** rows accounted for (100%, `v1_supervised_eligible = False`)",
        f"- `safecity/{{train,dev,test}}.csv`: **{safecity_mapped_total:,} / {safecity_total:,}** rows accounted for (100%, `v1_supervised_eligible = False`, `workspace_id = WOMEN_SAFETY`)",
        "",
        "## 2. Unmapped / Combined Raw Labels (`subgroup_id = null` or Combined)",
        f"- **Unmapped to `subgroup_id = null` ({len(unmapped_df)} raw label groups, {int(unmapped_df['record_count'].sum()):,} rows):**",
    ]
    for _, r in unmapped_df.iterrows():
        md_lines.append(f"  - `{r['raw_sub_category']}` ({r['group_id']}): {r['record_count']:,} rows — {r['mapping_notes']}")
    md_lines.append(f"- **Preserved as combined (`CYBER_HARASSMENT_COMBINED`):** {int(combined_df['record_count'].sum()):,} rows")
    md_lines.append("")
    md_lines.append("## 3. Full Source Label Mapping Summary")
    md_lines.append(f"See [source_label_mapping.csv](file:///{mapping_path.as_posix()}) ({len(mapping_df)} rows).")

    report_path = REPORTS_DIR / "phase2_taxonomy_report.md"
    report_path.write_text("\n".join(md_lines), encoding="utf-8")

    print(f"Saved {tax_path}")
    print(f"Saved {mapping_path} ({len(mapping_df)} mapping rows)")
    print(f"Saved {report_path}")
    print(f"Accountability: CIPHER={cipher_mapped_total:,}, Hinglish={hinglish_mapped_total:,}, Safecity={safecity_mapped_total:,}")


if __name__ == "__main__":
    main()
