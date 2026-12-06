import json
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

PriorKindLiteral = Literal[
    "POLICE_INVESTIGATION_PENDENCY",
    "COURT_DISPOSAL_PENDENCY",
    "RECOVERY_RATE",
    "ADMINISTRATIVE_TARGET",
    "STATUTORY_MILESTONE",
    "AGGREGATE_DISPOSAL_DURATION",
]

VerificationStatusLiteral = Literal[
    "VERIFIED_FROM_AUTHORITATIVE_SOURCE",
    "UNVERIFIED_SIMULATION_ASSUMPTION",
    "NEEDS_DOCUMENT_OCR_VERIFICATION",
]


class BenchmarkEntry(BaseModel):
    """Versioned legal, operational, or statistical benchmark with explicit provenance."""

    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    benchmark_id: str = Field(min_length=3, max_length=80)
    source_document: str = Field(min_length=3, max_length=240)
    source_url: str | None = Field(default=None, max_length=400)
    table_or_section: str = Field(min_length=1, max_length=120)
    publication_year: int = Field(ge=1950, le=2030)
    geography: str = Field(min_length=2, max_length=120)
    domain_applicability: list[str] = Field(min_length=1)
    category_applicability: list[str] = Field(default_factory=list)
    prior_kind: PriorKindLiteral
    event_definition: str = Field(min_length=10, max_length=400)
    value: float | None = None
    unit: Literal["HOURS", "DAYS", "WORKING_DAYS", "PERCENTAGE", "COUNT"]
    verification_status: VerificationStatusLiteral
    is_individual_case_probability: Literal[False] = False
    known_limitations: str = Field(min_length=10, max_length=600)

    @model_validator(mode="after")
    def validate_semantics(self) -> "BenchmarkEntry":
        if (
            self.prior_kind in {"POLICE_INVESTIGATION_PENDENCY", "COURT_DISPOSAL_PENDENCY"}
            and self.unit != "PERCENTAGE"
        ):
            raise ValueError("Pendency priors must use unit='PERCENTAGE'.")
        if self.prior_kind == "COURT_DISPOSAL_PENDENCY" and any(
            "police" in d.lower() and "court" not in d.lower() for d in [self.event_definition]
        ):
            raise ValueError(
                "Court disposal entries cannot describe themselves as police metrics."
            )
        if (
            self.verification_status == "VERIFIED_FROM_AUTHORITATIVE_SOURCE"
            and not self.source_url
            and not self.source_document.startswith("NCRB")
        ):
            raise ValueError(
                "Verified external statutory/government sources must cite an "
                "authoritative URL or NCRB report."
            )
        return self


class DomainPriorTables(BaseModel):
    """Separated police pendency, court pendency, and recovery priors for one domain."""

    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    domain_id: str
    police_pendency_all_india_pct: float | None = Field(default=None, ge=0.0, le=100.0)
    police_pendency_metro_pct: float | None = Field(default=None, ge=0.0, le=100.0)
    court_pendency_all_india_pct: float | None = Field(default=None, ge=0.0, le=100.0)
    court_pendency_metro_pct: float | None = Field(default=None, ge=0.0, le=100.0)
    recovery_rate_all_india_pct: float | None = Field(default=None, ge=0.0, le=100.0)
    police_state_pendency_pct: dict[str, float] = Field(default_factory=dict)
    police_city_pendency_pct: dict[str, float] = Field(default_factory=dict)
    court_state_pendency_pct: dict[str, float] = Field(default_factory=dict)
    recovery_state_pct: dict[str, float] = Field(default_factory=dict)


class VersionedBenchmarkRegistry(BaseModel):
    """Complete T02 versioned benchmark registry separating verified law from heuristics."""

    model_config = ConfigDict(extra="forbid")

    registry_version: str = Field(default="2.0.0-t02")
    entries: dict[str, BenchmarkEntry]
    domain_priors: dict[str, DomainPriorTables]

    def get_police_or_missing_note(self, domain_id: str) -> str:
        pri = self.domain_priors.get(domain_id)
        if pri is None:
            return "UNKNOWN_DOMAIN"
        if pri.police_pendency_all_india_pct is None and not pri.police_state_pendency_pct:
            return (
                "MISSING_STATE_POLICE_PENDENCY: Court disposal statistics kept strictly "
                "separate and not substituted."
            )
        return "AVAILABLE"


def normalize_raw_prior_dict(raw: dict[str, float]) -> dict[str, float]:
    """Strip V1 footnote markers such as 'Manipur *' cleanly without changing values."""
    cleaned: dict[str, float] = {}
    for key, val in raw.items():
        clean_key = key.replace(" *", "").strip()
        cleaned[clean_key] = float(val)
    return cleaned


def build_default_benchmark_registry(
    v1_benchmarks_path: Path | None = None,
) -> VersionedBenchmarkRegistry:
    """Build the reconciled T02 benchmark registry from verified sources and V1 NCRB tables."""
    if v1_benchmarks_path is None:
        v1_benchmarks_path = (
            Path(__file__).resolve().parents[2]
            / "data-and-lifecycle"
            / "configs"
            / "calibration"
            / "domain_sla_benchmarks.json"
        )
    raw = json.loads(v1_benchmarks_path.read_text(encoding="utf-8"))
    raw_domains = raw["domains"]

    entries: dict[str, BenchmarkEntry] = {
        "BM_POCSO_19_6_CWC_24H": BenchmarkEntry(
            benchmark_id="BM_POCSO_19_6_CWC_24H",
            source_document="Protection of Children from Sexual Offences (POCSO) Act, 2012",
            source_url="https://indiankanoon.org/doc/124912904/",
            table_or_section="Section 19(6)",
            publication_year=2012,
            geography="India (National)",
            domain_applicability=["CHILD_PROTECTION"],
            category_applicability=["RESTRICTED_CSAM"],
            prior_kind="STATUTORY_MILESTONE",
            event_definition=(
                "SJPU or local police report child sexual offence matter to CWC/Special Court."
            ),
            value=24.0,
            unit="HOURS",
            verification_status="VERIFIED_FROM_AUTHORITATIVE_SOURCE",
            known_limitations=(
                "Covers mandatory 24-hour reporting to Child Welfare Committee; does NOT "
                "govern full investigation or trial closure."
            ),
        ),
        "BM_MEITY_IT_RULES_NCII_24H": BenchmarkEntry(
            benchmark_id="BM_MEITY_IT_RULES_NCII_24H",
            source_document=(
                "IT (Intermediary Guidelines and Digital Media Ethics Code) Rules, "
                "2021 & MeitY NCII SOP"
            ),
            source_url="https://www.meity.gov.in/",
            table_or_section="Rule 3(2)(b)",
            publication_year=2021,
            geography="India (National)",
            domain_applicability=["WOMEN_SAFETY"],
            category_applicability=[
                "RESTRICTED_WOMEN_HARASSMENT_ONLINE",
                "RESTRICTED_ONLINE_SEXUAL_ABUSE",
                "RESTRICTED_SEXUALLY_EXPLICIT",
            ],
            prior_kind="STATUTORY_MILESTONE",
            event_definition=(
                "Intermediary disables/removes reported non-consensual intimate imagery."
            ),
            value=24.0,
            unit="HOURS",
            verification_status="VERIFIED_FROM_AUTHORITATIVE_SOURCE",
            known_limitations=(
                "Platform takedown deadline for intermediaries; distinct from criminal "
                "investigation closure by police."
            ),
        ),
        "BM_MWPSC_5_4_TRIBUNAL_90D": BenchmarkEntry(
            benchmark_id="BM_MWPSC_5_4_TRIBUNAL_90D",
            source_document="Maintenance and Welfare of Parents and Senior Citizens Act, 2007",
            source_url="https://www.indiacode.nic.in/",
            table_or_section="Section 5(4)",
            publication_year=2007,
            geography="India (National)",
            domain_applicability=["GENERAL_GRIEVANCES"],
            category_applicability=["SENIOR_CITIZENS"],
            prior_kind="ADMINISTRATIVE_TARGET",
            event_definition=(
                "Maintenance Tribunal disposes senior-citizen maintenance application "
                "from service of notice."
            ),
            value=90.0,
            unit="DAYS",
            verification_status="VERIFIED_FROM_AUTHORITATIVE_SOURCE",
            known_limitations=(
                "Tribunal statutory disposal target (extendable by 30 days in exceptional "
                "cases); applies to maintenance petitions, not police Beat Checks."
            ),
        ),
        "BM_RBI_ZERO_LIABILITY_3D": BenchmarkEntry(
            benchmark_id="BM_RBI_ZERO_LIABILITY_3D",
            source_document=(
                "RBI Circular on Customer Protection — Limiting Liability in "
                "Unauthorised Electronic Banking Transactions"
            ),
            source_url="https://www.rbi.org.in/",
            table_or_section="DBR.No.Leg.BC.78/09.07.005/2017-18",
            publication_year=2017,
            geography="India (National)",
            domain_applicability=["CYBERCRIME"],
            category_applicability=["CYBER_FINANCIAL_FRAUD"],
            prior_kind="STATUTORY_MILESTONE",
            event_definition=(
                "Customer reporting window (working days) after bank notice "
                "for zero liability."
            ),
            value=3.0,
            unit="WORKING_DAYS",
            verification_status="VERIFIED_FROM_AUTHORITATIVE_SOURCE",
            known_limitations=(
                "Citizen reporting rule in working days, NOT a law-enforcement resolution SLA."
            ),
        ),
        "BM_BNSS_193_3_II_PROGRESS_90D": BenchmarkEntry(
            benchmark_id="BM_BNSS_193_3_II_PROGRESS_90D",
            source_document="Bharatiya Nagarik Suraksha Sanhita (BNSS), 2023",
            source_url="https://www.indiacode.nic.in/",
            table_or_section="Section 193(3)(ii)",
            publication_year=2023,
            geography="India (National)",
            domain_applicability=[
                "WOMEN_SAFETY",
                "CHILD_PROTECTION",
                "CYBERCRIME",
                "PROPERTY_THEFT",
            ],
            prior_kind="STATUTORY_MILESTONE",
            event_definition=(
                "Police officer informs victim/informant about investigation progress "
                "within 90 days."
            ),
            value=90.0,
            unit="DAYS",
            verification_status="VERIFIED_FROM_AUTHORITATIVE_SOURCE",
            known_limitations=(
                "Corrects V1 mis-citation of Sec. 193(3)(i) as 2-month closure; "
                "60-day rule applies specifically to covered sexual/POCSO offences."
            ),
        ),
        "BM_CYBER_GOLDEN_FREEZE_24H": BenchmarkEntry(
            benchmark_id="BM_CYBER_GOLDEN_FREEZE_24H",
            source_document=(
                "CFCFRMS_SOP.pdf (Local Repository Copy — Verification Pending OCR)"
            ),
            source_url=None,
            table_or_section="Operational heuristic imported from V1 config",
            publication_year=2024,
            geography="India (National)",
            domain_applicability=["CYBERCRIME"],
            category_applicability=["CYBER_FINANCIAL_FRAUD"],
            prior_kind="STATUTORY_MILESTONE",
            event_definition="Simulated bank-lien / golden-hour ticket hold target.",
            value=24.0,
            unit="HOURS",
            verification_status="UNVERIFIED_SIMULATION_ASSUMPTION",
            known_limitations=(
                "Unverified operational target pending full-text extraction of "
                "CFCFRMS_SOP.pdf; must remain a simulation assumption."
            ),
        ),
        "BM_CYBER_EFIR_72H": BenchmarkEntry(
            benchmark_id="BM_CYBER_EFIR_72H",
            source_document="V1 Cybercrime config default_sla_hours",
            source_url=None,
            table_or_section="Unverified heuristic (V1 config)",
            publication_year=2024,
            geography="India (National)",
            domain_applicability=["CYBERCRIME"],
            prior_kind="STATUTORY_MILESTONE",
            event_definition="Simulated e-FIR registration SLA milestone.",
            value=72.0,
            unit="HOURS",
            verification_status="UNVERIFIED_SIMULATION_ASSUMPTION",
            known_limitations="Treated strictly as an unverified simulation assumption.",
        ),
        "BM_PROP_SCENE_VIDEO_24H": BenchmarkEntry(
            benchmark_id="BM_PROP_SCENE_VIDEO_24H",
            source_document="SOP of Audio Video Recording of Scene of Crime_pdf.pdf",
            source_url=None,
            table_or_section="Local SOP PDF (timeline unverified without full OCR)",
            publication_year=2024,
            geography="India (National)",
            domain_applicability=["PROPERTY_THEFT"],
            prior_kind="STATUTORY_MILESTONE",
            event_definition="Simulated initial crime-scene recording milestone.",
            value=24.0,
            unit="HOURS",
            verification_status="UNVERIFIED_SIMULATION_ASSUMPTION",
            known_limitations=(
                "Does not represent total stolen property recovery closure time."
            ),
        ),
        "BM_PROP_DISPOSAL_720H": BenchmarkEntry(
            benchmark_id="BM_PROP_DISPOSAL_720H",
            source_document="V1 Property Crime config default_sla_hours",
            source_url=None,
            table_or_section="Unverified 30-day heuristic",
            publication_year=2024,
            geography="India (National)",
            domain_applicability=["PROPERTY_THEFT"],
            prior_kind="ADMINISTRATIVE_TARGET",
            event_definition=(
                "Simulated 30-day administrative disposal horizon for property theft."
            ),
            value=720.0,
            unit="HOURS",
            verification_status="UNVERIFIED_SIMULATION_ASSUMPTION",
            known_limitations=(
                "Simulation assumption only; not derived from empirical timestamps."
            ),
        ),
        "BM_SENIOR_BEAT_CHECK_168H": BenchmarkEntry(
            benchmark_id="BM_SENIOR_BEAT_CHECK_168H",
            source_document=(
                "StandingOrderYear19Jul2019.pdf (Maharashtra Police Standing Order 03/2019)"
            ),
            source_url=None,
            table_or_section="Local SOP PDF (7-day verification pending full OCR)",
            publication_year=2019,
            geography="Maharashtra, India",
            domain_applicability=["GENERAL_GRIEVANCES"],
            category_applicability=["SENIOR_CITIZENS"],
            prior_kind="STATUTORY_MILESTONE",
            event_definition=(
                "Periodic beat-officer visit / verification milestone for senior citizens."
            ),
            value=168.0,
            unit="HOURS",
            verification_status="NEEDS_DOCUMENT_OCR_VERIFICATION",
            known_limitations=(
                "Jurisdiction-specific standing order (Maharashtra); not nationwide law."
            ),
        ),
        "BM_NCRB_2024_CYBER_POLICE_PENDENCY": BenchmarkEntry(
            benchmark_id="BM_NCRB_2024_CYBER_POLICE_PENDENCY",
            source_document="NCRB Crime in India 2024 (Flattened CSV staging)",
            source_url="https://ncrb.gov.in/",
            table_or_section="Cybercrime Police Disposal State/UT & City tables",
            publication_year=2024,
            geography="India (All-India & Metros)",
            domain_applicability=["CYBERCRIME"],
            prior_kind="POLICE_INVESTIGATION_PENDENCY",
            event_definition=(
                "Year-end aggregate percentage of cybercrime cases pending investigation."
            ),
            value=float(
                raw_domains["CYBERCRIME"]["ncrb_priors"]["ncrb_police_pendency_pct_all_india"]
            ),
            unit="PERCENTAGE",
            verification_status="VERIFIED_FROM_AUTHORITATIVE_SOURCE",
            known_limitations=(
                "Cross-sectional macro inventory ratio, NOT an individual case censoring or "
                "SLA breach probability."
            ),
        ),
        "BM_NCRB_2024_WOMEN_POLICE_PENDENCY": BenchmarkEntry(
            benchmark_id="BM_NCRB_2024_WOMEN_POLICE_PENDENCY",
            source_document="NCRB Crime in India 2024 Table 3A.6 & Table 3B.4",
            source_url="https://ncrb.gov.in/",
            table_or_section="Tables 3A.6 & 3B.4",
            publication_year=2024,
            geography="India (All-India & Metros)",
            domain_applicability=["WOMEN_SAFETY"],
            prior_kind="POLICE_INVESTIGATION_PENDENCY",
            event_definition=(
                "Year-end aggregate percentage of crimes against women pending police work."
            ),
            value=float(
                raw_domains["WOMEN_SAFETY"]["ncrb_priors"][
                    "ncrb_police_pendency_pct_all_india"
                ]
            ),
            unit="PERCENTAGE",
            verification_status="VERIFIED_FROM_AUTHORITATIVE_SOURCE",
            known_limitations=(
                "Macro aggregate only; distinct from 94.7% metro court disposal pendency."
            ),
        ),
        "BM_NCRB_2024_CHILD_COURT_PENDENCY": BenchmarkEntry(
            benchmark_id="BM_NCRB_2024_CHILD_COURT_PENDENCY",
            source_document="NCRB Crime in India 2024 Table 4A.61",
            source_url="https://ncrb.gov.in/",
            table_or_section="Table 4A.61 (Court Disposal)",
            publication_year=2024,
            geography="India (All-India States/UTs)",
            domain_applicability=["CHILD_PROTECTION"],
            prior_kind="COURT_DISPOSAL_PENDENCY",
            event_definition=(
                "Year-end percentage of child-protection cases pending judicial trial."
            ),
            value=float(
                raw_domains["CHILD_PROTECTION"]["ncrb_priors"][
                    "ncrb_court_pendency_pct_all_india"
                ]
            ),
            unit="PERCENTAGE",
            verification_status="VERIFIED_FROM_AUTHORITATIVE_SOURCE",
            known_limitations=(
                "Measures judicial court trial pendency, NOT police investigation duration; "
                "must never be substituted for missing State/UT police pendency."
            ),
        ),
        "BM_CPGRAMS_DARPG_GUIDELINE_21D": BenchmarkEntry(
            benchmark_id="BM_CPGRAMS_DARPG_GUIDELINE_21D",
            source_document="DARPG CPGRAMS Redressal Timelines & OGD India Summary",
            source_url="https://data.gov.in/",
            table_or_section=(
                "DARPG 21-day disposal guideline (average central disposal ~14-15 days)"
            ),
            publication_year=2024,
            geography="India (Central Ministries / General Grievances)",
            domain_applicability=["GENERAL_GRIEVANCES"],
            prior_kind="ADMINISTRATIVE_TARGET",
            event_definition=(
                "Prescribed maximum administrative grievance disposal guideline on CPGRAMS."
            ),
            value=21.0,
            unit="DAYS",
            verification_status="VERIFIED_FROM_AUTHORITATIVE_SOURCE",
            known_limitations=(
                "Public administrative grievance benchmark only; does not govern criminal or "
                "statutory safeguarding investigations."
            ),
        ),
    }

    cyber_pri = raw_domains["CYBERCRIME"]["ncrb_priors"]
    women_pri = raw_domains["WOMEN_SAFETY"]["ncrb_priors"]
    prop_pri = raw_domains["PROPERTY_CRIME"]["ncrb_priors"]
    senior_pri = raw_domains["SENIOR_CITIZENS"]["ncrb_priors"]
    child_pri = raw_domains["CHILD_PROTECTION"]["ncrb_priors"]

    domain_priors = {
        "CYBERCRIME": DomainPriorTables(
            domain_id="CYBERCRIME",
            police_pendency_all_india_pct=cyber_pri.get("ncrb_police_pendency_pct_all_india"),
            police_pendency_metro_pct=cyber_pri.get("ncrb_police_pendency_pct_metros"),
            recovery_rate_all_india_pct=cyber_pri.get("ncrb_recovery_rate_pct"),
            police_state_pendency_pct=normalize_raw_prior_dict(
                cyber_pri.get("state_pendency_priors", {})
            ),
            police_city_pendency_pct=normalize_raw_prior_dict(
                cyber_pri.get("city_pendency_priors", {})
            ),
        ),
        "WOMEN_SAFETY": DomainPriorTables(
            domain_id="WOMEN_SAFETY",
            police_pendency_all_india_pct=women_pri.get("ncrb_police_pendency_pct_all_india"),
            police_pendency_metro_pct=women_pri.get("ncrb_police_pendency_pct_metros"),
            court_pendency_metro_pct=women_pri.get("ncrb_court_pendency_pct_metros"),
            police_state_pendency_pct=normalize_raw_prior_dict(
                women_pri.get("state_pendency_priors", {})
            ),
            police_city_pendency_pct=normalize_raw_prior_dict(
                women_pri.get("city_pendency_priors", {})
            ),
        ),
        "CHILD_PROTECTION": DomainPriorTables(
            domain_id="CHILD_PROTECTION",
            # Deliberately None: All-India/State table 4A.61 is COURT pendency, NOT police!
            police_pendency_all_india_pct=None,
            police_pendency_metro_pct=child_pri.get("ncrb_police_pendency_pct_metros"),
            court_pendency_all_india_pct=child_pri.get("ncrb_court_pendency_pct_all_india"),
            police_state_pendency_pct={},
            police_city_pendency_pct=normalize_raw_prior_dict(
                child_pri.get("city_pendency_priors", {})
            ),
            court_state_pendency_pct=normalize_raw_prior_dict(
                child_pri.get("state_pendency_priors", {})
            ),
        ),
        "PROPERTY_THEFT": DomainPriorTables(
            domain_id="PROPERTY_THEFT",
            police_pendency_all_india_pct=prop_pri.get("ncrb_police_pendency_pct_all_india"),
            police_pendency_metro_pct=prop_pri.get("ncrb_police_pendency_pct_metros"),
            recovery_rate_all_india_pct=prop_pri.get("ncrb_recovery_rate_pct_all_india"),
            police_state_pendency_pct=normalize_raw_prior_dict(
                prop_pri.get("state_pendency_priors", {})
            ),
            police_city_pendency_pct=normalize_raw_prior_dict(
                prop_pri.get("city_pendency_priors", {})
            ),
            recovery_state_pct=normalize_raw_prior_dict(
                prop_pri.get("state_recovery_priors", {})
            ),
        ),
        "GENERAL_GRIEVANCES": DomainPriorTables(
            domain_id="GENERAL_GRIEVANCES",
            police_pendency_all_india_pct=senior_pri.get("ncrb_police_pendency_pct_all_india"),
            police_pendency_metro_pct=senior_pri.get("ncrb_police_pendency_pct_metros"),
            police_state_pendency_pct=normalize_raw_prior_dict(
                senior_pri.get("state_pendency_priors", {})
            ),
            police_city_pendency_pct={},
        ),
    }

    return VersionedBenchmarkRegistry(entries=entries, domain_priors=domain_priors)
