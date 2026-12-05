import type { GrievanceDetail } from '@/shared/api';

export type LocationDataProvenance =
  'NONE' | 'DEMONSTRATION' | 'SYNTHETIC' | 'VERIFIED_REAL';

export type LocationAvailabilityStatus =
  'AVAILABLE' | 'AWAITING_CONTRACT' | 'UNAVAILABLE' | 'REDACTED' | 'PROVIDER_ERROR';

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

export type JurisdictionResolutionStatus =
  'MATCHED' | 'AMBIGUOUS' | 'CROSS_JURISDICTION' | 'UNRESOLVED';

export type NearbyIncidentsAccessStatus =
  'AUTHORIZED' | 'UNAUTHORIZED' | 'RESTRICTED_REDACTION' | 'UNAVAILABLE';

export type RecurrenceDetectionStatus =
  | 'NONE_DETECTED'
  | 'POTENTIAL_CLUSTER'
  | 'CONFIRMED_HOTSPOT'
  | 'INSUFFICIENT_DATA'
  | 'UNAVAILABLE';

export interface IncidentLocationSummary {
  reported_location_label: string;
  precise_location_label: string | null;
  location_visibility: LocationVisibilityStatus;
  location_source: LocationSourceKind;
  locality_or_ward: string | null;
  city_or_tehsil: string | null;
  postal_code: string | null;
  jurisdiction_id: string;
  jurisdiction_label: string;
  jurisdiction_type: string | null;
  station_or_unit_name: string | null;
  jurisdiction_resolution_status: JurisdictionResolutionStatus;
  cross_jurisdiction_note: string | null;
}

export interface IncidentCoordinateInfo {
  latitude: number | null;
  longitude: number | null;
  srid: 4326 | null;
  precision: CoordinatePrecision;
  accuracy_radius_meters: number | null;
  coordinates_visibility: LocationVisibilityStatus;
  coordinate_source: LocationSourceKind;
  map_eligible: boolean;
}

export interface NearbyIncidentItem {
  grievance_id: string;
  case_reference: string;
  domain_label: string;
  category_label: string;
  status: string;
  priority: string;
  distance_meters: number;
  coarse_location_label: string;
  latitude: number | null;
  longitude: number | null;
  submitted_at: string;
  match_basis: 'SPATIAL_RADIUS' | 'SAME_LOCALITY' | 'SPATIAL_AND_CATEGORY';
  can_open_detail: boolean;
  is_restricted_summary: boolean;
}

export interface NearbyIncidentsSummary {
  access_status: NearbyIncidentsAccessStatus;
  unavailable_reason: string | null;
  search_radius_meters: number | null;
  suppressed_restricted_count: number;
  items: NearbyIncidentItem[];
}

export interface LocationRecurrenceAssessment {
  status: RecurrenceDetectionStatus;
  unavailable_reason: string | null;
  cluster_id: string | null;
  cluster_label: string | null;
  matching_incident_count: number | null;
  time_window_days: number | null;
  radius_meters: number | null;
  dominant_category_label: string | null;
  recurrence_basis: string | null;
  confidence_calibration: 'CALIBRATED' | 'UNCALIBRATED' | 'UNAVAILABLE';
  officer_review_status: 'NOT_REVIEWED' | 'CONFIRMED_HOTSPOT' | 'DISMISSED_COINCIDENCE';
  requires_human_confirmation: true;
}

export interface CaseLocationIntelligencePayload {
  grievance_id: string;
  availability_status: LocationAvailabilityStatus;
  unavailable_reason: string | null;
  data_provenance: LocationDataProvenance;
  is_demo: boolean;
  recorded_at: string | null;
  location_summary: IncidentLocationSummary;
  coordinates: IncidentCoordinateInfo;
  nearby_incidents: NearbyIncidentsSummary;
  recurrence: LocationRecurrenceAssessment;
}

export interface LocationValidationOptions {
  canViewSensitiveFields: boolean;
}

const VALID_AVAILABILITY = new Set<LocationAvailabilityStatus>([
  'AVAILABLE',
  'AWAITING_CONTRACT',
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
  'POTENTIAL_CLUSTER',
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

export function formatDistanceMeters(meters: number | null): string {
  if (meters === null || !Number.isFinite(meters) || meters < 0) {
    return 'Unknown distance';
  }
  if (meters < 1000) {
    return `${String(Math.round(meters))} m`;
  }
  return `${(meters / 1000).toFixed(2)} km`;
}

export function buildAwaitingLocationContractState(
  detail: GrievanceDetail,
  options?: { status?: LocationAvailabilityStatus; reason?: string },
): CaseLocationIntelligencePayload {
  const status = options?.status ?? 'AWAITING_CONTRACT';
  const defaultReason =
    status === 'UNAVAILABLE'
      ? 'Geospatial coordinates, interactive map, and spatial incident clustering remain unavailable pending backend verification.'
      : 'Coordinates, interactive GIS map, authorized nearby incident queries, and spatial recurrence detection await B04 shared contract approval and PostgreSQL persistence.';

  return {
    grievance_id: detail.grievance_id,
    availability_status: status,
    unavailable_reason: options?.reason ?? defaultReason,
    data_provenance: detail.is_demo ? 'DEMONSTRATION' : 'NONE',
    is_demo: detail.is_demo,
    recorded_at: null,
    location_summary: {
      reported_location_label: detail.incident_location_label,
      precise_location_label: null,
      location_visibility: detail.is_restricted ? 'COARSE_ONLY' : 'UNAVAILABLE',
      location_source: 'CITIZEN_REPORTED',
      locality_or_ward: null,
      city_or_tehsil: null,
      postal_code: null,
      jurisdiction_id: detail.jurisdiction_id,
      jurisdiction_label: detail.jurisdiction_label,
      jurisdiction_type: null,
      station_or_unit_name: null,
      jurisdiction_resolution_status: 'MATCHED',
      cross_jurisdiction_note: null,
    },
    coordinates: {
      latitude: null,
      longitude: null,
      srid: null,
      precision: 'UNAVAILABLE',
      accuracy_radius_meters: null,
      coordinates_visibility: detail.is_restricted ? 'REDACTED' : 'UNAVAILABLE',
      coordinate_source: 'NONE',
      map_eligible: false,
    },
    nearby_incidents: {
      access_status: detail.is_restricted ? 'RESTRICTED_REDACTION' : 'UNAVAILABLE',
      unavailable_reason: detail.is_restricted
        ? 'Nearby incident cross-case discovery is withheld for restricted safeguarding records.'
        : 'Authorized spatial radius queries await B04 shared backend endpoint approval.',
      search_radius_meters: null,
      suppressed_restricted_count: 0,
      items: [],
    },
    recurrence: {
      status: 'UNAVAILABLE',
      unavailable_reason:
        'Location-based recurring incident detection awaits verified spatial history and officer confirmation workflow.',
      cluster_id: null,
      cluster_label: null,
      matching_incident_count: null,
      time_window_days: null,
      radius_meters: null,
      dominant_category_label: null,
      recurrence_basis: null,
      confidence_calibration: 'UNAVAILABLE',
      officer_review_status: 'NOT_REVIEWED',
      requires_human_confirmation: true,
    },
  };
}

export function validateCaseLocationIntelligencePayload(
  raw: unknown,
  detail: GrievanceDetail,
  options: LocationValidationOptions,
): CaseLocationIntelligencePayload {
  if (raw === null || raw === undefined) {
    return buildAwaitingLocationContractState(detail);
  }
  if (!isRecord(raw) || raw.grievance_id !== detail.grievance_id) {
    return buildAwaitingLocationContractState(detail, {
      status: 'UNAVAILABLE',
      reason:
        'Location intelligence response failed schema verification and was isolated.',
    });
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

  // Fail-closed defense-in-depth redaction for restricted records or non-sensitive clearance.
  const canExposePrecise =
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

  const coordsVisibleToActor =
    availabilityStatus === 'AVAILABLE' &&
    (rawCoordVisibility === 'VISIBLE' ||
      (rawCoordVisibility === 'COARSE_ONLY' && !detail.is_restricted)) &&
    (!detail.is_restricted || options.canViewSensitiveFields);

  const hasValidPoint =
    coordsVisibleToActor &&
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
        !isSafeString(entry.category_label) ||
        !isSafeString(entry.status) ||
        !isSafeString(entry.priority) ||
        !isSafeString(entry.coarse_location_label) ||
        !isSafeString(entry.submitted_at)
      ) {
        continue;
      }
      const dist = parseFiniteNonNegative(entry.distance_meters);
      if (dist === null) continue;

      const entryHasCoords =
        coordsVisibleToActor &&
        !entry.is_restricted_summary &&
        isValidLatLng(entry.latitude, entry.longitude);

      validatedNearbyItems.push({
        grievance_id: entry.grievance_id,
        case_reference: entry.case_reference,
        domain_label: entry.domain_label,
        category_label: entry.category_label,
        status: entry.status,
        priority: entry.priority,
        distance_meters: dist,
        coarse_location_label: entry.coarse_location_label,
        latitude: entryHasCoords ? (entry.latitude as number) : null,
        longitude: entryHasCoords ? (entry.longitude as number) : null,
        submitted_at: entry.submitted_at,
        match_basis:
          entry.match_basis === 'SPATIAL_AND_CATEGORY' ||
          entry.match_basis === 'SAME_LOCALITY'
            ? entry.match_basis
            : 'SPATIAL_RADIUS',
        can_open_detail: Boolean(entry.can_open_detail) && !entry.is_restricted_summary,
        is_restricted_summary: Boolean(entry.is_restricted_summary),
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
    recorded_at: isSafeString(raw.recorded_at) ? raw.recorded_at : null,
    location_summary: {
      reported_location_label: isSafeString(summaryRaw.reported_location_label)
        ? summaryRaw.reported_location_label
        : detail.incident_location_label,
      precise_location_label:
        canExposePrecise && isSafeString(summaryRaw.precise_location_label)
          ? summaryRaw.precise_location_label
          : null,
      location_visibility:
        !options.canViewSensitiveFields && rawLocVisibility === 'VISIBLE'
          ? 'COARSE_ONLY'
          : rawLocVisibility,
      location_source: VALID_SOURCES.has(summaryRaw.location_source as LocationSourceKind)
        ? (summaryRaw.location_source as LocationSourceKind)
        : 'CITIZEN_REPORTED',
      locality_or_ward: isSafeString(summaryRaw.locality_or_ward)
        ? summaryRaw.locality_or_ward
        : null,
      city_or_tehsil: isSafeString(summaryRaw.city_or_tehsil)
        ? summaryRaw.city_or_tehsil
        : null,
      postal_code:
        canExposePrecise && isSafeString(summaryRaw.postal_code)
          ? summaryRaw.postal_code
          : null,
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
        !coordsVisibleToActor && rawCoordVisibility === 'VISIBLE'
          ? 'REDACTED'
          : rawCoordVisibility,
      coordinate_source: coordSource,
      map_eligible: hasValidPoint,
    },
    nearby_incidents: {
      access_status: nearbyAccessStatus,
      unavailable_reason: isSafeString(nearbyRaw.unavailable_reason)
        ? nearbyRaw.unavailable_reason
        : null,
      search_radius_meters: parseFiniteNonNegative(nearbyRaw.search_radius_meters),
      suppressed_restricted_count: Math.max(
        0,
        Math.floor(parseFiniteNonNegative(nearbyRaw.suppressed_restricted_count) ?? 0),
      ),
      items: validatedNearbyItems,
    },
    recurrence: {
      status: effectiveRecurrenceStatus,
      unavailable_reason: isSafeString(recurrenceRaw.unavailable_reason)
        ? recurrenceRaw.unavailable_reason
        : null,
      cluster_id:
        effectiveRecurrenceStatus === 'NONE_DETECTED' ||
        effectiveRecurrenceStatus === 'UNAVAILABLE'
          ? null
          : isSafeString(recurrenceRaw.cluster_id)
            ? recurrenceRaw.cluster_id
            : null,
      cluster_label:
        effectiveRecurrenceStatus === 'NONE_DETECTED' ||
        effectiveRecurrenceStatus === 'UNAVAILABLE'
          ? null
          : isSafeString(recurrenceRaw.cluster_label)
            ? recurrenceRaw.cluster_label
            : null,
      matching_incident_count:
        effectiveRecurrenceStatus === 'POTENTIAL_CLUSTER' ||
        effectiveRecurrenceStatus === 'CONFIRMED_HOTSPOT'
          ? parseFiniteNonNegative(recurrenceRaw.matching_incident_count)
          : null,
      time_window_days: parseFiniteNonNegative(recurrenceRaw.time_window_days),
      radius_meters: parseFiniteNonNegative(recurrenceRaw.radius_meters),
      dominant_category_label:
        effectiveRecurrenceStatus === 'POTENTIAL_CLUSTER' ||
        effectiveRecurrenceStatus === 'CONFIRMED_HOTSPOT'
          ? isSafeString(recurrenceRaw.dominant_category_label)
            ? recurrenceRaw.dominant_category_label
            : null
          : null,
      recurrence_basis: isSafeString(recurrenceRaw.recurrence_basis)
        ? recurrenceRaw.recurrence_basis
        : null,
      confidence_calibration:
        recurrenceRaw.confidence_calibration === 'CALIBRATED' ||
        recurrenceRaw.confidence_calibration === 'UNCALIBRATED'
          ? recurrenceRaw.confidence_calibration
          : 'UNAVAILABLE',
      officer_review_status:
        recurrenceRaw.officer_review_status === 'CONFIRMED_HOTSPOT' ||
        recurrenceRaw.officer_review_status === 'DISMISSED_COINCIDENCE'
          ? recurrenceRaw.officer_review_status
          : 'NOT_REVIEWED',
      requires_human_confirmation: true,
    },
  };
}
