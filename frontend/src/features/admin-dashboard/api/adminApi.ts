import { apiRequest, type PaginatedGrievanceResponse } from '@/shared/api';
import type { components, operations } from '@/shared/api/types.generated';

export type EligibleOfficerItem = components['schemas']['EligibleOfficerItem'];
export type EligibleOfficersResponse = components['schemas']['EligibleOfficersResponse'];
export type GrievanceAssignmentUpdate =
  components['schemas']['GrievanceAssignmentUpdate'];
export type GrievanceAssignmentUpdateResponse =
  components['schemas']['GrievanceAssignmentUpdateResponse'];

export type AdminGrievanceListParams = NonNullable<
  operations['list_admin_grievances_api_v1_admin_grievances_get']['parameters']['query']
>;
export type AdminQueueSortBy = NonNullable<AdminGrievanceListParams['sort_by']>;
export type AdminQueueSortDir = NonNullable<AdminGrievanceListParams['sort_dir']>;
export type AdminSlaFilter = NonNullable<AdminGrievanceListParams['sla_state']>;

export const adminQueryKeys = {
  // Shares the ['grievances', 'list'] prefix so CaseDetailPage invalidations refresh admin queues automatically.
  grievanceList: (filters: AdminGrievanceListParams) =>
    ['grievances', 'list', 'admin', filters] as const,
  eligibleOfficersPrefix: ['admin', 'officers'] as const,
  eligibleOfficers: (grievanceId?: string) =>
    ['admin', 'officers', grievanceId ?? 'all'] as const,
};

export function listAdminGrievances(
  params: AdminGrievanceListParams = {},
  signal?: AbortSignal,
): Promise<PaginatedGrievanceResponse> {
  const query = new URLSearchParams();
  if (params.search?.trim()) {
    query.set('search', params.search.trim());
  }
  if (params.domain && params.domain !== 'ALL') {
    query.set('domain', params.domain);
  }
  if (params.status && params.status !== 'ALL') {
    query.set('status', params.status);
  }
  if (params.priority && params.priority !== 'ALL') {
    query.set('priority', params.priority);
  }
  if (params.emergency_only) {
    query.set('emergency_only', 'true');
  }
  if (params.unassigned_only) {
    query.set('unassigned_only', 'true');
  }
  if (params.sla_state) {
    query.set('sla_state', params.sla_state);
  }
  if (params.assigned_officer_id) {
    query.set('assigned_officer_id', params.assigned_officer_id);
  }
  if (params.sort_by) {
    query.set('sort_by', params.sort_by);
  }
  if (params.sort_dir) {
    query.set('sort_dir', params.sort_dir);
  }
  if (params.pin_emergency_first !== undefined) {
    query.set('pin_emergency_first', String(params.pin_emergency_first));
  }
  if (params.page && params.page > 1) {
    query.set('page', String(params.page));
  }
  if (params.page_size) {
    query.set('page_size', String(params.page_size));
  }

  const suffix = query.toString() ? `?${query.toString()}` : '';
  return apiRequest<PaginatedGrievanceResponse>(`/api/v1/admin/grievances${suffix}`, {
    signal,
  });
}

export function listEligibleOfficers(
  grievanceId?: string,
  signal?: AbortSignal,
): Promise<EligibleOfficersResponse> {
  const suffix = grievanceId ? `?grievance_id=${encodeURIComponent(grievanceId)}` : '';
  return apiRequest<EligibleOfficersResponse>(`/api/v1/admin/officers${suffix}`, {
    signal,
  });
}

export function updateGrievanceAssignment(
  grievanceId: string,
  payload: GrievanceAssignmentUpdate,
): Promise<GrievanceAssignmentUpdateResponse> {
  return apiRequest<GrievanceAssignmentUpdateResponse>(
    `/api/v1/admin/grievances/${encodeURIComponent(grievanceId)}/assignment`,
    {
      method: 'PATCH',
      body: payload,
    },
  );
}
