import hashlib
import math
from datetime import UTC, datetime, timedelta

from app.core.audit import InMemoryAuditLog
from app.core.authz import (
    authorize_case_read,
    authorize_location_mutation,
    authorize_location_recurrence_review,
    can_actor_access_grievance,
)
from app.core.config import Settings
from app.core.errors import AppError
from app.schemas.auth import AdministratorIdentity
from app.schemas.grievance import CaseTimelineEvent
from app.schemas.location import (
    CaseLocationIntelligenceResponse,
    CaseLocationUpdateRequest,
    CaseLocationUpdateResponse,
    CoordinatePrecisionLiteral,
    IncidentCoordinateInfoModel,
    IncidentLocationSummaryModel,
    LocationRecurrenceAssessmentModel,
    LocationRecurrenceReviewRecordModel,
    LocationRecurrenceReviewRequest,
    LocationRecurrenceReviewResponse,
    LocationTimeBasisLiteral,
    LocationVisibilityStatusLiteral,
    NearbyIncidentItemModel,
    NearbyIncidentsSummaryModel,
    RecurrenceDetectionStatusLiteral,
    RecurrenceReviewStatusLiteral,
)
from app.services.grievance_repo import (
    GrievanceRepository,
    StoredCaseLocationRecord,
    StoredGrievance,
    StoredLocationRecurrenceReview,
    VersionConflictError,
    build_location_review_id,
    build_timeline_event_id,
)

EARTH_RADIUS_METERS = 6_371_008.8
APPROXIMATE_PRECISIONS: set[CoordinatePrecisionLiteral] = {
    "APPROXIMATE_LOCALITY",
    "COARSE_GRID",
    "JURISDICTION_CENTROID",
}
POLICY_DISCLAIMER = (
    "Configured spatial radius, time-window, and minimum-count parameters are "
    "development defaults only; they do not represent validated government policy "
    "or predictive crime-risk scoring."
)
DEFAULT_LIMITATIONS = [
    (
        "Known duplicate clustering awaits B05 duplicate detection; "
        "counts reflect authorized non-self records."
    ),
    (
        "Fictional development fixtures provide relative spatial geometry only "
        "and do not measure real-world accuracy."
    ),
]


def haversine_distance_meters(
    lat1: float,
    lng1: float,
    lat2: float,
    lng2: float,
) -> float:
    """Compute great-circle distance in meters using the Haversine formula."""
    if lat1 == lat2 and lng1 == lng2:
        return 0.0
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lng2 - lng1)

    a = math.sin(d_phi / 2.0) ** 2 + (
        math.cos(phi1) * math.cos(phi2) * (math.sin(d_lambda / 2.0) ** 2)
    )
    a_clamped = min(1.0, max(0.0, a))
    c = 2.0 * math.atan2(math.sqrt(a_clamped), math.sqrt(1.0 - a_clamped))
    return EARTH_RADIUS_METERS * c


def compute_bounding_box(
    lat: float,
    lng: float,
    radius_meters: float,
) -> tuple[float, float, list[tuple[float, float]]]:
    """Compute latitude bounds and wraparound-safe longitude intervals for SQL prefiltering."""
    d_lat = math.degrees(radius_meters / EARTH_RADIUS_METERS)
    min_lat = max(-90.0, lat - d_lat)
    max_lat = min(90.0, lat + d_lat)

    cos_lat = math.cos(math.radians(lat))
    if max_lat >= 89.9 or min_lat <= -89.9 or cos_lat <= 1e-4:
        return min_lat, max_lat, [(-180.0, 180.0)]

    d_lng = math.degrees(radius_meters / (EARTH_RADIUS_METERS * cos_lat))
    if d_lng >= 180.0:
        return min_lat, max_lat, [(-180.0, 180.0)]

    raw_min = lng - d_lng
    raw_max = lng + d_lng
    if raw_min < -180.0:
        return min_lat, max_lat, [(-180.0, raw_max), (raw_min + 360.0, 180.0)]
    if raw_max > 180.0:
        return min_lat, max_lat, [(-180.0, raw_max - 360.0), (raw_min, 180.0)]
    return min_lat, max_lat, [(raw_min, raw_max)]


def _coarsen_point(
    lat: float,
    lng: float,
    precision: CoordinatePrecisionLiteral,
    accuracy_radius_meters: float | None,
) -> tuple[float, float, CoordinatePrecisionLiteral, float]:
    """Coarsen exact pinpoints for callers lacking sensitive field clearance."""
    if precision == "EXACT_POINT":
        return (
            round(lat, 2),
            round(lng, 2),
            "COARSE_GRID",
            max(accuracy_radius_meters or 0.0, 1200.0),
        )
    return (
        round(lat, 3),
        round(lng, 3),
        precision,
        max(accuracy_radius_meters or 0.0, 500.0),
    )


def _fallback_record_from_grievance(grievance: StoredGrievance) -> StoredCaseLocationRecord:
    return StoredCaseLocationRecord(
        grievance_id=grievance.grievance_id,
        reported_location_label=grievance.incident_location_label,
        precise_location_label=None,
        complainant_location_note=None,
        is_same_as_incident_location=None,
        locality_or_ward=None,
        city_or_tehsil=None,
        postal_code=None,
        is_online_only=False,
        jurisdiction_id=grievance.jurisdiction_id,
        jurisdiction_label=grievance.jurisdiction_label,
        jurisdiction_type=None,
        station_or_unit_name=None,
        jurisdiction_resolution_status="MATCHED",
        cross_jurisdiction_note=None,
        latitude=None,
        longitude=None,
        srid=4326,
        coordinate_precision="UNAVAILABLE",
        accuracy_radius_meters=None,
        location_source="CITIZEN_REPORTED",
        coordinate_source="NONE",
        verification_status="UNVERIFIED",
        incident_occurred_at=None,
        data_provenance="DEMONSTRATION" if grievance.is_demo else "NONE",
        is_demo=grievance.is_demo,
        updated_by_actor_id=None,
        updated_by_name=None,
        last_change_reason=None,
        recorded_at=grievance.submitted_at,
        updated_at=grievance.updated_at,
        record_version=1,
    )


class LocationService:
    """Privacy-aware geographic computation, filtering, and recurrence analysis service."""

    def __init__(
        self,
        *,
        repo: GrievanceRepository,
        audit_log: InMemoryAuditLog,
        settings: Settings,
        duplicate_store: object | None = None,
    ) -> None:
        self._repo = repo
        self._audit_log = audit_log
        self._settings = settings
        self._duplicate_store = duplicate_store

    def _compute_assessment_ids(
        self,
        *,
        grievance_id: str,
        location_version: int,
        radius_meters: int,
        time_window_days: int,
        time_basis: LocationTimeBasisLiteral,
        category_filter: str | None,
        cohort_tokens: list[str],
    ) -> tuple[str, str]:
        raw = "|".join(
            [
                grievance_id,
                str(location_version),
                str(radius_meters),
                str(time_window_days),
                time_basis,
                category_filter or "ALL",
                *sorted(cohort_tokens),
            ]
        )
        fingerprint = hashlib.sha256(raw.encode("utf-8")).hexdigest()
        return f"loc_asm_{fingerprint[:16]}", fingerprint

    def _build_location_response(
        self,
        *,
        actor: AdministratorIdentity,
        grievance: StoredGrievance,
        loc: StoredCaseLocationRecord,
        radius_meters: int,
        time_window_days: int,
        time_basis: LocationTimeBasisLiteral,
        category_filter: str | None,
    ) -> CaseLocationIntelligenceResponse:
        can_sensitive = bool(actor.permissions.can_view_sensitive_fields)
        can_edit_location = (
            bool(actor.permissions.can_update_status)
            and bool(actor.permissions.can_edit_location)
            and "ROLE_READONLY_AUDITOR" not in actor.roles
        )
        can_review_recurrence = (
            bool(actor.permissions.can_update_status)
            and bool(actor.permissions.can_review_location_recurrence)
            and "ROLE_READONLY_AUDITOR" not in actor.roles
        )

        # Fail closed on sensitive address & exact coords when caller lacks clearance.
        expose_exact = can_sensitive
        loc_visibility: LocationVisibilityStatusLiteral = (
            "VISIBLE" if expose_exact else "COARSE_ONLY"
        )

        precise_label = loc.precise_location_label if expose_exact else None
        complainant_note = loc.complainant_location_note if expose_exact else None
        postal = loc.postal_code if expose_exact else None

        if loc.latitude is None or loc.longitude is None or loc.is_online_only:
            coord_visibility: LocationVisibilityStatusLiteral = "UNAVAILABLE"
            proj_lat: float | None = None
            proj_lng: float | None = None
            proj_precision: CoordinatePrecisionLiteral = "UNAVAILABLE"
            proj_acc: float | None = None
            map_eligible = False
        elif expose_exact:
            coord_visibility = "VISIBLE"
            proj_lat = loc.latitude
            proj_lng = loc.longitude
            proj_precision = loc.coordinate_precision
            proj_acc = loc.accuracy_radius_meters
            map_eligible = True
        else:
            coord_visibility = "COARSE_ONLY"
            proj_lat, proj_lng, proj_precision, proj_acc = _coarsen_point(
                loc.latitude,
                loc.longitude,
                loc.coordinate_precision,
                loc.accuracy_radius_meters,
            )
            map_eligible = True

        loc_summary = IncidentLocationSummaryModel(
            reported_location_label=loc.reported_location_label,
            precise_location_label=precise_label,
            complainant_location_note=complainant_note,
            is_same_as_incident_location=loc.is_same_as_incident_location,
            location_visibility=loc_visibility,
            location_source=loc.location_source,
            verification_status=loc.verification_status,
            locality_or_ward=loc.locality_or_ward,
            city_or_tehsil=loc.city_or_tehsil,
            postal_code=postal,
            is_online_only=loc.is_online_only,
            jurisdiction_id=loc.jurisdiction_id,
            jurisdiction_label=loc.jurisdiction_label,
            jurisdiction_type=loc.jurisdiction_type,
            station_or_unit_name=loc.station_or_unit_name,
            jurisdiction_resolution_status=loc.jurisdiction_resolution_status,
            cross_jurisdiction_note=loc.cross_jurisdiction_note,
            incident_occurred_at=loc.incident_occurred_at,
            registered_at=grievance.submitted_at,
        )

        coords_model = IncidentCoordinateInfoModel(
            latitude=proj_lat,
            longitude=proj_lng,
            srid=4326 if proj_lat is not None else None,
            precision=proj_precision,
            accuracy_radius_meters=proj_acc,
            coordinates_visibility=coord_visibility,
            coordinate_source=loc.coordinate_source,
            verification_status=loc.verification_status,
            map_eligible=map_eligible,
        )

        anchor_ts = (
            loc.incident_occurred_at
            if time_basis == "INCIDENT_OCCURRED_AT"
            else grievance.submitted_at
        )

        nearby_items: list[NearbyIncidentItemModel] = []
        cohort_tokens: list[str] = []
        excluded_missing_ts = 0
        uncertain_count = 0

        if grievance.is_restricted:
            nearby_summary = NearbyIncidentsSummaryModel(
                access_status="RESTRICTED_REDACTION",
                unavailable_reason=(
                    "Cross-case spatial discovery is isolated for restricted safeguarding "
                    "records to protect survivor/minor confidentiality."
                ),
                search_radius_meters=radius_meters,
                time_window_days=time_window_days,
                time_basis=time_basis,
                category_filter=category_filter,
                items=[],
            )
            assessment_id, assessment_fp = self._compute_assessment_ids(
                grievance_id=grievance.grievance_id,
                location_version=loc.record_version,
                radius_meters=radius_meters,
                time_window_days=time_window_days,
                time_basis=time_basis,
                category_filter=category_filter,
                cohort_tokens=["RESTRICTED_ISOLATED"],
            )
            rec_status: RecurrenceDetectionStatusLiteral = "UNAVAILABLE"
            rec_reason: str | None = (
                "Spatial recurrence analysis is isolated for restricted safeguarding records."
            )
            pattern_label: str | None = None
            dominant_cat: str | None = None
            rec_basis: str | None = None
            matched_count_out: int | None = None
        elif loc.is_online_only or loc.latitude is None or loc.longitude is None:
            nearby_summary = NearbyIncidentsSummaryModel(
                access_status="UNAVAILABLE",
                unavailable_reason=(
                    (
                        "Online-only incident without physical coordinates; "
                        "nearby radius search is disabled."
                    )
                    if loc.is_online_only
                    else (
                        "Physical occurrence coordinates have not been recorded for this case."
                    )
                ),
                search_radius_meters=radius_meters,
                time_window_days=time_window_days,
                time_basis=time_basis,
                category_filter=category_filter,
                items=[],
            )
            assessment_id, assessment_fp = self._compute_assessment_ids(
                grievance_id=grievance.grievance_id,
                location_version=loc.record_version,
                radius_meters=radius_meters,
                time_window_days=time_window_days,
                time_basis=time_basis,
                category_filter=category_filter,
                cohort_tokens=["NO_PHYSICAL_COORDINATES"],
            )
            rec_status = "INSUFFICIENT_DATA"
            rec_reason = nearby_summary.unavailable_reason
            pattern_label = None
            dominant_cat = None
            rec_basis = None
            matched_count_out = None
        elif anchor_ts is None:
            nearby_summary = NearbyIncidentsSummaryModel(
                access_status="UNAVAILABLE",
                unavailable_reason=(
                    "Incident occurrence timestamp is absent for this grievance; switch time "
                    "basis to 'REGISTERED_AT' or record incident occurrence time."
                ),
                search_radius_meters=radius_meters,
                time_window_days=time_window_days,
                time_basis=time_basis,
                category_filter=category_filter,
                items=[],
            )
            assessment_id, assessment_fp = self._compute_assessment_ids(
                grievance_id=grievance.grievance_id,
                location_version=loc.record_version,
                radius_meters=radius_meters,
                time_window_days=time_window_days,
                time_basis=time_basis,
                category_filter=category_filter,
                cohort_tokens=["MISSING_INCIDENT_TIMESTAMP"],
            )
            rec_status = "INSUFFICIENT_DATA"
            rec_reason = nearby_summary.unavailable_reason
            pattern_label = None
            dominant_cat = None
            rec_basis = None
            matched_count_out = None
        else:
            # Expand bbox modestly for approximate candidates within uncertainty buffer.
            src_acc = loc.accuracy_radius_meters or 0.0
            bbox_radius = min(
                float(self._settings.location_max_radius_meters * 2),
                float(radius_meters) + src_acc + 2000.0,
            )
            min_lat, max_lat, lon_ranges = compute_bounding_box(
                loc.latitude, loc.longitude, bbox_radius
            )
            raw_candidates = self._repo.list_location_candidates_in_bbox(
                min_lat=min_lat,
                max_lat=max_lat,
                lon_ranges=lon_ranges,
                exclude_grievance_id=grievance.grievance_id,
            )

            window_delta = timedelta(days=time_window_days)
            category_counts: dict[str, int] = {}

            for cand_g, cand_loc in raw_candidates:
                # Strict access & safeguarding isolation BEFORE any count/distance check.
                if cand_g.is_restricted:
                    continue
                allowed, _ = can_actor_access_grievance(actor, cand_g)
                if not allowed:
                    continue
                if category_filter and cand_g.category_id != category_filter:
                    continue

                cand_ts = (
                    cand_loc.incident_occurred_at
                    if time_basis == "INCIDENT_OCCURRED_AT"
                    else cand_g.submitted_at
                )
                if cand_ts is None:
                    excluded_missing_ts += 1
                    continue
                if abs((cand_ts - anchor_ts).total_seconds()) > window_delta.total_seconds():
                    continue
                if cand_loc.latitude is None or cand_loc.longitude is None:
                    continue

                dist = haversine_distance_meters(
                    loc.latitude,
                    loc.longitude,
                    cand_loc.latitude,
                    cand_loc.longitude,
                )
                cand_acc = cand_loc.accuracy_radius_meters or 0.0
                combined_uncertainty = src_acc + cand_acc
                if dist > float(radius_meters) + combined_uncertainty:
                    continue

                is_uncertain = (
                    loc.coordinate_precision in APPROXIMATE_PRECISIONS
                    or cand_loc.coordinate_precision in APPROXIMATE_PRECISIONS
                    or dist > float(radius_meters)
                )
                uncertainty_note: str | None = None
                if is_uncertain:
                    uncertainty_note = (
                        f"Approximate geometry (±{round(combined_uncertainty)}m combined "
                        "uncertainty)"
                    )
                    uncertain_count += 1

                if expose_exact:
                    cand_lat = cand_loc.latitude
                    cand_lng = cand_loc.longitude
                    cand_precision = cand_loc.coordinate_precision
                else:
                    cand_lat, cand_lng, cand_precision, _ = _coarsen_point(
                        cand_loc.latitude,
                        cand_loc.longitude,
                        cand_loc.coordinate_precision,
                        cand_loc.accuracy_radius_meters,
                    )

                match_basis = (
                    "SPATIAL_AND_CATEGORY"
                    if cand_g.category_id == grievance.category_id
                    else "SPATIAL_RADIUS"
                )
                nearby_items.append(
                    NearbyIncidentItemModel(
                        grievance_id=cand_g.grievance_id,
                        case_reference=cand_g.case_reference,
                        domain_label=cand_g.domain_label,
                        category_id=cand_g.category_id,
                        category_label=cand_g.category_label,
                        status=cand_g.status,
                        priority=cand_g.priority,
                        distance_meters=round(dist, 1),
                        is_uncertain_distance_match=is_uncertain,
                        uncertainty_note=uncertainty_note,
                        coarse_location_label=cand_loc.reported_location_label,
                        coordinate_precision=cand_precision,
                        latitude=cand_lat,
                        longitude=cand_lng,
                        incident_occurred_at=cand_loc.incident_occurred_at,
                        registered_at=cand_g.submitted_at,
                        match_basis=match_basis,
                        can_open_detail=True,
                    )
                )
                category_counts[cand_g.category_label] = (
                    category_counts.get(cand_g.category_label, 0) + 1
                )
                cohort_tokens.append(
                    f"{cand_g.grievance_id}:v{cand_loc.record_version}:{round(dist, 1)}"
                )

            nearby_items.sort(key=lambda item: (item.distance_meters, item.grievance_id))
            nearby_summary = NearbyIncidentsSummaryModel(
                access_status="AUTHORIZED",
                unavailable_reason=None,
                search_radius_meters=radius_meters,
                time_window_days=time_window_days,
                time_basis=time_basis,
                category_filter=category_filter,
                excluded_missing_timestamp_count=excluded_missing_ts,
                items=nearby_items,
            )

            matched_count_out = len(nearby_items)
            if self._duplicate_store is not None and nearby_items:
                from app.services.duplicate_detection_provider import (
                    deduplicate_authorized_recurrence_incidents,
                )

                accessible_ids = {
                    grievance.grievance_id,
                    *(item.grievance_id for item in nearby_items),
                }
                confirmed_pairs = self._duplicate_store.get_confirmed_duplicate_pairs(  # type: ignore[attr-defined]
                    accessible_ids
                )
                if confirmed_pairs:
                    distinct_total, _raw_total, _cluster_map = (
                        deduplicate_authorized_recurrence_incidents(
                            active_grievance_id=grievance.grievance_id,
                            authorized_nearby_ids={item.grievance_id for item in nearby_items},
                            confirmed_duplicate_edges=confirmed_pairs,
                        )
                    )
                    matched_count_out = max(0, distinct_total - 1)
                    for low_id, high_id in sorted(confirmed_pairs):
                        cohort_tokens.append(f"dup:{low_id}<->{high_id}")

            assessment_id, assessment_fp = self._compute_assessment_ids(
                grievance_id=grievance.grievance_id,
                location_version=loc.record_version,
                radius_meters=radius_meters,
                time_window_days=time_window_days,
                time_basis=time_basis,
                category_filter=category_filter,
                cohort_tokens=cohort_tokens,
            )

            min_required = self._settings.location_recurrence_min_count
            if matched_count_out >= min_required:
                rec_status = "RECURRENT_LOCATION_PATTERN"
                dominant_cat = max(category_counts.items(), key=lambda kv: (kv[1], kv[0]))[0]
                pattern_label = f"{loc.reported_location_label} ({radius_meters} m corridor)"
                rec_basis = (
                    f"{matched_count_out} authorized non-self cases observed within "
                    f"{radius_meters}m and {time_window_days}d ({time_basis})."
                )
                rec_reason = None
            else:
                rec_status = "NONE_DETECTED"
                dominant_cat = None
                pattern_label = None
                rec_basis = (
                    f"{matched_count_out} accessible matching case(s) found; below "
                    f"configured minimum threshold ({min_required})."
                )
                rec_reason = rec_basis

        latest_review_row = self._repo.get_latest_recurrence_review(grievance.grievance_id)
        latest_review_model: LocationRecurrenceReviewRecordModel | None = None
        review_status: RecurrenceReviewStatusLiteral = "NOT_REVIEWED"
        stale_review = False
        stale_reason: str | None = None

        if latest_review_row is not None:
            latest_review_model = LocationRecurrenceReviewRecordModel(
                review_id=latest_review_row.review_id,
                grievance_id=latest_review_row.grievance_id,
                assessment_id=latest_review_row.assessment_id,
                assessment_fingerprint=latest_review_row.assessment_fingerprint,
                decision=latest_review_row.decision,
                radius_meters=latest_review_row.radius_meters,
                time_window_days=latest_review_row.time_window_days,
                time_basis=latest_review_row.time_basis,
                category_filter=latest_review_row.category_filter,
                source_location_version=latest_review_row.source_location_version,
                matched_incident_count=latest_review_row.matched_incident_count,
                reason=latest_review_row.reason,
                actor_id=latest_review_row.actor_id,
                actor_name=latest_review_row.actor_name,
                actor_role=latest_review_row.actor_role,
                reviewed_at=latest_review_row.reviewed_at,
            )
            if (
                latest_review_row.assessment_id == assessment_id
                and latest_review_row.assessment_fingerprint == assessment_fp
                and latest_review_row.source_location_version == loc.record_version
                and latest_review_row.radius_meters == radius_meters
                and latest_review_row.time_window_days == time_window_days
                and latest_review_row.time_basis == time_basis
                and latest_review_row.category_filter == category_filter
            ):
                review_status = latest_review_row.decision
                if (
                    rec_status == "RECURRENT_LOCATION_PATTERN"
                    and review_status == "CONFIRMED_HOTSPOT"
                ):
                    rec_status = "CONFIRMED_HOTSPOT"
            else:
                stale_review = True
                review_status = "NOT_REVIEWED"
                stale_reason = (
                    "Previous recurrence review is stale because location version, filters, "
                    "or accessible neighborhood records changed."
                )

        recurrence_model = LocationRecurrenceAssessmentModel(
            assessment_id=assessment_id,
            assessment_fingerprint=assessment_fp,
            status=rec_status,
            unavailable_reason=rec_reason,
            pattern_label=pattern_label,
            matched_incident_count=matched_count_out,
            min_required_count=self._settings.location_recurrence_min_count,
            time_window_days=time_window_days,
            time_basis=time_basis,
            radius_meters=radius_meters,
            category_filter=category_filter,
            dominant_category_label=dominant_cat,
            uncertain_matches_included=uncertain_count,
            recurrence_basis=rec_basis,
            policy_basis_note=POLICY_DISCLAIMER,
            limitations=list(DEFAULT_LIMITATIONS),
            officer_review_status=review_status,
            stale_review=stale_review,
            stale_reason=stale_reason,
            latest_review=latest_review_model,
            requires_human_confirmation=True,
            never_auto_escalates=True,
        )

        availability_status: str
        unavailable_reason: str | None = None
        if loc.is_online_only:
            availability_status = "UNAVAILABLE"
            unavailable_reason = (
                "Incident is flagged as online-only without physical occurrence coordinates."
            )
        elif loc.latitude is None or loc.longitude is None:
            availability_status = "UNAVAILABLE"
            unavailable_reason = (
                "Physical geographic coordinates have not been recorded for this grievance."
            )
        else:
            availability_status = "AVAILABLE"

        return CaseLocationIntelligenceResponse(
            grievance_id=grievance.grievance_id,
            availability_status=availability_status,  # type: ignore[arg-type]
            unavailable_reason=unavailable_reason,
            data_provenance=loc.data_provenance,
            is_demo=loc.is_demo,
            record_version=loc.record_version,
            recorded_at=loc.recorded_at,
            updated_at=loc.updated_at,
            can_current_user_edit_location=can_edit_location,
            can_current_user_review_recurrence=can_review_recurrence,
            external_geocoding_enabled=self._settings.external_geocoding_enabled,
            external_map_tiles_enabled=self._settings.external_map_tiles_enabled,
            location_summary=loc_summary,
            coordinates=coords_model,
            nearby_incidents=nearby_summary,
            recurrence=recurrence_model,
        )

    def _validate_query_filters(
        self,
        *,
        radius_meters: int | None,
        time_window_days: int | None,
        category_filter: str | None,
    ) -> tuple[int, int, str | None]:
        resolved_radius = (
            radius_meters
            if radius_meters is not None
            else self._settings.location_default_radius_meters
        )
        if not (
            self._settings.location_min_radius_meters
            <= resolved_radius
            <= self._settings.location_max_radius_meters
        ):
            raise AppError(
                status_code=400,
                code="INVALID_LOCATION_FILTER",
                title="Invalid Radius Filter",
                message=(
                    f"radius_meters must be between "
                    f"{self._settings.location_min_radius_meters} "
                    f"and {self._settings.location_max_radius_meters}."
                ),
            )

        resolved_window = (
            time_window_days
            if time_window_days is not None
            else self._settings.location_default_time_window_days
        )
        if not (1 <= resolved_window <= self._settings.location_max_time_window_days):
            raise AppError(
                status_code=400,
                code="INVALID_LOCATION_FILTER",
                title="Invalid Time Window Filter",
                message=(
                    f"time_window_days must be between 1 and "
                    f"{self._settings.location_max_time_window_days}."
                ),
            )

        normalized_category = category_filter.strip() if category_filter else None
        if normalized_category == "ALL" or normalized_category == "":
            normalized_category = None
        return resolved_radius, resolved_window, normalized_category

    def get_case_location_intelligence(
        self,
        *,
        actor: AdministratorIdentity,
        grievance_id: str,
        request_id: str,
        radius_meters: int | None = None,
        time_window_days: int | None = None,
        time_basis: LocationTimeBasisLiteral = "INCIDENT_OCCURRED_AT",
        category_filter: str | None = None,
    ) -> CaseLocationIntelligenceResponse:
        grievance = self._repo.get_by_id(grievance_id)
        if grievance is None:
            raise AppError(
                status_code=404,
                code="CASE_NOT_FOUND",
                title="Case Not Found",
                message=f"Grievance '{grievance_id}' was not found.",
            )
        authorize_case_read(
            actor=actor,
            grievance=grievance,
            audit_log=self._audit_log,
            request_id=request_id,
        )

        resolved_radius, resolved_window, resolved_cat = self._validate_query_filters(
            radius_meters=radius_meters,
            time_window_days=time_window_days,
            category_filter=category_filter,
        )

        loc = self._repo.get_location_record(grievance_id) or _fallback_record_from_grievance(
            grievance
        )
        response = self._build_location_response(
            actor=actor,
            grievance=grievance,
            loc=loc,
            radius_meters=resolved_radius,
            time_window_days=resolved_window,
            time_basis=time_basis,
            category_filter=resolved_cat,
        )
        self._audit_log.record(
            event_type="LOCATION_ACCESSED",
            actor_id=actor.actor_id,
            persona_id=actor.persona_id,
            target_resource=f"grievance:{grievance_id}:location",
            outcome="SUCCESS",
            reason_code="AUTHORIZED_LOCATION_VIEW",
            request_id=request_id,
        )
        return response

    def update_case_location(
        self,
        *,
        actor: AdministratorIdentity,
        grievance_id: str,
        payload: CaseLocationUpdateRequest,
        request_id: str,
    ) -> CaseLocationUpdateResponse:
        grievance = self._repo.get_by_id(grievance_id)
        if grievance is None:
            raise AppError(
                status_code=404,
                code="CASE_NOT_FOUND",
                title="Case Not Found",
                message=f"Grievance '{grievance_id}' was not found.",
            )
        authorize_location_mutation(
            actor=actor,
            grievance=grievance,
            audit_log=self._audit_log,
            request_id=request_id,
        )

        existing = self._repo.get_location_record(
            grievance_id
        ) or _fallback_record_from_grievance(grievance)

        # Geocoder output alone cannot self-promote without an officer source.
        effective_verification = payload.verification_status
        if (
            payload.coordinate_source == "GEOCODER_VERIFIED"
            and payload.location_source != "OFFICER_VERIFIED"
            and payload.verification_status == "OFFICER_VERIFIED"
        ):
            raise AppError(
                status_code=400,
                code="INVALID_VERIFICATION_SOURCE",
                title="Geocoder Output Cannot Self-Verify",
                message=(
                    "A geocoder coordinate source alone cannot be marked 'OFFICER_VERIFIED'; "
                    "use 'GEOCODER_SUGGESTED' or set location_source='OFFICER_VERIFIED'."
                ),
            )

        now = datetime.now(UTC)
        new_rec = StoredCaseLocationRecord(
            grievance_id=grievance_id,
            reported_location_label=payload.reported_location_label.strip(),
            precise_location_label=(
                payload.precise_location_label.strip()
                if payload.precise_location_label is not None
                else existing.precise_location_label
            ),
            complainant_location_note=(
                payload.complainant_location_note.strip()
                if payload.complainant_location_note is not None
                else existing.complainant_location_note
            ),
            is_same_as_incident_location=(
                payload.is_same_as_incident_location
                if payload.is_same_as_incident_location is not None
                else existing.is_same_as_incident_location
            ),
            locality_or_ward=(
                payload.locality_or_ward.strip()
                if payload.locality_or_ward is not None
                else existing.locality_or_ward
            ),
            city_or_tehsil=(
                payload.city_or_tehsil.strip()
                if payload.city_or_tehsil is not None
                else existing.city_or_tehsil
            ),
            postal_code=(
                payload.postal_code.strip()
                if payload.postal_code is not None
                else existing.postal_code
            ),
            is_online_only=payload.is_online_only,
            jurisdiction_id=(
                payload.jurisdiction_id.strip()
                if payload.jurisdiction_id
                else existing.jurisdiction_id
            ),
            jurisdiction_label=(
                payload.jurisdiction_label.strip()
                if payload.jurisdiction_label
                else existing.jurisdiction_label
            ),
            jurisdiction_type=existing.jurisdiction_type,
            station_or_unit_name=(
                payload.station_or_unit_name.strip()
                if payload.station_or_unit_name is not None
                else existing.station_or_unit_name
            ),
            jurisdiction_resolution_status=payload.jurisdiction_resolution_status,
            cross_jurisdiction_note=(
                payload.cross_jurisdiction_note.strip()
                if payload.cross_jurisdiction_note is not None
                else existing.cross_jurisdiction_note
            ),
            latitude=None if payload.is_online_only else payload.latitude,
            longitude=None if payload.is_online_only else payload.longitude,
            srid=4326,
            coordinate_precision=(
                "UNAVAILABLE" if payload.is_online_only else payload.coordinate_precision
            ),
            accuracy_radius_meters=(
                None if payload.is_online_only else payload.accuracy_radius_meters
            ),
            location_source=payload.location_source,
            coordinate_source="NONE" if payload.is_online_only else payload.coordinate_source,
            verification_status=effective_verification,
            incident_occurred_at=(
                payload.incident_occurred_at
                if payload.incident_occurred_at is not None
                else existing.incident_occurred_at
            ),
            data_provenance=(
                "VERIFIED_REAL" if not grievance.is_demo else existing.data_provenance
            ),
            is_demo=grievance.is_demo,
            updated_by_actor_id=actor.actor_id,
            updated_by_name=actor.display_name,
            last_change_reason=payload.reason.strip(),
            recorded_at=existing.recorded_at,
            updated_at=now,
            record_version=existing.record_version,
        )

        timeline_event = CaseTimelineEvent(
            event_id=build_timeline_event_id(),
            grievance_id=grievance_id,
            event_type="LOCATION_UPDATED",
            title="Incident Location Updated",
            description=(
                f"{actor.display_name} updated incident location metadata "
                f"({new_rec.coordinate_precision}, {new_rec.verification_status}). "
                f"Reason: {payload.reason.strip()}"
            ),
            actor_id=actor.actor_id,
            actor_name=actor.display_name,
            actor_role=actor.role_label,
            created_at=now,
            metadata={"verification_status": new_rec.verification_status},
        )
        audit_record = self._audit_log.build_entry(
            event_type="LOCATION_UPDATED",
            actor_id=actor.actor_id,
            persona_id=actor.persona_id,
            target_resource=f"grievance:{grievance_id}:location",
            outcome="SUCCESS",
            reason_code="OFFICER_LOCATION_UPDATED",
            request_id=request_id,
            created_at=now,
        )

        try:
            saved = self._repo.upsert_or_update_location_record(
                record=new_rec,
                expected_version=payload.expected_version,
                grievance_location_label=new_rec.reported_location_label,
                updated_at=now,
                timeline_event=timeline_event,
                audit_record=audit_record,
            )
        except VersionConflictError as exc:
            raise AppError(
                status_code=409,
                code="LOCATION_VERSION_CONFLICT",
                title="Location Record Modified",
                message=str(exc),
            ) from exc

        self._audit_log.append_committed_entry(audit_record)
        updated_grievance = self._repo.get_by_id(grievance_id) or grievance
        loc_resp = self._build_location_response(
            actor=actor,
            grievance=updated_grievance,
            loc=saved,
            radius_meters=self._settings.location_default_radius_meters,
            time_window_days=self._settings.location_default_time_window_days,
            time_basis="INCIDENT_OCCURRED_AT",
            category_filter=None,
        )
        return CaseLocationUpdateResponse(
            location=loc_resp,
            audit_event_id=audit_record.audit_id,
            timeline_event_id=timeline_event.event_id,
        )

    def review_location_recurrence(
        self,
        *,
        actor: AdministratorIdentity,
        grievance_id: str,
        payload: LocationRecurrenceReviewRequest,
        request_id: str,
    ) -> LocationRecurrenceReviewResponse:
        grievance = self._repo.get_by_id(grievance_id)
        if grievance is None:
            raise AppError(
                status_code=404,
                code="CASE_NOT_FOUND",
                title="Case Not Found",
                message=f"Grievance '{grievance_id}' was not found.",
            )
        authorize_location_recurrence_review(
            actor=actor,
            grievance=grievance,
            audit_log=self._audit_log,
            request_id=request_id,
        )

        resolved_radius, resolved_window, resolved_cat = self._validate_query_filters(
            radius_meters=payload.radius_meters,
            time_window_days=payload.time_window_days,
            category_filter=payload.category_filter,
        )
        loc = self._repo.get_location_record(grievance_id) or _fallback_record_from_grievance(
            grievance
        )
        current_view = self._build_location_response(
            actor=actor,
            grievance=grievance,
            loc=loc,
            radius_meters=resolved_radius,
            time_window_days=resolved_window,
            time_basis=payload.time_basis,
            category_filter=resolved_cat,
        )

        if current_view.recurrence.status in {
            "UNAVAILABLE",
            "INSUFFICIENT_DATA",
            "NONE_DETECTED",
        }:
            raise AppError(
                status_code=409,
                code="NO_ACTIVE_RECURRENCE_PATTERN",
                title="No Observed Recurring Pattern",
                message=(
                    "Confirming or dismissing requires an observed recurring-location "
                    "pattern under the active query parameters."
                ),
            )

        if (
            current_view.record_version != payload.source_location_version
            or current_view.recurrence.assessment_id != payload.assessment_id
            or current_view.recurrence.assessment_fingerprint != payload.assessment_fingerprint
        ):
            raise AppError(
                status_code=409,
                code="STALE_RECURRENCE_ASSESSMENT",
                title="Stale Recurrence Assessment",
                message=(
                    "Location records or accessible neighborhood cases changed since this "
                    "recurrence pattern was computed. Refresh before submitting review."
                ),
            )

        now = datetime.now(UTC)
        review_row = StoredLocationRecurrenceReview(
            review_id=build_location_review_id(),
            grievance_id=grievance_id,
            assessment_id=current_view.recurrence.assessment_id,
            assessment_fingerprint=current_view.recurrence.assessment_fingerprint,
            decision=payload.decision,
            radius_meters=resolved_radius,
            time_window_days=resolved_window,
            time_basis=payload.time_basis,
            category_filter=resolved_cat,
            source_location_version=current_view.record_version,
            matched_incident_count=current_view.recurrence.matched_incident_count or 0,
            reason=payload.reason.strip(),
            actor_id=actor.actor_id,
            actor_name=actor.display_name,
            actor_role=actor.role_label,
            reviewed_at=now,
            created_at=now,
        )
        timeline_event = CaseTimelineEvent(
            event_id=build_timeline_event_id(),
            grievance_id=grievance_id,
            event_type="LOCATION_RECURRENCE_REVIEWED",
            title="Recurring Location Pattern Reviewed",
            description=(
                f"{actor.display_name} recorded decision {payload.decision} for assessment "
                f"{current_view.recurrence.assessment_id}. Reason: {payload.reason.strip()}"
            ),
            actor_id=actor.actor_id,
            actor_name=actor.display_name,
            actor_role=actor.role_label,
            created_at=now,
            metadata={
                "decision": payload.decision,
                "assessment_id": current_view.recurrence.assessment_id,
            },
        )
        audit_record = self._audit_log.build_entry(
            event_type="LOCATION_RECURRENCE_REVIEWED",
            actor_id=actor.actor_id,
            persona_id=actor.persona_id,
            target_resource=f"grievance:{grievance_id}:location:recurrence-review",
            outcome="SUCCESS",
            reason_code=f"RECURRENCE_{payload.decision}",
            request_id=request_id,
            created_at=now,
        )
        saved_review = self._repo.create_recurrence_review(
            review=review_row,
            timeline_event=timeline_event,
            audit_record=audit_record,
        )
        self._audit_log.append_committed_entry(audit_record)

        refreshed = self._build_location_response(
            actor=actor,
            grievance=grievance,
            loc=loc,
            radius_meters=resolved_radius,
            time_window_days=resolved_window,
            time_basis=payload.time_basis,
            category_filter=resolved_cat,
        )
        review_model = LocationRecurrenceReviewRecordModel(
            review_id=saved_review.review_id,
            grievance_id=saved_review.grievance_id,
            assessment_id=saved_review.assessment_id,
            assessment_fingerprint=saved_review.assessment_fingerprint,
            decision=saved_review.decision,
            radius_meters=saved_review.radius_meters,
            time_window_days=saved_review.time_window_days,
            time_basis=saved_review.time_basis,
            category_filter=saved_review.category_filter,
            source_location_version=saved_review.source_location_version,
            matched_incident_count=saved_review.matched_incident_count,
            reason=saved_review.reason,
            actor_id=saved_review.actor_id,
            actor_name=saved_review.actor_name,
            actor_role=saved_review.actor_role,
            reviewed_at=saved_review.reviewed_at,
        )
        return LocationRecurrenceReviewResponse(
            review=review_model,
            location=refreshed,
            audit_event_id=audit_record.audit_id,
            timeline_event_id=timeline_event.event_id,
        )
