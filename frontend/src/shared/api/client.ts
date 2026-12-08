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

function extractDownloadFilename(headerValue: string | null, fallback: string): string {
  if (!headerValue) {
    return fallback;
  }
  const match = /filename="?([^";\n]+)"?/i.exec(headerValue);
  return match && match[1] ? match[1].trim() : fallback;
}

export async function apiDownloadBlob(
  path: string,
  options: { method?: 'POST' | 'GET'; body?: unknown; fallbackFilename: string },
): Promise<{ blob: Blob; filename: string }> {
  const baseUrl = getApiBaseUrl();
  const normalizedPath = path.startsWith('/') ? path : `/${path}`;
  const url = `${baseUrl}${normalizedPath}`;
  const method = options.method ?? 'POST';

  const headers: Record<string, string> = {};
  if (options.body !== undefined) {
    headers['Content-Type'] = 'application/json';
  }
  if (MUTATING_METHODS.has(method)) {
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
    });
  } catch {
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
        `Download failed with HTTP ${String(response.status)}.`,
      status: response.status,
      code: payload?.error?.code ?? `HTTP_${String(response.status)}`,
      requestId:
        payload?.error?.request_id ?? response.headers.get('X-Request-ID') ?? undefined,
      details: payload?.error?.details,
    });
  }

  const blob = await response.blob();
  const filename = extractDownloadFilename(
    response.headers.get('Content-Disposition'),
    options.fallbackFilename,
  );
  return { blob, filename };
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

export function resolveApiAssetUrl(path: string): string {
  const baseUrl = getApiBaseUrl();
  if (/^https?:\/\//i.test(path)) {
    return path;
  }
  const normalizedPath = path.startsWith('/') ? path : `/${path}`;
  return `${baseUrl}${normalizedPath}`;
}

export interface MultipartUploadOptions {
  onProgress?: (percent: number) => void;
  signal?: AbortSignal;
}

export function uploadMultipartWithProgress<T>(
  path: string,
  formData: FormData,
  options: MultipartUploadOptions = {},
): Promise<T> {
  const url = resolveApiAssetUrl(path);
  return new Promise<T>((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open('POST', url, true);
    xhr.withCredentials = true;
    xhr.setRequestHeader('Accept', 'application/json');
    const csrf = getCsrfToken();
    if (csrf) {
      xhr.setRequestHeader('X-CSRF-Token', csrf);
    }

    const handleAbort = () => {
      xhr.abort();
    };
    if (options.signal) {
      if (options.signal.aborted) {
        reject(
          new ApiClientError({
            message: 'Upload request was cancelled.',
            status: 0,
            code: 'REQUEST_ABORTED',
            isAborted: true,
          }),
        );
        return;
      }
      options.signal.addEventListener('abort', handleAbort, { once: true });
    }

    xhr.upload.onprogress = (evt) => {
      if (evt.lengthComputable && evt.total > 0 && options.onProgress) {
        const pct = Math.min(99, Math.max(1, Math.round((evt.loaded / evt.total) * 100)));
        options.onProgress(pct);
      }
    };

    xhr.onerror = () => {
      options.signal?.removeEventListener('abort', handleAbort);
      reject(
        new ApiClientError({
          message: 'Unable to reach CIPHER backend during upload.',
          status: 0,
          code: 'NETWORK_UNAVAILABLE',
          isNetworkError: true,
        }),
      );
    };

    xhr.onabort = () => {
      options.signal?.removeEventListener('abort', handleAbort);
      reject(
        new ApiClientError({
          message: 'Upload request was cancelled.',
          status: 0,
          code: 'REQUEST_ABORTED',
          isAborted: true,
        }),
      );
    };

    xhr.onload = () => {
      options.signal?.removeEventListener('abort', handleAbort);
      let parsed: unknown = null;
      try {
        if (xhr.responseText) {
          parsed = JSON.parse(xhr.responseText);
        }
      } catch {
        parsed = null;
      }
      if (xhr.status >= 200 && xhr.status < 300) {
        options.onProgress?.(100);
        resolve(parsed as T);
        return;
      }
      const errPayload = parsed as ApiErrorPayload | null;
      reject(
        new ApiClientError({
          message:
            errPayload?.error?.message ??
            errPayload?.detail ??
            `Upload failed with HTTP ${String(xhr.status)}.`,
          status: xhr.status,
          code: errPayload?.error?.code ?? `HTTP_${String(xhr.status)}`,
          requestId:
            errPayload?.error?.request_id ??
            xhr.getResponseHeader('X-Request-ID') ??
            undefined,
          details: errPayload?.error?.details,
        }),
      );
    };

    xhr.send(formData);
  });
}

export function fetchSystemInfo(signal?: AbortSignal): Promise<SystemInfoResponse> {
  return apiRequest<SystemInfoResponse>('/api/v1/system/info', { signal });
}
