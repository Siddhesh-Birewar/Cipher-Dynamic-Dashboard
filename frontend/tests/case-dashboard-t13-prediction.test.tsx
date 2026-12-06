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

function makeDetail(): GrievanceDetail {
  return {
    grievance_id: 'CIP-DEMO-2026-0042',
    case_reference: 'CIP-DEMO-2026-0042',
    title: 'Unauthorized UPI Collect Request Fraud',
    summary: 'Sanitized financial fraud intake summary.',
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
    citizen_contact_masked: 'Citizen-Demo (+91-XXXX-XX4201)',
    incident_location_label: 'District-01 · Sector 7 (Approximate)',
    intake_channel: 'Web Portal',
    evidence_count: 0,
    assigned_officer_id: 'actor_dev_fin_fraud_officer',
    assigned_officer_name: 'M. Joshi',
    sla_state: 'AT_RISK',
    sla_remaining_hours: 4,
    submitted_at: '2026-12-01T09:00:00Z',
    updated_at: '2026-12-01T15:00:00Z',
    classification_status: 'CLASSIFIED',
    config_id: 'CASE_CYBER_FINANCIAL_FRAUD',
    workflow_stage_id: 'STAGE_NODAL_FREEZE',
    dynamic_fields: {},
    is_demo: true,
    version: 1,
    prediction_status: {
      available: false,
      status: 'DISABLED_BY_FEATURE_FLAG',
      reason: 'Operational prediction disabled pending validation.',
    },
    allowed_next_statuses: ['ASSIGNED'],
    can_current_user_mutate: true,
    recent_timeline: [],
  };
}

function makeDefinition(): CaseDashboardDefinition {
  return {
    grievance_id: 'CIP-DEMO-2026-0042',
    config_id: 'CASE_CYBER_FINANCIAL_FRAUD',
    schema_version: '1.1.0',
    dashboard_type: 'CASE_DETAIL',
    display_name: 'Online Financial Fraud Case',
    domain_id: 'CYBERCRIME',
    category_id: 'CYBER_FINANCIAL_FRAUD',
    workspace_id: 'CYBERCRIME_WORKSPACE',
    is_fallback: false,
    provenance: {
      resolution_strategy: 'DOMAIN_AND_CATEGORY',
      source_filename: 'case_cyber_financial_fraud.v1_1.json',
      registry_version: '1.1.0',
      taxonomy_version: '1.0.0-frozen',
    },
    sensitivity_restrictions: ['STANDARD_PII_MASKING'],
    sections: [],
    widgets: [
      {
        widget_id: 'pred_m11',
        widget_type: 'PREDICTION_AVAILABILITY',
        title: 'Resolution Time Prediction (M11)',
        status: 'IMPLEMENTED',
        data_source_tier: 'ML_CONTRACT',
        enabled: true,
        empty_state_message: 'Unavailable',
      },
      {
        widget_id: 'sla_m12',
        widget_type: 'SLA_AVAILABILITY',
        title: 'SLA Policy & Escalations (M12)',
        status: 'IMPLEMENTED',
        data_source_tier: 'POLICY_CONFIG',
        enabled: true,
        empty_state_message: 'Unavailable',
      },
    ],
    workflow: {
      workflow_id: 'WF_CYBER',
      display_name: 'Cyber Fraud Workflow',
      current_stage_id: 'STAGE_NODAL_FREEZE',
      is_demo_workflow: true,
      stages: [],
    },
    allowed_actions: ['VIEW', 'UPDATE_STATUS'],
    feature_availability: { dynamic_form_editing: true },
  };
}

function makeAuthResponse() {
  return {
    authenticated: true,
    auth_mode: 'development',
    session_expires_at: '2026-12-05T01:00:00Z',
    csrf_token: 'csrf_t13',
    dev_warning: 'Dev',
    user: {
      actor_id: 'actor_1',
      persona_id: 'DEV_CYBER_ADMIN',
      display_name: 'R. Kulkarni',
      role_label: 'Cyber Supervisor',
      roles: ['ROLE_CYBER_SUPERVISOR'],
      department_id: 'DEPT-CYBER-FIN-FRAUD',
      department_name: 'Cyber Cell',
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
        can_export_masked: true,
      },
    },
  };
}

function extractUrl(input: RequestInfo | URL): string {
  if (typeof input === 'string') return input;
  if (input instanceof URL) return input.toString();
  return input.url;
}

function matchCommonMock(url: string): Response | null {
  if (url.endsWith('/health/live')) {
    return jsonResponse({
      status: 'ok',
      service: 'CIPHER',
      timestamp: '2026-12-06T17:00:00Z',
    });
  }
  if (url.endsWith('/health/ready')) {
    return jsonResponse({
      status: 'ready',
      dependencies: {
        database: { status: 'ok', detail: 'PostgreSQL OK' },
        frozen_configs: { status: 'ok', detail: 'Taxonomy loaded.' },
        resolution_prediction: { status: 'ok', detail: 'Runtime ready.' },
      },
      timestamp: '2026-12-06T17:00:00Z',
    });
  }
  if (url.endsWith('/api/v1/system/info')) {
    return jsonResponse({ taxonomy_version: '1.0.0-frozen', implemented_endpoints: [] });
  }
  if (url.endsWith('/api/v1/auth/me')) {
    return jsonResponse(makeAuthResponse());
  }
  if (url.endsWith('/dashboard-definition')) {
    return jsonResponse(makeDefinition());
  }
  return null;
}

describe('T13 Prediction & SLA Tab Integration', () => {
  afterEach(() => {
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
  });

  it('displays operational unavailable contract, SLA separation, and empirical validation notice', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn((input: RequestInfo | URL) => {
        const url = extractUrl(input);
        const common = matchCommonMock(url);
        if (common) return Promise.resolve(common);
        if (url.endsWith('/resolution-prediction')) {
          return Promise.resolve(
            jsonResponse({
              grievance_id: 'CIP-DEMO-2026-0042',
              availability_status: 'UNAVAILABLE',
              prediction_source: 'NONE',
              supported_domain: true,
              estimated_remaining_duration_hours: null,
              prediction_range_hours: null,
              model_version: '2.1.1-t13-sec|cal=2.1.0-t10',
              prediction_timestamp: '2026-12-06T17:00:00Z',
              uncertainty_info:
                'Operational predictions disabled until genuine prospective validation and T14 sealed TEST sign-off.',
              sla_breach_probability: null,
              unavailable_reason:
                'OPERATIONAL_PREDICTIONS_DISABLED_PENDING_EMPIRICAL_VALIDATION|GATE_LIMITED:MISSING_POLICE_PRIOR',
              is_demo: true,
            }),
          );
        }
        return Promise.resolve(jsonResponse(makeDetail()));
      }),
    );

    const { container } = render(
      <Harness initialPath="/dashboard/cases/CIP-DEMO-2026-0042?tab=prediction" />,
    );

    expect(
      await screen.findByRole('heading', { name: /Resolution Time Prediction \(M11\)/i }),
    ).toBeInTheDocument();
    expect(screen.getByText('2.1.1-t13-sec|cal=2.1.0-t10')).toBeInTheDocument();
    expect(
      screen.getByText(/UNAVAILABLE \(Real-World Validation Pending\)/i),
    ).toBeInTheDocument();
    expect(
      screen.getByText(/UNIMPLEMENTED \(sla_breach_probability = null\)/i),
    ).toBeInTheDocument();
    expect(
      screen.getByText(/withheld until shared OpenAPI contract approval/i),
    ).toBeInTheDocument();

    const axeResults = await axe.run(container, {
      rules: { 'color-contrast': { enabled: false } },
    });
    expect(axeResults.violations).toEqual([]);
  });

  it('renders loading and retryable error states cleanly for prediction endpoint failures', async () => {
    const user = userEvent.setup();
    let failNext = true;

    vi.stubGlobal(
      'fetch',
      vi.fn((input: RequestInfo | URL) => {
        const url = extractUrl(input);
        const common = matchCommonMock(url);
        if (common) return Promise.resolve(common);
        if (url.endsWith('/resolution-prediction')) {
          if (failNext) {
            return Promise.resolve(
              jsonResponse(
                {
                  error: {
                    code: 'PREDICTION_UNAVAILABLE',
                    title: 'Service Error',
                    message:
                      'Runtime prediction status endpoint temporarily unreachable.',
                  },
                },
                503,
              ),
            );
          }
          return Promise.resolve(
            jsonResponse({
              grievance_id: 'CIP-DEMO-2026-0042',
              availability_status: 'UNAVAILABLE',
              prediction_source: 'NONE',
              supported_domain: true,
              model_version: '2.1.1-t13-sec|cal=2.1.0-t10',
              prediction_timestamp: '2026-12-06T17:00:00Z',
              unavailable_reason:
                'OPERATIONAL_PREDICTIONS_DISABLED_PENDING_EMPIRICAL_VALIDATION',
              sla_breach_probability: null,
              is_demo: true,
            }),
          );
        }
        return Promise.resolve(jsonResponse(makeDetail()));
      }),
    );

    render(<Harness initialPath="/dashboard/cases/CIP-DEMO-2026-0042?tab=prediction" />);

    expect(
      await screen.findByText(/Unable to load resolution prediction status/i),
    ).toBeInTheDocument();
    failNext = false;
    await user.click(screen.getByRole('button', { name: /Retry/i }));

    await waitFor(() => {
      expect(screen.getByText('2.1.1-t13-sec|cal=2.1.0-t10')).toBeInTheDocument();
    });
  });
});
