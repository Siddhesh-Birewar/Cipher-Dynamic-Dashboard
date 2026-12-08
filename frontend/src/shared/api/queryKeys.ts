import type { QueryClient } from '@tanstack/react-query';

export interface GrievanceQueryFilters {
  search?: string;
  domain?: string;
  status?: string;
  priority?: string;
  emergency_only?: boolean;
  page?: number;
  page_size?: number;
}

export interface LocationQueryFilters {
  radius_meters?: number;
  time_window_days?: number;
  time_basis?: 'INCIDENT_OCCURRED_AT' | 'REGISTERED_AT';
  category_filter?: string | null;
}

export interface HistoricalCasesQueryFilters {
  domain_id?: string | null;
  category_id?: string | null;
  source_kind?: 'OPERATIONAL_CASE' | 'DATASET_CORPUS' | 'SOP_DOCUMENT' | null;
  verified_resolution_only?: boolean;
  time_window_days?: number | null;
  jurisdiction_scope?: 'SAME_JURISDICTION' | 'ALL_AUTHORIZED';
  limit?: number;
}

export const cipherQueryKeys = {
  authMe: ['auth', 'me'] as const,
  devPersonas: ['auth', 'personas'] as const,
  overview: ['dashboard', 'overview'] as const,
  adminOfficersPrefix: ['admin', 'officers'] as const,
  workspaceDefinition: (workspaceId?: string) =>
    ['dashboard', 'workspace-definition', workspaceId ?? 'default'] as const,
  grievanceLists: ['grievances', 'list'] as const,
  grievanceList: (filters: GrievanceQueryFilters) =>
    ['grievances', 'list', filters] as const,
  grievanceDetails: ['grievances', 'detail'] as const,
  grievanceDetail: (grievanceId: string) =>
    ['grievances', 'detail', grievanceId] as const,
  grievanceIntake: (grievanceId: string) =>
    ['grievances', 'intake', grievanceId] as const,
  grievanceAiIntelligence: (grievanceId: string) =>
    ['grievances', 'ai-intelligence', grievanceId] as const,
  grievancePriorityAssessment: (grievanceId: string) =>
    ['grievances', 'priority-assessment', grievanceId] as const,
  caseDashboardDefinition: (grievanceId: string) =>
    ['grievances', 'dashboard-definition', grievanceId] as const,
  grievanceTimeline: (grievanceId: string) =>
    ['grievances', 'timeline', grievanceId] as const,
  resolutionPrediction: (grievanceId: string) =>
    ['grievances', 'resolution-prediction', grievanceId] as const,
  resolutionPredictionResearchPreviewPrefix: (grievanceId: string) =>
    ['grievances', 'resolution-prediction', 'research-preview', grievanceId] as const,
  resolutionPredictionResearchPreview: (
    grievanceId: string,
    caseVersion: number | string,
    actorId: string,
    mode: 'auto' | 'intake' | 'checkpoint' = 'auto',
  ) =>
    [
      'grievances',
      'resolution-prediction',
      'research-preview',
      grievanceId,
      caseVersion,
      actorId,
      mode,
    ] as const,
  grievanceLifecycle: (grievanceId: string) =>
    ['grievances', 'lifecycle', grievanceId] as const,
  grievanceEvidence: (grievanceId: string) =>
    ['grievances', 'evidence', grievanceId] as const,
  evidenceOcr: (grievanceId: string, evidenceId: string) =>
    ['grievances', 'evidence-ocr', grievanceId, evidenceId] as const,
  evidenceAccessHistory: (grievanceId: string, evidenceId: string) =>
    ['grievances', 'evidence-history', grievanceId, evidenceId] as const,
  grievanceLocationRoot: (grievanceId: string) =>
    ['grievances', 'location', grievanceId] as const,
  grievanceLocation: (grievanceId: string, filters: LocationQueryFilters = {}) =>
    ['grievances', 'location', grievanceId, filters] as const,
  grievanceHistoricalCasesRoot: (grievanceId: string) =>
    ['grievances', 'historical-cases', grievanceId] as const,
  grievanceHistoricalCases: (
    grievanceId: string,
    filters: HistoricalCasesQueryFilters = {},
  ) => ['grievances', 'historical-cases', grievanceId, filters] as const,
  grievanceDuplicates: (grievanceId: string) =>
    ['grievances', 'duplicates', grievanceId] as const,
  grievanceSla: (grievanceId: string) => ['grievances', 'sla', grievanceId] as const,
  grievanceWorkflow: (grievanceId: string) =>
    ['grievances', 'workflow', grievanceId] as const,
  grievanceCommunications: (grievanceId: string) =>
    ['grievances', 'communications', grievanceId] as const,
  grievanceConsolidatedTimelinePrefix: (grievanceId: string) =>
    ['grievances', 'timeline-consolidated', grievanceId] as const,
  grievanceConsolidatedTimeline: (
    grievanceId: string,
    scope: 'OFFICER_INTERNAL' | 'CITIZEN_SAFE',
    category: string | null,
    page: number,
  ) =>
    [
      'grievances',
      'timeline-consolidated',
      grievanceId,
      scope,
      category ?? 'ALL',
      page,
    ] as const,
  grievanceAuditPrefix: (grievanceId: string) =>
    ['grievances', 'audit', grievanceId] as const,
  grievanceAudit: (grievanceId: string, page: number) =>
    ['grievances', 'audit', grievanceId, page] as const,
  grievanceAnalytics: (grievanceId: string) =>
    ['grievances', 'analytics', grievanceId] as const,
};

/**
 * Invalidate all shared admin queue, officer workload, and individual case intelligence
 * queries after any case mutation from either dashboard.
 */
export function invalidateCrossDashboardCaseQueries(
  queryClient: QueryClient,
  grievanceId: string,
): void {
  const keysToInvalidate = [
    cipherQueryKeys.grievanceLists,
    cipherQueryKeys.overview,
    cipherQueryKeys.adminOfficersPrefix,
    cipherQueryKeys.grievanceDetail(grievanceId),
    cipherQueryKeys.caseDashboardDefinition(grievanceId),
    cipherQueryKeys.grievanceTimeline(grievanceId),
    cipherQueryKeys.grievanceLifecycle(grievanceId),
    cipherQueryKeys.grievanceAiIntelligence(grievanceId),
    cipherQueryKeys.grievancePriorityAssessment(grievanceId),
    cipherQueryKeys.resolutionPrediction(grievanceId),
    cipherQueryKeys.resolutionPredictionResearchPreviewPrefix(grievanceId),
    cipherQueryKeys.grievanceEvidence(grievanceId),
    cipherQueryKeys.grievanceLocationRoot(grievanceId),
    cipherQueryKeys.grievanceHistoricalCasesRoot(grievanceId),
    cipherQueryKeys.grievanceDuplicates(grievanceId),
    cipherQueryKeys.grievanceSla(grievanceId),
    cipherQueryKeys.grievanceWorkflow(grievanceId),
    cipherQueryKeys.grievanceCommunications(grievanceId),
    cipherQueryKeys.grievanceConsolidatedTimelinePrefix(grievanceId),
    cipherQueryKeys.grievanceAuditPrefix(grievanceId),
    cipherQueryKeys.grievanceAnalytics(grievanceId),
  ] as const;

  for (const queryKey of keysToInvalidate) {
    void queryClient.invalidateQueries({ queryKey });
  }
}

/**
 * Validate router-state returnTo targets strictly to internal /dashboard/admin routes,
 * rejecting protocol-relative URLs, backslashes, control chars, traversal, and external hosts.
 */
export function sanitizeAdminReturnToPath(candidate: unknown): string {
  if (typeof candidate !== 'string') {
    return '/dashboard/admin';
  }
  const trimmed = candidate.trim();
  if (
    !trimmed.startsWith('/dashboard/admin') ||
    trimmed.startsWith('//') ||
    trimmed.includes('\\')
  ) {
    return '/dashboard/admin';
  }
  for (let i = 0; i < trimmed.length; i += 1) {
    const code = trimmed.charCodeAt(i);
    if (code < 32 || code === 127) {
      return '/dashboard/admin';
    }
  }
  try {
    const parsed = new URL(trimmed, 'https://cipher.local');
    if (
      parsed.origin === 'https://cipher.local' &&
      parsed.pathname === '/dashboard/admin'
    ) {
      return `${parsed.pathname}${parsed.search}`;
    }
  } catch {
    // Reject malformed URLs and fall back cleanly.
  }
  return '/dashboard/admin';
}
