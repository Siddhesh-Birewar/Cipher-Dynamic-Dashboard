import { ArrowUpRight, PanelRightOpen, RotateCcw } from 'lucide-react';
import { Link } from 'react-router-dom';
import type { GrievanceListItem } from '@/shared/api';
import { EmptyState } from '@/shared/components/feedback';
import { AssignmentIndicator } from '@/shared/components/grievance';
import { Button } from '@/shared/components/ui';
import { formatJurisdictionCodeHuman } from '@/shared/utils/ds03-presentation';
import { formatDepartmentLabel } from '@/shared/utils/grievance-presentation';
import { EmergencyRowMarker, QueueRowStatusSla } from './AdminQueueRowMeta';

export interface AdminQueueMobileCardsProps {
  rows: GrievanceListItem[];
  hasActiveFilters: boolean;
  returnTo: string;
  selectedCaseId: string | null;
  onSelectCase: (grievanceId: string) => void;
  onResetFilters: () => void;
}

export function AdminQueueMobileCards({
  rows,
  hasActiveFilters,
  returnTo,
  selectedCaseId,
  onSelectCase,
  onResetFilters,
}: AdminQueueMobileCardsProps) {
  if (rows.length === 0) {
    return (
      <EmptyState
        title="No matching authorized grievances"
        description={
          hasActiveFilters
            ? 'No authorized grievances match your active search or filter criteria.'
            : 'Adjust search/filter parameters or inspect only records permitted for your active persona.'
        }
        action={
          hasActiveFilters ? (
            <Button variant="secondary" size="sm" onClick={onResetFilters}>
              <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
              Reset Filters
            </Button>
          ) : undefined
        }
      />
    );
  }

  return (
    <div className="divide-y divide-[var(--cipher-editorial-line)] rounded-[var(--cipher-radius-md)] border border-[var(--cipher-editorial-line)] bg-[var(--cipher-surface)]">
      {rows.map((row) => {
        const isSelected = selectedCaseId === row.grievance_id;
        return (
          <article
            key={row.grievance_id}
            data-grievance-id={row.grievance_id}
            data-emergency-row={row.is_emergency ? 'true' : 'false'}
            className="space-y-3 p-4"
          >
            <div className="flex flex-wrap items-center justify-between gap-2">
              <Link
                to={`/dashboard/cases/${row.grievance_id}`}
                state={{ returnTo }}
                className="font-mono text-xs font-semibold text-[var(--cipher-brass-link)] hover:underline"
              >
                {row.case_reference}
              </Link>
              <div className="flex flex-wrap items-center gap-2">
                {row.is_emergency ? <EmergencyRowMarker /> : null}
                {row.is_restricted ? (
                  <span className="text-[11px] font-semibold text-[var(--cipher-critical)]">
                    Restricted
                  </span>
                ) : null}
              </div>
            </div>

            <div className="space-y-1">
              <h3 className="text-sm font-semibold leading-snug text-[var(--cipher-text-primary)]">
                <Link
                  to={`/dashboard/cases/${row.grievance_id}`}
                  state={{ returnTo }}
                  className="hover:text-[var(--cipher-brass-link)] hover:underline"
                >
                  {row.title}
                </Link>
              </h3>
              <p className="text-[11px] text-[var(--cipher-text-secondary)]">
                {row.domain_label} · {row.category_label} ·{' '}
                {formatJurisdictionCodeHuman(row.jurisdiction_id)}
              </p>
            </div>

            <QueueRowStatusSla
              priority={row.priority}
              status={row.status}
              slaState={row.sla_state}
              slaRemainingHours={row.sla_remaining_hours}
            />

            <AssignmentIndicator
              department={formatDepartmentLabel(row.department_id)}
              officerName={row.assigned_officer_name}
            />

            <div className="flex flex-wrap gap-2 pt-1">
              <Button
                type="button"
                variant={isSelected ? 'primary' : 'outline'}
                size="sm"
                className="min-h-11 flex-1"
                aria-label={`Quick Triage ${row.case_reference}`}
                aria-expanded={isSelected}
                onClick={() => {
                  onSelectCase(row.grievance_id);
                }}
              >
                <PanelRightOpen className="h-3.5 w-3.5" aria-hidden="true" />
                Quick Triage
              </Button>
              <Button
                variant="secondary"
                size="sm"
                className="min-h-11 flex-1 whitespace-nowrap"
                asChild
              >
                <Link
                  to={`/dashboard/cases/${row.grievance_id}`}
                  state={{ returnTo }}
                  aria-label={`Open Case ${row.case_reference}`}
                >
                  Open
                  <ArrowUpRight className="h-3.5 w-3.5" aria-hidden="true" />
                </Link>
              </Button>
            </div>
          </article>
        );
      })}
    </div>
  );
}
