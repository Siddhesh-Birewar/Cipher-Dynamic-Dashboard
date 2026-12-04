import { QueryClient } from '@tanstack/react-query';
import { ApiClientError, isAbortLikeError } from './errors';

export function shouldRetryQuery(failureCount: number, error: unknown): boolean {
  if (isAbortLikeError(error)) {
    return false;
  }
  if (error instanceof ApiClientError) {
    // Do not retry client errors (4xx) or explicit 503 readiness unavailability
    if (error.status >= 400 && error.status < 500) {
      return false;
    }
    if (error.status === 503) {
      return false;
    }
  }
  return failureCount < 1;
}

export function createAppQueryClient(): QueryClient {
  return new QueryClient({
    defaultOptions: {
      queries: {
        retry: shouldRetryQuery,
        staleTime: 15_000,
        refetchOnWindowFocus: false,
      },
      mutations: {
        retry: false,
      },
    },
  });
}
