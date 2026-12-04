export interface ApiErrorPayload {
  error?: {
    code?: string;
    message?: string;
    details?: Record<string, unknown>;
    request_id?: string;
    timestamp?: string;
  };
  title?: string;
  detail?: string;
  status?: number;
}

export class ApiClientError extends Error {
  readonly status: number;
  readonly code: string;
  readonly requestId: string | undefined;
  readonly details: Record<string, unknown>;
  readonly isNetworkError: boolean;
  readonly isAborted: boolean;

  constructor(params: {
    message: string;
    status: number;
    code: string;
    requestId?: string;
    details?: Record<string, unknown>;
    isNetworkError?: boolean;
    isAborted?: boolean;
  }) {
    super(params.message);
    this.name = 'ApiClientError';
    this.status = params.status;
    this.code = params.code;
    this.requestId = params.requestId;
    this.details = params.details ?? {};
    this.isNetworkError = params.isNetworkError ?? false;
    this.isAborted = params.isAborted ?? false;
  }
}

export function isAbortLikeError(error: unknown): boolean {
  if (error instanceof ApiClientError) {
    return error.isAborted;
  }
  return error instanceof DOMException && error.name === 'AbortError';
}
