import { useEffect } from 'react';
import { useQuery } from '@tanstack/react-query';
import {
  AlertTriangle,
  ArrowUpRight,
  Clock,
  FolderKanban,
  UserMinus,
} from 'lucide-react';
import { Link, useLocation, useSearchParams } from 'react-router-dom';
import {
  ApiClientError,
  cipherQueryKeys,
  fetchDashboardOverview,
  fetchGrievances,
  fetchWorkspaceDefinition,
  type GrievanceListItem,
  type GrievanceQueryFilters,
} from '@/shared/api';
import { useAuthSession } from '@/shared/auth';
import {
  DataTable,
  FilterControl,
  MetricCard,
  PaginationControl,
  SearchInput,
  TableHeader,
  type DataTableColumn,
} from '@/shared/components/data-display';
import { EmptyState, ErrorState, LoadingSkeleton } from '@/shared/components/feedback';
import {
  AssignmentIndicator,
  CaseReference,
  DomainBadge,
  EmergencyIndicator,
  PriorityBadge,
  SLAIndicator,
  StatusBadge,
} from '@/shared/components/grievance';
import { ContentGrid, PageContainer, PageHeader } from '@/shared/components/layout';
import { Button } from '@/shared/components/ui';

const PAGE_SIZE = 10;

function formatSlaHours(hours: number, slaState: string): string {
  if (slaState === 'BREACHED' || hours < 0) {
    return `Breached (${String(Math.abs(hours))}h overdue)`;
  }
  return `${String(hours)}h remaining`;
}

export function AdminDashboardPage() {
  const { user, refreshSession } = useAuthSession();
  const location = useLocation();
  const [searchParams, setSearchParams] = useSearchParams();

  const search = searchParams.get('search') ?? '';
  const domainFilter = searchParams.get('domain') ?? 'ALL';
  const statusFilter = searchParams.get('status') ?? 'ALL';
  const rawPage = Number(searchParams.get('page') ?? '1');
  const page = Number.isFinite(rawPage) && rawPage >= 1 ? Math.floor(rawPage) : 1;

  const queryFilters: GrievanceQueryFilters = {
    search: search || undefined,
    domain: domainFilter !== 'ALL' ? domainFilter : undefined,
    status: statusFilter !== 'ALL' ? statusFilter : undefined,
    page,
    page_size: PAGE_SIZE,
  };

  const overviewQuery = useQuery({
    queryKey: cipherQueryKeys.overview,
    queryFn: ({ signal }) => fetchDashboardOverview(signal),
  });

  const workspaceDefQuery = useQuery({
    queryKey: cipherQueryKeys.workspaceDefinition(user?.workspace_ids[0]),
    queryFn: ({ signal }) => fetchWorkspaceDefinition(user?.workspace_ids[0], signal),
    enabled: Boolean(user),
  });

  const grievancesQuery = useQuery({
    queryKey: cipherQueryKeys.grievanceList(queryFilters),
    queryFn: ({ signal }) => fetchGrievances(queryFilters, signal),
  });

  useEffect(() => {
    const err = overviewQuery.error ?? grievancesQuery.error;
    if (err instanceof ApiClientError && err.status === 401) {
      void refreshSession();
    }
  }, [grievancesQuery.error, overviewQuery.error, refreshSession]);

  function updateUrlFilter(updates: {
    search?: string;
    domain?: string;
    status?: string;
    page?: number;
  }) {
    const next = new URLSearchParams(searchParams);

    const applyParam = (key: string, val: string | undefined, defaultVal: string) => {
      if (val === undefined) return;
      if (!val || val === defaultVal) {
        next.delete(key);
      } else {
        next.set(key, val);
      }
    };

    applyParam('search', updates.search, '');
    applyParam('domain', updates.domain, 'ALL');
    applyParam('status', updates.status, 'ALL');

    if (updates.page !== undefined) {
      if (updates.page <= 1) {
        next.delete('page');
      } else {
        next.set('page', String(updates.page));
      }
    } else {
      next.delete('page');
    }

    setSearchParams(next, { replace: true });
  }

  const returnTo = `${location.pathname}${location.search}`;

  const columns: DataTableColumn<GrievanceListItem>[] = [
    {
      key: 'case',
      header: 'Case Ref',
      className: 'whitespace-nowrap',
      render: (row) => (
        <div className="space-y-1 whitespace-nowrap">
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
      ),
    },
    {
      key: 'subject',
      header: 'Subject & Domain',
      render: (row) => (
        <div className="min-w-[180px] max-w-[260px] space-y-1">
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
      key: 'priority',
      header: 'Priority & Status',
      render: (row) => (
        <div className="flex flex-wrap gap-1.5">
          <PriorityBadge priority={row.priority} />
          <StatusBadge status={row.status} compact />
        </div>
      ),
    },
    {
      key: 'sla',
      header: 'SLA',
      render: (row) => (
        <SLAIndicator
          state={row.sla_state}
          remainingLabel={formatSlaHours(row.sla_remaining_hours, row.sla_state)}
        />
      ),
    },
    {
      key: 'assignment',
      header: 'Assignment',
      render: (row) => (
        <AssignmentIndicator
          department={row.department_id}
          officerName={row.assigned_officer_name}
        />
      ),
    },
    {
      key: 'action',
      header: 'Inspect',
      align: 'right',
      render: (row) => (
        <Button variant="secondary" size="sm" className="whitespace-nowrap" asChild>
          <Link to={`/dashboard/cases/${row.grievance_id}`} state={{ returnTo }}>
            Open Case
            <ArrowUpRight className="h-3.5 w-3.5" aria-hidden="true" />
          </Link>
        </Button>
      ),
    },
  ];

  const overview = overviewQuery.data;
  const workspaceDef = workspaceDefQuery.data;
  const listData = grievancesQuery.data;

  const availableFilters = Array.isArray(workspaceDef?.available_filters)
    ? workspaceDef.available_filters
    : [];
  const domainFilterMeta = availableFilters.find((f) => f.filter_id === 'domain');
  const dynamicDomainOptions =
    domainFilterMeta?.options && domainFilterMeta.options.length > 0
      ? domainFilterMeta.options.map((opt) => ({
          value: opt,
          label: opt === 'ALL' ? 'All Authorized Domains' : opt,
        }))
      : [
          { value: 'ALL', label: 'All Authorized Domains' },
          { value: 'CYBERCRIME', label: 'Cybercrime' },
          { value: 'WOMEN_SAFETY', label: 'Women Safety' },
          { value: 'CHILD_PROTECTION', label: 'Child Protection' },
          { value: 'PROPERTY_THEFT', label: 'Property & Theft' },
        ];

  const loadError =
    grievancesQuery.error instanceof ApiClientError
      ? grievancesQuery.error
      : overviewQuery.error instanceof ApiClientError
        ? overviewQuery.error
        : null;

  return (
    <PageContainer>
      <PageHeader
        title={
          workspaceDef?.display_name
            ? `Authorized Department Queue — ${workspaceDef.display_name}`
            : 'Authorized Department Queue'
        }
        subtitle={
          user
            ? `Server-authorized grievances for ${user.display_name} (${user.department_name}). Metadata resolved from workspace ${workspaceDef?.workspace_id ?? user.workspace_ids[0] ?? 'default'}.`
            : 'Server-authorized grievance queue.'
        }
        breadcrumbs={[{ label: 'Dashboards' }, { label: 'Authorized Queue' }]}
        badge={
          <div className="flex flex-wrap items-center gap-1.5">
            {user ? (
              <span className="rounded-[var(--cipher-radius-xs)] border border-[var(--cipher-info)]/45 bg-[var(--cipher-info-subtle)] px-2 py-0.5 text-xs font-semibold text-[var(--cipher-info)]">
                {user.role_label}
              </span>
            ) : null}
            {workspaceDef?.dashboard_id ? (
              <span className="rounded-[var(--cipher-radius-xs)] border border-[var(--cipher-border)] bg-[var(--cipher-surface-elevated)] px-2 py-0.5 font-mono text-[11px] text-[var(--cipher-text-secondary)]">
                {workspaceDef.dashboard_id}
              </span>
            ) : null}
          </div>
        }
      />

      {workspaceDef?.sensitivity_restrictions &&
      workspaceDef.sensitivity_restrictions.length > 0 ? (
        <div className="flex flex-wrap items-center gap-1.5 text-[11px]">
          <span className="text-[var(--cipher-text-secondary)]">
            Workspace Safeguards:
          </span>
          {workspaceDef.sensitivity_restrictions.map((tag) => (
            <span
              key={tag}
              className="rounded-[var(--cipher-radius-xs)] border border-[var(--cipher-border)] bg-[var(--cipher-surface)] px-1.5 py-0.5 font-mono text-[10px] text-[var(--cipher-text-secondary)]"
            >
              {tag}
            </span>
          ))}
        </div>
      ) : null}

      {overview?.restricted_aggregate_note ? (
        <div
          role="note"
          className="rounded-[var(--cipher-radius-md)] border border-[var(--cipher-border)] bg-[var(--cipher-surface-elevated)] px-3 py-2 text-xs text-[var(--cipher-text-secondary)]"
        >
          {overview.restricted_aggregate_note}
        </div>
      ) : null}

      <ContentGrid columns={4}>
        <MetricCard
          label="Accessible Cases"
          value={overview ? String(overview.total_accessible_cases) : '—'}
          tone="info"
          icon={<FolderKanban className="h-4 w-4" />}
          helperText="Authorized within active scope"
        />
        <MetricCard
          label="Emergency Flagged"
          value={overview ? String(overview.emergency_cases) : '—'}
          tone="critical"
          icon={<AlertTriangle className="h-4 w-4" />}
          helperText="Prioritized at top of queue"
        />
        <MetricCard
          label="Unassigned Cases"
          value={overview ? String(overview.unassigned_cases) : '—'}
          tone="warning"
          icon={<UserMinus className="h-4 w-4" />}
          helperText="Awaiting officer ownership"
        />
        <MetricCard
          label="SLA At Risk / Breached"
          value={overview ? String(overview.sla_at_risk_or_breached) : '—'}
          tone="warning"
          icon={<Clock className="h-4 w-4" />}
          helperText="Deterministic SLA tracking"
        />
      </ContentGrid>

      <div className="space-y-3 rounded-[var(--cipher-radius-md)] border border-[var(--cipher-border)] bg-[var(--cipher-surface)] p-4">
        <TableHeader
          title="Grievance Queue"
          subtitle="URL-synchronized filters preserve context when navigating into Individual Case Intelligence."
          className="border-b-0 px-0 pt-0"
          actions={
            <>
              <SearchInput
                value={search}
                onChange={(val) => {
                  updateUrlFilter({ search: val });
                }}
                placeholder="Search case ID or title..."
                className="w-full sm:w-60"
              />
              <FilterControl
                label="Domain"
                value={domainFilter}
                onChange={(val) => {
                  updateUrlFilter({ domain: val });
                }}
                options={dynamicDomainOptions}
              />
              <FilterControl
                label="Status"
                value={statusFilter}
                onChange={(val) => {
                  updateUrlFilter({ status: val });
                }}
                options={[
                  { value: 'ALL', label: 'All Statuses' },
                  { value: 'SUBMITTED', label: 'Submitted' },
                  { value: 'TRIAGE', label: 'Triage' },
                  { value: 'IN_REVIEW', label: 'In Review' },
                  { value: 'CLARIFICATION_REQUESTED', label: 'Clarification Requested' },
                  { value: 'ASSIGNED', label: 'Assigned' },
                  { value: 'ESCALATED', label: 'Escalated' },
                  { value: 'RESOLVED', label: 'Resolved' },
                  { value: 'REOPENED', label: 'Reopened' },
                  { value: 'CLOSED', label: 'Closed' },
                ]}
              />
            </>
          }
        />

        {loadError ? (
          <ErrorState
            title="Unable to Load Authorized Queue"
            description={loadError.message}
            onRetry={() => {
              void overviewQuery.refetch();
              void grievancesQuery.refetch();
            }}
          />
        ) : grievancesQuery.isPending ? (
          <LoadingSkeleton lines={6} label="Loading authorized grievances" />
        ) : (
          <>
            <DataTable
              caption="Server-authorized grievance queue"
              columns={columns}
              rows={listData?.items ?? []}
              getRowKey={(row) => row.grievance_id}
              emptyState={
                <EmptyState
                  title="No matching authorized grievances"
                  description="Adjust search/filter parameters or inspect only records permitted for your active persona."
                />
              }
            />
            <PaginationControl
              page={listData?.page ?? page}
              pageSize={listData?.page_size ?? PAGE_SIZE}
              totalItems={listData?.total ?? 0}
              onPageChange={(nextPage) => {
                updateUrlFilter({ page: nextPage });
              }}
            />
          </>
        )}
      </div>
    </PageContainer>
  );
}
