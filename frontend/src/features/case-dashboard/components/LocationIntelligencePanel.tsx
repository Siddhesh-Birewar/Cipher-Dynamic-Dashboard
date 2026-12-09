import { useState, type SyntheticEvent } from 'react';
import { AlertTriangle, Compass, Edit3, MapPin, Radar, RefreshCw } from 'lucide-react';
import { Link } from 'react-router-dom';
import type { GrievanceDetail } from '@/shared/api';
import { InformationCard, KeyValueList } from '@/shared/components/data-display';
import {
  ErrorState,
  LoadingSkeleton,
  UnavailableState,
} from '@/shared/components/feedback';
import { ContentGrid } from '@/shared/components/layout';
import { Button } from '@/shared/components/ui';
import { EditorialDrawer } from '@/shared/components/editorial';
import {
  formatJurisdictionCodeHuman,
  humanizeLocationLabel,
} from '@/shared/utils/ds03-presentation';
import { formatCaseTimestamp } from './formatCaseDate';
import {
  type CaseLocationUpdatePayload,
  type CoordinatePrecision,
  formatDistanceMeters,
  type LocationIntelligenceFilterState,
  type LocationRecurrenceReviewPayload,
  type LocationTimeBasis,
  type LocationVerificationStatus,
  type NearbyIncidentItem,
  validateCaseLocationIntelligencePayload,
} from './locationContracts';
import { LocationMapViewer } from './LocationMapViewer';

export interface LocationIntelligencePanelProps {
  detail: GrievanceDetail;
  canViewSensitiveFields: boolean;
  canMutate?: boolean;
  rawLocationIntelligence?: unknown;
  isLoading?: boolean;
  errorMessage?: string | null;
  filters?: LocationIntelligenceFilterState;
  onChangeFilters?: (next: LocationIntelligenceFilterState) => void;
  onRetry?: () => void;
  onReviewRecurrence?: (payload: LocationRecurrenceReviewPayload) => void;
  isReviewingRecurrence?: boolean;
  recurrenceFeedback?: string | null;
  recurrenceError?: string | null;
  onUpdateLocation?: (payload: CaseLocationUpdatePayload) => void;
  isUpdatingLocation?: boolean;
  locationUpdateFeedback?: string | null;
  locationUpdateError?: string | null;
}

const RADIUS_OPTIONS = [1000, 3000, 5000, 10000, 25000] as const;
const WINDOW_OPTIONS = [7, 14, 30, 90, 365] as const;

export function LocationIntelligencePanel({
  detail,
  canViewSensitiveFields,
  canMutate = false,
  rawLocationIntelligence = null,
  isLoading = false,
  errorMessage = null,
  filters = {
    radius_meters: 5000,
    time_window_days: 30,
    time_basis: 'INCIDENT_OCCURRED_AT',
    category_filter: null,
  },
  onChangeFilters,
  onRetry,
  onReviewRecurrence,
  isReviewingRecurrence = false,
  recurrenceFeedback = null,
  recurrenceError = null,
  onUpdateLocation,
  isUpdatingLocation = false,
  locationUpdateFeedback = null,
  locationUpdateError = null,
}: LocationIntelligencePanelProps) {
  const payload = validateCaseLocationIntelligencePayload(
    rawLocationIntelligence,
    detail,
    { canViewSensitiveFields },
  );

  const {
    location_summary: loc,
    coordinates: coords,
    nearby_incidents: nearby,
    recurrence,
  } = payload;

  const canReviewPattern =
    canMutate &&
    payload.can_current_user_review_recurrence &&
    Boolean(onReviewRecurrence);
  const canEditLocation =
    canMutate && payload.can_current_user_edit_location && Boolean(onUpdateLocation);

  const scopeKey = `${detail.grievance_id}:${String(payload.record_version)}:${recurrence.assessment_id}`;
  const [reviewFormState, setReviewFormState] = useState<{
    scope: string;
    reason: string;
    localError: string | null;
  }>({
    scope: scopeKey,
    reason: '',
    localError: null,
  });

  const activeReviewState =
    reviewFormState.scope === scopeKey
      ? reviewFormState
      : { scope: scopeKey, reason: '', localError: null };

  const [editOpenScope, setEditOpenScope] = useState<string | null>(null);
  const isEditOpen = editOpenScope === scopeKey;

  const [editDraft, setEditDraft] = useState<{
    scope: string;
    reportedLabel: string;
    isOnlineOnly: boolean;
    latitudeText: string;
    longitudeText: string;
    precision: CoordinatePrecision;
    accuracyText: string;
    verificationStatus: LocationVerificationStatus;
    reason: string;
    localError: string | null;
  }>({
    scope: scopeKey,
    reportedLabel: loc.reported_location_label,
    isOnlineOnly: loc.is_online_only,
    latitudeText: coords.latitude !== null ? String(coords.latitude) : '',
    longitudeText: coords.longitude !== null ? String(coords.longitude) : '',
    precision: coords.precision,
    accuracyText:
      coords.accuracy_radius_meters !== null ? String(coords.accuracy_radius_meters) : '',
    verificationStatus: loc.verification_status,
    reason: '',
    localError: null,
  });

  const activeEdit =
    editDraft.scope === scopeKey
      ? editDraft
      : {
          scope: scopeKey,
          reportedLabel: loc.reported_location_label,
          isOnlineOnly: loc.is_online_only,
          latitudeText: coords.latitude !== null ? String(coords.latitude) : '',
          longitudeText: coords.longitude !== null ? String(coords.longitude) : '',
          precision: coords.precision,
          accuracyText:
            coords.accuracy_radius_meters !== null
              ? String(coords.accuracy_radius_meters)
              : '',
          verificationStatus: loc.verification_status,
          reason: '',
          localError: null,
        };

  const badgeLabel =
    payload.availability_status === 'AVAILABLE'
      ? `v${String(payload.record_version)} · ${loc.verification_status} (${payload.data_provenance})`
      : payload.availability_status === 'REDACTED'
        ? 'Redacted Server-Side'
        : `Unavailable · ${loc.is_online_only ? 'Online-Only' : 'No Coordinates'}`;

  const coordinateValue =
    typeof coords.latitude === 'number' && typeof coords.longitude === 'number' ? (
      <span className="font-mono text-xs">
        {coords.latitude.toFixed(5)}, {coords.longitude.toFixed(5)} (EPSG:
        {coords.srid ?? 4326} · {coords.precision} · {coords.coordinates_visibility}
        {typeof coords.accuracy_radius_meters === 'number'
          ? ` · ±${String(Math.round(coords.accuracy_radius_meters))}m`
          : ''}
        )
      </span>
    ) : coords.coordinates_visibility === 'REDACTED' ? (
      <span className="text-xs italic text-[var(--cipher-warning)]">
        Redacted — exact coordinates require sensitive clearance
      </span>
    ) : (
      <span className="text-xs italic text-[var(--cipher-text-secondary)]">
        {loc.is_online_only
          ? 'Unavailable — online-only cyber incident without physical coordinates'
          : 'Unavailable — physical coordinates not recorded for this case'}
      </span>
    );

  function handleSubmitReview(decision: 'CONFIRMED_HOTSPOT' | 'DISMISSED_COINCIDENCE') {
    const trimmed = activeReviewState.reason.trim();
    if (trimmed.length < 5) {
      setReviewFormState({
        ...activeReviewState,
        scope: scopeKey,
        localError: 'Provide an officer review reason of at least 5 characters.',
      });
      return;
    }
    setReviewFormState({ ...activeReviewState, scope: scopeKey, localError: null });
    onReviewRecurrence?.({
      decision,
      assessment_id: recurrence.assessment_id,
      assessment_fingerprint: recurrence.assessment_fingerprint,
      source_location_version: payload.record_version,
      radius_meters: recurrence.radius_meters,
      time_window_days: recurrence.time_window_days,
      time_basis: recurrence.time_basis,
      category_filter: recurrence.category_filter,
      reason: trimmed,
    });
  }

  function handleSaveLocation(event: SyntheticEvent) {
    event.preventDefault();
    if (!onUpdateLocation) return;
    const trimmedReason = activeEdit.reason.trim();
    if (trimmedReason.length < 5) {
      setEditDraft({
        ...activeEdit,
        scope: scopeKey,
        localError: 'Provide a reason of at least 5 characters for location audit.',
      });
      return;
    }

    const latTrim = activeEdit.latitudeText.trim();
    const lngTrim = activeEdit.longitudeText.trim();
    let latVal: number | null = null;
    let lngVal: number | null = null;
    if (!activeEdit.isOnlineOnly && (latTrim.length > 0 || lngTrim.length > 0)) {
      if (latTrim.length === 0 || lngTrim.length === 0) {
        setEditDraft({
          ...activeEdit,
          scope: scopeKey,
          localError: 'Provide both latitude and longitude together or leave both blank.',
        });
        return;
      }
      latVal = Number(latTrim);
      lngVal = Number(lngTrim);
      if (
        !Number.isFinite(latVal) ||
        !Number.isFinite(lngVal) ||
        latVal < -90 ||
        latVal > 90 ||
        lngVal < -180 ||
        lngVal > 180
      ) {
        setEditDraft({
          ...activeEdit,
          scope: scopeKey,
          localError: 'Coordinates must be finite WGS84 values ([-90,90], [-180,180]).',
        });
        return;
      }
    }

    const accTrim = activeEdit.accuracyText.trim();
    const accVal = accTrim.length > 0 ? Number(accTrim) : null;
    if (accVal !== null && (!Number.isFinite(accVal) || accVal < 0)) {
      setEditDraft({
        ...activeEdit,
        scope: scopeKey,
        localError: 'Accuracy radius must be a non-negative number in meters.',
      });
      return;
    }

    const resolvedPrecision: CoordinatePrecision =
      latVal === null
        ? 'UNAVAILABLE'
        : activeEdit.precision === 'UNAVAILABLE'
          ? 'APPROXIMATE_LOCALITY'
          : activeEdit.precision;

    setEditDraft({ ...activeEdit, scope: scopeKey, localError: null });
    onUpdateLocation({
      reported_location_label: activeEdit.reportedLabel.trim(),
      is_online_only: activeEdit.isOnlineOnly,
      latitude: latVal,
      longitude: lngVal,
      coordinate_precision: resolvedPrecision,
      accuracy_radius_meters: latVal === null ? null : accVal,
      location_source: 'OFFICER_VERIFIED',
      coordinate_source: latVal === null ? 'NONE' : 'OFFICER_VERIFIED',
      verification_status: activeEdit.verificationStatus,
      jurisdiction_resolution_status: loc.jurisdiction_resolution_status,
      reason: trimmedReason,
      expected_version: payload.record_version,
    });
  }

  return (
    <div className="space-y-4">
      <InformationCard
        title="Location & Jurisdiction Context"
        description="Privacy-aware incident location, separate complainant context, coordinates, and recurring pattern analysis"
        headerAction={
          <div className="flex flex-wrap items-center gap-2">
            <span className="inline-flex items-center gap-1 rounded-[var(--cipher-radius-xs)] border border-[var(--cipher-border-strong)] bg-[var(--cipher-surface-elevated)] px-2 py-0.5 text-[11px] font-medium text-[var(--cipher-text-secondary)]">
              <Compass className="h-3 w-3" aria-hidden="true" />
              {badgeLabel}
            </span>
            {canEditLocation ? (
              <Button
                type="button"
                variant="secondary"
                size="sm"
                onClick={() => {
                  setEditOpenScope(isEditOpen ? null : scopeKey);
                }}
              >
                <Edit3 className="h-3.5 w-3.5" aria-hidden="true" />
                {isEditOpen ? 'Close Edit' : 'Update Location'}
              </Button>
            ) : null}
            {onRetry ? (
              <Button
                type="button"
                variant="secondary"
                size="sm"
                onClick={onRetry}
                disabled={isLoading}
              >
                <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
                Refresh
              </Button>
            ) : null}
          </div>
        }
        footer={
          <span>
            External basemap tiles:{' '}
            <strong>{payload.external_map_tiles_enabled ? 'Enabled' : 'Disabled'}</strong>{' '}
            · External geocoding:{' '}
            <strong>{payload.external_geocoding_enabled ? 'Enabled' : 'Disabled'}</strong>{' '}
            · Never fabricates coordinates, nearby incidents, or hidden restricted counts.
          </span>
        }
      >
        <div className="space-y-4">
          {isLoading ? (
            <LoadingSkeleton lines={3} label="Loading authorized location intelligence" />
          ) : null}

          {errorMessage ? (
            <ErrorState
              title="Location Intelligence Service Error"
              description={errorMessage}
              onRetry={onRetry}
            />
          ) : null}

          {locationUpdateFeedback ? (
            <p role="status" className="text-xs text-[var(--cipher-success)]">
              {locationUpdateFeedback}
            </p>
          ) : null}
          {locationUpdateError ? (
            <p role="alert" className="text-xs text-[var(--cipher-critical)]">
              {locationUpdateError}
            </p>
          ) : null}

          {/* M08-01, M08-02, M08-03 Metadata Grid */}
          <KeyValueList
            items={[
              {
                label: 'Reported Location (Approximate)',
                value: (
                  <span className="inline-flex items-center gap-1.5">
                    <MapPin
                      className="h-3.5 w-3.5 shrink-0 text-[var(--cipher-info)]"
                      aria-hidden="true"
                    />
                    <span>
                      {loc.reported_location_label}
                      {loc.locality_or_ward ? ` · ${loc.locality_or_ward}` : ''}
                      {loc.city_or_tehsil ? `, ${loc.city_or_tehsil}` : ''}
                    </span>
                  </span>
                ),
              },
              {
                label: 'Authorized Street / Precise Point',
                value: loc.precise_location_label ? (
                  <span>
                    {loc.precise_location_label}
                    {loc.postal_code ? ` (${loc.postal_code})` : ''}
                  </span>
                ) : (
                  <span className="text-xs italic text-[var(--cipher-text-secondary)]">
                    {canViewSensitiveFields
                      ? 'Not recorded — coarse locality only'
                      : 'Withheld — exact street address requires sensitive clearance'}
                  </span>
                ),
              },
              {
                label: 'Complainant vs Incident Location Semantics',
                value: loc.complainant_location_note ? (
                  <span>{loc.complainant_location_note}</span>
                ) : loc.is_same_as_incident_location === false ? (
                  <span>
                    Complainant location recorded separately from incident occurrence
                    site.
                  </span>
                ) : (
                  <span className="text-xs italic text-[var(--cipher-text-secondary)]">
                    Not disclosed or masked under sensitive clearance policy
                  </span>
                ),
              },
              {
                label: 'Jurisdiction',
                value: (
                  <span>
                    {loc.jurisdiction_label ||
                      formatJurisdictionCodeHuman(loc.jurisdiction_id)}{' '}
                    ·{' '}
                    <span className="font-medium">
                      {humanizeLocationLabel(loc.jurisdiction_resolution_status)}
                    </span>
                    {loc.station_or_unit_name ? ` · ${loc.station_or_unit_name}` : ''}
                  </span>
                ),
              },
              {
                label: 'Geographic Coordinates',
                value: coordinateValue,
              },
              {
                label: 'Location Source & Verification',
                value: (
                  <span>
                    {humanizeLocationLabel(loc.location_source)} ·{' '}
                    <strong>{humanizeLocationLabel(loc.verification_status)}</strong>
                  </span>
                ),
              },
              {
                label: 'Incident Occurred Timestamp',
                value: loc.incident_occurred_at ? (
                  <time
                    dateTime={formatCaseTimestamp(loc.incident_occurred_at).utcIso}
                    title={formatCaseTimestamp(loc.incident_occurred_at).localDisplay}
                  >
                    {formatCaseTimestamp(loc.incident_occurred_at).conciseDisplay}
                  </time>
                ) : (
                  <span className="text-xs italic text-[var(--cipher-text-secondary)]">
                    Not recorded separately from registration time
                  </span>
                ),
              },
              {
                label: 'Grievance Registration Timestamp',
                value: (
                  <time
                    dateTime={formatCaseTimestamp(loc.registered_at).utcIso}
                    title={formatCaseTimestamp(loc.registered_at).localDisplay}
                  >
                    {formatCaseTimestamp(loc.registered_at).conciseDisplay}
                  </time>
                ),
              },
              ...(loc.cross_jurisdiction_note
                ? [
                    {
                      label: 'Cross-Jurisdiction Boundary Note',
                      value: loc.cross_jurisdiction_note,
                    },
                  ]
                : []),
            ]}
          />

          <details className="rounded-[var(--cipher-radius-xs)] border border-[var(--cipher-editorial-line)] bg-[var(--cipher-bg)] px-3 py-2 text-xs">
            <summary className="cursor-pointer select-none font-medium text-[var(--cipher-text-secondary)] hover:text-[var(--cipher-text-primary)]">
              Technical location details
            </summary>
            <dl className="mt-2 grid gap-2 font-mono text-[11px] text-[var(--cipher-text-secondary)] sm:grid-cols-2">
              <div>
                <dt className="text-[var(--cipher-text-muted)]">
                  Jurisdiction &amp; Dept
                </dt>
                <dd>
                  {loc.jurisdiction_id} · {detail.department_id}
                </dd>
              </div>
              <div>
                <dt className="text-[var(--cipher-text-muted)]">Coordinate Provenance</dt>
                <dd>
                  {loc.location_source} · {coords.coordinate_source} · EPSG:4326
                </dd>
              </div>
            </dl>
          </details>

          {/* Authorized Explicit Location Edit Drawer (strictly gated on can_edit_location) */}
          {canEditLocation ? (
            <EditorialDrawer
              open={isEditOpen}
              onOpenChange={(open) => {
                setEditOpenScope(open ? scopeKey : null);
              }}
              title={`Update Incident Location (v${String(payload.record_version)})`}
              description="Correct or verify geographic location details with mandatory audit justification."
            >
              <form
                onSubmit={handleSaveLocation}
                aria-label="Update verified incident location"
                className="space-y-3 text-xs"
              >
                <div className="grid gap-3 sm:grid-cols-2">
                  <label className="space-y-1">
                    <span className="block font-medium text-[var(--cipher-text-secondary)]">
                      Coarse Reported Location Label
                    </span>
                    <input
                      type="text"
                      value={activeEdit.reportedLabel}
                      onChange={(e) => {
                        setEditDraft({
                          ...activeEdit,
                          scope: scopeKey,
                          reportedLabel: e.target.value,
                        });
                      }}
                      className="w-full rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-border)] bg-[var(--cipher-surface)] px-2.5 py-1.5 text-xs text-[var(--cipher-text-primary)]"
                      required
                    />
                  </label>
                  <label className="space-y-1">
                    <span className="block font-medium text-[var(--cipher-text-secondary)]">
                      Verification Status
                    </span>
                    <select
                      value={activeEdit.verificationStatus}
                      onChange={(e) => {
                        setEditDraft({
                          ...activeEdit,
                          scope: scopeKey,
                          verificationStatus: e.target
                            .value as LocationVerificationStatus,
                        });
                      }}
                      className="w-full rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-border)] bg-[var(--cipher-surface)] px-2.5 py-1.5 text-xs text-[var(--cipher-text-primary)]"
                    >
                      <option value="UNVERIFIED">UNVERIFIED</option>
                      <option value="GEOCODER_SUGGESTED">GEOCODER_SUGGESTED</option>
                      <option value="OFFICER_VERIFIED">OFFICER_VERIFIED</option>
                      <option value="DISPUTED">DISPUTED</option>
                    </select>
                  </label>
                  <label className="space-y-1">
                    <span className="block font-medium text-[var(--cipher-text-secondary)]">
                      Latitude (WGS84)
                    </span>
                    <input
                      type="text"
                      disabled={activeEdit.isOnlineOnly}
                      value={activeEdit.latitudeText}
                      onChange={(e) => {
                        setEditDraft({
                          ...activeEdit,
                          scope: scopeKey,
                          latitudeText: e.target.value,
                        });
                      }}
                      placeholder="e.g. 19.07602"
                      className="w-full rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-border)] bg-[var(--cipher-surface)] px-2.5 py-1.5 font-mono text-xs text-[var(--cipher-text-primary)]"
                    />
                  </label>
                  <label className="space-y-1">
                    <span className="block font-medium text-[var(--cipher-text-secondary)]">
                      Longitude (WGS84)
                    </span>
                    <input
                      type="text"
                      disabled={activeEdit.isOnlineOnly}
                      value={activeEdit.longitudeText}
                      onChange={(e) => {
                        setEditDraft({
                          ...activeEdit,
                          scope: scopeKey,
                          longitudeText: e.target.value,
                        });
                      }}
                      placeholder="e.g. 72.87771"
                      className="w-full rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-border)] bg-[var(--cipher-surface)] px-2.5 py-1.5 font-mono text-xs text-[var(--cipher-text-primary)]"
                    />
                  </label>
                </div>
                <label className="inline-flex items-center gap-2 text-xs text-[var(--cipher-text-primary)]">
                  <input
                    type="checkbox"
                    checked={activeEdit.isOnlineOnly}
                    onChange={(e) => {
                      setEditDraft({
                        ...activeEdit,
                        scope: scopeKey,
                        isOnlineOnly: e.target.checked,
                      });
                    }}
                  />
                  Online-only incident (no physical occurrence coordinates)
                </label>
                <label className="block space-y-1">
                  <span className="block font-medium text-[var(--cipher-text-secondary)]">
                    Audit Reason (Required, min 5 chars)
                  </span>
                  <input
                    type="text"
                    value={activeEdit.reason}
                    onChange={(e) => {
                      setEditDraft({
                        ...activeEdit,
                        scope: scopeKey,
                        reason: e.target.value,
                      });
                    }}
                    placeholder="Describe verified location source or correction"
                    className="w-full rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-border)] bg-[var(--cipher-surface)] px-2.5 py-1.5 text-xs text-[var(--cipher-text-primary)]"
                  />
                </label>
                {activeEdit.localError ? (
                  <p role="alert" className="text-xs text-[var(--cipher-critical)]">
                    {activeEdit.localError}
                  </p>
                ) : null}
                <div className="flex items-center gap-2 pt-1">
                  <Button type="submit" size="sm" disabled={isUpdatingLocation}>
                    Save Location Update
                  </Button>
                </div>
              </form>
            </EditorialDrawer>
          ) : null}

          {/* M08-04 Interactive Map only when valid physical coordinates exist (E06) */}
          {coords.map_eligible &&
          typeof coords.latitude === 'number' &&
          typeof coords.longitude === 'number' ? (
            <LocationMapViewer
              grievanceId={detail.grievance_id}
              caseReference={detail.case_reference}
              reportedLocationLabel={loc.reported_location_label}
              latitude={coords.latitude}
              longitude={coords.longitude}
              precision={coords.precision}
              accuracyRadiusMeters={coords.accuracy_radius_meters}
              searchRadiusMeters={nearby.search_radius_meters ?? filters.radius_meters}
              nearbyItems={nearby.items ?? []}
            />
          ) : (
            <p
              role="status"
              className="rounded-[var(--cipher-radius-xs)] border border-[var(--cipher-editorial-line)] bg-[var(--cipher-bg)] px-3 py-2 text-xs text-[var(--cipher-text-secondary)]"
            >
              <strong>Map view omitted:</strong>{' '}
              {coords.coordinates_visibility === 'REDACTED'
                ? 'Exact coordinates are redacted under sensitive clearance rules.'
                : (payload.unavailable_reason ??
                  'No physical occurrence coordinates recorded (online-only or coarse area only).')}
            </p>
          )}
        </div>
      </InformationCard>

      {/* M08-05 Nearby Related Incidents & M08-06 Location-Based Recurrence (E06/E07) */}
      {(typeof coords.latitude === 'number' && typeof coords.longitude === 'number') ||
      (nearby.items ?? []).length > 0 ||
      (recurrence.status !== 'UNAVAILABLE' &&
        recurrence.status !== 'INSUFFICIENT_DATA') ? (
        <details className="rounded-[var(--cipher-radius-md)] border border-[var(--cipher-editorial-line)] bg-[var(--cipher-surface)] px-4 py-3">
          <summary className="cursor-pointer select-none text-sm font-semibold text-[var(--cipher-text-primary)]">
            Nearby incidents &amp; recurrence analysis (
            {String((nearby.items ?? []).length)} nearby)
          </summary>
          <div className="mt-3">
            <ContentGrid columns={2}>
              <InformationCard
                title="Nearby Related Incidents"
                description="Authorized bounding-box + Haversine lookup across accessible workspaces"
                headerAction={
                  onChangeFilters ? (
                    <div className="flex flex-wrap items-center gap-2 text-xs">
                      <label className="flex items-center gap-1">
                        <span className="text-[11px] text-[var(--cipher-text-secondary)]">
                          Radius
                        </span>
                        <select
                          aria-label="Filter nearby radius"
                          value={filters.radius_meters}
                          onChange={(e) => {
                            onChangeFilters({
                              ...filters,
                              radius_meters: Number(e.target.value),
                            });
                          }}
                          className="rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-border)] bg-[var(--cipher-surface)] px-2 py-1 text-xs text-[var(--cipher-text-primary)]"
                        >
                          {RADIUS_OPTIONS.map((r) => (
                            <option key={r} value={r}>
                              {formatDistanceMeters(r)}
                            </option>
                          ))}
                        </select>
                      </label>

                      <label className="flex items-center gap-1">
                        <span className="text-[11px] text-[var(--cipher-text-secondary)]">
                          Window
                        </span>
                        <select
                          aria-label="Filter time window"
                          value={filters.time_window_days}
                          onChange={(e) => {
                            onChangeFilters({
                              ...filters,
                              time_window_days: Number(e.target.value),
                            });
                          }}
                          className="rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-border)] bg-[var(--cipher-surface)] px-2 py-1 text-xs text-[var(--cipher-text-primary)]"
                        >
                          {WINDOW_OPTIONS.map((d) => (
                            <option key={d} value={d}>
                              {String(d)}d
                            </option>
                          ))}
                        </select>
                      </label>

                      <label className="flex items-center gap-1">
                        <span className="text-[11px] text-[var(--cipher-text-secondary)]">
                          Time
                        </span>
                        <select
                          aria-label="Filter time basis"
                          value={filters.time_basis}
                          onChange={(e) => {
                            onChangeFilters({
                              ...filters,
                              time_basis: e.target.value as LocationTimeBasis,
                            });
                          }}
                          className="rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-border)] bg-[var(--cipher-surface)] px-2 py-1 text-xs text-[var(--cipher-text-primary)]"
                        >
                          <option value="INCIDENT_OCCURRED_AT">Incident Time</option>
                          <option value="REGISTERED_AT">Registration Time</option>
                        </select>
                      </label>

                      <label className="flex items-center gap-1">
                        <span className="text-[11px] text-[var(--cipher-text-secondary)]">
                          Category
                        </span>
                        <select
                          aria-label="Filter category scope"
                          value={filters.category_filter ?? 'ALL'}
                          onChange={(e) => {
                            onChangeFilters({
                              ...filters,
                              category_filter:
                                e.target.value === 'ALL' ? null : e.target.value,
                            });
                          }}
                          className="rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-border)] bg-[var(--cipher-surface)] px-2 py-1 text-xs text-[var(--cipher-text-primary)]"
                        >
                          <option value="ALL">All Accessible</option>
                          <option value={detail.category_id}>Same Category</option>
                        </select>
                      </label>
                    </div>
                  ) : null
                }
              >
                <div className="space-y-3">
                  {nearby.excluded_missing_timestamp_count > 0 ? (
                    <p className="text-[11px] text-[var(--cipher-text-secondary)]">
                      Note: {String(nearby.excluded_missing_timestamp_count)} nearby
                      accessible case(s) omitted under{' '}
                      <code className="font-mono">{nearby.time_basis}</code> because
                      occurrence timestamps were absent.
                    </p>
                  ) : null}

                  {nearby.access_status !== 'AUTHORIZED' ? (
                    <UnavailableState
                      title="Authorized Nearby Incident Query"
                      badgeText={
                        nearby.access_status === 'RESTRICTED_REDACTION'
                          ? 'Restricted'
                          : nearby.access_status === 'UNAUTHORIZED'
                            ? 'Unauthorized'
                            : 'Unavailable'
                      }
                      reason={
                        nearby.unavailable_reason ??
                        'Nearby cross-case spatial search is unavailable.'
                      }
                    />
                  ) : (nearby.items ?? []).length === 0 ? (
                    <UnavailableState
                      title="No Authorized Nearby Incidents Found"
                      badgeText="0 Matches"
                      reason={`No accessible non-restricted incidents matched within ${formatDistanceMeters(nearby.search_radius_meters ?? filters.radius_meters)} and ${String(nearby.time_window_days ?? filters.time_window_days)}d.`}
                    />
                  ) : (
                    <ul
                      className="space-y-2"
                      aria-label="Authorized nearby related incidents"
                    >
                      {(nearby.items ?? []).map((item: NearbyIncidentItem) => (
                        <li
                          key={item.grievance_id}
                          className="rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-border)] bg-[var(--cipher-surface-elevated)]/50 p-2.5 text-xs"
                        >
                          <div className="flex flex-wrap items-center justify-between gap-2">
                            {item.can_open_detail ? (
                              <Link
                                to={`/dashboard/cases/${item.grievance_id}`}
                                className="font-mono font-semibold text-[var(--cipher-accent)] underline-offset-2 hover:underline"
                              >
                                {item.case_reference}
                              </Link>
                            ) : (
                              <span className="font-mono font-semibold text-[var(--cipher-text-primary)]">
                                {item.case_reference}
                              </span>
                            )}
                            <span className="rounded bg-[var(--cipher-surface)] px-1.5 py-0.5 font-mono text-[11px] text-[var(--cipher-text-secondary)]">
                              {formatDistanceMeters(item.distance_meters)} ·{' '}
                              {item.coordinate_precision} · {item.priority}
                            </span>
                          </div>
                          <p className="mt-1 text-[var(--cipher-text-primary)]">
                            {item.domain_label} · {item.category_label}
                          </p>
                          <p className="mt-0.5 text-[11px] text-[var(--cipher-text-secondary)]">
                            {item.coarse_location_label} · {item.status} · Registered{' '}
                            {formatCaseTimestamp(item.registered_at).localDisplay} (
                            {item.match_basis})
                          </p>
                          {item.is_uncertain_distance_match && item.uncertainty_note ? (
                            <p className="mt-1 text-[11px] text-[var(--cipher-warning)]">
                              Uncertain match: {item.uncertainty_note}
                            </p>
                          ) : null}
                        </li>
                      ))}
                    </ul>
                  )}
                </div>
              </InformationCard>

              <InformationCard
                title="Location-Based Recurrence Analysis"
                description="Descriptive recurring-location pattern detection requiring officer review"
              >
                <div className="space-y-3">
                  {recurrence.stale_review && recurrence.stale_reason ? (
                    <div
                      role="status"
                      className="flex items-start gap-2 rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-warning)]/40 bg-[var(--cipher-warning-subtle)]/50 px-3 py-2 text-xs text-[var(--cipher-text-primary)]"
                    >
                      <AlertTriangle
                        className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[var(--cipher-warning)]"
                        aria-hidden="true"
                      />
                      <span>{recurrence.stale_reason}</span>
                    </div>
                  ) : null}

                  {recurrence.status === 'UNAVAILABLE' ||
                  recurrence.status === 'INSUFFICIENT_DATA' ? (
                    <UnavailableState
                      title="Recurring Location Pattern Assessment"
                      badgeText={
                        recurrence.status === 'INSUFFICIENT_DATA'
                          ? 'Insufficient Data'
                          : 'Unavailable'
                      }
                      reason={
                        recurrence.unavailable_reason ??
                        'Recurring location analysis requires verified accessible coordinates.'
                      }
                    />
                  ) : recurrence.status === 'NONE_DETECTED' ? (
                    <UnavailableState
                      title="No Recurrent Location Pattern Detected"
                      badgeText="None Detected"
                      reason={
                        recurrence.unavailable_reason ??
                        'Observed authorized non-self case count did not meet configured minimum threshold.'
                      }
                    />
                  ) : (
                    <>
                      <KeyValueList
                        items={[
                          {
                            label: 'Descriptive Pattern Status',
                            value: (
                              <span className="inline-flex items-center gap-1.5 font-semibold">
                                <Radar
                                  className="h-3.5 w-3.5 text-[var(--cipher-warning)]"
                                  aria-hidden="true"
                                />
                                <span>
                                  {recurrence.status} · Review:{' '}
                                  {recurrence.officer_review_status}
                                </span>
                              </span>
                            ),
                          },
                          {
                            label: 'Pattern / Assessment ID',
                            value: (
                              <span>
                                {recurrence.pattern_label ?? 'Corridor Pattern'} (
                                <span className="font-mono text-xs">
                                  {recurrence.assessment_id}
                                </span>
                                )
                              </span>
                            ),
                          },
                          {
                            label: 'Matched Accessible Cases',
                            value: `${String(recurrence.matched_incident_count ?? 0)} case(s) (min ${String(recurrence.min_required_count)}) in ${String(recurrence.time_window_days)}d / ${formatDistanceMeters(recurrence.radius_meters)} (${recurrence.time_basis})`,
                          },
                          {
                            label: 'Dominant Category & Uncertainty',
                            value: `${recurrence.dominant_category_label ?? 'Mixed'} · ${String(recurrence.uncertain_matches_included)} approximate-uncertainty match(es)`,
                          },
                        ]}
                      />

                      {canReviewPattern ? (
                        <div className="space-y-2 rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-border)] bg-[var(--cipher-surface-elevated)]/40 p-2.5 text-xs">
                          <label className="block space-y-1">
                            <span className="block font-medium text-[var(--cipher-text-secondary)]">
                              Officer Review Reason (Required)
                            </span>
                            <input
                              type="text"
                              value={activeReviewState.reason}
                              onChange={(e) => {
                                setReviewFormState({
                                  ...activeReviewState,
                                  scope: scopeKey,
                                  reason: e.target.value,
                                });
                              }}
                              placeholder="Record verification rationale (never auto-escalates)"
                              className="w-full rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-border)] bg-[var(--cipher-surface)] px-2.5 py-1.5 text-xs text-[var(--cipher-text-primary)]"
                            />
                          </label>
                          {activeReviewState.localError ? (
                            <p
                              role="alert"
                              className="text-xs text-[var(--cipher-critical)]"
                            >
                              {activeReviewState.localError}
                            </p>
                          ) : null}
                          <div className="flex flex-wrap items-center gap-2">
                            <Button
                              type="button"
                              variant="primary"
                              size="sm"
                              disabled={isReviewingRecurrence}
                              onClick={() => {
                                handleSubmitReview('CONFIRMED_HOTSPOT');
                              }}
                            >
                              Confirm Recurring Pattern
                            </Button>
                            <Button
                              type="button"
                              variant="secondary"
                              size="sm"
                              disabled={isReviewingRecurrence}
                              onClick={() => {
                                handleSubmitReview('DISMISSED_COINCIDENCE');
                              }}
                            >
                              Dismiss Coincidence
                            </Button>
                          </div>
                        </div>
                      ) : null}

                      {recurrenceFeedback ? (
                        <p role="status" className="text-xs text-[var(--cipher-success)]">
                          {recurrenceFeedback}
                        </p>
                      ) : null}
                      {recurrenceError ? (
                        <p role="alert" className="text-xs text-[var(--cipher-critical)]">
                          {recurrenceError}
                        </p>
                      ) : null}
                    </>
                  )}

                  <div className="space-y-1 border-t border-[var(--cipher-border)] pt-2 text-[11px] text-[var(--cipher-text-secondary)]">
                    <p>{recurrence.policy_basis_note}</p>
                    {(recurrence.limitations ?? []).map((item) => (
                      <p key={item}>• {item}</p>
                    ))}
                  </div>
                </div>
              </InformationCard>
            </ContentGrid>
          </div>
        </details>
      ) : null}
    </div>
  );
}
