import { useState } from 'react';
import {
  AlertTriangle,
  ArrowUpRight,
  Clock,
  FolderKanban,
  ShieldCheck,
} from 'lucide-react';
import { Link } from 'react-router-dom';
import {
  DataTable,
  FilterControl,
  MetricCard,
  PaginationControl,
  SearchInput,
  TableHeader,
  type DataTableColumn,
} from '@/shared/components/data-display';
import { EmptyState } from '@/shared/components/feedback';
import {
  AssignmentIndicator,
  CaseReference,
  DomainBadge,
  EmergencyIndicator,
  PriorityBadge,
  SLAIndicator,
  StatusBadge,
} from '@/shared/components/grievance';
import { PageContainer, PageHeader, ContentGrid } from '@/shared/components/layout';
import { Button } from '@/shared/components/ui';

interface AdminPreviewRow {
  trackingCode: string;
  title: string;
  domain: string;
  priority: string;
  status: string;
  slaState: string;
  slaRemaining: string;
  emergency: boolean;
  department: string;
  officer: string | null;
}

const DEMO_ADMIN_CASES: AdminPreviewRow[] = [
  {
    trackingCode: 'CIP-DEMO-2026-0042',
    title: 'Multi-channel payment credential compromise (Fictional)',
    domain: 'CYBERCRIME',
    priority: 'CRITICAL',
    status: 'ESCALATED',
    slaState: 'AT_RISK',
    slaRemaining: '3h 20m',
    emergency: true,
    department: 'Cyber Financial Cell',
    officer: 'Insp. R. Kulkarni',
  },
  {
    trackingCode: 'CIP-DEMO-2026-0043',
    title: 'Online stalking & impersonation report (Fictional)',
    domain: 'WOMEN_SAFETY',
    priority: 'HIGH',
    status: 'IN_REVIEW',
    slaState: 'ON_TRACK',
    slaRemaining: '19h 10m',
    emergency: false,
    department: 'Special Safeguarding Cell',
    officer: 'SI M. Nair',
  },
  {
    trackingCode: 'CIP-DEMO-2026-0044',
    title: 'Warehouse equipment theft grievance (Fictional)',
    domain: 'PROPERTY_THEFT',
    priority: 'MEDIUM',
    status: 'ASSIGNED',
    slaState: 'ON_TRACK',
    slaRemaining: '2d 6h',
    emergency: false,
    department: 'District Property Unit',
    officer: null,
  },
  {
    trackingCode: 'CIP-DEMO-2026-0045',
    title: 'Unclassified intake awaiting triage routing (Fictional)',
    domain: 'GENERAL_GRIEVANCES',
    priority: 'LOW',
    status: 'TRIAGE',
    slaState: 'PAUSED',
    slaRemaining: 'Awaiting Triage',
    emergency: false,
    department: 'Central Intake Desk',
    officer: null,
  },
];

export function AdminPreviewPage() {
  const [search, setSearch] = useState('');
  const [domainFilter, setDomainFilter] = useState('ALL');
  const [page, setPage] = useState(1);

  const filtered = DEMO_ADMIN_CASES.filter((item) => {
    const matchesDomain = domainFilter === 'ALL' || item.domain === domainFilter;
    const matchesSearch =
      !search ||
      item.trackingCode.toLowerCase().includes(search.toLowerCase()) ||
      item.title.toLowerCase().includes(search.toLowerCase());
    return matchesDomain && matchesSearch;
  });

  const columns: DataTableColumn<AdminPreviewRow>[] = [
    {
      key: 'case',
      header: 'Case Ref',
      render: (row) => (
        <div className="space-y-1">
          <CaseReference trackingCode={row.trackingCode} />
          {row.emergency ? (
            <div>
              <EmergencyIndicator active label="Emergency" />
            </div>
          ) : null}
        </div>
      ),
    },
    {
      key: 'subject',
      header: 'Subject & Domain',
      render: (row) => (
        <div className="min-w-[200px] space-y-1">
          <p className="text-sm font-medium text-[var(--cipher-text-primary)]">
            {row.title}
          </p>
          <DomainBadge domain={row.domain} />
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
        <SLAIndicator state={row.slaState} remainingLabel={row.slaRemaining} />
      ),
    },
    {
      key: 'assignment',
      header: 'Assignment',
      render: (row) => (
        <AssignmentIndicator department={row.department} officerName={row.officer} />
      ),
    },
    {
      key: 'action',
      header: 'Inspect',
      align: 'right',
      render: (row) => (
        <Button variant="secondary" size="sm" asChild>
          <Link to={`/preview/case/${row.trackingCode}`}>
            Open Case
            <ArrowUpRight className="h-3.5 w-3.5" aria-hidden="true" />
          </Link>
        </Button>
      ),
    },
  ];

  return (
    <PageContainer>
      <PageHeader
        title="Administrator Queue Overview (Layout Preview)"
        subtitle="Multi-domain department queue layout preview using the shared D02 design system. No live API or business logic is wired."
        breadcrumbs={[{ label: 'Dashboards' }, { label: 'Administrator Preview' }]}
        badge={
          <span className="rounded-[var(--cipher-radius-xs)] border border-[var(--cipher-warning)]/45 bg-[var(--cipher-warning-subtle)] px-2 py-0.5 text-xs font-semibold text-[var(--cipher-warning)]">
            Fictional Preview Data
          </span>
        }
      />

      <ContentGrid columns={4}>
        <MetricCard
          label="Open Queue (Demo)"
          value="124"
          tone="info"
          icon={<FolderKanban className="h-4 w-4" />}
          helperText="All authorized domains"
        />
        <MetricCard
          label="Emergency Flagged"
          value="4"
          tone="critical"
          icon={<AlertTriangle className="h-4 w-4" />}
          helperText="Highlighted for immediate triage"
        />
        <MetricCard
          label="SLA At Risk / Breached"
          value="11"
          tone="warning"
          icon={<Clock className="h-4 w-4" />}
          helperText="Rule-based SLA timers (D07)"
        />
        <MetricCard
          label="Resolved This Period"
          value="89"
          tone="success"
          icon={<ShieldCheck className="h-4 w-4" />}
          helperText="Officer-verified closures"
        />
      </ContentGrid>

      <div className="space-y-3 rounded-[var(--cipher-radius-md)] border border-[var(--cipher-border)] bg-[var(--cipher-surface)] p-4">
        <TableHeader
          title="Department Grievance Queue"
          subtitle="Select any sample row to inspect the Individual Case Intelligence layout preview."
          className="border-b-0 px-0 pt-0"
          actions={
            <>
              <SearchInput
                value={search}
                onChange={setSearch}
                className="w-full sm:w-64"
              />
              <FilterControl
                label="Domain"
                value={domainFilter}
                onChange={setDomainFilter}
                options={[
                  { value: 'ALL', label: 'All Domains' },
                  { value: 'CYBERCRIME', label: 'Cybercrime' },
                  { value: 'WOMEN_SAFETY', label: 'Women Safety' },
                  { value: 'PROPERTY_THEFT', label: 'Property & Theft' },
                  { value: 'GENERAL_GRIEVANCES', label: 'General Intake' },
                ]}
              />
            </>
          }
        />
        <DataTable
          caption="Administrator grievance queue layout preview"
          columns={columns}
          rows={filtered}
          getRowKey={(r) => r.trackingCode}
          emptyState={
            <EmptyState
              title="No matching preview cases"
              description="Reset filters to view fictional preview grievances."
            />
          }
        />
        <PaginationControl
          page={page}
          pageSize={10}
          totalItems={filtered.length}
          onPageChange={setPage}
        />
      </div>
    </PageContainer>
  );
}
