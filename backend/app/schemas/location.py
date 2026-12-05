import math
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

LocationDataProvenanceLiteral = Literal["NONE", "DEMONSTRATION", "SYNTHETIC", "VERIFIED_REAL"]
LocationAvailabilityStatusLiteral = Literal[
    "AVAILABLE",
    "UNAVAILABLE",
    "REDACTED",
    "PROVIDER_ERROR",
]
LocationVisibilityStatusLiteral = Literal[
    "VISIBLE",
    "COARSE_ONLY",
    "REDACTED",
    "UNAVAILABLE",
]
CoordinatePrecisionLiteral = Literal[
    "EXACT_POINT",
    "APPROXIMATE_LOCALITY",
    "COARSE_GRID",
    "JURISDICTION_CENTROID",
    "UNAVAILABLE",
]
LocationSourceLiteral = Literal[
    "CITIZEN_REPORTED",
    "INTAKE_PARSED",
    "GEOCODER_VERIFIED",
    "OFFICER_VERIFIED",
    "NONE",
]
LocationVerificationStatusLiteral = Literal[
    "UNVERIFIED",
    "GEOCODER_SUGGESTED",
    "OFFICER_VERIFIED",
    "DISPUTED",
]
JurisdictionResolutionStatusLiteral = Literal[
    "MATCHED",
    "AMBIGUOUS",
    "CROSS_JURISDICTION",
    "UNRESOLVED",
]
NearbyIncidentsAccessStatusLiteral = Literal[
    "AUTHORIZED",
    "UNAUTHORIZED",
    "RESTRICTED_REDACTION",
    "UNAVAILABLE",
]
LocationTimeBasisLiteral = Literal["INCIDENT_OCCURRED_AT", "REGISTERED_AT"]
RecurrenceDetectionStatusLiteral = Literal[
    "NONE_DETECTED",
    "RECURRENT_LOCATION_PATTERN",
    "CONFIRMED_HOTSPOT",
    "INSUFFICIENT_DATA",
    "UNAVAILABLE",
]
RecurrenceReviewDecisionLiteral = Literal["CONFIRMED_HOTSPOT", "DISMISSED_COINCIDENCE"]
RecurrenceReviewStatusLiteral = Literal[
    "NOT_REVIEWED",
    "CONFIRMED_HOTSPOT",
    "DISMISSED_COINCIDENCE",
]


class IncidentLocationSummaryModel(BaseModel):
    """Reported and jurisdiction-resolved incident location separated from complainant info."""

    model_config = ConfigDict(extra="forbid")

    reported_location_label: str
    precise_location_label: str | None = None
    complainant_location_note: str | None = None
    is_same_as_incident_location: bool | None = None
    location_visibility: LocationVisibilityStatusLiteral
    location_source: LocationSourceLiteral
    verification_status: LocationVerificationStatusLiteral
    locality_or_ward: str | None = None
    city_or_tehsil: str | None = None
    postal_code: str | None = None
    is_online_only: bool = False
    jurisdiction_id: str
    jurisdiction_label: str
    jurisdiction_type: str | None = None
    station_or_unit_name: str | None = None
    jurisdiction_resolution_status: JurisdictionResolutionStatusLiteral
    cross_jurisdiction_note: str | None = None
    incident_occurred_at: datetime | None = None
    registered_at: datetime


class IncidentCoordinateInfoModel(BaseModel):
    """Validated WGS84 coordinates, uncertainty radius, and redaction posture."""

    model_config = ConfigDict(extra="forbid")

    latitude: float | None = Field(default=None, ge=-90.0, le=90.0)
    longitude: float | None = Field(default=None, ge=-180.0, le=180.0)
    srid: int | None = None
    precision: CoordinatePrecisionLiteral
    accuracy_radius_meters: float | None = Field(default=None, ge=0.0)
    coordinates_visibility: LocationVisibilityStatusLiteral
    coordinate_source: LocationSourceLiteral
    verification_status: LocationVerificationStatusLiteral
    map_eligible: bool = False

    @model_validator(mode="after")
    def validate_coordinate_pair(self) -> "IncidentCoordinateInfoModel":
        if (self.latitude is None) != (self.longitude is None):
            raise ValueError(
                "latitude and longitude must be provided together or both omitted."
            )
        if self.latitude is not None and not math.isfinite(self.latitude):
            raise ValueError("latitude must be finite.")
        if self.longitude is not None and not math.isfinite(self.longitude):
            raise ValueError("longitude must be finite.")
        if self.accuracy_radius_meters is not None and not math.isfinite(
            self.accuracy_radius_meters
        ):
            raise ValueError("accuracy_radius_meters must be finite.")
        return self


class NearbyIncidentItemModel(BaseModel):
    """Authorized nearby accessible grievance summary without restricted leakage."""

    model_config = ConfigDict(extra="forbid")

    grievance_id: str
    case_reference: str
    domain_label: str
    category_id: str
    category_label: str
    status: str
    priority: str
    distance_meters: float = Field(ge=0.0)
    is_uncertain_distance_match: bool = False
    uncertainty_note: str | None = None
    coarse_location_label: str
    coordinate_precision: CoordinatePrecisionLiteral
    latitude: float | None = Field(default=None, ge=-90.0, le=90.0)
    longitude: float | None = Field(default=None, ge=-180.0, le=180.0)
    incident_occurred_at: datetime | None = None
    registered_at: datetime
    match_basis: Literal["SPATIAL_RADIUS", "SPATIAL_AND_CATEGORY"]
    can_open_detail: bool = True


class NearbyIncidentsSummaryModel(BaseModel):
    """Authorized spatial neighborhood query output (zero hidden restricted counts)."""

    model_config = ConfigDict(extra="forbid")

    access_status: NearbyIncidentsAccessStatusLiteral
    unavailable_reason: str | None = None
    search_radius_meters: int | None = None
    time_window_days: int | None = None
    time_basis: LocationTimeBasisLiteral = "INCIDENT_OCCURRED_AT"
    category_filter: str | None = None
    excluded_missing_timestamp_count: int = 0
    items: list[NearbyIncidentItemModel] = Field(default_factory=list)


class LocationRecurrenceReviewRecordModel(BaseModel):
    """Recorded officer confirmation/dismissal anchored to an exact assessment fingerprint."""

    model_config = ConfigDict(extra="forbid")

    review_id: str
    grievance_id: str
    assessment_id: str
    assessment_fingerprint: str
    decision: RecurrenceReviewDecisionLiteral
    radius_meters: int
    time_window_days: int
    time_basis: LocationTimeBasisLiteral
    category_filter: str | None = None
    source_location_version: int
    matched_incident_count: int
    reason: str
    actor_id: str
    actor_name: str
    actor_role: str
    reviewed_at: datetime


class LocationRecurrenceAssessmentModel(BaseModel):
    """Deterministic descriptive recurrence pattern analysis requiring human review."""

    model_config = ConfigDict(extra="forbid")

    assessment_id: str
    assessment_fingerprint: str
    status: RecurrenceDetectionStatusLiteral
    unavailable_reason: str | None = None
    pattern_label: str | None = None
    matched_incident_count: int | None = Field(default=None, ge=0)
    min_required_count: int = Field(ge=2)
    time_window_days: int = Field(ge=1)
    time_basis: LocationTimeBasisLiteral
    radius_meters: int = Field(ge=100)
    category_filter: str | None = None
    dominant_category_label: str | None = None
    uncertain_matches_included: int = 0
    recurrence_basis: str | None = None
    policy_basis_note: str
    limitations: list[str] = Field(default_factory=list)
    officer_review_status: RecurrenceReviewStatusLiteral = "NOT_REVIEWED"
    stale_review: bool = False
    stale_reason: str | None = None
    latest_review: LocationRecurrenceReviewRecordModel | None = None
    requires_human_confirmation: Literal[True] = True
    never_auto_escalates: Literal[True] = True


class CaseLocationIntelligenceResponse(BaseModel):
    """Complete B04 M08 privacy-aware location intelligence projection."""

    model_config = ConfigDict(extra="forbid")

    grievance_id: str
    availability_status: LocationAvailabilityStatusLiteral
    unavailable_reason: str | None = None
    data_provenance: LocationDataProvenanceLiteral
    is_demo: bool
    record_version: int
    recorded_at: datetime | None = None
    updated_at: datetime | None = None
    can_current_user_edit_location: bool = False
    can_current_user_review_recurrence: bool = False
    external_geocoding_enabled: bool = False
    external_map_tiles_enabled: bool = False
    location_summary: IncidentLocationSummaryModel
    coordinates: IncidentCoordinateInfoModel
    nearby_incidents: NearbyIncidentsSummaryModel
    recurrence: LocationRecurrenceAssessmentModel


class CaseLocationUpdateRequest(BaseModel):
    """Authorized officer update for verified incident location or coordinates."""

    model_config = ConfigDict(extra="forbid")

    reported_location_label: str = Field(min_length=3, max_length=200)
    precise_location_label: str | None = Field(default=None, max_length=255)
    complainant_location_note: str | None = Field(default=None, max_length=200)
    is_same_as_incident_location: bool | None = None
    locality_or_ward: str | None = Field(default=None, max_length=120)
    city_or_tehsil: str | None = Field(default=None, max_length=120)
    postal_code: str | None = Field(default=None, max_length=24)
    is_online_only: bool = False
    jurisdiction_id: str | None = Field(default=None, max_length=64)
    jurisdiction_label: str | None = Field(default=None, max_length=160)
    station_or_unit_name: str | None = Field(default=None, max_length=160)
    jurisdiction_resolution_status: JurisdictionResolutionStatusLiteral = "MATCHED"
    cross_jurisdiction_note: str | None = Field(default=None, max_length=500)
    latitude: float | None = Field(default=None, ge=-90.0, le=90.0)
    longitude: float | None = Field(default=None, ge=-180.0, le=180.0)
    coordinate_precision: CoordinatePrecisionLiteral = "UNAVAILABLE"
    accuracy_radius_meters: float | None = Field(default=None, ge=0.0, le=100_000.0)
    location_source: LocationSourceLiteral = "OFFICER_VERIFIED"
    coordinate_source: LocationSourceLiteral = "NONE"
    verification_status: LocationVerificationStatusLiteral = "UNVERIFIED"
    incident_occurred_at: datetime | None = None
    reason: str = Field(min_length=5, max_length=500)
    expected_version: int = Field(ge=1)

    @model_validator(mode="after")
    def validate_request(self) -> "CaseLocationUpdateRequest":
        if (self.latitude is None) != (self.longitude is None):
            raise ValueError(
                "latitude and longitude must be supplied together or both omitted."
            )
        if self.latitude is not None and not math.isfinite(self.latitude):
            raise ValueError("latitude must be finite.")
        if self.longitude is not None and not math.isfinite(self.longitude):
            raise ValueError("longitude must be finite.")
        if self.accuracy_radius_meters is not None and not math.isfinite(
            self.accuracy_radius_meters
        ):
            raise ValueError("accuracy_radius_meters must be finite.")
        if self.is_online_only and self.latitude is not None:
            raise ValueError(
                "Online-only incidents cannot assert a physical occurrence point."
            )
        if self.latitude is None and self.coordinate_precision != "UNAVAILABLE":
            raise ValueError(
                "coordinate_precision must be 'UNAVAILABLE' when coordinates are omitted."
            )
        if self.latitude is not None and self.coordinate_precision == "UNAVAILABLE":
            raise ValueError(
                "coordinate_precision must specify precision when coordinates are provided."
            )
        return self


class CaseLocationUpdateResponse(BaseModel):
    """Response wrapper after authorized location update with timeline & audit trace."""

    model_config = ConfigDict(extra="forbid")

    location: CaseLocationIntelligenceResponse
    audit_event_id: str
    timeline_event_id: str


class LocationRecurrenceReviewRequest(BaseModel):
    """Explicit officer confirmation or dismissal linked to an exact assessment version."""

    model_config = ConfigDict(extra="forbid")

    decision: RecurrenceReviewDecisionLiteral
    assessment_id: str = Field(min_length=8, max_length=80)
    assessment_fingerprint: str = Field(min_length=16, max_length=64)
    source_location_version: int = Field(ge=1)
    radius_meters: int = Field(ge=500, le=25_000)
    time_window_days: int = Field(ge=1, le=365)
    time_basis: LocationTimeBasisLiteral = "INCIDENT_OCCURRED_AT"
    category_filter: str | None = Field(default=None, max_length=80)
    reason: str = Field(min_length=5, max_length=500)


class LocationRecurrenceReviewResponse(BaseModel):
    """Response after recording an officer recurrence review."""

    model_config = ConfigDict(extra="forbid")

    review: LocationRecurrenceReviewRecordModel
    location: CaseLocationIntelligenceResponse
    audit_event_id: str
    timeline_event_id: str
