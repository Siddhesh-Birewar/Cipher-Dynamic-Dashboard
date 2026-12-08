import { useState } from 'react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { AppRoutes } from '@/routes/AppRoutes';
import { cipherQueryKeys, getCsrfToken, setCsrfToken } from '@/shared/api';
import { AuthProvider } from '@/shared/auth';
import { TooltipProvider } from '@/shared/components/ui';

function createTestClient() {
  return new QueryClient({
    defaultOptions: {
      queries: { retry: false },
      mutations: { retry: false },
    },
  });
}

function TestApp({
  initialEntries,
  queryClient,
}: {
  initialEntries: string[];
  queryClient?: QueryClient;
}) {
  const [client] = useState(() => queryClient ?? createTestClient());
  return (
    <QueryClientProvider client={client}>
      <TooltipProvider>
        <MemoryRouter initialEntries={initialEntries}>
          <AuthProvider>
            <AppRoutes />
          </AuthProvider>
        </MemoryRouter>
      </TooltipProvider>
    </QueryClientProvider>
  );
}

function extractUrl(input: RequestInfo | URL): string {
  if (typeof input === 'string') return input;
  if (input instanceof URL) return input.toString();
  return input.url;
}

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  });
}

function handleHealthEndpoints(url: string): Response | null {
  if (url.endsWith('/health/live')) {
    return jsonResponse({
      status: 'ok',
      service: 'CIPHER API',
      timestamp: '2026-12-04T15:00:00Z',
    });
  }
  if (url.endsWith('/health/ready')) {
    return jsonResponse({
      status: 'ready',
      dependencies: {
        database: { status: 'ok', detail: 'ok' },
        frozen_configs: { status: 'ok', detail: 'ok' },
      },
      timestamp: '2026-12-04T15:00:00Z',
    });
  }
  if (url.endsWith('/api/v1/system/info')) {
    return jsonResponse({
      service: 'CIPHER API',
      version: '0.1.0',
      environment: 'test',
      api_prefix: '/api/v1',
      taxonomy_version: '1.0.0-frozen',
      domain_count: 4,
      workspace_config_count: 11,
      widget_count: 10,
      implemented_endpoints: [],
      compatibility_notes: [],
      timestamp: '2026-12-04T15:00:00Z',
    });
  }
  return null;
}

const CYBER_ADMIN_SESSION = {
  authenticated: true,
  auth_mode: 'development',
  session_expires_at: '2026-12-05T12:00:00Z',
  csrf_token: 'csrf_test_cyber_token',
  dev_warning: 'Dev auth',
  user: {
    actor_id: 'actor_dev_cyber_admin',
    persona_id: 'DEV_CYBER_ADMIN',
    display_name: 'R. Kulkarni (Demo Cyber Supervisor)',
    role_label: 'Cybercrime Supervisor',
    roles: ['ROLE_CYBER_SUPERVISOR', 'ROLE_CYBER_OFFICER'],
    department_id: 'DEPT-CYBER-CELL',
    department_name: 'Cybercrime Investigation Cell (DIST-01)',
    workspace_ids: ['CYBERCRIME_WORKSPACE'],
    allowed_domains: ['CYBERCRIME'],
    allowed_categories: ['CYBER_FINANCIAL_FRAUD'],
    jurisdiction_scopes: ['DIST-01'],
    sensitive_clearance: false,
    is_active: true,
    permissions: {
      can_view_cases: true,
      can_update_status: true,
      can_assign_cases: true,
      can_escalate_cases: true,
      can_view_sensitive_fields: false,
      can_export_masked: false,
    },
  },
};

afterEach(() => {
  setCsrfToken(null);
  vi.restoreAllMocks();
});

describe('D04 frontend authentication, authorization, and cache synchronization', () => {
  it('redirects unauthenticated protected access to /login and preserves return location after sign-in', async () => {
    const user = userEvent.setup();
    let loggedIn = false;

    const fetchMock = vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      const url = extractUrl(input);
      const health = handleHealthEndpoints(url);
      if (health) return Promise.resolve(health);
      if (url.endsWith('/api/v1/auth/me')) {
        return Promise.resolve(
          loggedIn
            ? jsonResponse(CYBER_ADMIN_SESSION)
            : jsonResponse(
                { error: { code: 'AUTHENTICATION_REQUIRED', message: 'Login required' } },
                401,
              ),
        );
      }
      if (url.endsWith('/api/v1/auth/personas')) {
        return Promise.resolve(
          jsonResponse({
            auth_mode: 'development',
            dev_warning: 'Dev mode only',
            personas: [
              {
                ...CYBER_ADMIN_SESSION.user,
                summary: 'Cybercrime demo supervisor persona.',
              },
            ],
          }),
        );
      }
      if (url.endsWith('/api/v1/auth/login') && init?.method === 'POST') {
        expect(init.credentials).toBe('include');
        loggedIn = true;
        return Promise.resolve(jsonResponse(CYBER_ADMIN_SESSION));
      }
      if (url.endsWith('/api/v1/dashboard/overview')) {
        return Promise.resolve(
          jsonResponse({
            total_accessible_cases: 1,
            emergency_cases: 1,
            unassigned_cases: 0,
            sla_at_risk_or_breached: 1,
            by_domain: [{ key: 'CYBERCRIME', label: 'Cybercrime', count: 1 }],
            by_status: [{ key: 'IN_REVIEW', label: 'In Review', count: 1 }],
            restricted_aggregate_note: 'Restricted queues masked.',
            generated_at: '2026-12-04T15:00:00Z',
          }),
        );
      }
      if (
        url.includes('/api/v1/admin/grievances') ||
        url.includes('/api/v1/grievances')
      ) {
        return Promise.resolve(
          jsonResponse({
            items: [
              {
                grievance_id: 'CIP-DEMO-2026-0042',
                case_reference: 'CIP-DEMO-2026-0042',
                title: 'Unauthorized UPI Fraud (Test)',
                domain_id: 'CYBERCRIME',
                domain_label: 'Cybercrime',
                category_id: 'CYBER_FINANCIAL_FRAUD',
                category_label: 'Online Financial Fraud',
                workspace_id: 'CYBERCRIME_WORKSPACE',
                status: 'IN_REVIEW',
                priority: 'P1',
                severity: 'CRITICAL',
                is_emergency: true,
                is_restricted: false,
                jurisdiction_id: 'DIST-01',
                jurisdiction_label: 'District-01 Metro North',
                department_id: 'DEPT-CYBER-FIN-FRAUD',
                assigned_officer_id: 'actor_dev_fin_fraud_officer',
                assigned_officer_name: 'M. Joshi',
                sla_state: 'AT_RISK',
                sla_remaining_hours: 4,
                submitted_at: '2026-12-01T09:00:00Z',
                updated_at: '2026-12-01T15:00:00Z',
                version: 1,
              },
            ],
            total: 1,
            page: 1,
            page_size: 10,
            has_next: false,
          }),
        );
      }
      return Promise.resolve(jsonResponse({}));
    });
    vi.stubGlobal('fetch', fetchMock);

    render(<TestApp initialEntries={['/dashboard/admin?search=UPI']} />);

    expect(
      await screen.findByRole('heading', { name: /CIPHER Development Sign-In/i }),
    ).toBeInTheDocument();

    const signInBtn = await screen.findByRole('button', {
      name: /Sign In as R\. Kulkarni/i,
    });
    await user.click(signInBtn);

    expect(
      await screen.findByRole('heading', { name: /Authorized Department Queue/i }),
    ).toBeInTheDocument();
    expect(screen.getByDisplayValue('UPI')).toBeInTheDocument();
    expect(
      await screen.findByText(/Unauthorized UPI Fraud \(Test\)/i),
    ).toBeInTheDocument();
  });

  it('synchronizes TanStack Query cache across status update, logout, and read-only view', async () => {
    const user = userEvent.setup();
    const queryClient = createTestClient();
    let caseStatus = 'IN_REVIEW';

    const fetchMock = vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      const url = extractUrl(input);
      const health = handleHealthEndpoints(url);
      if (health) return Promise.resolve(health);
      if (url.endsWith('/api/v1/auth/me')) {
        return Promise.resolve(jsonResponse(CYBER_ADMIN_SESSION));
      }
      if (url.endsWith('/api/v1/dashboard/overview')) {
        return Promise.resolve(
          jsonResponse({
            total_accessible_cases: 1,
            emergency_cases: 1,
            unassigned_cases: 0,
            sla_at_risk_or_breached: 1,
            by_domain: [{ key: 'CYBERCRIME', label: 'Cybercrime', count: 1 }],
            by_status: [{ key: caseStatus, label: caseStatus, count: 1 }],
            restricted_aggregate_note: null,
            generated_at: '2026-12-04T15:00:00Z',
          }),
        );
      }
      if (
        url.endsWith('/api/v1/grievances/CIP-DEMO-2026-0042/status') &&
        init?.method === 'PATCH'
      ) {
        const hdrs = init.headers as Record<string, string>;
        expect(hdrs['X-CSRF-Token']).toBe('csrf_test_cyber_token');
        caseStatus = 'CLARIFICATION_REQUESTED';
        return Promise.resolve(
          jsonResponse({
            audit_event_id: 'aud_12345',
            timeline_event: {
              event_id: 'evt_new_1',
              grievance_id: 'CIP-DEMO-2026-0042',
              event_type: 'STATUS_CHANGED',
              title: 'Status updated: IN_REVIEW -> CLARIFICATION_REQUESTED',
              description: 'Requested bank UTR screenshot.',
              actor_id: 'actor_dev_cyber_admin',
              actor_name: 'R. Kulkarni (Demo Cyber Supervisor)',
              actor_role: 'ROLE_CYBER_SUPERVISOR',
              created_at: '2026-12-04T15:10:00Z',
              metadata: {},
            },
            grievance: {
              grievance_id: 'CIP-DEMO-2026-0042',
              case_reference: 'CIP-DEMO-2026-0042',
              title: 'Unauthorized UPI Fraud (Test)',
              summary: 'Masked UPI fraud complaint.',
              domain_id: 'CYBERCRIME',
              domain_label: 'Cybercrime',
              category_id: 'CYBER_FINANCIAL_FRAUD',
              category_label: 'Online Financial Fraud',
              workspace_id: 'CYBERCRIME_WORKSPACE',
              status: 'CLARIFICATION_REQUESTED',
              priority: 'P1',
              severity: 'CRITICAL',
              is_emergency: true,
              is_restricted: false,
              jurisdiction_id: 'DIST-01',
              jurisdiction_label: 'District-01 Metro North',
              department_id: 'DEPT-CYBER-FIN-FRAUD',
              citizen_contact_masked: '+91-XXXX-XX4201',
              incident_location_label: 'District-01',
              intake_channel: 'Web Portal',
              evidence_count: 3,
              assigned_officer_id: 'actor_dev_fin_fraud_officer',
              assigned_officer_name: 'M. Joshi',
              sla_state: 'AT_RISK',
              sla_remaining_hours: 4,
              submitted_at: '2026-12-01T09:00:00Z',
              updated_at: '2026-12-04T15:10:00Z',
              version: 2,
              prediction_status: {
                available: false,
                status: 'DISABLED_BY_FEATURE_FLAG',
                reason: 'Disabled in v1_feature_flags.json.',
              },
              allowed_next_statuses: ['IN_REVIEW', 'ASSIGNED', 'ESCALATED'],
              can_current_user_mutate: true,
              recent_timeline: [],
            },
          }),
        );
      }
      if (url.endsWith('/api/v1/grievances/CIP-DEMO-2026-0042')) {
        return Promise.resolve(
          jsonResponse({
            grievance_id: 'CIP-DEMO-2026-0042',
            case_reference: 'CIP-DEMO-2026-0042',
            title: 'Unauthorized UPI Fraud (Test)',
            summary: 'Masked UPI fraud complaint.',
            domain_id: 'CYBERCRIME',
            domain_label: 'Cybercrime',
            category_id: 'CYBER_FINANCIAL_FRAUD',
            category_label: 'Online Financial Fraud',
            workspace_id: 'CYBERCRIME_WORKSPACE',
            status: caseStatus,
            priority: 'P1',
            severity: 'CRITICAL',
            is_emergency: true,
            is_restricted: false,
            jurisdiction_id: 'DIST-01',
            jurisdiction_label: 'District-01 Metro North',
            department_id: 'DEPT-CYBER-FIN-FRAUD',
            citizen_contact_masked: '+91-XXXX-XX4201',
            incident_location_label: 'District-01',
            intake_channel: 'Web Portal',
            evidence_count: 3,
            assigned_officer_id: 'actor_dev_fin_fraud_officer',
            assigned_officer_name: 'M. Joshi',
            sla_state: 'AT_RISK',
            sla_remaining_hours: 4,
            submitted_at: '2026-12-01T09:00:00Z',
            updated_at: '2026-12-01T15:00:00Z',
            version: 1,
            prediction_status: {
              available: false,
              status: 'DISABLED_BY_FEATURE_FLAG',
              reason: 'Disabled in v1_feature_flags.json.',
            },
            allowed_next_statuses: ['CLARIFICATION_REQUESTED', 'ESCALATED'],
            can_current_user_mutate: true,
            recent_timeline: [],
          }),
        );
      }
      if (
        url.includes('/api/v1/admin/grievances') ||
        url.includes('/api/v1/grievances')
      ) {
        return Promise.resolve(
          jsonResponse({
            items: [
              {
                grievance_id: 'CIP-DEMO-2026-0042',
                case_reference: 'CIP-DEMO-2026-0042',
                title: 'Unauthorized UPI Fraud (Test)',
                domain_id: 'CYBERCRIME',
                domain_label: 'Cybercrime',
                category_id: 'CYBER_FINANCIAL_FRAUD',
                category_label: 'Online Financial Fraud',
                workspace_id: 'CYBERCRIME_WORKSPACE',
                status: caseStatus,
                priority: 'P1',
                severity: 'CRITICAL',
                is_emergency: true,
                is_restricted: false,
                jurisdiction_id: 'DIST-01',
                jurisdiction_label: 'District-01 Metro North',
                department_id: 'DEPT-CYBER-FIN-FRAUD',
                assigned_officer_id: 'actor_dev_fin_fraud_officer',
                assigned_officer_name: 'M. Joshi',
                sla_state: 'AT_RISK',
                sla_remaining_hours: 4,
                submitted_at: '2026-12-01T09:00:00Z',
                updated_at: '2026-12-01T15:00:00Z',
                version: 1,
              },
            ],
            total: 1,
            page: 1,
            page_size: 10,
            has_next: false,
          }),
        );
      }
      if (url.endsWith('/api/v1/auth/logout') && init?.method === 'POST') {
        const hdrs = init.headers as Record<string, string>;
        expect(hdrs['X-CSRF-Token']).toBe('csrf_test_cyber_token');
        return Promise.resolve(jsonResponse({ logged_out: true, message: 'Logged out' }));
      }
      if (url.endsWith('/api/v1/auth/personas')) {
        return Promise.resolve(
          jsonResponse({ auth_mode: 'development', dev_warning: 'Dev', personas: [] }),
        );
      }
      return Promise.resolve(jsonResponse({}));
    });
    vi.stubGlobal('fetch', fetchMock);

    render(
      <TestApp
        initialEntries={['/dashboard/admin?search=UPI']}
        queryClient={queryClient}
      />,
    );

    const openLink = await screen.findByRole('link', { name: /Open Case/i });
    await user.click(openLink);

    expect(
      await screen.findByRole('heading', {
        name: /Unauthorized UPI Fraud \(Test\)/i,
      }),
    ).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: /Assign \/ Act/i }));
    const reasonInput = await screen.findByLabelText(/Officer Justification/i);
    await user.type(reasonInput, 'Requested bank UTR screenshot.');
    await user.click(screen.getByRole('button', { name: /Update Case Status/i }));

    expect(
      await screen.findByText(/Status updated to CLARIFICATION_REQUESTED/i),
    ).toBeInTheDocument();

    // Close contextual drawer before navigating back via topbar link.
    await user.keyboard('{Escape}');

    // Navigate back to queue and ensure search query filter & updated status persist.
    await user.click(screen.getByRole('link', { name: /Back to Queue/i }));
    expect(screen.getByDisplayValue('UPI')).toBeInTheDocument();
    await waitFor(() => {
      expect(screen.getByText('Clarification')).toBeInTheDocument();
    });

    // Logout clears in-memory CSRF and all TanStack Query caches.
    await user.click(screen.getByRole('button', { name: /Sign Out/i }));
    await waitFor(() => {
      expect(getCsrfToken()).toBeNull();
      expect(queryClient.getQueryData(cipherQueryKeys.overview)).toBeUndefined();
      expect(
        queryClient.getQueryData(cipherQueryKeys.grievanceDetail('CIP-DEMO-2026-0042')),
      ).toBeUndefined();
    });
  });

  it('hides status mutation form for read-only auditors and renders 403 unauthorized state cleanly', async () => {
    const readonlySession = {
      ...CYBER_ADMIN_SESSION,
      user: {
        ...CYBER_ADMIN_SESSION.user,
        persona_id: 'DEV_READONLY_AUDITOR',
        roles: ['ROLE_READONLY_AUDITOR'],
        permissions: {
          ...CYBER_ADMIN_SESSION.user.permissions,
          can_update_status: false,
        },
      },
    };

    const fetchMock = vi.fn((input: RequestInfo | URL) => {
      const url = extractUrl(input);
      const health = handleHealthEndpoints(url);
      if (health) return Promise.resolve(health);
      if (url.endsWith('/api/v1/auth/me')) {
        return Promise.resolve(jsonResponse(readonlySession));
      }
      if (url.endsWith('/api/v1/grievances/CIP-DEMO-2026-0042')) {
        return Promise.resolve(
          jsonResponse({
            grievance_id: 'CIP-DEMO-2026-0042',
            case_reference: 'CIP-DEMO-2026-0042',
            title: 'Unauthorized UPI Fraud (Test)',
            summary: 'Masked complaint.',
            domain_id: 'CYBERCRIME',
            domain_label: 'Cybercrime',
            category_id: 'CYBER_FINANCIAL_FRAUD',
            category_label: 'Online Financial Fraud',
            workspace_id: 'CYBERCRIME_WORKSPACE',
            status: 'IN_REVIEW',
            priority: 'P1',
            severity: 'CRITICAL',
            is_emergency: true,
            is_restricted: false,
            jurisdiction_id: 'DIST-01',
            jurisdiction_label: 'District-01',
            department_id: 'DEPT-CYBER-FIN-FRAUD',
            citizen_contact_masked: '+91-XXXX-XX4201',
            incident_location_label: 'District-01',
            intake_channel: 'Web Portal',
            evidence_count: 1,
            assigned_officer_id: null,
            assigned_officer_name: null,
            sla_state: 'AT_RISK',
            sla_remaining_hours: 4,
            submitted_at: '2026-12-01T09:00:00Z',
            updated_at: '2026-12-01T15:00:00Z',
            version: 1,
            prediction_status: {
              available: false,
              status: 'UNAVAILABLE',
              reason: 'Unavailable.',
            },
            allowed_next_statuses: [],
            can_current_user_mutate: false,
            recent_timeline: [],
          }),
        );
      }
      if (url.endsWith('/api/v1/grievances/CIP-DEMO-2026-0110')) {
        return Promise.resolve(
          jsonResponse(
            {
              error: {
                code: 'FORBIDDEN_CASE_ACCESS',
                message: 'You do not have permission to access this grievance.',
              },
            },
            403,
          ),
        );
      }
      return Promise.resolve(jsonResponse({}));
    });
    vi.stubGlobal('fetch', fetchMock);

    const user = userEvent.setup();
    const { unmount } = render(
      <TestApp initialEntries={['/dashboard/cases/CIP-DEMO-2026-0042']} />,
    );
    expect(await screen.findByText(/Read-only access/i)).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: /Assign \/ Act/i }));
    expect(await screen.findByText(/Read-Only Inspection Mode/i)).toBeInTheDocument();
    expect(
      screen.queryByRole('button', { name: /Update Case Status/i }),
    ).not.toBeInTheDocument();
    unmount();

    render(<TestApp initialEntries={['/dashboard/cases/CIP-DEMO-2026-0110']} />);
    expect(
      await screen.findByText(/Unauthorized Case Access \(403\)/i),
    ).toBeInTheDocument();
  });
});
