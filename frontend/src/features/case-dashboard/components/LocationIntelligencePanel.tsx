import { Compass, MapPin, Radar, RefreshCw, ShieldAlert } from 'lucide-react';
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
import { formatCaseTimestamp } from './formatCaseDate';
import {
  formatDistanceMeters,
  validateCaseLocationIntelligencePayload,
  type NearbyIncidentItem,
} from './locationContracts';
import { LocationMapViewer } from './LocationMapViewer';

export interface LocationIntelligencePanelProps {
  detail: GrievanceDetail;
  canViewSensitiveFields: boolean;
  canMutate?: boolean;
  rawLocationIntelligence?: unknown;
  isLoading?: boolean;
  errorMessage?: string | null;
  selectedRadiusMeters?: number;
  onChangeRadiusMeters?: (radiusMeters: number) => void;
  onRetry?: () => void;
  onReviewRecurrence?: (decision: 'CONFIRMED_HOTSPOT' | 'DISMISSED_COINCIDENCE') => void;
  isReviewingRecurrence?: boolean;
  recurrenceFeedback?: string | null;
  recurrenceError?: string | null;
}

const RADIUS_OPTIONS = [1000, 3000, 5000, 10000] as const;

export function LocationIntelligencePanel({
  detail,
  canViewSensitiveFields,
  canMutate = false,
  rawLocationIntelligence = null,
  isLoading = false,
  errorMessage = null,
  selectedRadiusMeters = 5000,
  onChangeRadiusMeters,
  onRetry,
  onReviewRecurrence,
  isReviewingRecurrence = false,
  recurrenceFeedback = null,
  recurrenceError = null,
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

  const badgeLabel =
    payload.availability_status === 'AVAILABLE'
      ? `Provenance: ${payload.data_provenance}`
      : payload.availability_status === 'REDACTED'
        ? 'Redacted Server-Side'
        : payload.availability_status === 'AWAITING_CONTRACT'
          ? 'Awaiting Contract (B04)'
          : 'Unavailable';

  const coordinateValue =
    coords.latitude !== null && coords.longitude !== null ? (
      <span className="font-mono text-xs">
        {coords.latitude.toFixed(5)}, {coords.longitude.toFixed(5)} (EPSG:
        {coords.srid ?? 4326} · {coords.precision}
        {coords.accuracy_radius_meters !== null
          ? ` · ±${String(Math.round(coords.accuracy_radius_meters))}m`
          : ''}
        )
      </span>
    ) : coords.coordinates_visibility === 'REDACTED' ? (
      <span className="text-xs italic text-[var(--cipher-warning)]">
        Redacted — exact coordinates require sensitive clearance
      </span>
    ) : payload.availability_status === 'AWAITING_CONTRACT' ? (
      <span className="text-xs italic text-[var(--cipher-text-secondary)]">
        Unavailable — coordinates &amp; GIS index await B04 shared backend contract
      </span>
    ) : (
      <span className="text-xs italic text-[var(--cipher-text-secondary)]">
        Unavailable — coordinates not recorded for this case
      </span>
    );

  return (
    <div className="space-y-4">
      <InformationCard
        title="Location & Jurisdiction Context"
        description="Reported location, server-authorized coordinates, jurisdiction identification, and geospatial clustering (M08)"
        headerAction={
          <div className="flex flex-wrap items-center gap-2">
            <span className="inline-flex items-center gap-1 rounded-[var(--cipher-radius-xs)] border border-[var(--cipher-border-strong)] bg-[var(--cipher-surface-elevated)] px-2 py-0.5 text-[11px] font-medium text-[var(--cipher-text-secondary)]">
              <Compass className="h-3 w-3" aria-hidden="true" />
              {badgeLabel}
            </span>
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
            Strict privacy boundary: never fabricates coordinates, nearby incidents, or
            hotspot statistics; external tile servers are never queried with restricted
            locations.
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

          {/* M08-01, M08-02, M08-03 Metadata Grid */}
          <KeyValueList
            items={[
              {
                label: 'Reported Location (Coarse · M08-01)',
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
                ) : detail.is_restricted && !canViewSensitiveFields ? (
                  <span className="text-xs italic text-[var(--cipher-warning)]">
                    Redacted — precise address withheld without sensitive clearance
                  </span>
                ) : (
                  <span className="text-xs italic text-[var(--cipher-text-secondary)]">
                    Unavailable — coarse locality only
                  </span>
                ),
              },
              {
                label: 'Jurisdiction Identification (M08-03)',
                value: (
                  <span>
                    {loc.jurisdiction_label} ({loc.jurisdiction_id}) · Dept:{' '}
                    <span className="font-mono text-xs">{detail.department_id}</span> ·
                    Resolution:{' '}
                    <span className="font-medium">
                      {loc.jurisdiction_resolution_status}
                    </span>
                    {loc.station_or_unit_name ? ` · ${loc.station_or_unit_name}` : ''}
                  </span>
                ),
              },
              {
                label: 'Geographic Coordinates (M08-02)',
                value: coordinateValue,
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

          {/* M08-04 Interactive Map when applicable, else honest unavailable state */}
          {coords.map_eligible &&
          coords.latitude !== null &&
          coords.longitude !== null ? (
            <LocationMapViewer
              grievanceId={detail.grievance_id}
              caseReference={detail.case_reference}
              reportedLocationLabel={loc.reported_location_label}
              latitude={coords.latitude}
              longitude={coords.longitude}
              precision={coords.precision}
              accuracyRadiusMeters={coords.accuracy_radius_meters}
              searchRadiusMeters={nearby.search_radius_meters ?? selectedRadiusMeters}
              nearbyItems={nearby.items}
            />
          ) : (
            <UnavailableState
              title="Interactive Spatial Map (M08-04)"
              badgeText={
                coords.coordinates_visibility === 'REDACTED'
                  ? 'Redacted'
                  : payload.availability_status === 'AWAITING_CONTRACT'
                    ? 'Awaiting Contract (B04)'
                    : 'Unavailable'
              }
              reason={
                coords.coordinates_visibility === 'REDACTED'
                  ? 'Map rendering is withheld because exact coordinates are restricted under sensitive clearance rules.'
                  : (payload.unavailable_reason ??
                    'Interactive geospatial coordinate view renders only when verified WGS84 coordinates are available.')
              }
            />
          )}
        </div>
      </InformationCard>

      {/* M08-05 Nearby Related Incidents & M08-06 Location-Based Recurrence */}
      <ContentGrid columns={2}>
        <InformationCard
          title="Nearby Related Incidents (M08-05)"
          description="Authorized spatial radius lookup across accessible workspaces"
          headerAction={
            onChangeRadiusMeters ? (
              <div className="flex items-center gap-1.5 text-xs">
                <label
                  htmlFor={`radius-select-${detail.grievance_id}`}
                  className="text-[11px] font-medium text-[var(--cipher-text-secondary)]"
                >
                  Radius
                </label>
                <select
                  id={`radius-select-${detail.grievance_id}`}
                  value={selectedRadiusMeters}
                  onChange={(event) => {
                    onChangeRadiusMeters(Number(event.target.value));
                  }}
                  className="rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-border)] bg-[var(--cipher-surface)] px-2 py-1 text-xs text-[var(--cipher-text-primary)]"
                >
                  {RADIUS_OPTIONS.map((r) => (
                    <option key={r} value={r}>
                      {formatDistanceMeters(r)}
                    </option>
                  ))}
                </select>
              </div>
            ) : null
          }
        >
          <div className="space-y-3">
            {nearby.suppressed_restricted_count > 0 ? (
              <div
                role="status"
                className="flex items-start gap-2 rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-warning)]/40 bg-[var(--cipher-warning-subtle)]/50 px-3 py-2 text-xs text-[var(--cipher-text-primary)]"
              >
                <ShieldAlert
                  className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[var(--cipher-warning)]"
                  aria-hidden="true"
                />
                <span>
                  {nearby.suppressed_restricted_count} restricted case(s) within radius
                  withheld under RBAC/ABAC safeguarding policy.
                </span>
              </div>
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
                  'Nearby cross-case spatial search is unavailable without B04 spatial query authorization.'
                }
              />
            ) : nearby.items.length === 0 ? (
              <UnavailableState
                title="No Authorized Nearby Incidents Found"
                badgeText="0 Matches"
                reason={`No accessible incidents recorded within ${formatDistanceMeters(nearby.search_radius_meters ?? selectedRadiusMeters)}.`}
              />
            ) : (
              <ul className="space-y-2" aria-label="Authorized nearby related incidents">
                {nearby.items.map((item: NearbyIncidentItem) => (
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
                        {formatDistanceMeters(item.distance_meters)} · {item.priority}
                      </span>
                    </div>
                    <p className="mt-1 text-[var(--cipher-text-primary)]">
                      {item.domain_label} · {item.category_label}
                    </p>
                    <p className="mt-0.5 text-[11px] text-[var(--cipher-text-secondary)]">
                      {item.coarse_location_label} · {item.status} · Submitted{' '}
                      {formatCaseTimestamp(item.submitted_at).localDisplay} (
                      {item.match_basis})
                    </p>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </InformationCard>

        <InformationCard
          title="Location-Based Recurrence Detection (M08-06)"
          description="Spatial hotspot and repeat-incident signal requiring human review"
        >
          <div className="space-y-3">
            {recurrence.status === 'UNAVAILABLE' ||
            recurrence.status === 'INSUFFICIENT_DATA' ? (
              <UnavailableState
                title="Spatial Recurrence Assessment"
                badgeText={
                  recurrence.status === 'INSUFFICIENT_DATA'
                    ? 'Insufficient Data'
                    : 'Unavailable'
                }
                reason={
                  recurrence.unavailable_reason ??
                  'Spatial recurrence metrics require validated geocoded grievance history.'
                }
              />
            ) : recurrence.status === 'NONE_DETECTED' ? (
              <UnavailableState
                title="No Spatial Recurrence Cluster Detected"
                badgeText="None Detected"
                reason={
                  recurrence.unavailable_reason ??
                  'Checked authorized spatial history; no statistically grouped hotspot met cluster criteria.'
                }
              />
            ) : (
              <>
                <KeyValueList
                  items={[
                    {
                      label: 'Recurrence Signal Status',
                      value: (
                        <span className="inline-flex items-center gap-1.5 font-semibold">
                          <Radar
                            className="h-3.5 w-3.5 text-[var(--cipher-warning)]"
                            aria-hidden="true"
                          />
                          <span>
                            {recurrence.status} ({recurrence.officer_review_status})
                          </span>
                        </span>
                      ),
                    },
                    {
                      label: 'Cluster / Area Identifier',
                      value: recurrence.cluster_label ?? recurrence.cluster_id ?? 'N/A',
                    },
                    {
                      label: 'Matched Accessible Incidents',
                      value:
                        recurrence.matching_incident_count !== null
                          ? `${String(recurrence.matching_incident_count)} case(s)${recurrence.time_window_days ? ` in ${String(recurrence.time_window_days)}d` : ''}${recurrence.radius_meters ? ` within ${formatDistanceMeters(recurrence.radius_meters)}` : ''}`
                          : 'Unavailable',
                    },
                    {
                      label: 'Dominant Category / Basis',
                      value:
                        recurrence.dominant_category_label ??
                        recurrence.recurrence_basis ??
                        'Unspecified',
                    },
                    {
                      label: 'Confidence Calibration',
                      value: recurrence.confidence_calibration,
                    },
                  ]}
                />

                {canMutate && onReviewRecurrence ? (
                  <div className="flex flex-wrap items-center gap-2 pt-1">
                    <Button
                      type="button"
                      variant="primary"
                      size="sm"
                      disabled={isReviewingRecurrence}
                      onClick={() => {
                        onReviewRecurrence('CONFIRMED_HOTSPOT');
                      }}
                    >
                      Confirm Recurring Hotspot
                    </Button>
                    <Button
                      type="button"
                      variant="secondary"
                      size="sm"
                      disabled={isReviewingRecurrence}
                      onClick={() => {
                        onReviewRecurrence('DISMISSED_COINCIDENCE');
                      }}
                    >
                      Dismiss Coincidence
                    </Button>
                  </div>
                ) : (
                  <p className="text-[11px] text-[var(--cipher-text-secondary)]">
                    Human confirmation safeguard active: spatial clusters never trigger
                    automatic workflow or assignment mutations.
                  </p>
                )}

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
          </div>
        </InformationCard>
      </ContentGrid>
    </div>
  );
}
