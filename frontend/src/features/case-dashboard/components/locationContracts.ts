import type {
  CaseLocationIntelligenceApiResponse,
  CaseLocationUpdateRequestApi,
  GrievanceDetail,
  LocationRecurrenceReviewRequestApi,
  NearbyIncidentApiItem,
} from '@/shared/api';

export type LocationDataProvenance =
  'NONE' | 'DEMONSTRATION' | 'SYNTHETIC' | 'VERIFIED_REAL';

export type LocationAvailabilityStatus =
  'AVAILABLE' | 'UNAVAILABLE' | 'REDACTED' | 'PROVIDER_ERROR';

export type LocationVisibilityStatus =
  'VISIBLE' | 'COARSE_ONLY' | 'REDACTED' | 'UNAVAILABLE';

export type CoordinatePrecision =
  | 'EXACT_POINT'
  | 'APPROXIMATE_LOCALITY'
  | 'COARSE_GRID'
  | 'JURISDICTION_CENTROID'
  | 'UNAVAILABLE';

export type LocationSourceKind =
  | 'CITIZEN_REPORTED'
  | 'INTAKE_PARSED'
  | 'GEOCODER_VERIFIED'
  | 'OFFICER_VERIFIED'
  | 'NONE';

export type LocationVerificationStatus =
  'UNVERIFIED' | 'GEOCODER_SUGGESTED' | 'OFFICER_VERIFIED' | 'DISPUTED';

export type JurisdictionResolutionStatus =
  'MATCHED' | 'AMBIGUOUS' | 'CROSS_JURISDICTION' | 'UNRESOLVED';

export type NearbyIncidentsAccessStatus =
  'AUTHORIZED' | 'UNAUTHORIZED' | 'RESTRICTED_REDACTION' | 'UNAVAILABLE';

export type LocationTimeBasis = 'INCIDENT_OCCURRED_AT' | 'REGISTERED_AT';

export type RecurrenceDetectionStatus =
  | 'NONE_DETECTED'
  | 'RECURRENT_LOCATION_PATTERN'
  | 'CONFIRMED_HOTSPOT'
  | 'INSUFFICIENT_DATA'
  | 'UNAVAILABLE';

export type LocationIntelligenceFilterState = {
  radius_meters: number;
  time_window_days: number;
  time_basis: LocationTimeBasis;
  category_filter: string | null;
};

export type CaseLocationIntelligencePayload = CaseLocationIntelligenceApiResponse;
export type CaseLocationUpdatePayload = CaseLocationUpdateRequestApi;
export type LocationRecurrenceReviewPayload = LocationRecurrenceReviewRequestApi;
export type NearbyIncidentItem = NearbyIncidentApiItem;

export interface LocationValidationOptions {
  canViewSensitiveFields: boolean;
}

const VALID_AVAILABILITY = new Set<LocationAvailabilityStatus>([
  'AVAILABLE',
  'UNAVAILABLE',
  'REDACTED',
  'PROVIDER_ERROR',
]);

const VALID_VISIBILITY = new Set<LocationVisibilityStatus>([
  'VISIBLE',
  'COARSE_ONLY',
  'REDACTED',
  'UNAVAILABLE',
]);

const VALID_PRECISION = new Set<CoordinatePrecision>([
  'EXACT_POINT',
  'APPROXIMATE_LOCALITY',
  'COARSE_GRID',
  'JURISDICTION_CENTROID',
  'UNAVAILABLE',
]);

const VALID_SOURCES = new Set<LocationSourceKind>([
  'CITIZEN_REPORTED',
  'INTAKE_PARSED',
  'GEOCODER_VERIFIED',
  'OFFICER_VERIFIED',
  'NONE',
]);

const VALID_VERIFICATION = new Set<LocationVerificationStatus>([
  'UNVERIFIED',
  'GEOCODER_SUGGESTED',
  'OFFICER_VERIFIED',
  'DISPUTED',
]);

const VALID_JURISDICTION_STATUS = new Set<JurisdictionResolutionStatus>([
  'MATCHED',
  'AMBIGUOUS',
  'CROSS_JURISDICTION',
  'UNRESOLVED',
]);

const VALID_NEARBY_STATUS = new Set<NearbyIncidentsAccessStatus>([
  'AUTHORIZED',
  'UNAUTHORIZED',
  'RESTRICTED_REDACTION',
  'UNAVAILABLE',
]);

const VALID_RECURRENCE_STATUS = new Set<RecurrenceDetectionStatus>([
  'NONE_DETECTED',
  'RECURRENT_LOCATION_PATTERN',
  'CONFIRMED_HOTSPOT',
  'INSUFFICIENT_DATA',
  'UNAVAILABLE',
]);

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

function isSafeString(value: unknown): value is string {
  return typeof value === 'string' && value.trim().length > 0;
}

function isValidLatLng(lat: unknown, lng: unknown): lat is number {
  return (
    typeof lat === 'number' &&
    typeof lng === 'number' &&
    Number.isFinite(lat) &&
    Number.isFinite(lng) &&
    lat >= -90 &&
    lat <= 90 &&
    lng >= -180 &&
    lng <= 180
  );
}

function parseFiniteNonNegative(value: unknown): number | null {
  if (typeof value !== 'number' || !Number.isFinite(value) || value < 0) {
    return null;
  }
  return value;
}

export function formatDistanceMeters(meters: number | null | undefined): string {
  if (meters === null || meters === undefined || !Number.isFinite(meters) || meters < 0) {
    return 'Unknown distance';
  }
  if (meters < 1000) {
    return `${String(Math.round(meters))} m`;
  }
  return `${(meters / 1000).toFixed(2)} km`;
}

export function buildUnavailableLocationState(
  detail: GrievanceDetail,
  reason?: string,
): CaseLocationIntelligencePayload {
  return {
    grievance_id: detail.grievance_id,
    availability_status: 'UNAVAILABLE',
    unavailable_reason:
      reason ??
      'Persistent geospatial coordinates and spatial radius analysis are unavailable for this grievance.',
    data_provenance: detail.is_demo ? 'DEMONSTRATION' : 'NONE',
    is_demo: detail.is_demo,
    record_version: 1,
    recorded_at: null,
    updated_at: null,
    can_current_user_edit_location: false,
    can_current_user_review_recurrence: false,
    external_geocoding_enabled: false,
    external_map_tiles_enabled: false,
    location_summary: {
      reported_location_label: detail.incident_location_label,
      precise_location_label: null,
      complainant_location_note: null,
      is_same_as_incident_location: null,
      location_visibility: detail.is_restricted ? 'COARSE_ONLY' : 'UNAVAILABLE',
      location_source: 'CITIZEN_REPORTED',
      verification_status: 'UNVERIFIED',
      locality_or_ward: null,
      city_or_tehsil: null,
      postal_code: null,
      is_online_only: false,
      jurisdiction_id: detail.jurisdiction_id,
      jurisdiction_label: detail.jurisdiction_label,
      jurisdiction_type: null,
      station_or_unit_name: null,
      jurisdiction_resolution_status: 'MATCHED',
      cross_jurisdiction_note: null,
      incident_occurred_at: null,
      registered_at: detail.submitted_at,
    },
    coordinates: {
      latitude: null,
      longitude: null,
      srid: null,
      precision: 'UNAVAILABLE',
      accuracy_radius_meters: null,
      coordinates_visibility: detail.is_restricted ? 'REDACTED' : 'UNAVAILABLE',
      coordinate_source: 'NONE',
      verification_status: 'UNVERIFIED',
      map_eligible: false,
    },
    nearby_incidents: {
      access_status: detail.is_restricted ? 'RESTRICTED_REDACTION' : 'UNAVAILABLE',
      unavailable_reason: detail.is_restricted
        ? 'Nearby cross-case spatial queries are isolated for restricted safeguarding records.'
        : 'Nearby spatial query could not be completed.',
      search_radius_meters: null,
      time_window_days: null,
      time_basis: 'INCIDENT_OCCURRED_AT',
      category_filter: null,
      excluded_missing_timestamp_count: 0,
      items: [],
    },
    recurrence: {
      assessment_id: 'unavailable',
      assessment_fingerprint: 'unavailable',
      status: 'UNAVAILABLE',
      unavailable_reason:
        'Recurring-location pattern analysis requires valid accessible geospatial records.',
      pattern_label: null,
      matched_incident_count: null,
      min_required_count: 3,
      time_window_days: 30,
      time_basis: 'INCIDENT_OCCURRED_AT',
      radius_meters: 5000,
      category_filter: null,
      dominant_category_label: null,
      uncertain_matches_included: 0,
      recurrence_basis: null,
      policy_basis_note:
        'Configured thresholds do not represent validated government policy.',
      limitations: [],
      officer_review_status: 'NOT_REVIEWED',
      stale_review: false,
      stale_reason: null,
      latest_review: null,
      requires_human_confirmation: true,
      never_auto_escalates: true,
    },
  };
}

export function validateCaseLocationIntelligencePayload(
  raw: unknown,
  detail: GrievanceDetail,
  options: LocationValidationOptions,
): CaseLocationIntelligencePayload {
  if (raw === null || raw === undefined) {
    return buildUnavailableLocationState(detail);
  }
  if (!isRecord(raw) || raw.grievance_id !== detail.grievance_id) {
    return buildUnavailableLocationState(
      detail,
      'Location intelligence response failed schema verification and was isolated.',
    );
  }

  const availabilityStatus = VALID_AVAILABILITY.has(
    raw.availability_status as LocationAvailabilityStatus,
  )
    ? (raw.availability_status as LocationAvailabilityStatus)
    : 'UNAVAILABLE';

  const summaryRaw = isRecord(raw.location_summary) ? raw.location_summary : {};
  const rawLocVisibility = VALID_VISIBILITY.has(
    summaryRaw.location_visibility as LocationVisibilityStatus,
  )
    ? (summaryRaw.location_visibility as LocationVisibilityStatus)
    : 'COARSE_ONLY';

  const canExposeSensitive =
    options.canViewSensitiveFields &&
    rawLocVisibility === 'VISIBLE' &&
    availabilityStatus !== 'REDACTED';

  const coordsRaw = isRecord(raw.coordinates) ? raw.coordinates : {};
  const rawCoordVisibility = VALID_VISIBILITY.has(
    coordsRaw.coordinates_visibility as LocationVisibilityStatus,
  )
    ? (coordsRaw.coordinates_visibility as LocationVisibilityStatus)
    : 'UNAVAILABLE';

  const coordSource = VALID_SOURCES.has(coordsRaw.coordinate_source as LocationSourceKind)
    ? (coordsRaw.coordinate_source as LocationSourceKind)
    : 'NONE';

  const rawPrecision = VALID_PRECISION.has(coordsRaw.precision as CoordinatePrecision)
    ? (coordsRaw.precision as CoordinatePrecision)
    : 'UNAVAILABLE';

  const coordsVisible =
    availabilityStatus === 'AVAILABLE' &&
    (rawCoordVisibility === 'VISIBLE' ||
      (rawCoordVisibility === 'COARSE_ONLY' && !detail.is_restricted)) &&
    (!detail.is_restricted || options.canViewSensitiveFields) &&
    summaryRaw.is_online_only !== true;

  const hasValidPoint =
    coordsVisible &&
    isValidLatLng(coordsRaw.latitude, coordsRaw.longitude) &&
    !(coordsRaw.latitude === 0 && coordsRaw.longitude === 0 && coordSource === 'NONE');

  const nearbyRaw = isRecord(raw.nearby_incidents) ? raw.nearby_incidents : {};
  const nearbyAccessStatus = VALID_NEARBY_STATUS.has(
    nearbyRaw.access_status as NearbyIncidentsAccessStatus,
  )
    ? (nearbyRaw.access_status as NearbyIncidentsAccessStatus)
    : 'UNAVAILABLE';

  const validatedNearbyItems: NearbyIncidentItem[] = [];
  if (nearbyAccessStatus === 'AUTHORIZED' && Array.isArray(nearbyRaw.items)) {
    for (const entry of nearbyRaw.items) {
      if (
        !isRecord(entry) ||
        !isSafeString(entry.grievance_id) ||
        !isSafeString(entry.case_reference) ||
        !isSafeString(entry.domain_label) ||
        !isSafeString(entry.category_id) ||
        !isSafeString(entry.category_label) ||
        !isSafeString(entry.status) ||
        !isSafeString(entry.priority) ||
        !isSafeString(entry.coarse_location_label) ||
        !isSafeString(entry.registered_at)
      ) {
        continue;
      }
      const dist = parseFiniteNonNegative(entry.distance_meters);
      if (dist === null) continue;

      const candHasCoords =
        coordsVisible && isValidLatLng(entry.latitude, entry.longitude);
      const candPrecision = VALID_PRECISION.has(
        entry.coordinate_precision as CoordinatePrecision,
      )
        ? (entry.coordinate_precision as CoordinatePrecision)
        : 'COARSE_GRID';

      validatedNearbyItems.push({
        grievance_id: entry.grievance_id,
        case_reference: entry.case_reference,
        domain_label: entry.domain_label,
        category_id: entry.category_id,
        category_label: entry.category_label,
        status: entry.status,
        priority: entry.priority,
        distance_meters: dist,
        is_uncertain_distance_match: Boolean(entry.is_uncertain_distance_match),
        uncertainty_note: isSafeString(entry.uncertainty_note)
          ? entry.uncertainty_note
          : null,
        coarse_location_label: entry.coarse_location_label,
        coordinate_precision: candPrecision,
        latitude: candHasCoords ? (entry.latitude as number) : null,
        longitude: candHasCoords ? (entry.longitude as number) : null,
        incident_occurred_at: isSafeString(entry.incident_occurred_at)
          ? entry.incident_occurred_at
          : null,
        registered_at: entry.registered_at,
        match_basis:
          entry.match_basis === 'SPATIAL_AND_CATEGORY'
            ? 'SPATIAL_AND_CATEGORY'
            : 'SPATIAL_RADIUS',
        can_open_detail: Boolean(entry.can_open_detail),
      });
    }
  }

  const recurrenceRaw = isRecord(raw.recurrence) ? raw.recurrence : {};
  const recurrenceStatus = VALID_RECURRENCE_STATUS.has(
    recurrenceRaw.status as RecurrenceDetectionStatus,
  )
    ? (recurrenceRaw.status as RecurrenceDetectionStatus)
    : 'UNAVAILABLE';
  const effectiveRecurrenceStatus: RecurrenceDetectionStatus =
    availabilityStatus === 'REDACTED' ? 'UNAVAILABLE' : recurrenceStatus;

  const provenance =
    raw.data_provenance === 'DEMONSTRATION' ||
    raw.data_provenance === 'SYNTHETIC' ||
    raw.data_provenance === 'VERIFIED_REAL'
      ? raw.data_provenance
      : 'NONE';

  return {
    grievance_id: detail.grievance_id,
    availability_status: availabilityStatus,
    unavailable_reason: isSafeString(raw.unavailable_reason)
      ? raw.unavailable_reason
      : null,
    data_provenance: provenance,
    is_demo: Boolean(raw.is_demo ?? detail.is_demo),
    record_version:
      typeof raw.record_version === 'number' && Number.isFinite(raw.record_version)
        ? Math.max(1, Math.floor(raw.record_version))
        : 1,
    recorded_at: isSafeString(raw.recorded_at) ? raw.recorded_at : null,
    updated_at: isSafeString(raw.updated_at) ? raw.updated_at : null,
    can_current_user_edit_location: Boolean(raw.can_current_user_edit_location),
    can_current_user_review_recurrence: Boolean(raw.can_current_user_review_recurrence),
    external_geocoding_enabled: Boolean(raw.external_geocoding_enabled),
    external_map_tiles_enabled: Boolean(raw.external_map_tiles_enabled),
    location_summary: {
      reported_location_label: isSafeString(summaryRaw.reported_location_label)
        ? summaryRaw.reported_location_label
        : detail.incident_location_label,
      precise_location_label:
        canExposeSensitive && isSafeString(summaryRaw.precise_location_label)
          ? summaryRaw.precise_location_label
          : null,
      complainant_location_note:
        canExposeSensitive && isSafeString(summaryRaw.complainant_location_note)
          ? summaryRaw.complainant_location_note
          : null,
      is_same_as_incident_location:
        typeof summaryRaw.is_same_as_incident_location === 'boolean'
          ? summaryRaw.is_same_as_incident_location
          : null,
      location_visibility:
        !options.canViewSensitiveFields && rawLocVisibility === 'VISIBLE'
          ? 'COARSE_ONLY'
          : rawLocVisibility,
      location_source: VALID_SOURCES.has(summaryRaw.location_source as LocationSourceKind)
        ? (summaryRaw.location_source as LocationSourceKind)
        : 'CITIZEN_REPORTED',
      verification_status: VALID_VERIFICATION.has(
        summaryRaw.verification_status as LocationVerificationStatus,
      )
        ? (summaryRaw.verification_status as LocationVerificationStatus)
        : 'UNVERIFIED',
      locality_or_ward: isSafeString(summaryRaw.locality_or_ward)
        ? summaryRaw.locality_or_ward
        : null,
      city_or_tehsil: isSafeString(summaryRaw.city_or_tehsil)
        ? summaryRaw.city_or_tehsil
        : null,
      postal_code:
        canExposeSensitive && isSafeString(summaryRaw.postal_code)
          ? summaryRaw.postal_code
          : null,
      is_online_only: Boolean(summaryRaw.is_online_only),
      jurisdiction_id: isSafeString(summaryRaw.jurisdiction_id)
        ? summaryRaw.jurisdiction_id
        : detail.jurisdiction_id,
      jurisdiction_label: isSafeString(summaryRaw.jurisdiction_label)
        ? summaryRaw.jurisdiction_label
        : detail.jurisdiction_label,
      jurisdiction_type: isSafeString(summaryRaw.jurisdiction_type)
        ? summaryRaw.jurisdiction_type
        : null,
      station_or_unit_name: isSafeString(summaryRaw.station_or_unit_name)
        ? summaryRaw.station_or_unit_name
        : null,
      jurisdiction_resolution_status: VALID_JURISDICTION_STATUS.has(
        summaryRaw.jurisdiction_resolution_status as JurisdictionResolutionStatus,
      )
        ? (summaryRaw.jurisdiction_resolution_status as JurisdictionResolutionStatus)
        : 'MATCHED',
      cross_jurisdiction_note: isSafeString(summaryRaw.cross_jurisdiction_note)
        ? summaryRaw.cross_jurisdiction_note
        : null,
      incident_occurred_at: isSafeString(summaryRaw.incident_occurred_at)
        ? summaryRaw.incident_occurred_at
        : null,
      registered_at: isSafeString(summaryRaw.registered_at)
        ? summaryRaw.registered_at
        : detail.submitted_at,
    },
    coordinates: {
      latitude: hasValidPoint ? (coordsRaw.latitude as number) : null,
      longitude: hasValidPoint ? (coordsRaw.longitude as number) : null,
      srid: hasValidPoint ? 4326 : null,
      precision: hasValidPoint ? rawPrecision : 'UNAVAILABLE',
      accuracy_radius_meters: hasValidPoint
        ? parseFiniteNonNegative(coordsRaw.accuracy_radius_meters)
        : null,
      coordinates_visibility:
        !coordsVisible && rawCoordVisibility === 'VISIBLE'
          ? 'REDACTED'
          : rawCoordVisibility,
      coordinate_source: coordSource,
      verification_status: VALID_VERIFICATION.has(
        coordsRaw.verification_status as LocationVerificationStatus,
      )
        ? (coordsRaw.verification_status as LocationVerificationStatus)
        : 'UNVERIFIED',
      map_eligible: hasValidPoint,
    },
    nearby_incidents: {
      access_status: nearbyAccessStatus,
      unavailable_reason: isSafeString(nearbyRaw.unavailable_reason)
        ? nearbyRaw.unavailable_reason
        : null,
      search_radius_meters: parseFiniteNonNegative(nearbyRaw.search_radius_meters),
      time_window_days: parseFiniteNonNegative(nearbyRaw.time_window_days),
      time_basis:
        nearbyRaw.time_basis === 'REGISTERED_AT'
          ? 'REGISTERED_AT'
          : 'INCIDENT_OCCURRED_AT',
      category_filter: isSafeString(nearbyRaw.category_filter)
        ? nearbyRaw.category_filter
        : null,
      excluded_missing_timestamp_count: Math.max(
        0,
        Math.floor(
          parseFiniteNonNegative(nearbyRaw.excluded_missing_timestamp_count) ?? 0,
        ),
      ),
      items: validatedNearbyItems,
    },
    recurrence: {
      assessment_id: isSafeString(recurrenceRaw.assessment_id)
        ? recurrenceRaw.assessment_id
        : 'unavailable',
      assessment_fingerprint: isSafeString(recurrenceRaw.assessment_fingerprint)
        ? recurrenceRaw.assessment_fingerprint
        : 'unavailable',
      status: effectiveRecurrenceStatus,
      unavailable_reason: isSafeString(recurrenceRaw.unavailable_reason)
        ? recurrenceRaw.unavailable_reason
        : null,
      pattern_label:
        effectiveRecurrenceStatus === 'NONE_DETECTED' ||
        effectiveRecurrenceStatus === 'UNAVAILABLE'
          ? null
          : isSafeString(recurrenceRaw.pattern_label)
            ? recurrenceRaw.pattern_label
            : null,
      matched_incident_count:
        effectiveRecurrenceStatus === 'UNAVAILABLE' ||
        effectiveRecurrenceStatus === 'INSUFFICIENT_DATA'
          ? null
          : parseFiniteNonNegative(recurrenceRaw.matched_incident_count),
      min_required_count: Math.max(
        2,
        Math.floor(parseFiniteNonNegative(recurrenceRaw.min_required_count) ?? 3),
      ),
      time_window_days: Math.max(
        1,
        Math.floor(parseFiniteNonNegative(recurrenceRaw.time_window_days) ?? 30),
      ),
      time_basis:
        recurrenceRaw.time_basis === 'REGISTERED_AT'
          ? 'REGISTERED_AT'
          : 'INCIDENT_OCCURRED_AT',
      radius_meters: Math.max(
        100,
        Math.floor(parseFiniteNonNegative(recurrenceRaw.radius_meters) ?? 5000),
      ),
      category_filter: isSafeString(recurrenceRaw.category_filter)
        ? recurrenceRaw.category_filter
        : null,
      dominant_category_label:
        effectiveRecurrenceStatus === 'RECURRENT_LOCATION_PATTERN' ||
        effectiveRecurrenceStatus === 'CONFIRMED_HOTSPOT'
          ? isSafeString(recurrenceRaw.dominant_category_label)
            ? recurrenceRaw.dominant_category_label
            : null
          : null,
      uncertain_matches_included: Math.max(
        0,
        Math.floor(parseFiniteNonNegative(recurrenceRaw.uncertain_matches_included) ?? 0),
      ),
      recurrence_basis: isSafeString(recurrenceRaw.recurrence_basis)
        ? recurrenceRaw.recurrence_basis
        : null,
      policy_basis_note: isSafeString(recurrenceRaw.policy_basis_note)
        ? recurrenceRaw.policy_basis_note
        : 'Configured development thresholds do not represent validated government policy.',
      limitations: Array.isArray(recurrenceRaw.limitations)
        ? recurrenceRaw.limitations.filter(isSafeString)
        : [],
      officer_review_status:
        recurrenceRaw.officer_review_status === 'CONFIRMED_HOTSPOT' ||
        recurrenceRaw.officer_review_status === 'DISMISSED_COINCIDENCE'
          ? recurrenceRaw.officer_review_status
          : 'NOT_REVIEWED',
      stale_review: Boolean(recurrenceRaw.stale_review),
      stale_reason: isSafeString(recurrenceRaw.stale_reason)
        ? recurrenceRaw.stale_reason
        : null,
      latest_review:
        isRecord(recurrenceRaw.latest_review) &&
        isSafeString(recurrenceRaw.latest_review.review_id)
          ? (recurrenceRaw.latest_review as CaseLocationIntelligencePayload['recurrence']['latest_review'])
          : null,
      requires_human_confirmation: true,
      never_auto_escalates: true,
    },
  };
}
