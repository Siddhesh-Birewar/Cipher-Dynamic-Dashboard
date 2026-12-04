import { useQuery } from '@tanstack/react-query';
import {
  fetchLiveness,
  fetchReadiness,
  fetchSystemInfo,
  type LivenessResponse,
  type ReadinessResponse,
  type SystemInfoResponse,
} from './client';
import type { ApiClientError } from './errors';

export type BackendConnectivityStatus =
  'connecting' | 'available' | 'dependency_unavailable' | 'backend_unavailable';

export interface BackendStatusResult {
  connectivity: BackendConnectivityStatus;
  liveness: LivenessResponse | null;
  readiness: ReadinessResponse | null;
  systemInfo: SystemInfoResponse | null;
  errorMessage: string | null;
  isFetching: boolean;
  refetch: () => void;
}

interface ProbeSnapshot {
  liveness: LivenessResponse;
  readiness: ReadinessResponse;
  systemInfo: SystemInfoResponse;
}

export function useBackendStatus(): BackendStatusResult {
  const query = useQuery<ProbeSnapshot, ApiClientError>({
    queryKey: ['system', 'backend-status'],
    queryFn: async ({ signal }) => {
      const [liveness, readinessRes, systemInfo] = await Promise.all([
        fetchLiveness(signal),
        fetchReadiness(signal),
        fetchSystemInfo(signal),
      ]);
      return {
        liveness,
        readiness: readinessRes.data,
        systemInfo,
      };
    },
    refetchInterval: 30_000,
  });

  let connectivity: BackendConnectivityStatus;
  let errorMessage: string | null = null;

  if (query.isPending) {
    connectivity = 'connecting';
  } else if (query.isError) {
    connectivity = 'backend_unavailable';
    errorMessage = query.error.message;
  } else if (query.data.readiness.status !== 'ready') {
    connectivity = 'dependency_unavailable';
    const dbDetail = query.data.readiness.dependencies.database?.detail;
    errorMessage = dbDetail ?? 'One or more backend dependencies are unavailable.';
  } else {
    connectivity = 'available';
  }

  return {
    connectivity,
    liveness: query.data?.liveness ?? null,
    readiness: query.data?.readiness ?? null,
    systemInfo: query.data?.systemInfo ?? null,
    errorMessage,
    isFetching: query.isFetching,
    refetch: () => {
      void query.refetch();
    },
  };
}
