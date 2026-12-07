import { useMemo, useState } from 'react';
import { LocateFixed, Minus, Plus, Radar } from 'lucide-react';
import { Button } from '@/shared/components/ui';
import {
  formatDistanceMeters,
  type CoordinatePrecision,
  type NearbyIncidentItem,
} from './locationContracts';

export interface LocationMapViewerProps {
  grievanceId: string;
  caseReference: string;
  reportedLocationLabel: string;
  latitude: number;
  longitude: number;
  precision: CoordinatePrecision;
  accuracyRadiusMeters?: number | null;
  searchRadiusMeters?: number | null;
  nearbyItems: NearbyIncidentItem[];
}

interface ProjectedMarker {
  id: string;
  label: string;
  sublabel: string;
  isPrimary: boolean;
  xPct: number;
  yPct: number;
  latitude: number;
  longitude: number;
  distanceLabel: string;
  uncertaintyNote?: string | null;
  priority?: string;
  status?: string;
}

const ZOOM_LEVELS = [0.5, 1, 1.5, 2.2, 3.2] as const;

export function LocationMapViewer({
  grievanceId,
  caseReference,
  reportedLocationLabel,
  latitude,
  longitude,
  precision,
  accuracyRadiusMeters = null,
  searchRadiusMeters = null,
  nearbyItems,
}: LocationMapViewerProps) {
  const scopeKey = `${grievanceId}:${latitude.toFixed(6)}:${longitude.toFixed(6)}`;
  const [viewState, setViewState] = useState<{
    scope: string;
    zoomIdx: number;
    panX: number;
    panY: number;
    showRadius: boolean;
    selectedMarkerId: string;
  }>({
    scope: scopeKey,
    zoomIdx: 1,
    panX: 0,
    panY: 0,
    showRadius: true,
    selectedMarkerId: grievanceId,
  });

  const activeState =
    viewState.scope === scopeKey
      ? viewState
      : {
          scope: scopeKey,
          zoomIdx: 1,
          panX: 0,
          panY: 0,
          showRadius: true,
          selectedMarkerId: grievanceId,
        };

  const zoomFactor = ZOOM_LEVELS[activeState.zoomIdx] ?? 1;

  // Tangent-plane meters approximation around primary WGS84 point.
  const projection = useMemo(() => {
    const cosLat = Math.max(0.2, Math.cos((latitude * Math.PI) / 180));
    const metersPerDegLat = 111_132;
    const metersPerDegLng = 111_320 * cosLat;

    const plottedNearby = nearbyItems.filter(
      (item): item is NearbyIncidentItem & { latitude: number; longitude: number } =>
        item.latitude !== null && item.longitude !== null,
    );

    let maxExtentMeters = Math.max(
      searchRadiusMeters ?? 0,
      accuracyRadiusMeters ?? 0,
      1500,
    );
    for (const item of plottedNearby) {
      const dx = Math.abs((item.longitude - longitude) * metersPerDegLng);
      const dy = Math.abs((item.latitude - latitude) * metersPerDegLat);
      maxExtentMeters = Math.max(maxExtentMeters, dx * 1.35, dy * 1.35);
    }

    const halfSpanMeters = maxExtentMeters / zoomFactor;
    const toPct = (lat: number, lng: number) => {
      const dx = (lng - longitude) * metersPerDegLng;
      const dy = (lat - latitude) * metersPerDegLat;
      const xPct = 50 + (dx / (halfSpanMeters * 2)) * 100 + activeState.panX;
      const yPct = 50 - (dy / (halfSpanMeters * 2)) * 100 + activeState.panY;
      return { xPct, yPct };
    };

    const primaryPos = toPct(latitude, longitude);
    const primaryMarker: ProjectedMarker = {
      id: grievanceId,
      label: caseReference,
      sublabel: reportedLocationLabel,
      isPrimary: true,
      xPct: primaryPos.xPct,
      yPct: primaryPos.yPct,
      latitude,
      longitude,
      distanceLabel: 'Primary Incident Origin',
    };
    const markers: ProjectedMarker[] = [
      primaryMarker,
      ...plottedNearby.map((item) => {
        const pos = toPct(item.latitude, item.longitude);
        return {
          id: item.grievance_id,
          label: item.case_reference,
          sublabel: `${item.category_label} · ${item.coarse_location_label}`,
          isPrimary: false,
          xPct: pos.xPct,
          yPct: pos.yPct,
          latitude: item.latitude,
          longitude: item.longitude,
          distanceLabel: formatDistanceMeters(item.distance_meters),
          uncertaintyNote: item.is_uncertain_distance_match
            ? item.uncertainty_note
            : null,
          priority: item.priority,
          status: item.status,
        };
      }),
    ];

    const effectiveRadiusMeters = searchRadiusMeters ?? accuracyRadiusMeters ?? null;
    const radiusPct =
      effectiveRadiusMeters !== null && effectiveRadiusMeters > 0
        ? Math.min(48, (effectiveRadiusMeters / (halfSpanMeters * 2)) * 100)
        : null;

    return {
      primaryMarker,
      markers,
      halfSpanMeters,
      radiusPct,
      effectiveRadiusMeters,
      primaryPos,
    };
  }, [
    accuracyRadiusMeters,
    activeState.panX,
    activeState.panY,
    caseReference,
    grievanceId,
    latitude,
    longitude,
    nearbyItems,
    reportedLocationLabel,
    searchRadiusMeters,
    zoomFactor,
  ]);

  const selectedMarker: ProjectedMarker =
    projection.markers.find((m) => m.id === activeState.selectedMarkerId) ??
    projection.primaryMarker;

  const updateView = (patch: Partial<typeof activeState>) => {
    setViewState({ ...activeState, ...patch, scope: scopeKey });
  };

  return (
    <div
      className="space-y-3 rounded-[var(--cipher-radius-md)] border border-[var(--cipher-border)] bg-[var(--cipher-surface-elevated)]/60 p-3"
      data-testid="location-interactive-map"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <p className="text-xs font-semibold text-[var(--cipher-text-primary)]">
            Coordinate &amp; Radius Visualization Plot (M08-04)
          </p>
          <p className="text-[11px] text-[var(--cipher-text-secondary)]">
            Relative WGS84 / EPSG:4326 plot only (not a street-level basemap) · External
            map tiles disabled · Precision: {precision}
          </p>
        </div>

        <div
          className="flex flex-wrap items-center gap-1"
          role="group"
          aria-label="Map viewport controls"
        >
          <Button
            type="button"
            variant="secondary"
            size="sm"
            aria-label="Zoom out map"
            disabled={activeState.zoomIdx <= 0}
            onClick={() => {
              updateView({ zoomIdx: Math.max(0, activeState.zoomIdx - 1) });
            }}
          >
            <Minus className="h-3.5 w-3.5" aria-hidden="true" />
          </Button>
          <Button
            type="button"
            variant="secondary"
            size="sm"
            aria-label="Zoom in map"
            disabled={activeState.zoomIdx >= ZOOM_LEVELS.length - 1}
            onClick={() => {
              updateView({
                zoomIdx: Math.min(ZOOM_LEVELS.length - 1, activeState.zoomIdx + 1),
              });
            }}
          >
            <Plus className="h-3.5 w-3.5" aria-hidden="true" />
          </Button>
          <Button
            type="button"
            variant="secondary"
            size="sm"
            aria-label="Reset map center"
            onClick={() => {
              updateView({ zoomIdx: 1, panX: 0, panY: 0 });
            }}
          >
            <LocateFixed className="h-3.5 w-3.5" aria-hidden="true" />
            Reset
          </Button>
          {projection.effectiveRadiusMeters !== null ? (
            <Button
              type="button"
              variant={activeState.showRadius ? 'primary' : 'secondary'}
              size="sm"
              aria-pressed={activeState.showRadius}
              onClick={() => {
                updateView({ showRadius: !activeState.showRadius });
              }}
            >
              <Radar className="h-3.5 w-3.5" aria-hidden="true" />
              {activeState.showRadius ? 'Radius On' : 'Radius Off'}
            </Button>
          ) : null}
        </div>
      </div>

      {/* Interactive coordinate canvas with keyboard pan nudges */}
      <div
        role="region"
        aria-label={`Interactive spatial coordinate plot centered at ${latitude.toFixed(4)}, ${longitude.toFixed(4)}`}
        className="relative h-64 w-full overflow-hidden rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-border)] bg-[var(--cipher-surface)]"
      >
        <svg
          aria-hidden="true"
          viewBox="0 0 600 300"
          preserveAspectRatio="none"
          className="h-full w-full"
        >
          {/* Coordinate graticule grid */}
          {[20, 40, 60, 80].map((pct) => (
            <g key={pct} stroke="currentColor" strokeOpacity="0.1" strokeWidth="1">
              <line x1={(pct / 100) * 600} y1="0" x2={(pct / 100) * 600} y2="300" />
              <line x1="0" y1={(pct / 100) * 300} x2="600" y2={(pct / 100) * 300} />
            </g>
          ))}
          {activeState.showRadius && projection.radiusPct !== null ? (
            <circle
              cx={(projection.primaryPos.xPct / 100) * 600}
              cy={(projection.primaryPos.yPct / 100) * 300}
              r={(projection.radiusPct / 100) * 300}
              fill="currentColor"
              fillOpacity="0.06"
              stroke="currentColor"
              strokeOpacity="0.45"
              strokeWidth="1.5"
              strokeDasharray="4 4"
            />
          ) : null}
        </svg>

        {/* Plotted incident pins */}
        {projection.markers.map((marker) => {
          const isSelected = marker.id === selectedMarker.id;
          const clampedX = Math.max(6, Math.min(94, marker.xPct));
          const clampedY = Math.max(10, Math.min(90, marker.yPct));
          return (
            <button
              key={marker.id}
              type="button"
              onClick={() => {
                updateView({ selectedMarkerId: marker.id });
              }}
              aria-pressed={isSelected}
              aria-label={`${marker.isPrimary ? 'Primary incident' : 'Nearby authorized incident'} ${marker.label} at ${marker.latitude.toFixed(4)}, ${marker.longitude.toFixed(4)}`}
              style={{ left: `${String(clampedX)}%`, top: `${String(clampedY)}%` }}
              className={`absolute -translate-x-1/2 -translate-y-1/2 rounded-full border px-2 py-0.5 text-[11px] font-semibold shadow-sm transition-transform focus-visible:outline focus-visible:outline-2 focus-visible:outline-[var(--cipher-accent)] ${
                marker.isPrimary
                  ? 'z-20 border-[var(--cipher-critical)] bg-[var(--cipher-critical)] text-[var(--cipher-text-inverse)]'
                  : isSelected
                    ? 'z-10 border-[var(--cipher-accent)] bg-[var(--cipher-accent)] text-[var(--cipher-text-inverse)]'
                    : 'z-10 border-[var(--cipher-info)] bg-[var(--cipher-surface-elevated)] text-[var(--cipher-text-primary)] hover:scale-105'
              }`}
            >
              {marker.isPrimary ? 'Primary' : marker.label}
            </button>
          );
        })}

        {/* Scale & Pan status overlay */}
        <div className="pointer-events-none absolute bottom-2 left-2 rounded bg-[var(--cipher-surface-elevated)]/90 px-2 py-0.5 font-mono text-[10px] text-[var(--cipher-text-secondary)]">
          Zoom {zoomFactor}x · Span ±{formatDistanceMeters(projection.halfSpanMeters)}
          {projection.effectiveRadiusMeters
            ? ` · Ring ${formatDistanceMeters(projection.effectiveRadiusMeters)}`
            : ''}
        </div>
      </div>

      {/* Selected pin inspector + keyboard pan nudge */}
      <div className="flex flex-wrap items-center justify-between gap-2 rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-border)] bg-[var(--cipher-surface)] px-3 py-2 text-xs">
        <div>
          <p className="font-semibold text-[var(--cipher-text-primary)]">
            {selectedMarker.label}{' '}
            <span className="font-normal text-[var(--cipher-text-secondary)]">
              ({selectedMarker.distanceLabel})
            </span>
          </p>
          <p className="text-[11px] text-[var(--cipher-text-secondary)]">
            {selectedMarker.sublabel} ·{' '}
            <span className="font-mono">
              {selectedMarker.latitude.toFixed(5)}, {selectedMarker.longitude.toFixed(5)}
            </span>
            {selectedMarker.uncertaintyNote ? ` · ${selectedMarker.uncertaintyNote}` : ''}
          </p>
        </div>

        <div className="flex items-center gap-1" role="group" aria-label="Pan map">
          <Button
            type="button"
            variant="secondary"
            size="sm"
            aria-label="Pan west"
            onClick={() => {
              updateView({ panX: Math.min(35, activeState.panX + 10) });
            }}
          >
            ←
          </Button>
          <Button
            type="button"
            variant="secondary"
            size="sm"
            aria-label="Pan north"
            onClick={() => {
              updateView({ panY: Math.min(35, activeState.panY + 10) });
            }}
          >
            ↑
          </Button>
          <Button
            type="button"
            variant="secondary"
            size="sm"
            aria-label="Pan south"
            onClick={() => {
              updateView({ panY: Math.max(-35, activeState.panY - 10) });
            }}
          >
            ↓
          </Button>
          <Button
            type="button"
            variant="secondary"
            size="sm"
            aria-label="Pan east"
            onClick={() => {
              updateView({ panX: Math.max(-35, activeState.panX - 10) });
            }}
          >
            →
          </Button>
        </div>
      </div>
    </div>
  );
}
