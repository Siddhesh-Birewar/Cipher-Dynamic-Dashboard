import { useState } from 'react';
import axe from 'axe-core';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes, useLocation } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { setCsrfToken } from '@/shared/api';
import { AuthProvider } from '@/shared/auth';
import { TooltipProvider } from '@/shared/components/ui';
import { AdminDashboardPage } from '../AdminDashboardPage';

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

function renderAdminAnalyticsApp(initialEntry = '/dashboard/admin?page=3') {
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
              </Routes>
            </AuthProvider>
          </MemoryRouter>
        </TooltipProvider>
      </QueryClientProvider>
    );
  }

  return render(<Wrapper />);
}

const ADMIN_SESSION = {
  authenticated: true,
  auth_mode: 'development',
  session_expires_at: '2026-12-08T12:00:00Z',
  csrf_token: 'csrf_analytics_token',
  dev_warning: 'Dev auth',
  user: {
    actor_id: 'actor_dev_district_admin',
    persona_id: 'DEV_DISTRICT_ADMIN',
    display_name: 'A. Deshmukh (Demo District Admin)',
    role_label: 'District Administrator',
    roles: ['ROLE_DISTRICT_ADMIN'],
    department_id: 'DEPT-DISTRICT-COMMAND',
    department_name: 'District Grievance Command (DIST-01)',
    workspace_ids: ['DISTRICT_OVERVIEW'],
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

afterEach(() => {
  setCsrfToken(null);
  vi.restoreAllMocks();
});

describe('AdminDashboardPage Milestone 1C Department Analytics & Operational Readiness', () => {
  it('renders by_domain and by_status bars, cross-filters queue on click, toggles off on second click, and renders honest UnavailableState cards', async () => {
    const user = userEvent.setup();
    const grievanceUrls: string[] = [];

    const fetchMock = vi.fn((input: RequestInfo | URL) => {
      const url = extractUrl(input);
      if (url.endsWith('/api/v1/auth/me')) {
        return Promise.resolve(jsonResponse(ADMIN_SESSION));
      }
      if (url.endsWith('/api/v1/dashboard/overview')) {
        return Promise.resolve(
          jsonResponse({
            total_accessible_cases: 10,
            emergency_cases: 2,
            unassigned_cases: 3,
            sla_at_risk_or_breached: 4,
            by_domain: [
              { key: 'CYBERCRIME', label: 'Cybercrime', count: 7 },
              { key: 'PROPERTY_THEFT', label: 'Property & Theft', count: 3 },
            ],
            by_status: [
              { key: 'IN_REVIEW', label: 'In Review', count: 6 },
              { key: 'ESCALATED', label: 'Escalated', count: 4 },
            ],
            restricted_aggregate_note:
              'Restricted special-cell queues excluded without clearance.',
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
        grievanceUrls.push(url);
        return Promise.resolve(
          jsonResponse({
            items: [],
            total: 0,
            page: 1,
            page_size: 10,
            has_next: false,
          }),
        );
      }
      return Promise.resolve(jsonResponse({}));
    });
    vi.stubGlobal('fetch', fetchMock);

    const { container } = renderAdminAnalyticsApp('/dashboard/admin?page=3');

    await user.click(screen.getByText('Department analytics'));
    await user.click(screen.getByText('System & workspace information'));

    const analyticsSection = await screen.findByRole('region', {
      name: /Department Analytics/i,
    });
    expect(
      within(analyticsSection).getByText(
        /Excludes restricted special-cell counts without clearance/i,
      ),
    ).toBeInTheDocument();

    // Wait for queue to finish initial render, then verify structural accessibility with populated charts
    expect(
      await screen.findByText(/No matching authorized grievances/i),
    ).toBeInTheDocument();
    const populatedAxe = await axe.run(container, {
      rules: {
        'color-contrast': { enabled: false },
        region: { enabled: false },
      },
    });
    expect(populatedAxe.violations).toEqual([]);

    // Domain bars render counts and percentages
    const cyberDomainBar = await within(analyticsSection).findByRole('button', {
      name: /Filter queue by domain Cybercrime: 7 cases \(70%\)/i,
    });
    expect(cyberDomainBar).toHaveAttribute('aria-pressed', 'false');

    // Click domain bar -> sets domain=CYBERCRIME & resets page=1
    await user.click(cyberDomainBar);
    await waitFor(() => {
      expect(cyberDomainBar).toHaveAttribute('aria-pressed', 'true');
      expect(screen.getByTestId('location-spy')).toHaveTextContent(
        '/dashboard/admin?domain=CYBERCRIME',
      );
      expect(grievanceUrls.some((u) => u.includes('domain=CYBERCRIME'))).toBe(true);
    });

    // Click already-active domain bar -> clears domain filter
    await user.click(cyberDomainBar);
    await waitFor(() => {
      expect(cyberDomainBar).toHaveAttribute('aria-pressed', 'false');
      expect(screen.getByTestId('location-spy')).toHaveTextContent('/dashboard/admin');
    });

    // Click status bar -> sets status=ESCALATED & toggles off on second click
    const escalatedStatusBar = within(analyticsSection).getByRole('button', {
      name: /Filter queue by status Escalated: 4 cases \(40%\)/i,
    });
    await user.click(escalatedStatusBar);
    await waitFor(() => {
      expect(escalatedStatusBar).toHaveAttribute('aria-pressed', 'true');
      expect(screen.getByTestId('location-spy')).toHaveTextContent(
        '/dashboard/admin?status=ESCALATED',
      );
    });
    await user.click(escalatedStatusBar);
    await waitFor(() => {
      expect(escalatedStatusBar).toHaveAttribute('aria-pressed', 'false');
      expect(screen.getByTestId('location-spy')).toHaveTextContent('/dashboard/admin');
    });

    // Honest UnavailableState placeholders
    const readinessSection = screen.getByRole('region', {
      name: /Operational Readiness and Upcoming Capabilities/i,
    });
    expect(
      within(readinessSection).getByText(/SLA Breach & Turnaround Trend/i),
    ).toBeInTheDocument();
    expect(
      within(readinessSection).getByText(/Resolution Time Forecast Summary/i),
    ).toBeInTheDocument();
    expect(
      within(readinessSection).getByText(/Masked Queue Export \(CSV\)/i),
    ).toBeInTheDocument();
    expect(
      within(readinessSection).getByText(/includes masked export permission/i),
    ).toBeInTheDocument();
  });

  it('renders empty chart states and passes structural axe-core accessibility checks', async () => {
    const fetchMock = vi.fn((input: RequestInfo | URL) => {
      const url = extractUrl(input);
      if (url.endsWith('/api/v1/auth/me')) {
        return Promise.resolve(
          jsonResponse({
            ...ADMIN_SESSION,
            user: {
              ...ADMIN_SESSION.user,
              sensitive_clearance: true,
              permissions: {
                ...ADMIN_SESSION.user.permissions,
                can_export_masked: false,
              },
            },
          }),
        );
      }
      if (url.endsWith('/api/v1/dashboard/overview')) {
        return Promise.resolve(
          jsonResponse({
            total_accessible_cases: 0,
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
      if (
        url.includes('/api/v1/admin/grievances') ||
        url.includes('/api/v1/grievances')
      ) {
        return Promise.resolve(
          jsonResponse({
            items: [],
            total: 0,
            page: 1,
            page_size: 10,
            has_next: false,
          }),
        );
      }
      return Promise.resolve(jsonResponse({}));
    });
    vi.stubGlobal('fetch', fetchMock);

    const user = userEvent.setup();
    const { container } = renderAdminAnalyticsApp('/dashboard/admin');

    await user.click(screen.getByText('Department analytics'));
    await user.click(screen.getByText('System & workspace information'));

    expect(
      await screen.findByText(/No authorized domain aggregates available\./i),
    ).toBeInTheDocument();
    expect(
      screen.getByText(/No workflow status aggregates available\./i),
    ).toBeInTheDocument();
    expect(
      screen.queryByText(/Excludes restricted special-cell counts/i),
    ).not.toBeInTheDocument();
    expect(
      screen.getByText(/active role does not grant export permission/i),
    ).toBeInTheDocument();

    const axeResults = await axe.run(container, {
      rules: {
        'color-contrast': { enabled: false },
        region: { enabled: false },
      },
    });
    expect(axeResults.violations).toEqual([]);
  });
});
