import type {
  AdminGrievanceListParams,
  AdminQueueSortBy,
  AdminQueueSortDir,
  AdminSlaFilter,
} from '../api/adminApi';

export const ADMIN_PAGE_SIZE = 10;

export interface AdminSelectOption {
  value: string;
  label: string;
}

export const STATUS_FILTER_OPTIONS: AdminSelectOption[] = [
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
];

export const PRIORITY_FILTER_OPTIONS: AdminSelectOption[] = [
  { value: 'ALL', label: 'All Priorities' },
  { value: 'P1', label: 'P1 · Critical' },
  { value: 'P2', label: 'P2 · High' },
  { value: 'P3', label: 'P3 · Medium' },
  { value: 'P4', label: 'P4 · Low' },
];

export const SLA_FILTER_OPTIONS: AdminSelectOption[] = [
  { value: 'ALL', label: 'All SLA States' },
  { value: 'AT_RISK_OR_BREACHED', label: 'At Risk or Breached' },
  { value: 'BREACHED', label: 'Breached' },
  { value: 'AT_RISK', label: 'At Risk' },
  { value: 'ON_TRACK', label: 'On Track' },
  { value: 'PAUSED', label: 'Paused' },
];

export const SORT_BY_OPTIONS: AdminSelectOption[] = [
  { value: 'sla_due_at', label: 'SLA Due' },
  { value: 'priority', label: 'Priority' },
  { value: 'created_at', label: 'Created' },
  { value: 'updated_at', label: 'Updated' },
  { value: 'status', label: 'Status' },
];

export const ALLOWED_STATUS_TRANSITIONS: Record<string, readonly string[]> = {
  SUBMITTED: ['TRIAGE', 'IN_REVIEW', 'ASSIGNED', 'ESCALATED'],
  TRIAGE: ['IN_REVIEW', 'CLARIFICATION_REQUESTED', 'ASSIGNED', 'ESCALATED', 'CLOSED'],
  IN_REVIEW: ['CLARIFICATION_REQUESTED', 'ASSIGNED', 'ESCALATED', 'RESOLVED', 'CLOSED'],
  CLARIFICATION_REQUESTED: ['IN_REVIEW', 'ASSIGNED', 'ESCALATED', 'CLOSED'],
  ASSIGNED: ['IN_REVIEW', 'CLARIFICATION_REQUESTED', 'ESCALATED', 'RESOLVED'],
  ESCALATED: ['IN_REVIEW', 'ASSIGNED', 'RESOLVED', 'CLOSED'],
  RESOLVED: ['REOPENED', 'CLOSED'],
  REOPENED: ['IN_REVIEW', 'ASSIGNED', 'ESCALATED', 'RESOLVED'],
  CLOSED: ['REOPENED'],
};

const STATUS_LABELS: Record<string, string> = {
  SUBMITTED: 'Submitted',
  TRIAGE: 'Triage',
  IN_REVIEW: 'In Review',
  CLARIFICATION_REQUESTED: 'Clarification Requested',
  ASSIGNED: 'Assigned',
  ESCALATED: 'Escalated',
  RESOLVED: 'Resolved',
  REOPENED: 'Reopened',
  CLOSED: 'Closed',
};

export function formatStatusOptionLabel(status: string): string {
  return STATUS_LABELS[status] ?? status;
}

export function formatShortTimestamp(isoTimestamp: string): string {
  const parsed = new Date(isoTimestamp);
  if (Number.isNaN(parsed.getTime())) {
    return isoTimestamp;
  }
  return parsed.toLocaleString(undefined, {
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  });
}

export const FALLBACK_DOMAIN_OPTIONS: AdminSelectOption[] = [
  { value: 'ALL', label: 'All Authorized Domains' },
  { value: 'CYBERCRIME', label: 'Cybercrime' },
  { value: 'WOMEN_SAFETY', label: 'Women Safety' },
  { value: 'CHILD_PROTECTION', label: 'Child Protection' },
  { value: 'PROPERTY_THEFT', label: 'Property & Theft' },
];

const WORKSPACE_LABELS: Record<string, string> = {
  DISTRICT_OVERVIEW: 'District Overview',
  CYBERCRIME_WORKSPACE: 'Cybercrime Workspace',
  WOMEN_SAFETY: 'Women Safety (Restricted)',
  CHILD_PROTECTION: 'Child Protection (Restricted)',
  SENSITIVE_CONTENT_REVIEW: 'Sensitive Content Review',
  GENERAL_GRIEVANCES: 'General Grievances',
};

const DOMAIN_LABELS: Record<string, string> = {
  ALL: 'All Authorized Domains',
  CYBERCRIME: 'Cybercrime',
  WOMEN_SAFETY: 'Women Safety',
  CHILD_PROTECTION: 'Child Protection',
  PROPERTY_THEFT: 'Property & Theft',
  GENERAL_GRIEVANCES: 'General Grievances',
};

const VALID_PRIORITIES = new Set(['P1', 'P2', 'P3', 'P4']);
const VALID_SLA_FILTERS = new Set<string>([
  'AT_RISK_OR_BREACHED',
  'BREACHED',
  'AT_RISK',
  'ON_TRACK',
  'PAUSED',
]);
const VALID_SORT_BY = new Set<string>([
  'sla_due_at',
  'priority',
  'created_at',
  'updated_at',
  'status',
]);

export const DEFAULT_SORT_BY: AdminQueueSortBy = 'sla_due_at';
export const DEFAULT_SORT_DIR: AdminQueueSortDir = 'asc';

export interface ParsedAdminQueueState {
  workspaceId: string | undefined;
  search: string;
  domain: string;
  status: string;
  priority: string;
  emergencyOnly: boolean;
  unassignedOnly: boolean;
  slaState: string;
  sortBy: AdminQueueSortBy;
  sortDir: AdminQueueSortDir;
  pinEmergencyFirst: boolean;
  page: number;
}

export interface AdminQueueFilterUpdates {
  workspace?: string;
  search?: string;
  domain?: string;
  status?: string;
  priority?: string;
  emergencyOnly?: boolean;
  unassignedOnly?: boolean;
  slaState?: string;
  sortBy?: AdminQueueSortBy;
  sortDir?: AdminQueueSortDir;
  pinEmergencyFirst?: boolean;
  page?: number;
}

export interface ActiveFilterChip {
  key:
    | 'search'
    | 'domain'
    | 'status'
    | 'priority'
    | 'emergencyOnly'
    | 'unassignedOnly'
    | 'slaState';
  label: string;
  valueLabel: string;
}

export function formatWorkspaceLabel(workspaceId: string): string {
  const known = WORKSPACE_LABELS[workspaceId];
  if (known) {
    return known;
  }
  return workspaceId
    .replace(/[_-]+/g, ' ')
    .toLowerCase()
    .replace(/\b\w/g, (ch) => ch.toUpperCase());
}

export function formatDomainOptionLabel(domainId: string): string {
  const known = DOMAIN_LABELS[domainId];
  if (known) {
    return known;
  }
  return domainId
    .replace(/[_-]+/g, ' ')
    .toLowerCase()
    .replace(/\b\w/g, (ch) => ch.toUpperCase());
}

export function formatSlaHours(hours: number, slaState: string): string {
  if (slaState === 'BREACHED' || hours < 0) {
    return `Breached (${String(Math.abs(hours))}h overdue)`;
  }
  return `${String(hours)}h remaining`;
}

export function parseAdminQueueParams(
  searchParams: URLSearchParams,
  userWorkspaces: readonly string[],
): ParsedAdminQueueState {
  const requestedWorkspace = searchParams.get('workspace');
  const defaultWorkspace = userWorkspaces[0];
  const workspaceId =
    requestedWorkspace && userWorkspaces.includes(requestedWorkspace)
      ? requestedWorkspace
      : defaultWorkspace;

  const search = searchParams.get('search') ?? '';
  const domain = searchParams.get('domain') ?? 'ALL';
  const status = searchParams.get('status') ?? 'ALL';
  const rawPriority = searchParams.get('priority') ?? 'ALL';
  const priority = VALID_PRIORITIES.has(rawPriority) ? rawPriority : 'ALL';
  const emergencyOnly = searchParams.get('emergency_only') === 'true';
  const unassignedOnly = searchParams.get('unassigned_only') === 'true';

  const rawSla = searchParams.get('sla_state') ?? 'ALL';
  const slaState = VALID_SLA_FILTERS.has(rawSla) ? rawSla : 'ALL';

  const rawSortBy = searchParams.get('sort_by') ?? DEFAULT_SORT_BY;
  const sortBy = (
    VALID_SORT_BY.has(rawSortBy) ? rawSortBy : DEFAULT_SORT_BY
  ) as AdminQueueSortBy;

  const rawSortDir = searchParams.get('sort_dir') ?? DEFAULT_SORT_DIR;
  const sortDir: AdminQueueSortDir = rawSortDir === 'desc' ? 'desc' : 'asc';

  const pinEmergencyFirst = searchParams.get('pin_emergency_first') !== 'false';

  const rawPage = Number(searchParams.get('page') ?? '1');
  const page = Number.isFinite(rawPage) && rawPage >= 1 ? Math.floor(rawPage) : 1;

  return {
    workspaceId,
    search,
    domain,
    status,
    priority,
    emergencyOnly,
    unassignedOnly,
    slaState,
    sortBy,
    sortDir,
    pinEmergencyFirst,
    page,
  };
}

export function toAdminGrievanceListParams(
  state: ParsedAdminQueueState,
): AdminGrievanceListParams {
  return {
    search: state.search.trim() || undefined,
    domain: state.domain !== 'ALL' ? state.domain : undefined,
    status: state.status !== 'ALL' ? state.status : undefined,
    priority: state.priority !== 'ALL' ? state.priority : undefined,
    emergency_only: state.emergencyOnly || undefined,
    unassigned_only: state.unassignedOnly || undefined,
    sla_state: state.slaState !== 'ALL' ? (state.slaState as AdminSlaFilter) : undefined,
    sort_by: state.sortBy,
    sort_dir: state.sortDir,
    pin_emergency_first: state.pinEmergencyFirst,
    page: state.page,
    page_size: ADMIN_PAGE_SIZE,
  };
}

export function buildAdminQueueSearchParams(
  current: URLSearchParams,
  updates: AdminQueueFilterUpdates,
  defaultWorkspace?: string,
): URLSearchParams {
  const next = new URLSearchParams(current);

  const applyStringParam = (key: string, val: string | undefined, defaultVal: string) => {
    if (val === undefined) return;
    const normalized = key === 'search' ? val.trim() : val;
    if (!normalized || normalized === defaultVal) {
      next.delete(key);
    } else {
      next.set(key, val);
    }
  };

  if (updates.workspace !== undefined) {
    if (!updates.workspace || updates.workspace === defaultWorkspace) {
      next.delete('workspace');
    } else {
      next.set('workspace', updates.workspace);
    }
  }

  applyStringParam('search', updates.search, '');
  applyStringParam('domain', updates.domain, 'ALL');
  applyStringParam('status', updates.status, 'ALL');
  applyStringParam('priority', updates.priority, 'ALL');
  applyStringParam('sla_state', updates.slaState, 'ALL');
  applyStringParam('sort_by', updates.sortBy, DEFAULT_SORT_BY);
  applyStringParam('sort_dir', updates.sortDir, DEFAULT_SORT_DIR);

  if (updates.emergencyOnly !== undefined) {
    if (updates.emergencyOnly) {
      next.set('emergency_only', 'true');
    } else {
      next.delete('emergency_only');
    }
  }

  if (updates.unassignedOnly !== undefined) {
    if (updates.unassignedOnly) {
      next.set('unassigned_only', 'true');
    } else {
      next.delete('unassigned_only');
    }
  }

  if (updates.pinEmergencyFirst !== undefined) {
    if (updates.pinEmergencyFirst) {
      next.delete('pin_emergency_first');
    } else {
      next.set('pin_emergency_first', 'false');
    }
  }

  if (updates.page !== undefined) {
    if (updates.page <= 1) {
      next.delete('page');
    } else {
      next.set('page', String(updates.page));
    }
  } else {
    next.delete('page');
  }

  return next;
}

export function clearQueueFilterParams(
  current: URLSearchParams,
  resetSort = false,
): URLSearchParams {
  const next = new URLSearchParams(current);
  next.delete('search');
  next.delete('domain');
  next.delete('status');
  next.delete('priority');
  next.delete('emergency_only');
  next.delete('unassigned_only');
  next.delete('sla_state');
  next.delete('page');
  if (resetSort) {
    next.delete('sort_by');
    next.delete('sort_dir');
    next.delete('pin_emergency_first');
  }
  return next;
}

export function getActiveFilterChips(
  state: ParsedAdminQueueState,
  domainOptions: readonly AdminSelectOption[],
): ActiveFilterChip[] {
  const chips: ActiveFilterChip[] = [];

  if (state.search.trim()) {
    chips.push({
      key: 'search',
      label: 'Search',
      valueLabel: `"${state.search.trim()}"`,
    });
  }

  if (state.domain !== 'ALL') {
    const matched = domainOptions.find((opt) => opt.value === state.domain);
    chips.push({
      key: 'domain',
      label: 'Domain',
      valueLabel: matched?.label ?? formatDomainOptionLabel(state.domain),
    });
  }

  if (state.status !== 'ALL') {
    const matched = STATUS_FILTER_OPTIONS.find((opt) => opt.value === state.status);
    chips.push({
      key: 'status',
      label: 'Status',
      valueLabel: matched?.label ?? state.status,
    });
  }

  if (state.priority !== 'ALL') {
    const matched = PRIORITY_FILTER_OPTIONS.find((opt) => opt.value === state.priority);
    chips.push({
      key: 'priority',
      label: 'Priority',
      valueLabel: matched?.label ?? state.priority,
    });
  }

  if (state.emergencyOnly) {
    chips.push({
      key: 'emergencyOnly',
      label: 'Emergency',
      valueLabel: 'Emergency Only',
    });
  }

  if (state.unassignedOnly) {
    chips.push({
      key: 'unassignedOnly',
      label: 'Assignment',
      valueLabel: 'Unassigned Only',
    });
  }

  if (state.slaState !== 'ALL') {
    const matched = SLA_FILTER_OPTIONS.find((opt) => opt.value === state.slaState);
    chips.push({
      key: 'slaState',
      label: 'SLA',
      valueLabel: matched?.label ?? state.slaState,
    });
  }

  return chips;
}
