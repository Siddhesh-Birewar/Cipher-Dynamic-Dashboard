export interface GrievanceQueryFilters {
  search?: string;
  domain?: string;
  status?: string;
  priority?: string;
  emergency_only?: boolean;
  page?: number;
  page_size?: number;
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
  grievanceLifecycle: (grievanceId: string) =>
    ['grievances', 'lifecycle', grievanceId] as const,
  grievanceEvidence: (grievanceId: string) =>
    ['grievances', 'evidence', grievanceId] as const,
  evidenceOcr: (grievanceId: string, evidenceId: string) =>
    ['grievances', 'evidence-ocr', grievanceId, evidenceId] as const,
  evidenceAccessHistory: (grievanceId: string, evidenceId: string) =>
    ['grievances', 'evidence-history', grievanceId, evidenceId] as const,
};
