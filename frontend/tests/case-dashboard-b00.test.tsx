import { useState } from 'react';
import axe from 'axe-core';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';
import type { CaseDashboardDefinition } from '@/engine/types';
import { AppRoutes } from '@/routes/AppRoutes';
import { AuthProvider } from '@/shared/auth';
import type { GrievanceDetail } from '@/shared/api';

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  });
}

function Harness({ initialPath }: { initialPath: string }) {
  const [qc] = useState(
    () =>
      new QueryClient({
        defaultOptions: { queries: { retry: false } },
      }),
  );
  return (
    <QueryClientProvider client={qc}>
      <MemoryRouter initialEntries={[initialPath]}>
        <AuthProvider>
          <AppRoutes />
        </AuthProvider>
      </MemoryRouter>
    </QueryClientProvider>
  );
}

function mockStandardFetch(options?: {
  restricted?: boolean;
  readOnly?: boolean;
  emptySections?: boolean;
  failDefinition?: boolean;
}) {
  const isRestricted = options?.restricted ?? false;
  const isReadOnly = options?.readOnly ?? false;
  const grievanceId = isRestricted ? 'CIP-DEMO-2026-0084' : 'CIP-DEMO-2026-0042';

  const detail: GrievanceDetail = {
    grievance_id: grievanceId,
    case_reference: grievanceId,
    title: isRestricted ? 'Restricted Safeguarding Escalation' : 'UPI Fraud Collection',
    summary: 'Sanitized intake narrative.',
    domain_id: isRestricted ? 'WOMEN_SAFETY' : 'CYBERCRIME',
    domain_label: isRestricted ? 'Women Safety' : 'Cybercrime',
    category_id: isRestricted ? 'RESTRICTED_WOMEN_HARASSMENT' : 'CYBER_FINANCIAL_FRAUD',
    category_label: isRestricted ? 'Restricted Stalking' : 'Online Financial Fraud',
    workspace_id: isRestricted ? 'WOMEN_SAFETY' : 'CYBERCRIME_WORKSPACE',
    status: 'IN_REVIEW',
    priority: 'P1',
    severity: 'CRITICAL',
    is_emergency: true,
    is_restricted: isRestricted,
    jurisdiction_id: 'DIST-01',
    jurisdiction_label: 'District-01 Metro North',
    department_id: isRestricted ? 'DEPT-WOMEN-SAFETY' : 'DEPT-CYBER-FIN-FRAUD',
    citizen_contact_masked: '+91-XXXX-0042',
    incident_location_label: 'Sector 7 Approximate',
    intake_channel: 'Helpline',
    evidence_count: 2,
    assigned_officer_id: 'actor_1',
    assigned_officer_name: 'R. Kulkarni',
    sla_state: 'AT_RISK',
    sla_remaining_hours: 4,
    submitted_at: '2026-12-01T09:00:00Z',
    updated_at: '2026-12-02T11:00:00Z',
    version: 3,
    dynamic_fields: { reported_loss_inr: 42500 },
    is_demo: true,
    workflow_stage_id: 'STAGE_TRIAGE',
    classification_status: 'CLASSIFIED',
    config_id: isRestricted ? 'CASE_WOMEN_SAFETY' : 'CASE_CYBER_FINANCIAL_FRAUD',
    prediction_status: {
      available: false,
      status: 'DISABLED_BY_FEATURE_FLAG',
      reason: 'Empirical prediction disabled pending T00-T14.',
    },
    allowed_next_statuses: isReadOnly ? [] : ['ESCALATED', 'RESOLVED'],
    can_current_user_mutate: !isReadOnly,
    recent_timeline: [
      {
        event_id: 'evt_1',
        grievance_id: grievanceId,
        event_type: 'STATUS_CHANGED',
        title: 'Assigned to Specialist Cell',
        description: 'Routing completed.',
        actor_id: 'actor_1',
        actor_name: 'R. Kulkarni',
        actor_role: 'ROLE_CYBER_SUPERVISOR',
        created_at: '2026-12-02T11:00:00Z',
        metadata: {},
      },
    ],
  };

  const definition: CaseDashboardDefinition = {
    grievance_id: grievanceId,
    config_id: detail.config_id ?? 'CASE_CYBER_FINANCIAL_FRAUD',
    schema_version: '1.1.0',
    dashboard_type: 'CASE_DETAIL',
    display_name: 'Case Intelligence Config',
    domain_id: detail.domain_id,
    category_id: detail.category_id,
    workspace_id: detail.workspace_id,
    is_fallback: false,
    provenance: {
      resolution_strategy: 'DOMAIN_AND_CATEGORY',
      source_filename: 'case_cyber_financial_fraud.v1_1.json',
      registry_version: '1.1.0',
      taxonomy_version: '1.0.0-frozen',
    },
    sensitivity_restrictions: isRestricted
      ? ['RESTRICTED_ACCESS', 'NO_PUBLIC_EXPORT']
      : ['STANDARD_PII_MASKING'],
    sections: options?.emptySections
      ? []
      : [
          {
            section_id: 'sec_1',
            title: 'Financial Telemetry',
            currently_visible: true,
            fields: [
              {
                field_id: 'reported_loss_inr',
                label: 'Reported Loss',
                field_type: 'currency',
                required: true,
                editable_for_current_user: !isReadOnly,
                is_verified_only: false,
                pii_sensitive: false,
                sensitivity_level: 'STANDARD',
                currently_visible: true,
                is_masked_for_current_user: false,
              },
            ],
          },
        ],
    widgets: [
      ...(isRestricted
        ? [
            {
              widget_id: 'CASE_WIDGET_RESTRICTED_NOTICE',
              title: 'Restricted Special Cell Safeguards',
              widget_type: 'RESTRICTED_NOTICE',
              status: 'IMPLEMENTED' as const,
              data_source_tier: 'POLICY_CONFIG',
              enabled: true,
              empty_state_message: 'Restricted',
            },
          ]
        : []),
      {
        widget_id: 'CASE_WIDGET_HEADER',
        title: 'Case Header & Routing',
        widget_type: 'CASE_HEADER',
        status: 'IMPLEMENTED',
        data_source_tier: 'LIVE_PORTAL',
        enabled: true,
        empty_state_message: 'Missing',
      },
      {
        widget_id: 'CASE_WIDGET_PREDICTION',
        title: 'Resolution Time Prediction (M11)',
        widget_type: 'PREDICTION_AVAILABILITY',
        status: 'UNAVAILABLE',
        data_source_tier: 'POLICY_CONFIG',
        enabled: false,
        empty_state_message: 'Unavailable',
      },
      {
        widget_id: 'CASE_WIDGET_TIMELINE',
        title: 'Case & Audit Timeline',
        widget_type: 'TIMELINE_FEED',
        status: 'IMPLEMENTED',
        data_source_tier: 'LIVE_PORTAL',
        enabled: true,
        empty_state_message: 'Empty',
      },
    ],
    workflow: {
      workflow_id: 'WF_TEST',
      display_name: 'Domain Workflow',
      is_demo_workflow: true,
      current_stage_id: 'STAGE_TRIAGE',
      stages: [
        {
          stage_id: 'STAGE_TRIAGE',
          label: 'Triage Review',
          sequence: 1,
          required_tasks: ['Check receipts'],
          applicable: true,
          completion_state: 'COMPLETED',
          permitted_for_current_user: true,
        },
      ],
    },
    allowed_actions: isReadOnly ? ['VIEW'] : ['VIEW', 'UPDATE_STATUS'],
    feature_availability: { dynamic_form_editing: !isReadOnly },
  };

  return vi.fn((input: RequestInfo | URL) => {
    const url =
      typeof input === 'string'
        ? input
        : input instanceof URL
          ? input.toString()
          : input.url;
    if (url.endsWith('/health/live')) {
      return Promise.resolve(
        jsonResponse({
          status: 'ok',
          service: 'cipher',
          timestamp: '2026-12-05T00:00:00Z',
        }),
      );
    }
    if (url.endsWith('/health/ready')) {
      return Promise.resolve(
        jsonResponse({
          status: 'ready',
          dependencies: {
            database: { status: 'ok', detail: 'ok' },
            frozen_configs: { status: 'ok', detail: 'ok' },
          },
          timestamp: '2026-12-05T00:00:00Z',
        }),
      );
    }
    if (url.endsWith('/api/v1/system/info')) {
      return Promise.resolve(
        jsonResponse({ taxonomy_version: '1.0.0-frozen', implemented_endpoints: [] }),
      );
    }
    if (url.endsWith('/api/v1/auth/me')) {
      return Promise.resolve(
        jsonResponse({
          authenticated: true,
          auth_mode: 'development',
          session_expires_at: '2026-12-05T01:00:00Z',
          csrf_token: 'csrf_b00',
          dev_warning: 'Dev',
          user: {
            actor_id: 'actor_1',
            persona_id: isReadOnly ? 'DEV_READONLY_AUDITOR' : 'DEV_CYBER_ADMIN',
            display_name: isReadOnly ? 'V. Sharma' : 'R. Kulkarni',
            role_label: isReadOnly ? 'Read-Only Auditor' : 'Cyber Supervisor',
            roles: [isReadOnly ? 'ROLE_READONLY_AUDITOR' : 'ROLE_CYBER_SUPERVISOR'],
            department_id: 'DEPT-CYBER',
            department_name: 'Cyber Cell',
            workspace_ids: ['CYBERCRIME_WORKSPACE'],
            allowed_domains: ['CYBERCRIME'],
            allowed_categories: ['CYBER_FINANCIAL_FRAUD'],
            jurisdiction_scopes: ['DIST-01'],
            sensitive_clearance: isRestricted,
            is_active: true,
            permissions: {
              can_view_cases: true,
              can_update_status: !isReadOnly,
              can_assign_cases: !isReadOnly,
              can_escalate_cases: !isReadOnly,
              can_view_sensitive_fields: isRestricted,
              can_export_masked: !isRestricted,
            },
          },
        }),
      );
    }
    if (url.endsWith(`/api/v1/grievances/${grievanceId}/dashboard-definition`)) {
      if (options?.failDefinition) {
        return Promise.resolve(
          jsonResponse(
            {
              error: {
                code: 'CONFIG_UNAVAILABLE',
                title: 'Config Load Failed',
                message: 'Schema service offline',
              },
            },
            503,
          ),
        );
      }
      return Promise.resolve(jsonResponse(definition));
    }
    if (url.endsWith(`/api/v1/grievances/${grievanceId}/resolution-prediction`)) {
      return Promise.resolve(
        jsonResponse({
          grievance_id: grievanceId,
          availability_status: 'UNAVAILABLE',
          prediction_source: 'NONE',
          supported_domain: false,
          prediction_timestamp: '2026-12-05T00:00:00Z',
          unavailable_reason: 'No calibrated dataset.',
          is_demo: true,
        }),
      );
    }
    if (url.endsWith(`/api/v1/grievances/${grievanceId}/analytics`)) {
      return Promise.resolve(
        jsonResponse({
          grievance_id: grievanceId,
          case_reference: grievanceId,
          title: 'Mock Case',
          status: 'UNDER_REVIEW',
          priority: 'HIGH',
          severity: 'MEDIUM',
          domain_label: 'Cybercrime',
          category_label: 'Financial Fraud',
          is_restricted: isRestricted,
          is_demo: true,
          ml_prediction_status: 'UNAVAILABLE',
          ml_prediction_notice:
            'Operational ML predictions remain UNAVAILABLE (CASE-M12-04). Metrics here are deterministic.',
          sla_workflow_provenance_notice:
            'SLA policy provenance: DEMONSTRATION; Workflow provenance: DEMONSTRATION.',
          completeness: {
            applicable_fields_count: 1,
            populated_fields_count: 1,
            missing_fields_count: 0,
            excluded_not_applicable_count: 0,
            excluded_restricted_count: isRestricted ? 1 : 0,
            excluded_unavailable_count: 0,
            overall_completeness_pct: 100.0,
            required_applicable_count: 1,
            required_populated_count: 1,
            required_completeness_pct: 100.0,
            missing_required_labels: [],
            by_category: [],
            field_details: [],
            completeness_vs_progress_note: '1/1 applicable fields populated.',
          },
          investigation_time: {
            submitted_at: '2026-12-05T00:00:00Z',
            first_assigned_at: null,
            first_resolved_at: null,
            verified_closed_at: null,
            reopened_at: null,
            computed_at: '2026-12-05T02:00:00Z',
            is_closed: false,
            is_reopened: false,
            reopening_cycles: 0,
            total_calendar_elapsed_hours: 2.0,
            time_to_first_assignment_hours: null,
            time_to_first_resolution_hours: null,
            sla_paused_hours: 0.0,
            active_investigation_hours: 2.0,
            sla_elapsed_hours: 2.0,
            sla_remaining_hours: 46.0,
            sla_overdue_hours: 0.0,
            sla_state: 'ON_TRACK',
            clock_anomaly_detected: false,
            clock_anomaly_notes: [],
            missing_timestamp_fields: ['first_assigned_at'],
            stage_durations: [],
            timing_basis_note: 'Calendar hours minus paused hours.',
          },
          workflow_progress: {
            workflow_id: 'WF_TEST',
            workflow_label: 'Domain Workflow',
            workflow_provenance: 'DEMONSTRATION',
            current_stage_id: 'STAGE_TRIAGE',
            overall_progress_pct: 100.0,
            required_stages_total: 1,
            required_stages_completed: 1,
            total_tasks: 1,
            completed_tasks: 1,
            pending_tasks: 0,
            in_progress_tasks: 0,
            cancelled_tasks: 0,
            open_coordination_requests: 0,
            open_info_requests: 0,
            unreviewed_citizen_responses: 0,
            total_notes: 0,
            pending_recommendations: 0,
            resolution_proposals_count: 0,
            stage_breakdown: [],
          },
          risk_indicators: [],
          active_risk_count: 0,
          highest_risk_severity: 'LOW',
          related_grievances: {
            duplicate_candidates_count: 0,
            confirmed_duplicates_count: 0,
            historical_matches_count: 0,
            location_recurrence_count: 0,
            location_recurrence_status: 'NONE',
            hidden_restricted_excluded: true,
            corpus_isolation_notice: 'Restricted excluded.',
            items: [],
          },
          generated_at: '2026-12-05T02:00:00Z',
        }),
      );
    }
    if (url.endsWith(`/api/v1/grievances/${grievanceId}`)) {
      return Promise.resolve(jsonResponse(detail));
    }
    return Promise.resolve(jsonResponse({}));
  });
}

describe('B00 Individual Case Intelligence Dashboard Layout', () => {
  afterEach(() => {
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
  });

  it('organizes modules into keyboard-accessible tabs without mounting all 22 modules simultaneously', async () => {
    const user = userEvent.setup();
    vi.stubGlobal('fetch', mockStandardFetch());

    const { container } = render(
      <Harness initialPath="/dashboard/cases/CIP-DEMO-2026-0042" />,
    );

    // Persistent header + Overview active initially.
    expect(
      await screen.findByLabelText(/Persistent case status and assignment strip/i),
    ).toBeInTheDocument();
    expect(screen.getByText(/Financial Telemetry/i)).toBeInTheDocument();
    // Analytics/Reports or AI Summary are NOT mounted until their tabs open.
    expect(
      screen.queryByText(/AI-Generated Case Summary & Entities/i),
    ).not.toBeInTheDocument();

    // Switch to Evidence & Location tab.
    await user.click(screen.getByRole('tab', { name: /Evidence/i }));
    expect(
      await screen.findByText(/Location & Jurisdiction Context/i),
    ).toBeInTheDocument();

    // Switch to AI & Intelligence tab (honest unavailable notices).
    await user.click(screen.getByRole('tab', { name: /Intelligence/i }));
    expect(
      await screen.findByRole('heading', {
        name: /AI-Generated Case Summary & Entities/i,
      }),
    ).toBeInTheDocument();

    // Switch to Prediction & SLA tab.
    await user.click(screen.getByRole('tab', { name: /Prediction/i }));
    expect(
      await screen.findByRole('heading', {
        name: /Lifecycle Timestamps & Scientific Separation/i,
      }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole('heading', { name: /Resolution Time Prediction \(M11\)/i }),
    ).toBeInTheDocument();

    // Switch to Analytics & Reports tab (B09 live M20 analytics + M21 export controls).
    await user.click(screen.getByRole('tab', { name: /Reports/i }));
    expect(
      await screen.findByText(/Category-Aware Completeness Breakdown \(M20\)/i),
    ).toBeInTheDocument();
    expect(screen.getAllByText('100.0%')).toHaveLength(2);

    const axeResults = await axe.run(container, {
      rules: { 'color-contrast': { enabled: false } },
    });
    expect(axeResults.violations).toEqual([]);
  });

  it('renders restricted notice persistently across tabs and handles read-only, empty sections, and config error states cleanly', async () => {
    vi.stubGlobal(
      'fetch',
      mockStandardFetch({
        restricted: true,
        readOnly: true,
        emptySections: true,
      }),
    );

    render(<Harness initialPath="/dashboard/cases/CIP-DEMO-2026-0084?tab=reports" />);

    expect(
      await screen.findByText(/Restricted Special Cell Safeguards/i),
    ).toBeInTheDocument();
    expect(screen.getByText('Read-Only Access')).toBeInTheDocument();
    expect(await screen.findByText(/Excluded Restricted: 1/i)).toBeInTheDocument();

    // Also test empty sections & config error recovery.
    vi.stubGlobal('fetch', mockStandardFetch({ failDefinition: true }));
    render(<Harness initialPath="/dashboard/cases/CIP-DEMO-2026-0042" />);
    await waitFor(() => {
      expect(screen.getByText(/Dynamic Configuration Unavailable/i)).toBeInTheDocument();
    });
  });
});
