import { ArrowUpRight, PanelRightOpen, RotateCcw } from 'lucide-react';
import { Link } from 'react-router-dom';
import type { GrievanceListItem } from '@/shared/api';
import { EmptyState } from '@/shared/components/feedback';
import {
  AssignmentIndicator,
  CaseReference,
  DomainBadge,
  EmergencyIndicator,
  SLAIndicator,
  StatusBadge,
} from '@/shared/components/grievance';
import { Button } from '@/shared/components/ui';
import { formatDepartmentLabel } from '@/shared/utils/grievance-presentation';
import { formatSlaHours } from '../utils/adminQueueHelpers';
import { AdminPriorityBadge } from './AdminPriorityBadge';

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
            className="space-y-3 p-4"
          >
            <div className="flex flex-wrap items-center justify-between gap-2">
              <CaseReference trackingCode={row.case_reference} />
              <div className="flex flex-wrap items-center gap-1.5">
                {row.is_emergency ? (
                  <EmergencyIndicator active label="Emergency" />
                ) : null}
                {row.is_restricted ? (
                  <span className="rounded-[var(--cipher-radius-xs)] border border-[var(--cipher-critical)]/45 bg-[var(--cipher-critical-subtle)] px-1.5 py-0.5 text-[10px] font-semibold uppercase text-[var(--cipher-critical)]">
                    Restricted
                  </span>
                ) : null}
              </div>
            </div>

            <div className="space-y-1">
              <h3 className="text-sm font-semibold leading-snug text-[var(--cipher-text-primary)]">
                {row.title}
              </h3>
              <div className="flex flex-wrap items-center gap-1.5 text-[11px] text-[var(--cipher-text-secondary)]">
                <DomainBadge domain={row.domain_id} />
                <span>
                  {row.category_label} · {row.jurisdiction_id}
                </span>
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-1.5">
              <AdminPriorityBadge priority={row.priority} />
              <StatusBadge status={row.status} compact />
              <SLAIndicator
                state={row.sla_state}
                remainingLabel={formatSlaHours(row.sla_remaining_hours, row.sla_state)}
              />
            </div>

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
                <Link to={`/dashboard/cases/${row.grievance_id}`} state={{ returnTo }}>
                  Open Case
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
