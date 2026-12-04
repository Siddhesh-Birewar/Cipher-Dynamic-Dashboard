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
  grievanceLists: ['grievances', 'list'] as const,
  grievanceList: (filters: GrievanceQueryFilters) =>
    ['grievances', 'list', filters] as const,
  grievanceDetails: ['grievances', 'detail'] as const,
  grievanceDetail: (grievanceId: string) =>
    ['grievances', 'detail', grievanceId] as const,
  grievanceTimeline: (grievanceId: string) =>
    ['grievances', 'timeline', grievanceId] as const,
};
