import { useState } from 'react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes, useLocation } from 'react-router-dom';
import { afterEach, beforeAll, describe, expect, it, vi } from 'vitest';
import { setCsrfToken } from '@/shared/api';
import { AuthProvider } from '@/shared/auth';
import { TooltipProvider } from '@/shared/components/ui';
import { AdminDashboardPage } from '../AdminDashboardPage';

beforeAll(() => {
  if (typeof Element.prototype.hasPointerCapture !== 'function') {
    Element.prototype.hasPointerCapture = () => false;
  }
  if (typeof Element.prototype.setPointerCapture !== 'function') {
    Element.prototype.setPointerCapture = () => {};
  }
  if (typeof Element.prototype.releasePointerCapture !== 'function') {
    Element.prototype.releasePointerCapture = () => {};
  }
  if (typeof Element.prototype.scrollIntoView !== 'function') {
    Element.prototype.scrollIntoView = () => {};
  }
});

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

function LocationSpy() {
  const location = useLocation();
  return <div data-testid="location-spy">{`${location.pathname}${location.search}`}</div>;
}

function CaseRouteSpy() {
  const location = useLocation();
  const state = location.state as { returnTo?: string } | null;
  return (
    <div data-testid="case-route-spy">
      <span>{location.pathname}</span>
      <span data-testid="case-return-to">{state?.returnTo ?? ''}</span>
    </div>
  );
}

function renderAdminPage(initialEntry = '/dashboard/admin') {
  const queryClient = new QueryClient({
    defaultOptions: {
      queries: { retry: false },
      mutations: { retry: false },
    },
  });

  function Wrapper() {
    const [client] = useState(() => queryClient);
    return (
      <QueryClientProvider client={client}>
        <TooltipProvider>
          <MemoryRouter initialEntries={[initialEntry]}>
            <AuthProvider>
              <LocationSpy />
              <Routes>
                <Route path="/dashboard/admin" element={<AdminDashboardPage />} />
                <Route path="/dashboard/cases/:grievanceId" element={<CaseRouteSpy />} />
              </Routes>
            </AuthProvider>
          </MemoryRouter>
        </TooltipProvider>
      </QueryClientProvider>
    );
  }

  return render(<Wrapper />);
}

const MULTI_WORKSPACE_ADMIN_SESSION = {
  authenticated: true,
  auth_mode: 'development',
  session_expires_at: '2026-12-08T12:00:00Z',
  csrf_token: 'csrf_admin_test_token',
  dev_warning: 'Dev auth',
  user: {
    actor_id: 'actor_dev_district_admin',
    persona_id: 'DEV_DISTRICT_ADMIN',
    display_name: 'A. Deshmukh (Demo District Admin)',
    role_label: 'District Administrator',
    roles: ['ROLE_DISTRICT_ADMIN', 'ROLE_SUPERVISOR'],
    department_id: 'DEPT-DISTRICT-COMMAND',
    department_name: 'District Grievance Command (DIST-01)',
    workspace_ids: ['DISTRICT_OVERVIEW', 'CYBERCRIME_WORKSPACE', 'GENERAL_GRIEVANCES'],
    allowed_domains: ['CYBERCRIME', 'PROPERTY_THEFT'],
    allowed_categories: ['CYBER_FINANCIAL_FRAUD', 'PROPERTY_THEFT_OTHER'],
    jurisdiction_scopes: ['DIST-01'],
    sensitive_clearance: false,
    is_active: true,
    permissions: {
      can_view_cases: true,
      can_update_status: true,
      can_assign_cases: true,
      can_escalate_cases: true,
      can_view_sensitive_fields: false,
      can_export_masked: true,
    },
  },
};

const SINGLE_WORKSPACE_ADMIN_SESSION = {
  ...MULTI_WORKSPACE_ADMIN_SESSION,
  user: {
    ...MULTI_WORKSPACE_ADMIN_SESSION.user,
    persona_id: 'DEV_CYBER_ADMIN',
    workspace_ids: ['CYBERCRIME_WORKSPACE'],
    allowed_domains: ['CYBERCRIME'],
  },
};

const SAMPLE_ITEMS = [
  {
    grievance_id: 'CIP-DEMO-2026-0042',
    case_reference: 'CIP-DEMO-2026-0042',
    title: 'Unauthorized UPI Collect Request Fraud',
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
  {
    grievance_id: 'CIP-DEMO-2026-0048',
    case_reference: 'CIP-DEMO-2026-0048',
    title: 'District Warehouse Equipment Theft',
    domain_id: 'PROPERTY_THEFT',
    domain_label: 'Property & Theft',
    category_id: 'PROPERTY_THEFT_OTHER',
    category_label: 'Property Theft',
    workspace_id: 'GENERAL_GRIEVANCES',
    status: 'TRIAGE',
    priority: 'P3',
    severity: 'MEDIUM',
    is_emergency: false,
    is_restricted: false,
    jurisdiction_id: 'DIST-01',
    jurisdiction_label: 'District-01 Metro North',
    department_id: 'DEPT-GENERAL-TRIAGE',
    assigned_officer_id: null,
    assigned_officer_name: null,
    sla_state: 'ON_TRACK',
    sla_remaining_hours: 36,
    submitted_at: '2026-12-02T09:00:00Z',
    updated_at: '2026-12-02T12:00:00Z',
    version: 1,
  },
];

afterEach(() => {
  setCsrfToken(null);
  vi.restoreAllMocks();
});

describe('AdminDashboardPage Milestone 1A', () => {
  it('renders workspace switcher for multi-workspace personas, syncs workspace URL param, and passes workspace_id', async () => {
    const user = userEvent.setup();
    const workspaceRequests: string[] = [];

    const fetchMock = vi.fn((input: RequestInfo | URL) => {
      const url = extractUrl(input);
      if (url.endsWith('/api/v1/auth/me')) {
        return Promise.resolve(jsonResponse(MULTI_WORKSPACE_ADMIN_SESSION));
      }
      if (url.endsWith('/api/v1/dashboard/overview')) {
        return Promise.resolve(
          jsonResponse({
            total_accessible_cases: 2,
            emergency_cases: 1,
            unassigned_cases: 1,
            sla_at_risk_or_breached: 1,
            by_domain: [],
            by_status: [],
            restricted_aggregate_note: 'Restricted special-cell queues excluded.',
            generated_at: '2026-12-07T10:00:00Z',
          }),
        );
      }
      if (url.includes('/api/v1/dashboard/workspace-definition')) {
        workspaceRequests.push(url);
        const isCyber = url.includes('workspace_id=CYBERCRIME_WORKSPACE');
        return Promise.resolve(
          jsonResponse({
            dashboard_id: isCyber ? 'DASH_CYBERCRIME_OVERVIEW' : 'DASH_DISTRICT_OVERVIEW',
            workspace_id: isCyber ? 'CYBERCRIME_WORKSPACE' : 'DISTRICT_OVERVIEW',
            display_name: isCyber ? 'Cybercrime Overview' : 'District Overview',
            schema_version: '1.1.0',
            is_restricted: false,
            sensitivity_restrictions: ['AGGREGATE_ONLY_FOR_RESTRICTED_QUEUES'],
            queue_columns: [],
            available_filters: [
              {
                filter_id: 'domain',
                label: 'Domain',
                filter_type: 'select',
                options: ['ALL', 'CYBERCRIME', 'PROPERTY_THEFT'],
              },
            ],
            overview_widgets: [],
            allowed_actions: ['VIEW_QUEUE', 'OPEN_AND_MUTATE_CASES'],
            feature_availability: {},
          }),
        );
      }
      if (url.includes('/api/v1/grievances')) {
        return Promise.resolve(
          jsonResponse({
            items: SAMPLE_ITEMS,
            total: 2,
            page: 1,
            page_size: 10,
            has_next: false,
          }),
        );
      }
      return Promise.resolve(jsonResponse({}));
    });
    vi.stubGlobal('fetch', fetchMock);

    renderAdminPage('/dashboard/admin');

    const switcher = await screen.findByRole('combobox', { name: /Active workspace/i });
    expect(switcher).toBeInTheDocument();
    expect(
      await screen.findByText(/Restricted special-cell queues excluded\./i),
    ).toBeInTheDocument();

    await user.click(switcher);
    await user.click(await screen.findByRole('option', { name: 'Cybercrime Workspace' }));

    await waitFor(() => {
      expect(screen.getByTestId('location-spy')).toHaveTextContent(
        '/dashboard/admin?workspace=CYBERCRIME_WORKSPACE',
      );
      expect(
        workspaceRequests.some((u) => u.includes('workspace_id=CYBERCRIME_WORKSPACE')),
      ).toBe(true);
    });
    expect(
      await screen.findByRole('heading', {
        name: /Authorized Department Queue — Cybercrime Overview/i,
      }),
    ).toBeInTheDocument();
  });

  it('hides workspace switcher when user only has a single workspace', async () => {
    const fetchMock = vi.fn((input: RequestInfo | URL) => {
      const url = extractUrl(input);
      if (url.endsWith('/api/v1/auth/me')) {
        return Promise.resolve(jsonResponse(SINGLE_WORKSPACE_ADMIN_SESSION));
      }
      if (url.endsWith('/api/v1/dashboard/overview')) {
        return Promise.resolve(
          jsonResponse({
            total_accessible_cases: 1,
            emergency_cases: 1,
            unassigned_cases: 0,
            sla_at_risk_or_breached: 1,
            by_domain: [],
            by_status: [],
            restricted_aggregate_note: null,
            generated_at: '2026-12-07T10:00:00Z',
          }),
        );
      }
      if (url.includes('/api/v1/dashboard/workspace-definition')) {
        return Promise.resolve(
          jsonResponse({
            dashboard_id: 'DASH_CYBERCRIME_OVERVIEW',
            workspace_id: 'CYBERCRIME_WORKSPACE',
            display_name: 'Cybercrime Overview',
            schema_version: '1.1.0',
            is_restricted: false,
            sensitivity_restrictions: ['STANDARD_PII_MASKING'],
            queue_columns: [],
            available_filters: [],
            overview_widgets: [],
            allowed_actions: ['VIEW_QUEUE'],
            feature_availability: {},
          }),
        );
      }
      if (url.includes('/api/v1/grievances')) {
        return Promise.resolve(
          jsonResponse({
            items: [SAMPLE_ITEMS[0]],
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

    renderAdminPage('/dashboard/admin');

    expect(
      await screen.findByRole('heading', { name: /Authorized Department Queue/i }),
    ).toBeInTheDocument();
    expect(
      screen.queryByRole('combobox', { name: /Active workspace/i }),
    ).not.toBeInTheDocument();
  });

  it('syncs all queue filters with URL, toggles interactive KPIs, renders P1-P4 badges, and preserves returnTo', async () => {
    const user = userEvent.setup();
    const grievanceRequests: string[] = [];

    const fetchMock = vi.fn((input: RequestInfo | URL) => {
      const url = extractUrl(input);
      if (url.endsWith('/api/v1/auth/me')) {
        return Promise.resolve(jsonResponse(MULTI_WORKSPACE_ADMIN_SESSION));
      }
      if (url.endsWith('/api/v1/dashboard/overview')) {
        return Promise.resolve(
          jsonResponse({
            total_accessible_cases: 2,
            emergency_cases: 1,
            unassigned_cases: 1,
            sla_at_risk_or_breached: 1,
            by_domain: [],
            by_status: [],
            restricted_aggregate_note: null,
            generated_at: '2026-12-07T10:00:00Z',
          }),
        );
      }
      if (url.includes('/api/v1/dashboard/workspace-definition')) {
        return Promise.resolve(
          jsonResponse({
            dashboard_id: 'DASH_DISTRICT_OVERVIEW',
            workspace_id: 'DISTRICT_OVERVIEW',
            display_name: 'District Overview',
            schema_version: '1.1.0',
            is_restricted: false,
            sensitivity_restrictions: [],
            queue_columns: [],
            available_filters: [
              {
                filter_id: 'domain',
                label: 'Domain',
                filter_type: 'select',
                options: ['ALL', 'CYBERCRIME', 'PROPERTY_THEFT'],
              },
            ],
            overview_widgets: [],
            allowed_actions: ['VIEW_QUEUE'],
            feature_availability: {},
          }),
        );
      }
      if (
        url.includes('/api/v1/admin/grievances') ||
        url.includes('/api/v1/grievances')
      ) {
        grievanceRequests.push(url);
        const parsed = new URL(url, 'http://localhost');
        const emergencyOnly = parsed.searchParams.get('emergency_only') === 'true';
        const priority = parsed.searchParams.get('priority');
        const filtered = SAMPLE_ITEMS.filter((item) => {
          if (emergencyOnly && !item.is_emergency) return false;
          if (priority && item.priority !== priority) return false;
          return true;
        });
        return Promise.resolve(
          jsonResponse({
            items: filtered,
            total: filtered.length,
            page: Number(parsed.searchParams.get('page') ?? '1'),
            page_size: 10,
            has_next: false,
          }),
        );
      }
      return Promise.resolve(jsonResponse({}));
    });
    vi.stubGlobal('fetch', fetchMock);

    renderAdminPage('/dashboard/admin?page=2');

    // Displays local P1-P4 labels cleanly without (Unrecognized)
    expect(await screen.findByText('P1 · Critical')).toBeInTheDocument();
    expect(screen.getByText('P3 · Medium')).toBeInTheDocument();
    expect(screen.queryByText(/Unrecognized/i)).not.toBeInTheDocument();

    // Emergency row accent attribute is present on emergency row
    const emergencyRowMarker = document.querySelector('[data-emergency-row="true"]');
    expect(emergencyRowMarker).toBeInTheDocument();

    // Click Emergency Flagged KPI card -> sets emergency_only=true and resets page=1
    const emergencyKpiBtn = screen.getByRole('button', { name: /Emergency Flagged/i });
    await user.click(emergencyKpiBtn);

    await waitFor(() => {
      expect(emergencyKpiBtn).toHaveAttribute('aria-pressed', 'true');
      expect(screen.getByTestId('location-spy')).toHaveTextContent(
        '/dashboard/admin?emergency_only=true',
      );
      expect(grievanceRequests.some((u) => u.includes('emergency_only=true'))).toBe(true);
    });

    // Open Filters popover and select Priority P1 filter -> adds priority=P1 chip & URL param
    await user.click(screen.getByRole('button', { name: /^Filters/i }));
    const prioritySelect = screen.getByRole('combobox', { name: 'Priority' });
    await user.click(prioritySelect);
    await user.click(await screen.findByRole('option', { name: 'P1 · Critical' }));

    await waitFor(() => {
      expect(screen.getByTestId('location-spy')).toHaveTextContent(
        '/dashboard/admin?emergency_only=true&priority=P1',
      );
    });
    expect(
      screen.getByRole('button', { name: /Remove Priority filter/i }),
    ).toBeInTheDocument();

    // Click Open Case -> preserves exact URL query in router state.returnTo
    await user.click(screen.getByRole('link', { name: /Open Case/i }));
    expect(await screen.findByTestId('case-return-to')).toHaveTextContent(
      '/dashboard/admin?emergency_only=true&priority=P1',
    );
  });

  it('clears active filters via Accessible Cases KPI or Reset Filters and retries on error', async () => {
    const user = userEvent.setup();
    let failQueue = true;

    const fetchMock = vi.fn((input: RequestInfo | URL) => {
      const url = extractUrl(input);
      if (url.endsWith('/api/v1/auth/me')) {
        return Promise.resolve(jsonResponse(SINGLE_WORKSPACE_ADMIN_SESSION));
      }
      if (url.endsWith('/api/v1/dashboard/overview')) {
        return Promise.resolve(
          jsonResponse({
            total_accessible_cases: 1,
            emergency_cases: 0,
            unassigned_cases: 0,
            sla_at_risk_or_breached: 0,
            by_domain: [],
            by_status: [],
            restricted_aggregate_note: null,
            generated_at: '2026-12-07T10:00:00Z',
          }),
        );
      }
      if (url.includes('/api/v1/dashboard/workspace-definition')) {
        return Promise.resolve(
          jsonResponse({
            dashboard_id: 'DASH_CYBERCRIME_OVERVIEW',
            workspace_id: 'CYBERCRIME_WORKSPACE',
            display_name: 'Cybercrime Overview',
            schema_version: '1.1.0',
            is_restricted: false,
            sensitivity_restrictions: [],
            queue_columns: [],
            available_filters: [],
            overview_widgets: [],
            allowed_actions: ['VIEW_QUEUE'],
            feature_availability: {},
          }),
        );
      }
      if (
        url.includes('/api/v1/admin/grievances') ||
        url.includes('/api/v1/grievances')
      ) {
        if (failQueue) {
          return Promise.resolve(
            jsonResponse(
              { error: { code: 'DB_TIMEOUT', message: 'Temporary database timeout.' } },
              503,
            ),
          );
        }
        const parsed = new URL(url, 'http://localhost');
        const hasStatus = parsed.searchParams.get('status') === 'CLOSED';
        return Promise.resolve(
          jsonResponse({
            items: hasStatus ? [] : [SAMPLE_ITEMS[0]],
            total: hasStatus ? 0 : 1,
            page: 1,
            page_size: 10,
            has_next: false,
          }),
        );
      }
      return Promise.resolve(jsonResponse({}));
    });
    vi.stubGlobal('fetch', fetchMock);

    renderAdminPage('/dashboard/admin?status=CLOSED');

    expect(
      await screen.findByText(/Unable to Load Authorized Queue/i),
    ).toBeInTheDocument();
    failQueue = false;
    await user.click(screen.getByRole('button', { name: /Retry/i }));

    expect(
      await screen.findByText(/No matching authorized grievances/i),
    ).toBeInTheDocument();

    // Clicking Accessible Cases KPI clears active filters and loads queue items
    await user.click(screen.getByRole('button', { name: /Accessible Cases/i }));
    await waitFor(() => {
      expect(screen.getByTestId('location-spy')).toHaveTextContent('/dashboard/admin');
    });
    expect(
      await screen.findByText(/Unauthorized UPI Collect Request Fraud/i),
    ).toBeInTheDocument();

    // Debounced search syncs search param, and Reset Filters button clears it
    const searchInput = screen.getByRole('searchbox', { name: /Search grievances/i });
    await user.type(searchInput, 'UPI');
    await waitFor(() => {
      expect(screen.getByTestId('location-spy')).toHaveTextContent(
        '/dashboard/admin?search=UPI',
      );
    });
    await user.click(screen.getByRole('button', { name: /Reset Filters/i }));
    await waitFor(() => {
      expect(screen.getByTestId('location-spy')).toHaveTextContent('/dashboard/admin');
    });
  });

  it('wires /api/v1/admin/grievances sorting, pin_emergency_first, and clickable Unassigned & SLA KPI cards', async () => {
    const user = userEvent.setup();
    const adminQueueUrls: string[] = [];

    const fetchMock = vi.fn((input: RequestInfo | URL) => {
      const url = extractUrl(input);
      if (url.endsWith('/api/v1/auth/me')) {
        return Promise.resolve(jsonResponse(MULTI_WORKSPACE_ADMIN_SESSION));
      }
      if (url.endsWith('/api/v1/dashboard/overview')) {
        return Promise.resolve(
          jsonResponse({
            total_accessible_cases: 2,
            emergency_cases: 1,
            unassigned_cases: 1,
            sla_at_risk_or_breached: 1,
            by_domain: [],
            by_status: [],
            restricted_aggregate_note: null,
            generated_at: '2026-12-07T10:00:00Z',
          }),
        );
      }
      if (url.includes('/api/v1/dashboard/workspace-definition')) {
        return Promise.resolve(
          jsonResponse({
            dashboard_id: 'DASH_DISTRICT_OVERVIEW',
            workspace_id: 'DISTRICT_OVERVIEW',
            display_name: 'District Overview',
            schema_version: '1.1.0',
            is_restricted: false,
            sensitivity_restrictions: [],
            queue_columns: [],
            available_filters: [],
            overview_widgets: [],
            allowed_actions: ['VIEW_QUEUE'],
            feature_availability: {},
          }),
        );
      }
      if (url.includes('/api/v1/admin/grievances')) {
        adminQueueUrls.push(url);
        return Promise.resolve(
          jsonResponse({
            items: SAMPLE_ITEMS,
            total: 2,
            page: 1,
            page_size: 10,
            has_next: false,
          }),
        );
      }
      return Promise.resolve(jsonResponse({}));
    });
    vi.stubGlobal('fetch', fetchMock);

    renderAdminPage('/dashboard/admin?page=3');

    await waitFor(() => {
      expect(adminQueueUrls.some((u) => u.includes('/api/v1/admin/grievances'))).toBe(
        true,
      );
    });

    // Click Unassigned Cases KPI -> sets unassigned_only=true & resets page=1
    const unassignedKpiBtn = screen.getByRole('button', { name: /Unassigned Cases/i });
    await user.click(unassignedKpiBtn);
    await waitFor(() => {
      expect(unassignedKpiBtn).toHaveAttribute('aria-pressed', 'true');
      expect(screen.getByTestId('location-spy')).toHaveTextContent(
        '/dashboard/admin?unassigned_only=true',
      );
      expect(adminQueueUrls.some((u) => u.includes('unassigned_only=true'))).toBe(true);
    });
    expect(
      screen.getByRole('button', { name: /Remove Assignment filter/i }),
    ).toBeInTheDocument();

    // Click SLA At Risk / Breached KPI -> sets sla_state=AT_RISK_OR_BREACHED
    const slaKpiBtn = screen.getByRole('button', { name: /SLA At Risk \/ Breached/i });
    await user.click(slaKpiBtn);
    await waitFor(() => {
      expect(slaKpiBtn).toHaveAttribute('aria-pressed', 'true');
      expect(screen.getByTestId('location-spy')).toHaveTextContent(
        '/dashboard/admin?unassigned_only=true&sla_state=AT_RISK_OR_BREACHED',
      );
      expect(
        adminQueueUrls.some((u) => u.includes('sla_state=AT_RISK_OR_BREACHED')),
      ).toBe(true);
    });
    expect(
      screen.getByRole('button', { name: /Remove SLA filter/i }),
    ).toBeInTheDocument();

    // Change Sort By -> Priority, toggle Sort Dir -> Desc, toggle Pin Emergencies -> false
    await user.click(screen.getByRole('combobox', { name: 'Sort' }));
    await user.click(await screen.findByRole('option', { name: 'Priority' }));
    await user.click(screen.getByRole('button', { name: /Sort direction/i }));
    await user.click(
      screen.getByRole('switch', { name: /Pin emergencies at top of queue/i }),
    );

    await waitFor(() => {
      const locText = screen.getByTestId('location-spy').textContent;
      expect(locText).toContain('sort_by=priority');
      expect(locText).toContain('sort_dir=desc');
      expect(locText).toContain('pin_emergency_first=false');
      expect(
        adminQueueUrls.some(
          (u) =>
            u.includes('sort_by=priority') &&
            u.includes('sort_dir=desc') &&
            u.includes('pin_emergency_first=false'),
        ),
      ).toBe(true);
    });

    // Reset Filters clears filters AND restores default sort & pin_emergency_first=true
    await user.click(screen.getByRole('button', { name: /Reset Filters/i }));
    await waitFor(() => {
      expect(screen.getByTestId('location-spy')).toHaveTextContent('/dashboard/admin');
    });
  });
});
