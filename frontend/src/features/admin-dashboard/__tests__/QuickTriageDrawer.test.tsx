import { useState } from 'react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen, waitFor, within } from '@testing-library/react';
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

function renderAdminApp(initialEntry = '/dashboard/admin?domain=CYBERCRIME&page=2') {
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

const ADMIN_SESSION = {
  authenticated: true,
  auth_mode: 'development',
  session_expires_at: '2026-12-08T12:00:00Z',
  csrf_token: 'csrf_triage_test_token',
  dev_warning: 'Dev auth',
  user: {
    actor_id: 'actor_dev_cyber_admin',
    persona_id: 'DEV_CYBER_ADMIN',
    display_name: 'R. Kulkarni (Demo Cyber Supervisor)',
    role_label: 'Cybercrime Supervisor',
    roles: ['ROLE_CYBER_SUPERVISOR'],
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

const READONLY_SESSION = {
  ...ADMIN_SESSION,
  user: {
    ...ADMIN_SESSION.user,
    persona_id: 'DEV_READONLY_AUDITOR',
    display_name: 'V. Sharma (Demo Compliance Auditor)',
    role_label: 'Read-Only Compliance Auditor',
    roles: ['ROLE_READONLY_AUDITOR'],
    permissions: {
      can_view_cases: true,
      can_update_status: false,
      can_assign_cases: false,
      can_escalate_cases: false,
      can_view_sensitive_fields: false,
      can_export_masked: true,
    },
  },
};

function makeListItem(status = 'IN_REVIEW', version = 2) {
  return {
    grievance_id: 'CIP-DEMO-2026-0042',
    case_reference: 'CIP-DEMO-2026-0042',
    title: 'Unauthorized UPI Collect Request Fraud',
    domain_id: 'CYBERCRIME',
    domain_label: 'Cybercrime',
    category_id: 'CYBER_FINANCIAL_FRAUD',
    category_label: 'Online Financial Fraud',
    workspace_id: 'CYBERCRIME_WORKSPACE',
    status,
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
    version,
  };
}

function makeDetail(status = 'IN_REVIEW', version = 2, canMutate = true) {
  return {
    ...makeListItem(status, version),
    summary: 'Citizen reported masked UPI debit authorizations via spoofed KYC link.',
    citizen_contact_masked: 'Citizen-Demo-0042 (+91-XXXX-XX4201)',
    incident_location_label: 'District-01 · Sector 7 (Approximate)',
    intake_channel: 'Web Portal',
    evidence_count: 3,
    classification_status: 'CLASSIFIED',
    workflow_stage_id: 'STAGE_NODAL_FREEZE',
    dynamic_fields: {},
    is_demo: true,
    prediction_status: {
      available: false,
      status: 'DISABLED_BY_FEATURE_FLAG',
      reason: 'Disabled',
    },
    allowed_next_statuses: canMutate
      ? status === 'ESCALATED'
        ? ['IN_REVIEW', 'ASSIGNED', 'RESOLVED', 'CLOSED']
        : ['CLARIFICATION_REQUESTED', 'ASSIGNED', 'ESCALATED', 'RESOLVED']
      : [],
    can_current_user_mutate: canMutate,
    recent_timeline: [],
  };
}

function makeTimelineEvents(extraEvents: Array<{ id: string; title: string }> = []) {
  const base = [1, 2, 3, 4, 5, 6].map((n) => ({
    event_id: `evt_${String(n)}`,
    grievance_id: 'CIP-DEMO-2026-0042',
    event_type: 'NOTE',
    title: `Historical Event ${String(n)}`,
    description: `Detail ${String(n)}`,
    actor_id: 'system',
    actor_name: 'System',
    actor_role: 'SYSTEM',
    created_at: `2026-12-01T1${String(n)}:00:00Z`,
    metadata: {},
  }));
  const added = extraEvents.map((e, idx) => ({
    event_id: e.id,
    grievance_id: 'CIP-DEMO-2026-0042',
    event_type: 'STATUS_CHANGED',
    title: e.title,
    description: 'Updated via Quick Triage.',
    actor_id: 'actor_dev_cyber_admin',
    actor_name: 'R. Kulkarni',
    actor_role: 'ROLE_CYBER_SUPERVISOR',
    created_at: `2026-12-02T0${String(idx + 1)}:00:00Z`,
    metadata: {},
  }));
  return [...base, ...added];
}

afterEach(() => {
  setCsrfToken(null);
  vi.restoreAllMocks();
});

describe('AdminDashboardPage Milestone 1B Quick Triage Drawer', () => {
  it('opens on row click or Quick Triage trigger, highlights row, displays detail + 5 timeline events, and closes via X, backdrop, and Escape while preserving URL state', async () => {
    const user = userEvent.setup();

    const fetchMock = vi.fn((input: RequestInfo | URL) => {
      const url = extractUrl(input);
      if (url.endsWith('/api/v1/auth/me'))
        return Promise.resolve(jsonResponse(ADMIN_SESSION));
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
            sensitivity_restrictions: [],
            queue_columns: [],
            available_filters: [],
            overview_widgets: [],
            allowed_actions: ['VIEW_QUEUE', 'OPEN_AND_MUTATE_CASES'],
            feature_availability: {},
          }),
        );
      }
      if (url.includes('/api/v1/admin/officers')) {
        return Promise.resolve(
          jsonResponse({
            grievance_id: 'CIP-DEMO-2026-0042',
            total: 2,
            officers: [
              {
                officer_id: 'actor_dev_district_admin',
                persona_id: 'DEV_DISTRICT_ADMIN',
                display_name: 'A. Deshmukh',
                role_label: 'District Administrator',
                roles: ['ROLE_DISTRICT_ADMIN'],
                department_id: 'DEPT-DISTRICT-COMMAND',
                jurisdiction_scopes: ['DIST-01'],
                sensitive_clearance: false,
                open_case_count: 0,
                emergency_case_count: 0,
              },
              {
                officer_id: 'actor_dev_fin_fraud_officer',
                persona_id: 'DEV_FIN_FRAUD_OFFICER',
                display_name: 'M. Joshi',
                role_label: 'Financial Fraud Investigator',
                roles: ['ROLE_FINANCIAL_CELL'],
                department_id: 'DEPT-CYBER-FIN-FRAUD',
                jurisdiction_scopes: ['DIST-01', 'DIST-02'],
                sensitive_clearance: false,
                open_case_count: 1,
                emergency_case_count: 1,
              },
            ],
          }),
        );
      }
      if (url.endsWith('/api/v1/grievances/CIP-DEMO-2026-0042/timeline')) {
        return Promise.resolve(
          jsonResponse({
            grievance_id: 'CIP-DEMO-2026-0042',
            events: makeTimelineEvents(),
          }),
        );
      }
      if (url.endsWith('/api/v1/grievances/CIP-DEMO-2026-0042')) {
        return Promise.resolve(jsonResponse(makeDetail()));
      }
      if (
        url.includes('/api/v1/admin/grievances') ||
        url.includes('/api/v1/grievances')
      ) {
        return Promise.resolve(
          jsonResponse({
            items: [makeListItem()],
            total: 1,
            page: 2,
            page_size: 10,
            has_next: false,
          }),
        );
      }
      return Promise.resolve(jsonResponse({}));
    });
    vi.stubGlobal('fetch', fetchMock);

    renderAdminApp('/dashboard/admin?domain=CYBERCRIME&page=2');

    const titleCell = await screen.findByText('Unauthorized UPI Collect Request Fraud');
    await user.click(titleCell);

    const dialog = await screen.findByRole('dialog');
    expect(dialog).toBeInTheDocument();
    expect(
      await within(dialog).findByText(
        /Citizen reported masked UPI debit authorizations/i,
      ),
    ).toBeInTheDocument();
    expect(
      within(dialog).getByText('Citizen-Demo-0042 (+91-XXXX-XX4201)'),
    ).toBeInTheDocument();
    expect(
      await within(dialog).findByRole('combobox', { name: /Assign Officer/i }),
    ).toBeInTheDocument();

    // Latest 5 timeline events shown (Event 6..2, Event 1 excluded)
    expect(await within(dialog).findByText('Historical Event 6')).toBeInTheDocument();
    expect(within(dialog).getByText('Historical Event 2')).toBeInTheDocument();
    expect(within(dialog).queryByText('Historical Event 1')).not.toBeInTheDocument();

    // Selected row marker is active while open & URL state is intact
    expect(document.querySelector('[data-selected-row="true"]')).toBeInTheDocument();
    expect(screen.getByTestId('location-spy')).toHaveTextContent(
      '/dashboard/admin?domain=CYBERCRIME&page=2',
    );

    // Close via Escape
    await user.keyboard('{Escape}');
    await waitFor(() => {
      expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
    });

    // Re-open via Quick Triage button, then close via backdrop
    await user.click(
      screen.getByRole('button', { name: /Quick Triage CIP-DEMO-2026-0042/i }),
    );
    expect(await screen.findByRole('dialog')).toBeInTheDocument();
    await user.click(screen.getByTestId('quick-triage-backdrop'));
    await waitFor(() => {
      expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
    });

    // Re-open, verify Open Full Case handoff preserves returnTo, and X closes
    await user.click(
      screen.getByRole('button', { name: /Quick Triage CIP-DEMO-2026-0042/i }),
    );
    const openDrawer = await screen.findByRole('dialog');
    await user.click(
      within(openDrawer).getByRole('button', { name: /Close Quick Triage drawer/i }),
    );
    await waitFor(() => {
      expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
    });

    await user.click(
      screen.getByRole('button', { name: /Quick Triage CIP-DEMO-2026-0042/i }),
    );
    const reopened = await screen.findByRole('dialog');
    await user.click(within(reopened).getByRole('link', { name: /Open Full Case/i }));
    expect(await screen.findByTestId('case-return-to')).toHaveTextContent(
      '/dashboard/admin?domain=CYBERCRIME&page=2',
    );
  });

  it('updates status with expected_version, handles 409 conflict refresh, and executes Escalate Case confirmation workflow', async () => {
    const user = userEvent.setup();
    let currentStatus = 'IN_REVIEW';
    let currentVersion = 2;
    let triggerConflictOnce = true;
    const extraTimeline: Array<{ id: string; title: string }> = [];

    const fetchMock = vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      const url = extractUrl(input);
      if (url.endsWith('/api/v1/auth/me'))
        return Promise.resolve(jsonResponse(ADMIN_SESSION));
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
            sensitivity_restrictions: [],
            queue_columns: [],
            available_filters: [],
            overview_widgets: [],
            allowed_actions: ['VIEW_QUEUE', 'OPEN_AND_MUTATE_CASES'],
            feature_availability: {},
          }),
        );
      }
      if (
        url.endsWith('/api/v1/grievances/CIP-DEMO-2026-0042/status') &&
        init?.method === 'PATCH'
      ) {
        const headers = init.headers as Record<string, string>;
        expect(headers['X-CSRF-Token']).toBe('csrf_triage_test_token');
        const bodyText = typeof init.body === 'string' ? init.body : '{}';
        const body = JSON.parse(bodyText) as {
          new_status: string;
          reason: string;
          expected_version: number;
        };
        if (triggerConflictOnce) {
          triggerConflictOnce = false;
          currentVersion = 3;
          return Promise.resolve(
            jsonResponse(
              {
                error: {
                  code: 'VERSION_CONFLICT',
                  message:
                    'The grievance was updated by another request. Refresh before retrying.',
                },
              },
              409,
            ),
          );
        }
        expect(body.expected_version).toBe(currentVersion);
        currentStatus = body.new_status;
        currentVersion += 1;
        extraTimeline.push({
          id: `evt_mut_${String(currentVersion)}`,
          title: `Status updated -> ${currentStatus}`,
        });
        const updatedDetail = makeDetail(currentStatus, currentVersion, true);
        return Promise.resolve(
          jsonResponse({
            audit_event_id: `aud_${String(currentVersion)}`,
            timeline_event: extraTimeline[extraTimeline.length - 1],
            grievance: updatedDetail,
          }),
        );
      }
      if (url.includes('/api/v1/admin/officers')) {
        return Promise.resolve(
          jsonResponse({
            grievance_id: 'CIP-DEMO-2026-0042',
            total: 2,
            officers: [
              {
                officer_id: 'actor_dev_district_admin',
                persona_id: 'DEV_DISTRICT_ADMIN',
                display_name: 'A. Deshmukh',
                role_label: 'District Administrator',
                roles: ['ROLE_DISTRICT_ADMIN'],
                department_id: 'DEPT-DISTRICT-COMMAND',
                jurisdiction_scopes: ['DIST-01'],
                sensitive_clearance: false,
                open_case_count: 0,
                emergency_case_count: 0,
              },
              {
                officer_id: 'actor_dev_fin_fraud_officer',
                persona_id: 'DEV_FIN_FRAUD_OFFICER',
                display_name: 'M. Joshi',
                role_label: 'Financial Fraud Investigator',
                roles: ['ROLE_FINANCIAL_CELL'],
                department_id: 'DEPT-CYBER-FIN-FRAUD',
                jurisdiction_scopes: ['DIST-01', 'DIST-02'],
                sensitive_clearance: false,
                open_case_count: 1,
                emergency_case_count: 1,
              },
            ],
          }),
        );
      }
      if (url.endsWith('/api/v1/grievances/CIP-DEMO-2026-0042/timeline')) {
        return Promise.resolve(
          jsonResponse({
            grievance_id: 'CIP-DEMO-2026-0042',
            events: makeTimelineEvents(extraTimeline),
          }),
        );
      }
      if (url.endsWith('/api/v1/grievances/CIP-DEMO-2026-0042')) {
        return Promise.resolve(
          jsonResponse(makeDetail(currentStatus, currentVersion, true)),
        );
      }
      if (
        url.includes('/api/v1/admin/grievances') ||
        url.includes('/api/v1/grievances')
      ) {
        return Promise.resolve(
          jsonResponse({
            items: [makeListItem(currentStatus, currentVersion)],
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

    renderAdminApp('/dashboard/admin');

    await user.click(
      await screen.findByRole('button', { name: /Quick Triage CIP-DEMO-2026-0042/i }),
    );
    const dialog = await screen.findByRole('dialog');
    await within(dialog).findByLabelText(/Transition Reason/i);

    // First submit triggers 409 VERSION_CONFLICT -> shows Refresh Case button
    await user.type(
      within(dialog).getByLabelText(/Transition Reason/i),
      'Verified transaction logs.',
    );
    await user.click(within(dialog).getByRole('button', { name: /^Update Status$/i }));

    expect(
      await within(dialog).findByText(/grievance was updated by another request/i),
    ).toBeInTheDocument();
    await user.click(within(dialog).getByRole('button', { name: /Refresh Case/i }));

    await waitFor(() => {
      expect(within(dialog).getByText(/Version 3/i)).toBeInTheDocument();
    });

    // Retry submit with refreshed expected_version=3 -> succeeds & updates queue + timeline
    await user.click(within(dialog).getByRole('button', { name: /^Update Status$/i }));
    expect(
      await within(dialog).findByText(/Status updated to Clarification Requested/i),
    ).toBeInTheDocument();
    await waitFor(() => {
      expect(screen.getAllByText('Clarification').length).toBeGreaterThanOrEqual(2);
    });

    // Escalate Case button opens ConfirmationDialog with reason input
    await user.click(within(dialog).getByRole('button', { name: /Escalate Case/i }));
    const alertDialog = await screen.findByRole('alertdialog');
    await user.type(
      within(alertDialog).getByLabelText(/Escalation Reason/i),
      'High-value fraud requires immediate supervisor action.',
    );
    await user.click(
      within(alertDialog).getByRole('button', { name: /Confirm Escalation/i }),
    );

    expect(
      await within(dialog).findByText(/Status updated to Escalated/i),
    ).toBeInTheDocument();
    await waitFor(() => {
      expect(
        within(dialog).queryByRole('button', { name: /Escalate Case/i }),
      ).not.toBeInTheDocument();
      expect(within(dialog).getByText('Status updated -> ESCALATED')).toBeInTheDocument();
    });
  });

  it('enforces read-only inspection mode for auditors and handles 404 gracefully', async () => {
    const user = userEvent.setup();
    let return404 = false;

    const fetchMock = vi.fn((input: RequestInfo | URL) => {
      const url = extractUrl(input);
      if (url.endsWith('/api/v1/auth/me')) {
        return Promise.resolve(jsonResponse(READONLY_SESSION));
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
            sensitivity_restrictions: [],
            queue_columns: [],
            available_filters: [],
            overview_widgets: [],
            allowed_actions: ['VIEW_QUEUE'],
            feature_availability: {},
          }),
        );
      }
      if (url.includes('/api/v1/admin/officers')) {
        return Promise.resolve(
          jsonResponse({
            grievance_id: 'CIP-DEMO-2026-0042',
            total: 2,
            officers: [
              {
                officer_id: 'actor_dev_district_admin',
                persona_id: 'DEV_DISTRICT_ADMIN',
                display_name: 'A. Deshmukh',
                role_label: 'District Administrator',
                roles: ['ROLE_DISTRICT_ADMIN'],
                department_id: 'DEPT-DISTRICT-COMMAND',
                jurisdiction_scopes: ['DIST-01'],
                sensitive_clearance: false,
                open_case_count: 0,
                emergency_case_count: 0,
              },
              {
                officer_id: 'actor_dev_fin_fraud_officer',
                persona_id: 'DEV_FIN_FRAUD_OFFICER',
                display_name: 'M. Joshi',
                role_label: 'Financial Fraud Investigator',
                roles: ['ROLE_FINANCIAL_CELL'],
                department_id: 'DEPT-CYBER-FIN-FRAUD',
                jurisdiction_scopes: ['DIST-01', 'DIST-02'],
                sensitive_clearance: false,
                open_case_count: 1,
                emergency_case_count: 1,
              },
            ],
          }),
        );
      }
      if (url.endsWith('/api/v1/grievances/CIP-DEMO-2026-0042/timeline')) {
        if (return404) {
          return Promise.resolve(
            jsonResponse(
              { error: { code: 'CASE_NOT_FOUND', message: 'Not found' } },
              404,
            ),
          );
        }
        return Promise.resolve(
          jsonResponse({
            grievance_id: 'CIP-DEMO-2026-0042',
            events: [],
          }),
        );
      }
      if (url.endsWith('/api/v1/grievances/CIP-DEMO-2026-0042')) {
        if (return404) {
          return Promise.resolve(
            jsonResponse(
              { error: { code: 'CASE_NOT_FOUND', message: 'Grievance not found.' } },
              404,
            ),
          );
        }
        return Promise.resolve(jsonResponse(makeDetail('IN_REVIEW', 1, false)));
      }
      if (
        url.includes('/api/v1/admin/grievances') ||
        url.includes('/api/v1/grievances')
      ) {
        return Promise.resolve(
          jsonResponse({
            items: [makeListItem()],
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

    renderAdminApp('/dashboard/admin');

    await user.click(
      await screen.findByRole('button', { name: /Quick Triage CIP-DEMO-2026-0042/i }),
    );
    const dialog = await screen.findByRole('dialog');

    expect(
      await within(dialog).findByText(/Read-Only Inspection Mode/i),
    ).toBeInTheDocument();
    expect(
      within(dialog).queryByRole('button', { name: /Update Status/i }),
    ).not.toBeInTheDocument();
    expect(
      within(dialog).queryByRole('button', { name: /Escalate Case/i }),
    ).not.toBeInTheDocument();

    // Close, switch backend response to 404, and re-open to verify graceful 404 state
    await user.keyboard('{Escape}');
    return404 = true;
    // Render fresh client to avoid stale cached detail
    const freshRender = renderAdminApp('/dashboard/admin');
    const triggers = await freshRender.findAllByRole('button', {
      name: /Quick Triage CIP-DEMO-2026-0042/i,
    });
    const lastTrigger = triggers.at(-1);
    if (!lastTrigger) throw new Error('Expected Quick Triage trigger button');
    await user.click(lastTrigger);
    expect(await screen.findByText(/Case Not Found or Restricted/i)).toBeInTheDocument();
  });

  it('supports workload-aware officer assignment, unassignment, 409 conflict refresh, and read-only lock when can_assign_cases=false', async () => {
    const user = userEvent.setup();
    let assignedOfficerId: string | null = 'actor_dev_fin_fraud_officer';
    let assignedOfficerName: string | null = 'M. Joshi';
    let departmentId = 'DEPT-CYBER-FIN-FRAUD';
    let currentVersion = 2;
    let triggerConflictOnce = true;

    const buildDetail = () => ({
      ...makeDetail('IN_REVIEW', currentVersion, true),
      assigned_officer_id: assignedOfficerId,
      assigned_officer_name: assignedOfficerName,
      department_id: departmentId,
    });

    const buildItem = () => ({
      ...makeListItem('IN_REVIEW', currentVersion),
      assigned_officer_id: assignedOfficerId,
      assigned_officer_name: assignedOfficerName,
      department_id: departmentId,
    });

    const fetchMock = vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      const url = extractUrl(input);
      if (url.endsWith('/api/v1/auth/me')) {
        return Promise.resolve(jsonResponse(ADMIN_SESSION));
      }
      if (url.endsWith('/api/v1/dashboard/overview')) {
        return Promise.resolve(
          jsonResponse({
            total_accessible_cases: 1,
            emergency_cases: 1,
            unassigned_cases: assignedOfficerId === null ? 1 : 0,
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
            sensitivity_restrictions: [],
            queue_columns: [],
            available_filters: [],
            overview_widgets: [],
            allowed_actions: ['VIEW_QUEUE', 'OPEN_AND_MUTATE_CASES'],
            feature_availability: {},
          }),
        );
      }
      if (url.includes('/api/v1/admin/officers')) {
        return Promise.resolve(
          jsonResponse({
            grievance_id: 'CIP-DEMO-2026-0042',
            total: 2,
            officers: [
              {
                officer_id: 'actor_dev_district_admin',
                persona_id: 'DEV_DISTRICT_ADMIN',
                display_name: 'A. Deshmukh',
                role_label: 'District Administrator',
                roles: ['ROLE_DISTRICT_ADMIN'],
                department_id: 'DEPT-DISTRICT-COMMAND',
                jurisdiction_scopes: ['DIST-01'],
                sensitive_clearance: false,
                open_case_count: 0,
                emergency_case_count: 0,
              },
              {
                officer_id: 'actor_dev_fin_fraud_officer',
                persona_id: 'DEV_FIN_FRAUD_OFFICER',
                display_name: 'M. Joshi',
                role_label: 'Financial Fraud Investigator',
                roles: ['ROLE_FINANCIAL_CELL'],
                department_id: 'DEPT-CYBER-FIN-FRAUD',
                jurisdiction_scopes: ['DIST-01', 'DIST-02'],
                sensitive_clearance: false,
                open_case_count: 1,
                emergency_case_count: 1,
              },
            ],
          }),
        );
      }
      if (
        url.endsWith('/api/v1/admin/grievances/CIP-DEMO-2026-0042/assignment') &&
        init?.method === 'PATCH'
      ) {
        const headers = init.headers as Record<string, string>;
        expect(headers['X-CSRF-Token']).toBe('csrf_triage_test_token');
        const bodyText = typeof init.body === 'string' ? init.body : '{}';
        const body = JSON.parse(bodyText) as {
          assigned_officer_id: string | null;
          reason: string;
          expected_version: number;
        };
        if (triggerConflictOnce) {
          triggerConflictOnce = false;
          currentVersion = 3;
          return Promise.resolve(
            jsonResponse(
              {
                error: {
                  code: 'VERSION_CONFLICT',
                  message:
                    'The grievance was updated by another request. Refresh before retrying.',
                },
              },
              409,
            ),
          );
        }
        expect(body.expected_version).toBe(currentVersion);
        currentVersion += 1;
        if (body.assigned_officer_id === null) {
          assignedOfficerId = null;
          assignedOfficerName = null;
        } else if (body.assigned_officer_id === 'actor_dev_district_admin') {
          assignedOfficerId = 'actor_dev_district_admin';
          assignedOfficerName = 'A. Deshmukh';
          departmentId = 'DEPT-DISTRICT-COMMAND';
        }
        return Promise.resolve(
          jsonResponse({
            audit_event_id: `aud_assign_${String(currentVersion)}`,
            timeline_event: {
              event_id: `evt_assign_${String(currentVersion)}`,
              grievance_id: 'CIP-DEMO-2026-0042',
              event_type:
                body.assigned_officer_id === null ? 'CASE_UNASSIGNED' : 'CASE_ASSIGNED',
              title:
                body.assigned_officer_id === null
                  ? 'Officer assignment cleared'
                  : 'Assigned to A. Deshmukh',
              description: body.reason,
              actor_id: 'actor_dev_cyber_admin',
              actor_name: 'R. Kulkarni',
              actor_role: 'ROLE_CYBER_SUPERVISOR',
              created_at: '2026-12-07T12:00:00Z',
              metadata: {},
            },
            grievance: buildDetail(),
          }),
        );
      }
      if (url.endsWith('/api/v1/grievances/CIP-DEMO-2026-0042/timeline')) {
        return Promise.resolve(
          jsonResponse({ grievance_id: 'CIP-DEMO-2026-0042', events: [] }),
        );
      }
      if (url.endsWith('/api/v1/grievances/CIP-DEMO-2026-0042')) {
        return Promise.resolve(jsonResponse(buildDetail()));
      }
      if (url.includes('/api/v1/admin/grievances')) {
        return Promise.resolve(
          jsonResponse({
            items: [buildItem()],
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

    const firstRender = renderAdminApp('/dashboard/admin');

    await user.click(
      await screen.findByRole('button', { name: /Quick Triage CIP-DEMO-2026-0042/i }),
    );
    const dialog = await screen.findByRole('dialog');

    const officerSelect = await within(dialog).findByRole('combobox', {
      name: /Assign Officer/i,
    });
    await user.click(officerSelect);
    expect(
      await screen.findByRole('option', {
        name: /M\. Joshi \(DEPT-CYBER-FIN-FRAUD\) · 1 open \(1 emergency\)/i,
      }),
    ).toBeInTheDocument();
    await user.click(
      screen.getByRole('option', {
        name: /A\. Deshmukh \(DEPT-DISTRICT-COMMAND\) · 0 open \(0 emergency\)/i,
      }),
    );

    await user.type(
      within(dialog).getByLabelText(/Assignment Reason/i),
      'Rebalancing workload to district command',
    );
    await user.click(within(dialog).getByRole('button', { name: /Save Assignment/i }));

    // 409 conflict displays Refresh Case button
    expect(
      await within(dialog).findByText(/grievance was updated by another request/i),
    ).toBeInTheDocument();
    await user.click(within(dialog).getByRole('button', { name: /Refresh Case/i }));
    await waitFor(() => {
      expect(within(dialog).getByText(/Version 3/i)).toBeInTheDocument();
    });

    // Retry assignment -> succeeds & updates queue + overview
    await user.click(within(dialog).getByRole('button', { name: /Save Assignment/i }));
    expect(
      await within(dialog).findByText(/Assigned to A\. Deshmukh/i),
    ).toBeInTheDocument();

    // Unassign Case -> clears officer and updates Unassigned KPI to 1
    await user.click(within(dialog).getByRole('combobox', { name: /Assign Officer/i }));
    await user.click(
      await screen.findByRole('option', {
        name: /Unassign Case \(Clear Current Officer\)/i,
      }),
    );
    await user.type(
      within(dialog).getByLabelText(/Assignment Reason/i),
      'Returning to intake queue',
    );
    await user.click(within(dialog).getByRole('button', { name: /Save Assignment/i }));

    expect(await within(dialog).findByText(/Case unassigned/i)).toBeInTheDocument();
    firstRender.unmount();

    // Verify read-only assignment lock when can_assign_cases=false
    const finOfficerFetch = vi.fn((input: RequestInfo | URL) => {
      const url = extractUrl(input);
      if (url.endsWith('/api/v1/auth/me')) {
        return Promise.resolve(
          jsonResponse({
            ...ADMIN_SESSION,
            user: {
              ...ADMIN_SESSION.user,
              persona_id: 'DEV_FIN_FRAUD_OFFICER',
              permissions: {
                ...ADMIN_SESSION.user.permissions,
                can_assign_cases: false,
              },
            },
          }),
        );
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
            sensitivity_restrictions: [],
            queue_columns: [],
            available_filters: [],
            overview_widgets: [],
            allowed_actions: ['VIEW_QUEUE'],
            feature_availability: {},
          }),
        );
      }
      if (url.endsWith('/api/v1/grievances/CIP-DEMO-2026-0042/timeline')) {
        return Promise.resolve(
          jsonResponse({ grievance_id: 'CIP-DEMO-2026-0042', events: [] }),
        );
      }
      if (url.endsWith('/api/v1/grievances/CIP-DEMO-2026-0042')) {
        return Promise.resolve(jsonResponse(makeDetail('IN_REVIEW', 1, true)));
      }
      if (url.includes('/api/v1/admin/grievances')) {
        return Promise.resolve(
          jsonResponse({
            items: [makeListItem()],
            total: 1,
            page: 1,
            page_size: 10,
            has_next: false,
          }),
        );
      }
      return Promise.resolve(jsonResponse({}));
    });
    vi.stubGlobal('fetch', finOfficerFetch);

    const lockedRender = renderAdminApp('/dashboard/admin');
    const lockTriggers = await lockedRender.findAllByRole('button', {
      name: /Quick Triage CIP-DEMO-2026-0042/i,
    });
    const lastLockTrigger = lockTriggers.at(-1);
    if (!lastLockTrigger) throw new Error('Expected Quick Triage button');
    await user.click(lastLockTrigger);

    expect(
      await screen.findByText(
        /Read-only assignment view: your active role does not permit/i,
      ),
    ).toBeInTheDocument();
    expect(
      screen.queryByRole('button', { name: /Save Assignment/i }),
    ).not.toBeInTheDocument();
  });
});
