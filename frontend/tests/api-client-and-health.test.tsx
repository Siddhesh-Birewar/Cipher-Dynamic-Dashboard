import { useState, type ReactNode } from 'react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen, waitFor } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import {
  ApiClientError,
  apiRequest,
  fetchLiveness,
  fetchReadiness,
  fetchSystemInfo,
} from '@/shared/api';
import { BackendConnectivityBadge } from '@/shared/components/layout';

function QueryHarness({ children }: { children: ReactNode }) {
  const [client] = useState(
    () =>
      new QueryClient({
        defaultOptions: {
          queries: { retry: false },
        },
      }),
  );
  return <QueryClientProvider client={client}>{children}</QueryClientProvider>;
}

afterEach(() => {
  vi.restoreAllMocks();
});

function extractUrl(input: RequestInfo | URL): string {
  if (typeof input === 'string') {
    return input;
  }
  if (input instanceof URL) {
    return input.toString();
  }
  return input.url;
}

describe('Shared API client and BackendConnectivityBadge', () => {
  it('handles successful health & system info responses', async () => {
    const fetchMock = vi.fn((input: RequestInfo | URL) => {
      const url = extractUrl(input);
      if (url.endsWith('/health/live')) {
        return Promise.resolve(
          new Response(
            JSON.stringify({
              status: 'ok',
              service: 'CIPHER Grievance Intelligence API',
              timestamp: '2026-12-04T15:00:00Z',
            }),
            { status: 200, headers: { 'Content-Type': 'application/json' } },
          ),
        );
      }
      if (url.endsWith('/health/ready')) {
        return Promise.resolve(
          new Response(
            JSON.stringify({
              status: 'ready',
              dependencies: {
                database: { status: 'ok', detail: 'PostgreSQL connection verified.' },
                frozen_configs: { status: 'ok', detail: 'Taxonomy 1.0.0-frozen loaded.' },
              },
              timestamp: '2026-12-04T15:00:00Z',
            }),
            { status: 200, headers: { 'Content-Type': 'application/json' } },
          ),
        );
      }
      return Promise.resolve(
        new Response(
          JSON.stringify({
            service: 'CIPHER Grievance Intelligence API',
            version: '0.1.0',
            environment: 'development',
            api_prefix: '/api/v1',
            taxonomy_version: '1.0.0-frozen',
            domain_count: 4,
            workspace_config_count: 11,
            widget_count: 10,
            implemented_endpoints: [
              'GET /health/live',
              'GET /health/ready',
              'GET /api/v1/system/info',
            ],
            compatibility_notes: [],
            timestamp: '2026-12-04T15:00:00Z',
          }),
          { status: 200, headers: { 'Content-Type': 'application/json' } },
        ),
      );
    });
    vi.stubGlobal('fetch', fetchMock);

    const live = await fetchLiveness();
    expect(live.status).toBe('ok');
    const ready = await fetchReadiness();
    expect(ready.httpStatus).toBe(200);
    expect(ready.data.status).toBe('ready');
    const info = await fetchSystemInfo();
    expect(info.taxonomy_version).toBe('1.0.0-frozen');

    render(
      <QueryHarness>
        <BackendConnectivityBadge />
      </QueryHarness>,
    );

    expect(
      screen.getByRole('button', { name: 'Backend connectivity: Connecting' }),
    ).toBeInTheDocument();

    await waitFor(() => {
      expect(
        screen.getByRole('button', {
          name: 'Backend connectivity: Backend available',
        }),
      ).toBeInTheDocument();
    });
  });

  it('displays dependency unavailable state when /health/ready returns 503', async () => {
    const fetchMock = vi.fn((input: RequestInfo | URL) => {
      const url = extractUrl(input);
      if (url.endsWith('/health/live')) {
        return Promise.resolve(
          new Response(
            JSON.stringify({
              status: 'ok',
              service: 'CIPHER',
              timestamp: '2026-12-04T15:00:00Z',
            }),
            { status: 200, headers: { 'Content-Type': 'application/json' } },
          ),
        );
      }
      if (url.endsWith('/health/ready')) {
        return Promise.resolve(
          new Response(
            JSON.stringify({
              status: 'not_ready',
              dependencies: {
                database: {
                  status: 'unavailable',
                  detail: 'PostgreSQL dependency unreachable.',
                },
                frozen_configs: { status: 'ok', detail: 'Loaded' },
              },
              timestamp: '2026-12-04T15:00:00Z',
            }),
            { status: 503, headers: { 'Content-Type': 'application/json' } },
          ),
        );
      }
      return Promise.resolve(
        new Response(
          JSON.stringify({
            service: 'CIPHER',
            version: '0.1.0',
            environment: 'development',
            api_prefix: '/api/v1',
            taxonomy_version: '1.0.0-frozen',
            domain_count: 4,
            workspace_config_count: 11,
            widget_count: 10,
            implemented_endpoints: [],
            compatibility_notes: [],
            timestamp: '2026-12-04T15:00:00Z',
          }),
          { status: 200, headers: { 'Content-Type': 'application/json' } },
        ),
      );
    });
    vi.stubGlobal('fetch', fetchMock);

    render(
      <QueryHarness>
        <BackendConnectivityBadge />
      </QueryHarness>,
    );

    await waitFor(() => {
      expect(
        screen.getByRole('button', {
          name: 'Backend connectivity: Dependency unavailable',
        }),
      ).toBeInTheDocument();
    });
  });

  it('displays backend unavailable state on network failure and handles request cancellation', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('Failed to fetch')));

    await expect(apiRequest('/health/live')).rejects.toMatchObject({
      name: 'ApiClientError',
      code: 'NETWORK_UNAVAILABLE',
      isNetworkError: true,
    });

    render(
      <QueryHarness>
        <BackendConnectivityBadge />
      </QueryHarness>,
    );

    await waitFor(() => {
      expect(
        screen.getByRole('button', {
          name: 'Backend connectivity: Backend unavailable',
        }),
      ).toBeInTheDocument();
    });

    const controller = new AbortController();
    vi.stubGlobal(
      'fetch',
      vi
        .fn()
        .mockRejectedValue(new DOMException('The user aborted a request.', 'AbortError')),
    );
    controller.abort();

    try {
      await apiRequest('/health/live', { signal: controller.signal });
      expect.unreachable('Expected ApiClientError for aborted request');
    } catch (err) {
      expect(err).toBeInstanceOf(ApiClientError);
      expect((err as ApiClientError).isAborted).toBe(true);
      expect((err as ApiClientError).code).toBe('REQUEST_ABORTED');
    }
  });
});
