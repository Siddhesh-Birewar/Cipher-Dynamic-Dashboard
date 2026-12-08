import type { DepartmentOverviewResponse } from '@/shared/api';
import { cn } from '@/shared/utils/cn';

export interface AdminOverviewKpisProps {
  overview: DepartmentOverviewResponse | undefined;
  emergencyOnly: boolean;
  unassignedOnly: boolean;
  slaState: string;
  hasActiveFilters: boolean;
  onResetQuickFilters: () => void;
  onToggleEmergencyOnly: () => void;
  onToggleUnassignedOnly: () => void;
  onToggleSlaAtRiskOrBreached: () => void;
}

const SEGMENT_BASE =
  'group flex flex-col justify-between gap-1 px-4 py-3 text-left transition-colors hover:bg-[var(--cipher-editorial-row)]/70 focus-visible:z-10 focus-visible:outline-2 focus-visible:outline-offset-[-2px] focus-visible:outline-[var(--cipher-focus-ring)] cursor-pointer border-b-2';

export function AdminOverviewKpis({
  overview,
  emergencyOnly,
  unassignedOnly,
  slaState,
  hasActiveFilters,
  onResetQuickFilters,
  onToggleEmergencyOnly,
  onToggleUnassignedOnly,
  onToggleSlaAtRiskOrBreached,
}: AdminOverviewKpisProps) {
  const allAccessibleActive = !hasActiveFilters;
  const slaAtRiskActive = slaState === 'AT_RISK_OR_BREACHED';

  return (
    <div className="grid grid-cols-2 divide-x divide-y divide-[var(--cipher-editorial-line)] overflow-hidden rounded-[var(--cipher-radius-md)] border border-[var(--cipher-editorial-line)] bg-[var(--cipher-surface)] lg:grid-cols-4 lg:divide-y-0">
      <button
        type="button"
        aria-pressed={allAccessibleActive}
        aria-label="Accessible Cases — click to clear quick filters and show all authorized cases"
        onClick={onResetQuickFilters}
        className={cn(
          SEGMENT_BASE,
          allAccessibleActive
            ? 'border-b-[var(--cipher-info)] bg-[var(--cipher-editorial-row)]/40'
            : 'border-b-transparent',
        )}
      >
        <span className="text-[11px] font-medium uppercase tracking-wider text-[var(--cipher-text-secondary)]">
          Accessible Cases
        </span>
        <span className="font-[var(--cipher-font-heading)] text-2xl font-semibold tabular-nums text-[var(--cipher-text-primary)]">
          {overview ? String(overview.total_accessible_cases) : '—'}
        </span>
      </button>

      <button
        type="button"
        aria-pressed={emergencyOnly}
        aria-label="Emergency Flagged — click to toggle emergency cases filter"
        onClick={onToggleEmergencyOnly}
        className={cn(
          SEGMENT_BASE,
          emergencyOnly
            ? 'border-b-[var(--cipher-critical)] bg-[var(--cipher-critical-subtle)]/35'
            : 'border-b-transparent',
        )}
      >
        <span className="text-[11px] font-medium uppercase tracking-wider text-[var(--cipher-text-secondary)]">
          Emergency Flagged
        </span>
        <span
          className={cn(
            'font-[var(--cipher-font-heading)] text-2xl font-semibold tabular-nums',
            (overview?.emergency_cases ?? 0) > 0
              ? 'text-[var(--cipher-critical)]'
              : 'text-[var(--cipher-text-primary)]',
          )}
        >
          {overview ? String(overview.emergency_cases) : '—'}
        </span>
      </button>

      <button
        type="button"
        aria-pressed={unassignedOnly}
        aria-label="Unassigned Cases — click to toggle unassigned cases filter"
        onClick={onToggleUnassignedOnly}
        className={cn(
          SEGMENT_BASE,
          unassignedOnly
            ? 'border-b-[var(--cipher-warning)] bg-[var(--cipher-warning-subtle)]/35'
            : 'border-b-transparent',
        )}
      >
        <span className="text-[11px] font-medium uppercase tracking-wider text-[var(--cipher-text-secondary)]">
          Unassigned Cases
        </span>
        <span
          className={cn(
            'font-[var(--cipher-font-heading)] text-2xl font-semibold tabular-nums',
            (overview?.unassigned_cases ?? 0) > 0
              ? 'text-[var(--cipher-warning)]'
              : 'text-[var(--cipher-text-primary)]',
          )}
        >
          {overview ? String(overview.unassigned_cases) : '—'}
        </span>
      </button>

      <button
        type="button"
        aria-pressed={slaAtRiskActive}
        aria-label="SLA At Risk / Breached — click to toggle at-risk or breached SLA filter"
        onClick={onToggleSlaAtRiskOrBreached}
        className={cn(
          SEGMENT_BASE,
          slaAtRiskActive
            ? 'border-b-[var(--cipher-warning)] bg-[var(--cipher-warning-subtle)]/35'
            : 'border-b-transparent',
        )}
      >
        <span className="text-[11px] font-medium uppercase tracking-wider text-[var(--cipher-text-secondary)]">
          SLA At Risk / Breached
        </span>
        <span
          className={cn(
            'font-[var(--cipher-font-heading)] text-2xl font-semibold tabular-nums',
            (overview?.sla_at_risk_or_breached ?? 0) > 0
              ? 'text-[var(--cipher-warning)]'
              : 'text-[var(--cipher-text-primary)]',
          )}
        >
          {overview ? String(overview.sla_at_risk_or_breached) : '—'}
        </span>
      </button>
    </div>
  );
}
