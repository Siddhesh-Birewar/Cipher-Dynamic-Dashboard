from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

UsageScopeLiteral = Literal[
    "SYNTHETIC_EXPERIMENTAL_TRAINING",
    "EXTERNAL_STRUCTURAL_BENCHMARKING",
    "OPERATIONAL_TRAINING",
    "OPERATIONAL_EVALUATION",
]


class DatasetEligibilityError(PermissionError):
    """Raised when a dataset source is used outside its permitted licensing or safety scope."""


class DatasetSourceRecord(BaseModel):
    """Metadata, official terms, limitations, and strict scope gating per dataset source."""

    model_config = ConfigDict(extra="forbid")

    source_id: Literal[
        "CIPHER_OPERATIONAL",
        "CIPHER_SYNTHETIC_V1",
        "CIPHER_SYNTHETIC_V2",
        "NYC_311",
        "CFPB_COMPLAINTS",
        "NCRB_AGGREGATES",
        "CPGRAMS_AGGREGATES",
    ]
    display_name: str
    publisher: str
    official_url: str | None = None
    license_or_terms: str
    terms_verification_status: Literal[
        "VERIFIED_PUBLIC_TERMS", "INTERNAL_PLATFORM", "SYNTHETIC_INTERNAL"
    ]
    granularity: Literal["CASE_LEVEL_EVENTS", "SYNTHETIC_CASE_ROWS", "AGGREGATE_TABLES_ONLY"]
    contains_verified_closure_timestamps: bool
    permitted_scopes: list[UsageScopeLiteral]
    prohibited_uses: list[str] = Field(min_length=1)
    limitations: str = Field(min_length=10, max_length=600)


INDIAN_DATASET_SEARCH_STATEMENT = (
    "No suitable open case-level Indian lifecycle dataset has been identified and validated "
    "during the completed search; public Indian sources inspected (NCRB 2024 disposal tables "
    "and CPGRAMS/DARPG on data.gov.in) provide aggregate statistics rather than individual "
    "timestamped grievance trajectories."
)


def build_dataset_source_registry() -> dict[str, DatasetSourceRecord]:
    """Build the authoritative V2 dataset eligibility and licensing registry."""
    sources = [
        DatasetSourceRecord(
            source_id="CIPHER_OPERATIONAL",
            display_name="CIPHER Operational PostgreSQL Lifecycle Events",
            publisher="CIPHER Platform (Internal)",
            license_or_terms=(
                "Internal Restricted Governance (is_training_eligible=True, is_demo=False)"
            ),
            terms_verification_status="INTERNAL_PLATFORM",
            granularity="CASE_LEVEL_EVENTS",
            contains_verified_closure_timestamps=True,
            permitted_scopes=["OPERATIONAL_TRAINING", "OPERATIONAL_EVALUATION"],
            prohibited_uses=[
                "Public repository commits",
                "Mixing demo fixtures (is_demo=True) into operational partitions",
            ],
            limitations=(
                "Live empirical operational volume must accrue past T11 minimum sample gates "
                "before activating live dashboard predictions."
            ),
        ),
        DatasetSourceRecord(
            source_id="CIPHER_SYNTHETIC_V1",
            display_name=(
                "CIPHER View C V1 Calibrated Synthetic Dataset (lifecycle_calibrated_v1)"
            ),
            publisher="CIPHER V1 Pipeline (seed=42)",
            license_or_terms=(
                "Internal Non-Operational Synthetic Artifact "
                "(source_type=SYNTHETIC_CALIBRATED)"
            ),
            terms_verification_status="SYNTHETIC_INTERNAL",
            granularity="SYNTHETIC_CASE_ROWS",
            contains_verified_closure_timestamps=False,
            permitted_scopes=[],
            prohibited_uses=[
                "Operational model training or evaluation",
                "Real-world accuracy or calibration claims",
            ],
            limitations=(
                "Deprecated baseline containing biased early-censored SLA labels (34.05% of "
                "censored rows), informative censoring, and police/court mixing."
            ),
        ),
        DatasetSourceRecord(
            source_id="CIPHER_SYNTHETIC_V2",
            display_name="CIPHER View C V2 Independent-Censoring Synthetic Simulation",
            publisher="CIPHER V2 Simulator Spec",
            license_or_terms=(
                "Internal Experimental Synthetic (is_training_eligible=False for production)"
            ),
            terms_verification_status="SYNTHETIC_INTERNAL",
            granularity="SYNTHETIC_CASE_ROWS",
            contains_verified_closure_timestamps=False,
            permitted_scopes=["SYNTHETIC_EXPERIMENTAL_TRAINING"],
            prohibited_uses=[
                "OPERATIONAL_TRAINING",
                "OPERATIONAL_EVALUATION",
                "Representing simulated outputs as verified empirical Indian timelines",
            ],
            limitations=(
                "Calibrated from macro NCRB priors and simulation assumptions for pipeline, "
                "censoring-math, and sensitivity verification only."
            ),
        ),
        DatasetSourceRecord(
            source_id="NYC_311",
            display_name="NYC 311 Service Requests",
            publisher="City of New York (NYC Open Data)",
            official_url="https://opendata.cityofnewyork.us/",
            license_or_terms="NYC.gov Terms of Use / Public Domain (No Warranties)",
            terms_verification_status="VERIFIED_PUBLIC_TERMS",
            granularity="CASE_LEVEL_EVENTS",
            contains_verified_closure_timestamps=True,
            permitted_scopes=["EXTERNAL_STRUCTURAL_BENCHMARKING"],
            prohibited_uses=[
                "OPERATIONAL_TRAINING",
                "OPERATIONAL_EVALUATION",
                "Transferring U.S. 311 estimates to Indian criminal/safeguarding domains",
            ],
            limitations=(
                "Genuine right-censored ticket timestamps for IPCW/conformal "
                "verification only; non-Indian scope invalidates Indian policing claims."
            ),
        ),
        DatasetSourceRecord(
            source_id="CFPB_COMPLAINTS",
            display_name="CFPB Consumer Complaint Database",
            publisher="U.S. Consumer Financial Protection Bureau",
            official_url="https://www.consumerfinance.gov/data-research/consumer-complaints/",
            license_or_terms="U.S. Government Public Domain Open Data",
            terms_verification_status="VERIFIED_PUBLIC_TERMS",
            granularity="CASE_LEVEL_EVENTS",
            contains_verified_closure_timestamps=False,
            permitted_scopes=["EXTERNAL_STRUCTURAL_BENCHMARKING"],
            prohibited_uses=[
                "OPERATIONAL_TRAINING",
                "OPERATIONAL_EVALUATION",
                "Transferring U.S. regulatory timelines to Indian CFCFRMS/NCRP workflows",
            ],
            limitations=(
                "Exposes 15-day timely-response milestone and In-progress status, but lacks "
                "exact final closure timestamps."
            ),
        ),
        DatasetSourceRecord(
            source_id="NCRB_AGGREGATES",
            display_name="NCRB Crime in India 2024 Disposal & Pendency Tables",
            publisher="National Crime Records Bureau (Ministry of Home Affairs, India)",
            official_url="https://ncrb.gov.in/",
            license_or_terms="Indian Government Public Report Statistics",
            terms_verification_status="VERIFIED_PUBLIC_TERMS",
            granularity="AGGREGATE_TABLES_ONLY",
            contains_verified_closure_timestamps=False,
            permitted_scopes=["SYNTHETIC_EXPERIMENTAL_TRAINING"],
            prohibited_uses=[
                "OPERATIONAL_TRAINING",
                "OPERATIONAL_EVALUATION",
                "Treating macro pendency ratios as individual case breach probabilities",
            ],
            limitations=(
                "Aggregate year-end percentages only; contains zero case-level timestamps."
            ),
        ),
        DatasetSourceRecord(
            source_id="CPGRAMS_AGGREGATES",
            display_name="CPGRAMS / DARPG Monthly Grievance Disposal Statistics",
            publisher="DARPG via Open Government Data (data.gov.in)",
            official_url="https://data.gov.in/",
            license_or_terms=(
                "Government Open Data License - India (GODL, attribution required)"
            ),
            terms_verification_status="VERIFIED_PUBLIC_TERMS",
            granularity="AGGREGATE_TABLES_ONLY",
            contains_verified_closure_timestamps=False,
            permitted_scopes=["SYNTHETIC_EXPERIMENTAL_TRAINING"],
            prohibited_uses=[
                "OPERATIONAL_TRAINING",
                "OPERATIONAL_EVALUATION",
            ],
            limitations=(
                "Aggregate ministry counts and mean disposal metrics without case timestamps."
            ),
        ),
    ]
    return {s.source_id: s for s in sources}


def assert_dataset_eligible(
    source_id: str,
    intended_scope: UsageScopeLiteral,
    *,
    is_demo_or_synthetic_row: bool = False,
    registry: dict[str, DatasetSourceRecord] | None = None,
) -> DatasetSourceRecord:
    """Enforce strict licensing, safety, and operational vs synthetic isolation."""
    reg = registry or build_dataset_source_registry()
    if source_id not in reg:
        raise DatasetEligibilityError(f"Unknown dataset source_id '{source_id}'.")
    record = reg[source_id]
    if is_demo_or_synthetic_row and intended_scope in {
        "OPERATIONAL_TRAINING",
        "OPERATIONAL_EVALUATION",
    }:
        raise DatasetEligibilityError(
            "Demo or synthetic rows are strictly forbidden in "
            "operational training or evaluation."
        )
    if intended_scope not in record.permitted_scopes:
        raise DatasetEligibilityError(
            f"Dataset '{source_id}' is not permitted for scope '{intended_scope}'. "
            f"Allowed scopes: {record.permitted_scopes}."
        )
    return record
