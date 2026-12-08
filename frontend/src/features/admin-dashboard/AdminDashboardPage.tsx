import { useEffect, useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { Users } from 'lucide-react';
import { useLocation, useSearchParams } from 'react-router-dom';
import {
  ApiClientError,
  cipherQueryKeys,
  fetchDashboardOverview,
  fetchWorkspaceDefinition,
} from '@/shared/api';
import { useAuthSession } from '@/shared/auth';
import { PageContainer, PageHeader } from '@/shared/components/layout';
import { Button } from '@/shared/components/ui';
import { adminQueryKeys, listAdminGrievances } from './api/adminApi';
import { AdminOverviewKpis } from './components/AdminOverviewKpis';
import { AdminQueueTable } from './components/AdminQueueTable';
import { AdminQueueToolbar } from './components/AdminQueueToolbar';
import { DepartmentAnalytics } from './components/DepartmentAnalytics';
import { OperationalReadinessPanel } from './components/OperationalReadinessPanel';
import { QuickTriageDrawer } from './components/QuickTriageDrawer';
import { UnitWorkloadDrawer } from './components/UnitWorkloadDrawer';
import { WorkspaceMetadataBar, WorkspaceSwitcher } from './components/WorkspaceSwitcher';
import {
  ADMIN_PAGE_SIZE,
  buildAdminQueueSearchParams,
  clearQueueFilterParams,
  FALLBACK_DOMAIN_OPTIONS,
  formatDomainOptionLabel,
  getActiveFilterChips,
  parseAdminQueueParams,
  toAdminGrievanceListParams,
  type ActiveFilterChip,
  type AdminQueueFilterUpdates,
  type AdminSelectOption,
} from './utils/adminQueueHelpers';

export function AdminDashboardPage() {
  const { user, refreshSession } = useAuthSession();
  const location = useLocation();
  const [searchParams, setSearchParams] = useSearchParams();
  const [selectedCaseId, setSelectedCaseId] = useState<string | null>(null);
  const [workloadOpen, setWorkloadOpen] = useState(false);

  const userWorkspaces = user?.workspace_ids ?? [];
  const defaultWorkspace = userWorkspaces[0];
  const parsedState = parseAdminQueueParams(searchParams, userWorkspaces);
  const queryFilters = toAdminGrievanceListParams(parsedState);

  const overviewQuery = useQuery({
    queryKey: cipherQueryKeys.overview,
    queryFn: ({ signal }) => fetchDashboardOverview(signal),
  });

  const workspaceDefQuery = useQuery({
    queryKey: cipherQueryKeys.workspaceDefinition(parsedState.workspaceId),
    queryFn: ({ signal }) => fetchWorkspaceDefinition(parsedState.workspaceId, signal),
    enabled: Boolean(user),
  });

  const grievancesQuery = useQuery({
    queryKey: adminQueryKeys.grievanceList(queryFilters),
    queryFn: ({ signal }) => listAdminGrievances(queryFilters, signal),
  });

  useEffect(() => {
    const err = overviewQuery.error ?? grievancesQuery.error ?? workspaceDefQuery.error;
    if (err instanceof ApiClientError && err.status === 401) {
      void refreshSession();
    }
  }, [
    grievancesQuery.error,
    overviewQuery.error,
    refreshSession,
    workspaceDefQuery.error,
  ]);

  function updateUrlState(updates: AdminQueueFilterUpdates) {
    const next = buildAdminQueueSearchParams(searchParams, updates, defaultWorkspace);
    setSearchParams(next, { replace: true });
  }

  function handleResetFilters() {
    setSearchParams(clearQueueFilterParams(searchParams, true), { replace: true });
  }

  function handleClearQuickFilters() {
    setSearchParams(clearQueueFilterParams(searchParams, false), { replace: true });
  }

  function handleRemoveChip(key: ActiveFilterChip['key']) {
    switch (key) {
      case 'search':
        updateUrlState({ search: '' });
        break;
      case 'domain':
        updateUrlState({ domain: 'ALL' });
        break;
      case 'status':
        updateUrlState({ status: 'ALL' });
        break;
      case 'priority':
        updateUrlState({ priority: 'ALL' });
        break;
      case 'emergencyOnly':
        updateUrlState({ emergencyOnly: false });
        break;
      case 'unassignedOnly':
        updateUrlState({ unassignedOnly: false });
        break;
      case 'slaState':
        updateUrlState({ slaState: 'ALL' });
        break;
    }
  }

  const overview = overviewQuery.data;
  const workspaceDef = workspaceDefQuery.data;
  const listData = grievancesQuery.data;

  const availableFilters = Array.isArray(workspaceDef?.available_filters)
    ? workspaceDef.available_filters
    : [];
  const domainFilterMeta = availableFilters.find((f) => f.filter_id === 'domain');
  const dynamicDomainOptions: AdminSelectOption[] =
    domainFilterMeta?.options && domainFilterMeta.options.length > 0
      ? domainFilterMeta.options.map((opt) => ({
          value: opt,
          label: formatDomainOptionLabel(opt),
        }))
      : FALLBACK_DOMAIN_OPTIONS;

  const activeChips = getActiveFilterChips(parsedState, dynamicDomainOptions);
  const hasActiveFilters = activeChips.length > 0;
  const returnTo = `${location.pathname}${location.search}`;

  const overviewError =
    overviewQuery.error instanceof ApiClientError ? overviewQuery.error : null;

  const loadError =
    grievancesQuery.error instanceof ApiClientError
      ? grievancesQuery.error
      : overviewError;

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
            ? `Server-authorized grievances for ${user.display_name} (${user.department_name}).`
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
        actions={
          <div className="flex flex-wrap items-center gap-2">
            {user?.permissions.can_assign_cases ? (
              <Button
                variant="outline"
                size="sm"
                className="min-h-10 sm:min-h-8"
                onClick={() => {
                  setWorkloadOpen(true);
                }}
              >
                <Users className="h-3.5 w-3.5" aria-hidden="true" />
                Unit Workload
              </Button>
            ) : null}
            {parsedState.workspaceId ? (
              <WorkspaceSwitcher
                workspaceIds={userWorkspaces}
                activeWorkspaceId={parsedState.workspaceId}
                onWorkspaceChange={(nextWs) => {
                  updateUrlState({ workspace: nextWs });
                }}
              />
            ) : null}
          </div>
        }
      />

      <AdminOverviewKpis
        overview={overview}
        emergencyOnly={parsedState.emergencyOnly}
        unassignedOnly={parsedState.unassignedOnly}
        slaState={parsedState.slaState}
        hasActiveFilters={hasActiveFilters}
        onResetQuickFilters={handleClearQuickFilters}
        onToggleEmergencyOnly={() => {
          updateUrlState({ emergencyOnly: !parsedState.emergencyOnly });
        }}
        onToggleUnassignedOnly={() => {
          updateUrlState({ unassignedOnly: !parsedState.unassignedOnly });
        }}
        onToggleSlaAtRiskOrBreached={() => {
          updateUrlState({
            slaState:
              parsedState.slaState === 'AT_RISK_OR_BREACHED'
                ? 'ALL'
                : 'AT_RISK_OR_BREACHED',
          });
        }}
      />

      <section
        aria-label="Authorized Grievance Queue"
        className="space-y-3 rounded-[var(--cipher-radius-md)] border border-[var(--cipher-border)] bg-[var(--cipher-surface)] p-4"
      >
        <h2 className="sr-only">Authorized Grievance Queue</h2>
        <AdminQueueToolbar
          search={parsedState.search}
          domain={parsedState.domain}
          status={parsedState.status}
          priority={parsedState.priority}
          emergencyOnly={parsedState.emergencyOnly}
          unassignedOnly={parsedState.unassignedOnly}
          slaState={parsedState.slaState}
          sortBy={parsedState.sortBy}
          sortDir={parsedState.sortDir}
          pinEmergencyFirst={parsedState.pinEmergencyFirst}
          domainOptions={dynamicDomainOptions}
          activeChips={activeChips}
          isRefreshing={grievancesQuery.isFetching && !grievancesQuery.isPending}
          onSearchChange={(val) => {
            updateUrlState({ search: val });
          }}
          onDomainChange={(val) => {
            updateUrlState({ domain: val });
          }}
          onStatusChange={(val) => {
            updateUrlState({ status: val });
          }}
          onPriorityChange={(val) => {
            updateUrlState({ priority: val });
          }}
          onEmergencyOnlyChange={(checked) => {
            updateUrlState({ emergencyOnly: checked });
          }}
          onUnassignedOnlyChange={(checked) => {
            updateUrlState({ unassignedOnly: checked });
          }}
          onSlaStateChange={(val) => {
            updateUrlState({ slaState: val });
          }}
          onSortByChange={(val) => {
            updateUrlState({ sortBy: val });
          }}
          onSortDirToggle={() => {
            updateUrlState({ sortDir: parsedState.sortDir === 'asc' ? 'desc' : 'asc' });
          }}
          onPinEmergencyFirstChange={(checked) => {
            updateUrlState({ pinEmergencyFirst: checked });
          }}
          onRemoveChip={handleRemoveChip}
          onResetFilters={handleResetFilters}
        />

        <AdminQueueTable
          rows={listData?.items ?? []}
          total={listData?.total ?? 0}
          page={listData?.page ?? parsedState.page}
          pageSize={listData?.page_size ?? ADMIN_PAGE_SIZE}
          isLoading={grievancesQuery.isPending}
          error={loadError}
          hasActiveFilters={hasActiveFilters}
          returnTo={returnTo}
          selectedCaseId={selectedCaseId}
          onSelectCase={setSelectedCaseId}
          onPageChange={(nextPage) => {
            updateUrlState({ page: nextPage });
          }}
          onResetFilters={handleResetFilters}
          onRetry={() => {
            void overviewQuery.refetch();
            void workspaceDefQuery.refetch();
            void grievancesQuery.refetch();
          }}
        />
      </section>

      <DepartmentAnalytics
        overview={overview}
        isLoading={overviewQuery.isPending}
        error={overviewError}
        activeDomain={parsedState.domain}
        activeStatus={parsedState.status}
        hasSensitiveClearance={Boolean(user?.sensitive_clearance)}
        onToggleDomain={(domainKey) => {
          updateUrlState({
            domain: parsedState.domain === domainKey ? 'ALL' : domainKey,
          });
        }}
        onToggleStatus={(statusKey) => {
          updateUrlState({
            status: parsedState.status === statusKey ? 'ALL' : statusKey,
          });
        }}
        onRetry={() => {
          void overviewQuery.refetch();
        }}
      />

      <details className="rounded-[var(--cipher-radius-md)] border border-[var(--cipher-editorial-line)] bg-[var(--cipher-surface)] px-4 py-2.5">
        <summary className="cursor-pointer text-xs font-medium text-[var(--cipher-text-secondary)] hover:text-[var(--cipher-text-primary)]">
          Workspace Schema &amp; Sensitivity Restrictions
        </summary>
        <div className="pt-3">
          <WorkspaceMetadataBar
            workspaceDef={workspaceDef}
            restrictedAggregateNote={overview?.restricted_aggregate_note}
          />
        </div>
      </details>

      <OperationalReadinessPanel
        canExportMasked={Boolean(user?.permissions.can_export_masked)}
      />

      <QuickTriageDrawer
        grievanceId={selectedCaseId}
        returnTo={returnTo}
        onClose={() => {
          setSelectedCaseId(null);
        }}
      />

      <UnitWorkloadDrawer open={workloadOpen} onOpenChange={setWorkloadOpen} />
    </PageContainer>
  );
}
