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

export const cipherQueryKeys = {
  authMe: ['auth', 'me'] as const,
  devPersonas: ['auth', 'personas'] as const,
  overview: ['dashboard', 'overview'] as const,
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
};
