import type { components } from './types.generated';
import { getApiBaseUrl } from './config';
import { ApiClientError, type ApiErrorPayload } from './errors';

export type LivenessResponse = components['schemas']['LivenessResponse'];
export type ReadinessResponse = components['schemas']['ReadinessResponse'];
export type SystemInfoResponse = components['schemas']['SystemInfoResponse'];

const MUTATING_METHODS = new Set(['POST', 'PUT', 'PATCH', 'DELETE']);
const CSRF_COOKIE_NAME = 'cipher_csrf_token';

// CSRF token kept strictly in JS memory; never persisted in browser storage.
let inMemoryCsrfToken: string | null = null;

export function setCsrfToken(token: string | null): void {
  inMemoryCsrfToken = token;
}

export function getCsrfToken(): string | null {
  if (inMemoryCsrfToken) {
    return inMemoryCsrfToken;
  }
  if (typeof document !== 'undefined' && document.cookie) {
    const prefix = `${CSRF_COOKIE_NAME}=`;
    for (const part of document.cookie.split(';')) {
      const trimmed = part.trim();
      if (trimmed.startsWith(prefix)) {
        return decodeURIComponent(trimmed.slice(prefix.length));
      }
    }
  }
  return null;
}

export interface RequestOptions {
  method?: 'GET' | 'POST' | 'PUT' | 'PATCH' | 'DELETE';
  body?: unknown;
  headers?: Record<string, string>;
  signal?: AbortSignal;
}

async function parseErrorResponse(response: Response): Promise<ApiErrorPayload | null> {
  try {
    const contentType = response.headers.get('content-type') ?? '';
    if (
      contentType.includes('application/json') ||
      contentType.includes('application/problem+json')
    ) {
      return (await response.json()) as ApiErrorPayload;
    }
  } catch {
    return null;
  }
  return null;
}

export async function apiRequest<T>(
  path: string,
  options: RequestOptions = {},
): Promise<T> {
  const baseUrl = getApiBaseUrl();
  const normalizedPath = path.startsWith('/') ? path : `/${path}`;
  const url = `${baseUrl}${normalizedPath}`;
  const method = options.method ?? 'GET';

  const headers: Record<string, string> = {
    Accept: 'application/json',
    ...options.headers,
  };
  if (options.body !== undefined) {
    headers['Content-Type'] = 'application/json';
  }
  if (MUTATING_METHODS.has(method) && !headers['X-CSRF-Token']) {
    const csrf = getCsrfToken();
    if (csrf) {
      headers['X-CSRF-Token'] = csrf;
    }
  }

  let response: Response;
  try {
    response = await fetch(url, {
      method,
      headers,
      credentials: 'include',
      body: options.body !== undefined ? JSON.stringify(options.body) : undefined,
      signal: options.signal,
    });
  } catch (err) {
    if (err instanceof DOMException && err.name === 'AbortError') {
      throw new ApiClientError({
        message: 'Request was cancelled.',
        status: 0,
        code: 'REQUEST_ABORTED',
        isAborted: true,
      });
    }
    throw new ApiClientError({
      message: 'Unable to reach CIPHER backend service.',
      status: 0,
      code: 'NETWORK_UNAVAILABLE',
      isNetworkError: true,
    });
  }

  if (!response.ok) {
    const payload = await parseErrorResponse(response);
    throw new ApiClientError({
      message:
        payload?.error?.message ??
        payload?.detail ??
        `Request failed with HTTP ${String(response.status)}.`,
      status: response.status,
      code: payload?.error?.code ?? `HTTP_${String(response.status)}`,
      requestId:
        payload?.error?.request_id ?? response.headers.get('X-Request-ID') ?? undefined,
      details: payload?.error?.details,
    });
  }

  return (await response.json()) as T;
}

export function fetchLiveness(signal?: AbortSignal): Promise<LivenessResponse> {
  return apiRequest<LivenessResponse>('/health/live', { signal });
}

export async function fetchReadiness(
  signal?: AbortSignal,
): Promise<{ httpStatus: number; data: ReadinessResponse }> {
  const baseUrl = getApiBaseUrl();
  let response: Response;
  try {
    response = await fetch(`${baseUrl}/health/ready`, {
      method: 'GET',
      headers: { Accept: 'application/json' },
      credentials: 'include',
      signal,
    });
  } catch (err) {
    if (err instanceof DOMException && err.name === 'AbortError') {
      throw new ApiClientError({
        message: 'Readiness probe cancelled.',
        status: 0,
        code: 'REQUEST_ABORTED',
        isAborted: true,
      });
    }
    throw new ApiClientError({
      message: 'Unable to reach CIPHER backend service.',
      status: 0,
      code: 'NETWORK_UNAVAILABLE',
      isNetworkError: true,
    });
  }

  if (response.status !== 200 && response.status !== 503) {
    throw new ApiClientError({
      message: `Unexpected readiness status HTTP ${String(response.status)}.`,
      status: response.status,
      code: `HTTP_${String(response.status)}`,
    });
  }

  const data = (await response.json()) as ReadinessResponse;
  return { httpStatus: response.status, data };
}

export function fetchSystemInfo(signal?: AbortSignal): Promise<SystemInfoResponse> {
  return apiRequest<SystemInfoResponse>('/api/v1/system/info', { signal });
}
