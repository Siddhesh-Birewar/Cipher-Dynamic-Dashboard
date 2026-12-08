import {
  Activity,
  AlertTriangle,
  CheckCircle2,
  Loader2,
  RefreshCw,
  WifiOff,
} from 'lucide-react';
import {
  useBackendStatus,
  type BackendConnectivityStatus,
} from '@/shared/api/useBackendStatus';
import {
  Button,
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from '@/shared/components/ui';
import type { SemanticTone } from '@/shared/types/grievance';
import { cn } from '@/shared/utils/cn';

const STATUS_PRESENTATION: Record<
  BackendConnectivityStatus,
  { label: string; shortLabel: string; tone: SemanticTone }
> = {
  connecting: {
    label: 'Connecting',
    shortLabel: 'Connecting',
    tone: 'info',
  },
  available: {
    label: 'Backend available',
    shortLabel: 'API Ready',
    tone: 'success',
  },
  dependency_unavailable: {
    label: 'Dependency unavailable',
    shortLabel: 'DB Offline',
    tone: 'warning',
  },
  backend_unavailable: {
    label: 'Backend unavailable',
    shortLabel: 'API Offline',
    tone: 'critical',
  },
};

const TONE_BADGE_CLASSES: Record<SemanticTone, string> = {
  neutral:
    'border-[var(--cipher-border-strong)] bg-[var(--cipher-surface-elevated)] text-[var(--cipher-text-secondary)]',
  info: 'border-[var(--cipher-info)]/45 bg-[var(--cipher-info-subtle)] text-[var(--cipher-info)]',
  success:
    'border-[var(--cipher-success)]/45 bg-[var(--cipher-success-subtle)] text-[var(--cipher-success)]',
  warning:
    'border-[var(--cipher-warning)]/45 bg-[var(--cipher-warning-subtle)] text-[var(--cipher-warning)]',
  critical:
    'border-[var(--cipher-critical)]/45 bg-[var(--cipher-critical-subtle)] text-[var(--cipher-critical)]',
  accent:
    'border-[var(--cipher-accent)]/45 bg-[var(--cipher-accent-subtle)] text-[var(--cipher-accent)]',
};

function StatusIcon({ status }: { status: BackendConnectivityStatus }) {
  if (status === 'connecting') {
    return (
      <Loader2 className="h-3.5 w-3.5 motion-safe:animate-spin" aria-hidden="true" />
    );
  }
  if (status === 'available') {
    return <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />;
  }
  if (status === 'dependency_unavailable') {
    return <AlertTriangle className="h-3.5 w-3.5" aria-hidden="true" />;
  }
  return <WifiOff className="h-3.5 w-3.5" aria-hidden="true" />;
}

export interface BackendConnectivityBadgeProps {
  hideWhenHealthy?: boolean;
}

export function BackendConnectivityBadge({
  hideWhenHealthy = false,
}: BackendConnectivityBadgeProps) {
  const {
    connectivity,
    liveness,
    readiness,
    systemInfo,
    errorMessage,
    isFetching,
    refetch,
  } = useBackendStatus();

  if (hideWhenHealthy && connectivity === 'available') {
    return null;
  }

  const meta = STATUS_PRESENTATION[connectivity];
  const dbStatus = readiness?.dependencies.database;
  const cfgStatus = readiness?.dependencies.frozen_configs;

  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <button
          type="button"
          data-connectivity-state={connectivity}
          aria-label={`Backend connectivity: ${meta.label}`}
          className={cn(
            'inline-flex cursor-pointer items-center gap-1.5 rounded-[var(--cipher-radius-sm)] border px-2.5 py-1 text-xs font-medium transition-colors focus-visible:outline-2 focus-visible:outline-[var(--cipher-focus-ring)]',
            TONE_BADGE_CLASSES[meta.tone],
          )}
        >
          <StatusIcon status={connectivity} />
          <span className="hidden sm:inline">{meta.label}</span>
          <span className="sm:hidden">{meta.shortLabel}</span>
        </button>
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end" className="w-80 p-3">
        <DropdownMenuLabel className="flex items-center justify-between px-0 pt-0">
          <span className="inline-flex items-center gap-1.5">
            <Activity
              className="h-3.5 w-3.5 text-[var(--cipher-accent)]"
              aria-hidden="true"
            />
            Backend Connectivity
          </span>
          <span className="text-[10px] font-semibold">{meta.label}</span>
        </DropdownMenuLabel>
        <DropdownMenuSeparator />
        <dl className="space-y-1.5 py-1 text-xs">
          <div className="flex justify-between gap-2">
            <dt className="text-[var(--cipher-text-secondary)]">
              Process (/health/live)
            </dt>
            <dd className="font-mono text-[var(--cipher-text-primary)]">
              {liveness
                ? liveness.status
                : connectivity === 'connecting'
                  ? 'probing'
                  : 'unreachable'}
            </dd>
          </div>
          <div className="flex justify-between gap-2">
            <dt className="text-[var(--cipher-text-secondary)]">PostgreSQL</dt>
            <dd className="font-mono text-[var(--cipher-text-primary)]">
              {dbStatus?.status ?? 'unavailable'}
            </dd>
          </div>
          <div className="flex justify-between gap-2">
            <dt className="text-[var(--cipher-text-secondary)]">Frozen Configs</dt>
            <dd className="font-mono text-[var(--cipher-text-primary)]">
              {cfgStatus?.status ?? 'unknown'}
            </dd>
          </div>
          {systemInfo ? (
            <div className="flex justify-between gap-2">
              <dt className="text-[var(--cipher-text-secondary)]">Taxonomy</dt>
              <dd className="font-mono text-[var(--cipher-text-primary)]">
                {systemInfo.taxonomy_version} ({String(systemInfo.domain_count)} domains)
              </dd>
            </div>
          ) : null}
        </dl>
        {errorMessage ? (
          <p className="mt-2 rounded-[var(--cipher-radius-xs)] border border-[var(--cipher-border)] bg-[var(--cipher-bg)] p-2 text-[11px] text-[var(--cipher-text-secondary)]">
            {errorMessage}
          </p>
        ) : null}
        <p className="mt-2 text-[11px] text-[var(--cipher-text-secondary)]">
          Live backend liveness and database readiness telemetry.
        </p>
        <div className="mt-2.5 flex justify-end">
          <Button variant="secondary" size="sm" onClick={refetch} disabled={isFetching}>
            <RefreshCw
              className={cn('h-3.5 w-3.5', isFetching && 'motion-safe:animate-spin')}
              aria-hidden="true"
            />
            Refresh Status
          </Button>
        </div>
      </DropdownMenuContent>
    </DropdownMenu>
  );
}
