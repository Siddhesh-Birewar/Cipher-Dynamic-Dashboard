import { useEffect, useState, type MouseEvent } from 'react';
import { ArrowUpRight, PanelRightOpen, RotateCcw } from 'lucide-react';
import { Link } from 'react-router-dom';
import type { ApiClientError, GrievanceListItem } from '@/shared/api';
import {
  DataTable,
  PaginationControl,
  type DataTableColumn,
} from '@/shared/components/data-display';
import { EmptyState, ErrorState, LoadingSkeleton } from '@/shared/components/feedback';
import {
  AssignmentIndicator,
  CaseReference,
  DomainBadge,
  EmergencyIndicator,
  SLAIndicator,
  StatusBadge,
} from '@/shared/components/grievance';
import { Button } from '@/shared/components/ui';
import { cn } from '@/shared/utils/cn';
import { formatDepartmentLabel } from '@/shared/utils/grievance-presentation';
import { formatSlaHours } from '../utils/adminQueueHelpers';
import { AdminPriorityBadge } from './AdminPriorityBadge';
import { AdminQueueMobileCards } from './AdminQueueMobileCards';

export interface AdminQueueTableProps {
  rows: GrievanceListItem[];
  total: number;
  page: number;
  pageSize: number;
  isLoading: boolean;
  error: ApiClientError | null;
  hasActiveFilters: boolean;
  returnTo: string;
  selectedCaseId: string | null;
  onSelectCase: (grievanceId: string) => void;
  onPageChange: (nextPage: number) => void;
  onResetFilters: () => void;
  onRetry: () => void;
}

function useIsNarrowViewport(): boolean {
  const [narrow, setNarrow] = useState(() =>
    typeof window !== 'undefined' && typeof window.matchMedia === 'function'
      ? window.matchMedia('(max-width: 767px)').matches
      : false,
  );

  useEffect(() => {
    if (typeof window === 'undefined' || typeof window.matchMedia !== 'function') {
      return;
    }
    const mq = window.matchMedia('(max-width: 767px)');
    const onChange = () => {
      setNarrow(mq.matches);
    };
    mq.addEventListener('change', onChange);
    return () => {
      mq.removeEventListener('change', onChange);
    };
  }, []);

  return narrow;
}

export function AdminQueueTable({
  rows,
  total,
  page,
  pageSize,
  isLoading,
  error,
  hasActiveFilters,
  returnTo,
  selectedCaseId,
  onSelectCase,
  onPageChange,
  onResetFilters,
  onRetry,
}: AdminQueueTableProps) {
  const isMobile = useIsNarrowViewport();

  if (error) {
    return (
      <ErrorState
        title="Unable to Load Authorized Queue"
        description={error.message}
        onRetry={onRetry}
      />
    );
  }

  if (isLoading) {
    return <LoadingSkeleton lines={6} label="Loading authorized grievances" />;
  }

  function handleTableContainerClick(event: MouseEvent<HTMLDivElement>) {
    const target = event.target as HTMLElement | null;
    if (!target) return;
    if (target.closest('a, button, input, select, textarea')) {
      return;
    }
    const rowEl = target.closest('tbody tr');
    if (!rowEl) return;
    const marker = rowEl.querySelector<HTMLElement>('[data-grievance-id]');
    const gid = marker?.dataset.grievanceId;
    if (gid) {
      onSelectCase(gid);
    }
  }

  const columns: DataTableColumn<GrievanceListItem>[] = [
    {
      key: 'case',
      header: 'Case Ref',
      className: 'whitespace-nowrap',
      render: (row) => {
        const isSelected = selectedCaseId === row.grievance_id;
        return (
          <div
            data-grievance-id={row.grievance_id}
            data-emergency-row={row.is_emergency ? 'true' : 'false'}
            data-selected-row={isSelected ? 'true' : 'false'}
            className={cn(
              'space-y-1 whitespace-nowrap',
              row.is_emergency &&
                'border-l-[3px] border-l-[var(--cipher-critical)] pl-2.5',
            )}
          >
            <CaseReference trackingCode={row.case_reference} />
            <div className="flex flex-wrap gap-1">
              {row.is_emergency ? <EmergencyIndicator active label="Emergency" /> : null}
              {row.is_restricted ? (
                <span className="rounded-[var(--cipher-radius-xs)] border border-[var(--cipher-critical)]/45 bg-[var(--cipher-critical-subtle)] px-1.5 py-0.5 text-[10px] font-semibold uppercase text-[var(--cipher-critical)]">
                  Restricted
                </span>
              ) : null}
            </div>
          </div>
        );
      },
    },
    {
      key: 'subject',
      header: 'Subject & Domain',
      render: (row) => (
        <div className="min-w-0 max-w-[260px] space-y-1">
          <p className="break-words text-sm font-medium leading-snug text-[var(--cipher-text-primary)]">
            {row.title}
          </p>
          <div className="flex flex-wrap items-center gap-1.5">
            <DomainBadge domain={row.domain_id} />
            <span className="text-[11px] leading-tight text-[var(--cipher-text-secondary)]">
              {row.category_label} · {row.jurisdiction_id}
            </span>
          </div>
        </div>
      ),
    },
    {
      key: 'status_sla',
      header: 'Priority, Status & SLA',
      render: (row) => (
        <div className="space-y-1.5">
          <div className="flex flex-wrap gap-1.5">
            <AdminPriorityBadge priority={row.priority} />
            <StatusBadge status={row.status} compact />
          </div>
          <div>
            <SLAIndicator
              state={row.sla_state}
              remainingLabel={formatSlaHours(row.sla_remaining_hours, row.sla_state)}
            />
          </div>
        </div>
      ),
    },
    {
      key: 'assignment',
      header: 'Unit & Officer',
      render: (row) => (
        <div className="min-w-0 max-w-[180px]">
          <AssignmentIndicator
            department={formatDepartmentLabel(row.department_id)}
            officerName={row.assigned_officer_name}
          />
        </div>
      ),
    },
    {
      key: 'action',
      header: 'Inspect',
      align: 'right',
      render: (row) => {
        const isSelected = selectedCaseId === row.grievance_id;
        return (
          <div className="inline-flex flex-wrap items-center justify-end gap-1.5">
            <Button
              type="button"
              variant={isSelected ? 'primary' : 'outline'}
              size="sm"
              aria-label={`Quick Triage ${row.case_reference}`}
              aria-expanded={isSelected}
              onClick={(event) => {
                event.stopPropagation();
                onSelectCase(row.grievance_id);
              }}
            >
              <PanelRightOpen className="h-3.5 w-3.5" aria-hidden="true" />
              Quick Triage
            </Button>
            <Button variant="secondary" size="sm" className="whitespace-nowrap" asChild>
              <Link
                to={`/dashboard/cases/${row.grievance_id}`}
                state={{ returnTo }}
                onClick={(event) => {
                  event.stopPropagation();
                }}
              >
                Open Case
                <ArrowUpRight className="h-3.5 w-3.5" aria-hidden="true" />
              </Link>
            </Button>
          </div>
        );
      },
    },
  ];

  return (
    <>
      {isMobile ? (
        <AdminQueueMobileCards
          rows={rows}
          hasActiveFilters={hasActiveFilters}
          returnTo={returnTo}
          selectedCaseId={selectedCaseId}
          onSelectCase={onSelectCase}
          onResetFilters={onResetFilters}
        />
      ) : (
        <div onClick={handleTableContainerClick}>
          <DataTable
            caption="Server-authorized grievance queue"
            columns={columns}
            rows={rows}
            getRowKey={(row) => row.grievance_id}
            className="[&_tbody_tr]:cursor-pointer [&_tbody_tr:has([data-emergency-row='true'])]:bg-[var(--cipher-critical-subtle)]/20 [&_tbody_tr:has([data-emergency-row='true']):hover]:bg-[var(--cipher-critical-subtle)]/35 [&_tbody_tr:has([data-selected-row='true'])]:bg-[var(--cipher-surface-elevated)] [&_tbody_tr:has([data-selected-row='true'])]:ring-1 [&_tbody_tr:has([data-selected-row='true'])]:ring-inset [&_tbody_tr:has([data-selected-row='true'])]:ring-[var(--cipher-accent)]/60"
            emptyState={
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
            }
          />
        </div>
      )}

      <PaginationControl
        page={page}
        pageSize={pageSize}
        totalItems={total}
        onPageChange={onPageChange}
      />
    </>
  );
}
