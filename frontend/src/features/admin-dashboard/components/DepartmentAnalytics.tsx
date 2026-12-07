import { RotateCcw, ShieldAlert } from 'lucide-react';
import type { ApiClientError, DepartmentOverviewResponse } from '@/shared/api';
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
  ChartEmptyState,
  ChartLegend,
  ChartLoadingState,
  type ChartLegendItem,
} from '@/shared/components/data-display';
import { ErrorState } from '@/shared/components/feedback';
import { ContentGrid, SectionHeader } from '@/shared/components/layout';
import { Button } from '@/shared/components/ui';
import { chartTokens } from '@/shared/design-system/tokens/tokens';
import { cn } from '@/shared/utils/cn';

export interface DepartmentAnalyticsProps {
  overview: DepartmentOverviewResponse | undefined;
  isLoading: boolean;
  error: ApiClientError | null;
  activeDomain: string;
  activeStatus: string;
  hasSensitiveClearance: boolean;
  onToggleDomain: (domainKey: string) => void;
  onToggleStatus: (statusKey: string) => void;
  onRetry: () => void;
}

const STATUS_CHART_COLOR: Record<string, string> = {
  SUBMITTED: 'var(--cipher-info)',
  TRIAGE: 'var(--cipher-info)',
  IN_REVIEW: 'var(--cipher-info)',
  CLARIFICATION_REQUESTED: 'var(--cipher-warning)',
  ASSIGNED: 'var(--cipher-accent)',
  ESCALATED: 'var(--cipher-critical)',
  RESOLVED: 'var(--cipher-success)',
  REOPENED: 'var(--cipher-warning)',
  CLOSED: 'var(--cipher-text-muted)',
};

function getDomainSeriesColor(index: number): string {
  return chartTokens.series[index % chartTokens.series.length] ?? 'var(--cipher-chart-1)';
}

function getStatusSeriesColor(statusKey: string, index: number): string {
  return STATUS_CHART_COLOR[statusKey] ?? getDomainSeriesColor(index);
}

interface ProportionalBarListProps {
  items: ReadonlyArray<{ key: string; label: string; count: number }>;
  total: number;
  activeKey: string;
  getColor: (key: string, index: number) => string;
  dimensionLabel: string;
  groupLabel: string;
  onToggle: (key: string) => void;
}

function ProportionalBarList({
  items,
  total,
  activeKey,
  getColor,
  dimensionLabel,
  groupLabel,
  onToggle,
}: ProportionalBarListProps) {
  const maxCount = items.reduce((acc, item) => Math.max(acc, item.count), 0);

  return (
    <div
      role="group"
      aria-label={groupLabel}
      className="space-y-2 rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-border)] bg-[var(--cipher-bg)] p-3"
    >
      {items.map((item, idx) => {
        const sharePct = total > 0 ? Math.round((item.count / total) * 100) : 0;
        const barWidthPct =
          maxCount > 0 && item.count > 0
            ? Math.max(4, Math.round((item.count / maxCount) * 100))
            : 0;
        const color = getColor(item.key, idx);
        const isActive = activeKey === item.key;

        return (
          <button
            key={item.key}
            type="button"
            aria-pressed={isActive}
            aria-label={`Filter queue by ${dimensionLabel} ${item.label}: ${String(item.count)} cases (${String(sharePct)}%)`}
            onClick={() => {
              onToggle(item.key);
            }}
            className={cn(
              'block w-full cursor-pointer rounded-[var(--cipher-radius-sm)] border p-2 text-left transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--cipher-focus-ring)]',
              isActive
                ? 'border-[var(--cipher-accent)] bg-[var(--cipher-surface-elevated)] ring-1 ring-[var(--cipher-accent)]/60'
                : 'border-transparent bg-[var(--cipher-surface)]/55 hover:border-[var(--cipher-border-strong)] hover:bg-[var(--cipher-surface-elevated)]/70',
            )}
          >
            <div className="flex items-center justify-between gap-2 text-xs">
              <span className="min-w-0 truncate font-medium text-[var(--cipher-text-primary)]">
                {item.label}
              </span>
              <span className="shrink-0 tabular-nums text-[var(--cipher-text-secondary)]">
                <strong className="font-semibold text-[var(--cipher-text-primary)]">
                  {item.count}
                </strong>{' '}
                ({sharePct}%)
              </span>
            </div>
            <div className="mt-1.5 h-2 w-full overflow-hidden rounded-[var(--cipher-radius-xs)] bg-[var(--cipher-surface-elevated)]">
              <div
                className="h-full rounded-[var(--cipher-radius-xs)] transition-[width] duration-[var(--cipher-duration-normal)]"
                style={{
                  width: `${String(barWidthPct)}%`,
                  backgroundColor: color,
                }}
              />
            </div>
          </button>
        );
      })}
    </div>
  );
}

interface AnalyticsCardProps {
  title: string;
  description: string;
  isLoading: boolean;
  isEmpty: boolean;
  emptyMessage: string;
  legend: ChartLegendItem[];
  clearLabel?: string;
  onClear?: () => void;
  children: React.ReactNode;
}

function AnalyticsCard({
  title,
  description,
  isLoading,
  isEmpty,
  emptyMessage,
  legend,
  clearLabel,
  onClear,
  children,
}: AnalyticsCardProps) {
  return (
    <Card>
      <CardHeader>
        <div>
          <CardTitle>{title}</CardTitle>
          <CardDescription>{description}</CardDescription>
        </div>
        {clearLabel && onClear ? (
          <Button type="button" variant="ghost" size="sm" onClick={onClear}>
            <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
            {clearLabel}
          </Button>
        ) : null}
      </CardHeader>
      <CardContent className="space-y-3">
        {isLoading ? (
          <ChartLoadingState />
        ) : isEmpty ? (
          <ChartEmptyState message={emptyMessage} />
        ) : (
          children
        )}
        {legend.length > 0 ? <ChartLegend items={legend} /> : null}
      </CardContent>
    </Card>
  );
}

export function DepartmentAnalytics({
  overview,
  isLoading,
  error,
  activeDomain,
  activeStatus,
  hasSensitiveClearance,
  onToggleDomain,
  onToggleStatus,
  onRetry,
}: DepartmentAnalyticsProps) {
  const byDomain = [...(overview?.by_domain ?? [])].sort(
    (a, b) => b.count - a.count || a.label.localeCompare(b.label),
  );
  const byStatus = [...(overview?.by_status ?? [])].sort(
    (a, b) => b.count - a.count || a.label.localeCompare(b.label),
  );

  const domainTotal = byDomain.reduce((sum, item) => sum + item.count, 0);
  const statusTotal = byStatus.reduce((sum, item) => sum + item.count, 0);

  const domainLegend: ChartLegendItem[] = byDomain.map((item, idx) => ({
    label: item.label,
    value: item.count,
    colorToken: getDomainSeriesColor(idx),
  }));

  const statusLegend: ChartLegendItem[] = byStatus.map((item, idx) => ({
    label: item.label,
    value: item.count,
    colorToken: getStatusSeriesColor(item.key, idx),
  }));

  return (
    <section aria-label="Department Analytics" className="space-y-3">
      <SectionHeader
        title="Department Analytics"
        description="Live distribution across authorized grievances. Select any bar to cross-filter the queue."
        actions={
          !hasSensitiveClearance ? (
            <span className="inline-flex items-center gap-1.5 rounded-[var(--cipher-radius-xs)] border border-[var(--cipher-border)] bg-[var(--cipher-surface)] px-2.5 py-1 text-[11px] text-[var(--cipher-text-secondary)]">
              <ShieldAlert
                className="h-3.5 w-3.5 shrink-0 text-[var(--cipher-warning)]"
                aria-hidden="true"
              />
              <span>Excludes restricted special-cell counts without clearance</span>
            </span>
          ) : undefined
        }
      />

      {error && !overview ? (
        <ErrorState
          title="Unable to Load Department Analytics"
          description={error.message}
          onRetry={onRetry}
        />
      ) : (
        <ContentGrid columns={2}>
          <AnalyticsCard
            title="Cases by Domain"
            description="Proportional share across authorized grievance domains"
            isLoading={isLoading}
            isEmpty={!isLoading && byDomain.length === 0}
            emptyMessage="No authorized domain aggregates available."
            legend={domainLegend}
            clearLabel={activeDomain !== 'ALL' ? 'Clear Domain' : undefined}
            onClear={
              activeDomain !== 'ALL'
                ? () => {
                    onToggleDomain(activeDomain);
                  }
                : undefined
            }
          >
            <ProportionalBarList
              items={byDomain}
              total={domainTotal}
              activeKey={activeDomain}
              getColor={(_key, idx) => getDomainSeriesColor(idx)}
              dimensionLabel="domain"
              groupLabel="Interactive bar chart of accessible grievances grouped by domain"
              onToggle={onToggleDomain}
            />
          </AnalyticsCard>

          <AnalyticsCard
            title="Cases by Workflow Status"
            description="Proportional distribution across grievance lifecycle stages"
            isLoading={isLoading}
            isEmpty={!isLoading && byStatus.length === 0}
            emptyMessage="No workflow status aggregates available."
            legend={statusLegend}
            clearLabel={activeStatus !== 'ALL' ? 'Clear Status' : undefined}
            onClear={
              activeStatus !== 'ALL'
                ? () => {
                    onToggleStatus(activeStatus);
                  }
                : undefined
            }
          >
            <ProportionalBarList
              items={byStatus}
              total={statusTotal}
              activeKey={activeStatus}
              getColor={getStatusSeriesColor}
              dimensionLabel="status"
              groupLabel="Interactive bar chart of accessible grievances grouped by workflow status"
              onToggle={onToggleStatus}
            />
          </AnalyticsCard>
        </ContentGrid>
      )}
    </section>
  );
}
