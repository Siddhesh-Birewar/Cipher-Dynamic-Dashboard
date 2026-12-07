import { AlertTriangle, Clock, FolderKanban, UserMinus } from 'lucide-react';
import type { DepartmentOverviewResponse } from '@/shared/api';
import { MetricCard } from '@/shared/components/data-display';
import { ContentGrid } from '@/shared/components/layout';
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

const CARD_BUTTON_BASE =
  'block w-full cursor-pointer rounded-[var(--cipher-radius-md)] text-left transition-shadow focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--cipher-focus-ring)]';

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
    <ContentGrid columns={4}>
      <button
        type="button"
        aria-pressed={allAccessibleActive}
        aria-label="Accessible Cases — click to clear quick filters and show all authorized cases"
        onClick={onResetQuickFilters}
        className={CARD_BUTTON_BASE}
      >
        <MetricCard
          label="Accessible Cases"
          value={overview ? String(overview.total_accessible_cases) : '—'}
          tone="info"
          icon={<FolderKanban className="h-4 w-4" />}
          badge={
            <span
              className={cn(
                'rounded-[var(--cipher-radius-xs)] border px-1.5 py-0.5 text-[10px] font-semibold uppercase',
                allAccessibleActive
                  ? 'border-[var(--cipher-info)]/50 bg-[var(--cipher-info-subtle)] text-[var(--cipher-info)]'
                  : 'border-[var(--cipher-border-strong)] bg-[var(--cipher-surface-elevated)] text-[var(--cipher-text-secondary)]',
              )}
            >
              {allAccessibleActive ? 'All Active' : 'Show All'}
            </span>
          }
          helperText="Click to clear queue filters"
          className={cn(
            'h-full transition-colors hover:bg-[var(--cipher-surface-elevated)]/60',
            allAccessibleActive &&
              'border-[var(--cipher-info)] ring-2 ring-[var(--cipher-info)]/60',
          )}
        />
      </button>

      <button
        type="button"
        aria-pressed={emergencyOnly}
        aria-label="Emergency Flagged — click to toggle emergency cases filter"
        onClick={onToggleEmergencyOnly}
        className={CARD_BUTTON_BASE}
      >
        <MetricCard
          label="Emergency Flagged"
          value={overview ? String(overview.emergency_cases) : '—'}
          tone="critical"
          icon={<AlertTriangle className="h-4 w-4" />}
          badge={
            <span
              className={cn(
                'rounded-[var(--cipher-radius-xs)] border px-1.5 py-0.5 text-[10px] font-semibold uppercase',
                emergencyOnly
                  ? 'border-[var(--cipher-critical)]/60 bg-[var(--cipher-critical-subtle)] text-[var(--cipher-critical)]'
                  : 'border-[var(--cipher-border-strong)] bg-[var(--cipher-surface-elevated)] text-[var(--cipher-text-secondary)]',
              )}
            >
              {emergencyOnly ? 'Filtered' : 'Filter'}
            </span>
          }
          helperText={
            emergencyOnly
              ? 'Showing emergency cases only (click to clear)'
              : 'Click to filter emergency cases'
          }
          className={cn(
            'h-full transition-colors hover:bg-[var(--cipher-surface-elevated)]/60',
            emergencyOnly &&
              'border-[var(--cipher-critical)] ring-2 ring-[var(--cipher-critical)]/65',
          )}
        />
      </button>

      <button
        type="button"
        aria-pressed={unassignedOnly}
        aria-label="Unassigned Cases — click to toggle unassigned cases filter"
        onClick={onToggleUnassignedOnly}
        className={CARD_BUTTON_BASE}
      >
        <MetricCard
          label="Unassigned Cases"
          value={overview ? String(overview.unassigned_cases) : '—'}
          tone="warning"
          icon={<UserMinus className="h-4 w-4" />}
          badge={
            <span
              className={cn(
                'rounded-[var(--cipher-radius-xs)] border px-1.5 py-0.5 text-[10px] font-semibold uppercase',
                unassignedOnly
                  ? 'border-[var(--cipher-warning)]/60 bg-[var(--cipher-warning-subtle)] text-[var(--cipher-warning)]'
                  : 'border-[var(--cipher-border-strong)] bg-[var(--cipher-surface-elevated)] text-[var(--cipher-text-secondary)]',
              )}
            >
              {unassignedOnly ? 'Filtered' : 'Filter'}
            </span>
          }
          helperText={
            unassignedOnly
              ? 'Showing unassigned cases only (click to clear)'
              : 'Click to filter unassigned cases'
          }
          className={cn(
            'h-full transition-colors hover:bg-[var(--cipher-surface-elevated)]/60',
            unassignedOnly &&
              'border-[var(--cipher-warning)] ring-2 ring-[var(--cipher-warning)]/60',
          )}
        />
      </button>

      <button
        type="button"
        aria-pressed={slaAtRiskActive}
        aria-label="SLA At Risk / Breached — click to toggle at-risk or breached SLA filter"
        onClick={onToggleSlaAtRiskOrBreached}
        className={CARD_BUTTON_BASE}
      >
        <MetricCard
          label="SLA At Risk / Breached"
          value={overview ? String(overview.sla_at_risk_or_breached) : '—'}
          tone="warning"
          icon={<Clock className="h-4 w-4" />}
          badge={
            <span
              className={cn(
                'rounded-[var(--cipher-radius-xs)] border px-1.5 py-0.5 text-[10px] font-semibold uppercase',
                slaAtRiskActive
                  ? 'border-[var(--cipher-warning)]/60 bg-[var(--cipher-warning-subtle)] text-[var(--cipher-warning)]'
                  : 'border-[var(--cipher-border-strong)] bg-[var(--cipher-surface-elevated)] text-[var(--cipher-text-secondary)]',
              )}
            >
              {slaAtRiskActive ? 'Filtered' : 'Filter'}
            </span>
          }
          helperText={
            slaAtRiskActive
              ? 'Showing at-risk & breached SLA (click to clear)'
              : 'Click to filter SLA risk / breached'
          }
          className={cn(
            'h-full transition-colors hover:bg-[var(--cipher-surface-elevated)]/60',
            slaAtRiskActive &&
              'border-[var(--cipher-warning)] ring-2 ring-[var(--cipher-warning)]/60',
          )}
        />
      </button>
    </ContentGrid>
  );
}
