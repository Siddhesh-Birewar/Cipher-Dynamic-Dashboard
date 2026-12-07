import math
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

HistoricalSourceKindLiteral = Literal[
    "OPERATIONAL_CASE",
    "DATASET_CORPUS",
    "SOP_DOCUMENT",
]
HistoricalAvailabilityStatusLiteral = Literal[
    "AVAILABLE",
    "UNAVAILABLE",
    "RESTRICTED_REDACTION",
    "PROVIDER_ERROR",
]
HistoricalDataProvenanceLiteral = Literal[
    "NONE",
    "DEMONSTRATION",
    "SYNTHETIC",
    "VERIFIED_REAL",
]
SimilarityScoreSemanticsLiteral = Literal[
    "COSINE_EMBEDDING_SIMILARITY",
    "LEXICAL_BM25_RANK",
    "HYBRID_RANK_UNSPECIFIED",
    "UNAVAILABLE",
]
ResolutionAvailabilityStatusLiteral = Literal[
    "VERIFIED_OPERATIONAL_RESOLUTION",
    "UNAVAILABLE_CORPUS_TEXT_ONLY",
    "NOT_RECORDED",
    "NOT_APPLICABLE_SOP",
]
HistoricalJurisdictionScopeLiteral = Literal["ALL_AUTHORIZED", "SAME_JURISDICTION"]

DuplicateAvailabilityStatusLiteral = Literal[
    "AVAILABLE",
    "UNAVAILABLE",
    "INSUFFICIENT_INFORMATION",
    "RESTRICTED_REDACTION",
    "PROVIDER_ERROR",
]
DuplicateRelationshipTypeLiteral = Literal[
    "POTENTIAL_DUPLICATE",
    "CONFIRMED_DUPLICATE",
    "RELATED_INCIDENT",
    "DISMISSED",
    "INSUFFICIENT_INFORMATION",
]
DuplicateReviewStatusLiteral = Literal[
    "UNREVIEWED_CANDIDATE",
    "CONFIRMED_DUPLICATE",
    "CONFIRMED_RELATED",
    "DISMISSED",
    "REVERSED",
]
DomainCategoryCompatibilityLiteral = Literal[
    "EXACT_CATEGORY_MATCH",
    "SAME_DOMAIN_DIFFERENT_CATEGORY",
    "CROSS_DOMAIN_RELATED",
    "INCOMPATIBLE",
]
TemporalTimeBasisLiteral = Literal["INCIDENT_OCCURRED_AT", "REGISTERED_AT"]


class HistoricalRetrievalFilterModel(BaseModel):
    """Structured filters supported by historical case memory & precedent search."""

    model_config = ConfigDict(extra="forbid")

    domain_id: str | None = Field(default=None, max_length=64)
    category_id: str | None = Field(default=None, max_length=80)
    source_kind: Literal["ALL", "OPERATIONAL_CASE", "DATASET_CORPUS", "SOP_DOCUMENT"] = "ALL"
    verified_resolution_only: bool = False
    time_window_days: int | None = Field(default=None, ge=1, le=3650)
    jurisdiction_scope: HistoricalJurisdictionScopeLiteral = "ALL_AUTHORIZED"
    limit: int = Field(default=10, ge=1, le=25)


class HistoricalSimilarityIndicatorModel(BaseModel):
    """Similarity metric kept strictly distinct from duplicate or correctness probability."""

    model_config = ConfigDict(extra="forbid")

    score: float | None = Field(default=None, ge=0.0, le=1.0)
    score_semantics: SimilarityScoreSemanticsLiteral = "UNAVAILABLE"
    model_version: str | None = Field(default=None, max_length=120)
    retrieved_at: datetime | None = None
    is_probability_of_correctness: Literal[False] = False
    interpretation_note: str = Field(
        default=(
            "Retrieval similarity reflects vector or lexical closeness only; "
            "it is not a probability of correctness or verified resolution."
        ),
        max_length=320,
    )

    @model_validator(mode="after")
    def validate_finite_score(self) -> "HistoricalSimilarityIndicatorModel":
        if self.score is not None and not math.isfinite(self.score):
            raise ValueError("similarity score must be a finite number in [0.0, 1.0].")
        if self.score is not None and self.score_semantics == "UNAVAILABLE":
            raise ValueError(
                "score_semantics cannot be 'UNAVAILABLE' when a similarity score is supplied."
            )
        return self


class HistoricalComparisonRowModel(BaseModel):
    """Structured side-by-side comparison separating active facts vs candidate claims."""

    model_config = ConfigDict(extra="forbid")

    field_label: str = Field(min_length=1, max_length=100)
    active_case_value: str = Field(max_length=400)
    active_claim_status: Literal["OFFICER_VERIFIED", "CITIZEN_REPORTED", "SYSTEM_METADATA"]
    candidate_value: str = Field(max_length=400)
    candidate_provenance: Literal[
        "VERIFIED_OPERATIONAL",
        "UNVERIFIED_CITIZEN_OR_CORPUS",
        "SOP_POLICY_REFERENCE",
    ]
    comparison_note: str | None = Field(default=None, max_length=240)


class HistoricalCaseMatchItemModel(BaseModel):
    """Single historical grievance or offline corpus precedent item with strict provenance."""

    model_config = ConfigDict(extra="forbid")

    match_id: str = Field(min_length=1, max_length=96)
    source_record_id: str = Field(min_length=1, max_length=96)
    source_kind: Literal["OPERATIONAL_CASE", "DATASET_CORPUS"]
    source_dataset_or_system: str = Field(min_length=1, max_length=120)
    data_provenance: HistoricalDataProvenanceLiteral
    domain_id: str = Field(min_length=1, max_length=64)
    category_id: str | None = Field(default=None, max_length=80)
    workspace_id: str | None = Field(default=None, max_length=64)
    jurisdiction_id: str | None = Field(default=None, max_length=64)
    relevant_excerpt: str = Field(min_length=1, max_length=1200)
    excerpt_is_redacted: bool = False
    similarity: HistoricalSimilarityIndicatorModel
    outcome_available: bool = False
    resolution_status: ResolutionAvailabilityStatusLiteral
    resolution_summary: str | None = Field(default=None, max_length=800)
    resolution_provenance: str | None = Field(default=None, max_length=160)
    precedent_notes: str | None = Field(default=None, max_length=400)
    referenced_grievance_id: str | None = Field(default=None, max_length=64)
    referenced_case_reference: str | None = Field(default=None, max_length=64)
    can_open_reference: bool = False
    sensitivity_flags: list[str] = Field(default_factory=list)
    recorded_at: datetime | None = None
    comparison_rows: list[HistoricalComparisonRowModel] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_provenance_consistency(self) -> "HistoricalCaseMatchItemModel":
        if self.source_kind == "DATASET_CORPUS":
            if (
                self.resolution_status == "VERIFIED_OPERATIONAL_RESOLUTION"
                or self.outcome_available
            ):
                raise ValueError(
                    "DATASET_CORPUS records (e.g. case_memory_corpus.parquet) do not hold "
                    "verified operational resolutions."
                )
            if self.can_open_reference or self.referenced_grievance_id is not None:
                raise ValueError(
                    "DATASET_CORPUS rows cannot expose navigable operational grievance links."
                )
        if self.can_open_reference and self.referenced_grievance_id is None:
            raise ValueError(
                "can_open_reference=True requires a non-null referenced_grievance_id."
            )
        if (
            self.outcome_available
            and self.resolution_status != "VERIFIED_OPERATIONAL_RESOLUTION"
        ):
            raise ValueError(
                "outcome_available=True is allowed only when resolution_status is "
                "'VERIFIED_OPERATIONAL_RESOLUTION'."
            )
        if self.outcome_available and not self.resolution_summary:
            raise ValueError("Verified resolution claims must provide resolution_summary.")
        return self


class SopPrecedentReferenceModel(BaseModel):
    """SOP and policy PDF citation cleanly separated from grievance records."""

    model_config = ConfigDict(extra="forbid")

    doc_id: str = Field(min_length=1, max_length=32)
    domain: str = Field(min_length=1, max_length=64)
    filename: str = Field(min_length=1, max_length=200)
    relative_path: str = Field(min_length=1, max_length=300)
    section_or_clause: str | None = Field(default=None, max_length=160)
    excerpt: str | None = Field(default=None, max_length=800)
    intended_use: Literal["RAG_POLICY_AND_OPA_GROUNDING"] = "RAG_POLICY_AND_OPA_GROUNDING"
    similarity: HistoricalSimilarityIndicatorModel | None = None


class CaseHistoricalMemoryResponse(BaseModel):
    """Validated B05 historical case memory and SOP precedent retrieval envelope."""

    model_config = ConfigDict(extra="forbid")

    grievance_id: str = Field(min_length=1, max_length=64)
    availability_status: HistoricalAvailabilityStatusLiteral
    unavailable_reason: str | None = Field(default=None, max_length=600)
    provider_id: str | None = Field(default=None, max_length=80)
    model_version: str | None = Field(default=None, max_length=120)
    retrieved_at: datetime | None = None
    data_provenance: HistoricalDataProvenanceLiteral
    is_demo: bool = True
    opa_workspace_enforced: bool = False
    corpus_resolution_limitation_note: str = Field(
        default=(
            "CIPHER V1 case_memory_corpus.parquet (99,214 rows) contains grievance narratives "
            "and taxonomy metadata only; verified case resolutions are absent unless matched "
            "against authorized operational historical cases."
        ),
        max_length=400,
    )
    applied_filters: HistoricalRetrievalFilterModel = Field(
        default_factory=HistoricalRetrievalFilterModel
    )
    matches: list[HistoricalCaseMatchItemModel] = Field(default_factory=list)
    sop_references: list[SopPrecedentReferenceModel] = Field(default_factory=list)


class DuplicateSemanticSignalModel(BaseModel):
    """Semantic retrieval signal from an approved retrieval provider only."""

    model_config = ConfigDict(extra="forbid")

    score: float = Field(ge=0.0, le=1.0)
    score_semantics: SimilarityScoreSemanticsLiteral
    model_version: str = Field(min_length=1, max_length=120)
    retrieved_at: datetime

    @model_validator(mode="after")
    def validate_finite_semantic(self) -> "DuplicateSemanticSignalModel":
        if not math.isfinite(self.score):
            raise ValueError("semantic similarity score must be finite.")
        if self.score_semantics == "UNAVAILABLE":
            raise ValueError("DuplicateSemanticSignalModel requires defined score_semantics.")
        return self


class DuplicateTemporalSignalModel(BaseModel):
    """Temporal proximity signal reusing B04 occurrence vs registration timestamp rules."""

    model_config = ConfigDict(extra="forbid")

    delta_hours: float = Field(ge=0.0)
    time_basis: TemporalTimeBasisLiteral
    within_window: bool

    @model_validator(mode="after")
    def validate_finite_delta(self) -> "DuplicateTemporalSignalModel":
        if not math.isfinite(self.delta_hours):
            raise ValueError("temporal delta_hours must be finite.")
        return self


class DuplicateGeographicSignalModel(BaseModel):
    """Geographic distance signal reusing B04 Haversine distance & uncertainty bounds."""

    model_config = ConfigDict(extra="forbid")

    distance_meters: float = Field(ge=0.0)
    precision_a: str = Field(min_length=1, max_length=40)
    precision_b: str = Field(min_length=1, max_length=40)
    is_uncertain_distance_match: bool = False
    uncertainty_note: str | None = Field(default=None, max_length=240)

    @model_validator(mode="after")
    def validate_finite_dist(self) -> "DuplicateGeographicSignalModel":
        if not math.isfinite(self.distance_meters):
            raise ValueError("geographic distance_meters must be finite.")
        return self


class DuplicateMatchingSignalsModel(BaseModel):
    """Decoupled observable matching signals without synthetic composite probability."""

    model_config = ConfigDict(extra="forbid")

    exact_normalized_text_match: bool = False
    shared_authorized_references: list[str] = Field(default_factory=list)
    semantic_similarity: DuplicateSemanticSignalModel | None = None
    temporal_proximity: DuplicateTemporalSignalModel | None = None
    geographic_proximity: DuplicateGeographicSignalModel | None = None
    domain_category_compatibility: DomainCategoryCompatibilityLiteral = (
        "SAME_DOMAIN_DIFFERENT_CATEGORY"
    )
    no_composite_probability_note: str = Field(
        default=(
            "Matching signals are reported individually; CIPHER never blends signals "
            "into an uncalibrated duplicate probability."
        ),
        max_length=240,
    )


class DuplicateReviewHistoryItemModel(BaseModel):
    """Append-only human review and reversal record for candidate grievance pairs."""

    model_config = ConfigDict(extra="forbid")

    review_id: str = Field(min_length=1, max_length=64)
    link_id: str = Field(min_length=1, max_length=64)
    previous_relationship_type: DuplicateRelationshipTypeLiteral | None = None
    new_relationship_type: DuplicateRelationshipTypeLiteral
    actor_id: str = Field(min_length=1, max_length=80)
    actor_name: str = Field(min_length=1, max_length=120)
    actor_role: str = Field(min_length=1, max_length=100)
    reason: str = Field(min_length=10, max_length=1000)
    source_version_at_review: int = Field(ge=1)
    target_version_at_review: int = Field(ge=1)
    link_version_after: int = Field(ge=1)
    reviewed_at: datetime


class DuplicateCandidateItemModel(BaseModel):
    """Authorized operational candidate grievance for duplicate or related-incident review."""

    model_config = ConfigDict(extra="forbid")

    link_id: str | None = Field(default=None, max_length=64)
    canonical_low_grievance_id: str = Field(min_length=1, max_length=64)
    canonical_high_grievance_id: str = Field(min_length=1, max_length=64)
    target_grievance_id: str = Field(min_length=1, max_length=64)
    target_case_reference: str = Field(min_length=1, max_length=64)
    target_title: str = Field(min_length=1, max_length=240)
    target_domain_id: str = Field(min_length=1, max_length=64)
    target_category_label: str = Field(min_length=1, max_length=120)
    target_status: str = Field(min_length=1, max_length=40)
    target_priority: str = Field(min_length=1, max_length=16)
    target_jurisdiction_id: str = Field(min_length=1, max_length=64)
    target_version: int = Field(ge=1)
    excerpt_redacted: str = Field(min_length=1, max_length=800)
    excerpt_is_redacted: bool = False
    relationship_type: DuplicateRelationshipTypeLiteral
    review_status: DuplicateReviewStatusLiteral
    candidate_provenance: Literal[
        "RULE_BASED_SIGNALS",
        "RAG_SEMANTIC_PROVIDER",
        "OFFICER_MANUAL_LINK",
    ]
    link_version: int = Field(default=1, ge=1)
    cluster_id: str | None = Field(default=None, max_length=64)
    signals: DuplicateMatchingSignalsModel
    last_reviewed_by_actor_id: str | None = Field(default=None, max_length=80)
    last_reviewed_at: datetime | None = None
    last_review_reason: str | None = Field(default=None, max_length=1000)
    can_open_target: bool = True

    @model_validator(mode="after")
    def validate_canonical_pair(self) -> "DuplicateCandidateItemModel":
        if self.canonical_low_grievance_id >= self.canonical_high_grievance_id:
            raise ValueError(
                "canonical_low_grievance_id must be strictly less than "
                "canonical_high_grievance_id to prevent self-links and symmetric duplicates."
            )
        if self.target_grievance_id not in {
            self.canonical_low_grievance_id,
            self.canonical_high_grievance_id,
        }:
            raise ValueError(
                "target_grievance_id must belong to the canonical grievance pair."
            )
        return self


class DuplicateReviewRequest(BaseModel):
    """Authorized officer confirmation, dismissal, related linking, or reversal input."""

    model_config = ConfigDict(extra="forbid")

    source_grievance_id: str = Field(min_length=1, max_length=64)
    target_grievance_id: str = Field(min_length=1, max_length=64)
    target_relationship_type: DuplicateRelationshipTypeLiteral
    reason: str = Field(min_length=10, max_length=1000)
    expected_source_version: int = Field(ge=1)
    expected_target_version: int = Field(ge=1)
    expected_link_version: int | None = Field(default=None, ge=1)

    @model_validator(mode="after")
    def validate_no_self_link_and_reason(self) -> "DuplicateReviewRequest":
        if self.source_grievance_id == self.target_grievance_id:
            raise ValueError("A grievance cannot be linked as a duplicate of itself.")
        if len(self.reason.strip()) < 10:
            raise ValueError("Substantive review rationale (>= 10 chars) is required.")
        return self


class CaseDuplicateDetectionResponse(BaseModel):
    """Validated B05 duplicate & related-incident detection response envelope."""

    model_config = ConfigDict(extra="forbid")

    grievance_id: str = Field(min_length=1, max_length=64)
    source_grievance_version: int = Field(default=1, ge=1)
    availability_status: DuplicateAvailabilityStatusLiteral
    unavailable_reason: str | None = Field(default=None, max_length=600)
    provider_id: str | None = Field(default=None, max_length=80)
    model_version: str | None = Field(default=None, max_length=120)
    retrieved_at: datetime | None = None
    data_provenance: HistoricalDataProvenanceLiteral
    is_demo: bool = True
    original_records_preserved: Literal[True] = True
    auto_mutation_prohibited: Literal[True] = True
    confirmed_duplicate_cluster_id: str | None = Field(default=None, max_length=64)
    confirmed_duplicate_cluster_size: int = Field(default=1, ge=1)
    b04_recurrence_deduplication_note: str = Field(
        default=(
            "Confirmed duplicate links inside an authorized caller's scope collapse to a "
            "single incident cluster in deduplicated recurrence counts; suspected candidates "
            "are never excluded and unauthorized links never leak existence."
        ),
        max_length=400,
    )
    candidates: list[DuplicateCandidateItemModel] = Field(default_factory=list)
    review_history: list[DuplicateReviewHistoryItemModel] = Field(default_factory=list)
