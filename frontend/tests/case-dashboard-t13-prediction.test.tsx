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
      screen.getByText(
        /isolated synthetic research previews are restricted to authorized evaluators/i,
      ),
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

  it('renders authorized synthetic research visualizations separately and switches horizons cleanly', async () => {
    const user = userEvent.setup();
    const authWithPreview = makeAuthResponse();
    (
      authWithPreview.user.permissions as Record<string, boolean>
    ).can_view_research_preview = true;

    const requestedModes: string[] = [];

    vi.stubGlobal(
      'fetch',
      vi.fn((input: RequestInfo | URL) => {
        const url = extractUrl(input);
        if (url.endsWith('/api/v1/auth/me')) {
          return Promise.resolve(jsonResponse(authWithPreview));
        }
        const common = matchCommonMock(url);
        if (common) return Promise.resolve(common);
        if (url.includes('/resolution-prediction/research-preview')) {
          requestedModes.push(url);
          const isIntake = url.includes('requested_mode=intake');
          return Promise.resolve(
            jsonResponse({
              grievance_id: 'CIP-DEMO-2026-0042',
              case_version: 1,
              observation_at: '2026-12-01T15:00:00Z',
              prediction_mode: isIntake ? 'intake' : 'checkpoint',
              availability_status: 'LIMITED',
              authorized_for_operational_use: false,
              is_demo_record: true,
              supported_domain: true,
              provenance: {
                is_synthetic: true,
                model_training_provenance: 'SYNTHETIC_CALIBRATED_V2',
                is_training_eligible_operational: false,
                demo_provenance_tag: 'CIPHER_D05_DEV_FIXTURE',
                fallback_origin: 'NONE_PRIMARY_SYNTHETIC_SURVIVAL_MODEL',
              },
              reason_codes: ['PARTIAL_HORIZON_CYBERCRIME_CAPPED_AT_168H'],
              caution_codes: ['SUBGROUP_CRITICAL_SEVERITY_ECE_CAUTION'],
              supported_horizons_hours: [24, 72, 168],
              unsupported_horizons_hours: [720, 2160],
              max_supported_horizon_hours: 168.0,
              model_version: '2.1.1-t13-sec|cal=2.1.0-t10',
              runtime_version: '2.1.1-t13-sec',
              calibrator_version: '2.1.0-t10',
              applicability_policy_version: '2.1.0-t11',
              model_ownership: {
                prediction_source: 'SURVIVAL_MODEL',
                survival_curve_owner: 't08_static_conditional_loglogistic',
                competing_cif_owner: 't08_competing_risk_cox',
                interval_owner: 't08_static_conditional_loglogistic',
                interval_suppression_reasons: [],
                use_empirical_fallback_only: false,
              },
              cause_specific_survival_probs: {
                '24': 0.912,
                '72': 0.745,
                '168': 0.415,
                '720': null,
                '2160': null,
              },
              overall_event_free_survival: {
                '24': 0.89,
                '72': 0.71,
                '168': 0.38,
                '720': null,
                '2160': null,
              },
              substantive_resolution_cif: {
                '24': 0.08,
                '72': 0.22,
                '168': 0.49,
                '720': null,
                '2160': null,
              },
              duplicate_closure_cif: {
                '24': 0.015,
                '72': 0.035,
                '168': 0.06,
                '720': null,
                '2160': null,
              },
              withdrawal_cif: {
                '24': 0.01,
                '72': 0.02,
                '168': 0.04,
                '720': null,
                '2160': null,
              },
              transfer_cif: {
                '24': 0.005,
                '72': 0.015,
                '168': 0.03,
                '720': null,
                '2160': null,
              },
              cause_specific_quantiles: {
                available: true,
                distribution_owner: 't08_static_conditional_loglogistic',
                p10_hours: 34.2,
                p25_hours: 68.5,
                p50_hours: 132.4,
                p75_hours: 161.0,
                p90_hours: null,
                max_horizon_hours: 168.0,
                experimental_notice:
                  'Counterfactual cause-specific survival quantiles; NOT observable closure.',
              },
              observable_cif_quantiles: {
                available: false,
                distribution_owner: 't08_competing_risk_cox',
                unavailable_reason:
                  'OBSERVABLE_SUBDISTRIBUTION_QUANTILES_NOT_CAL_ESTIMATED',
                experimental_notice:
                  'Observable competing-risk CIF subdistribution quantiles are not separately estimated.',
              },
              uncertainty_intervals: {
                'p25-p75': {
                  interval_label: 'p25-p75',
                  nominal_coverage: 0.5,
                  available: true,
                  lower_hours: 68.5,
                  median_hours: 132.4,
                  upper_hours: 161.0,
                  calibrator_method: 'ipcw_cqr_log_scale',
                  formal_finite_sample_guarantee: false,
                  coverage_caveat:
                    'Experimentally assessed using censor-aware methods on synthetic data; formal finite-sample coverage guarantees not established.',
                },
              },
              synthetic_aalen_johansen_cif: null,
              sla_breach_probability: null,
              statutory_sla_breach_prediction: 'UNIMPLEMENTED',
              estimand_notice: 'NON-OPERATIONAL RESEARCH OUTPUT ONLY.',
              experimental_disclaimer:
                'Synthetic experimental prediction — not authorized for operational decision-making.',
            }),
          );
        }
        if (url.endsWith('/resolution-prediction')) {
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

    const { container } = render(
      <Harness initialPath="/dashboard/cases/CIP-DEMO-2026-0042?tab=prediction" />,
    );

    expect(
      await screen.findByText(
        /Synthetic experimental prediction — not authorized for operational decision-making\./i,
      ),
    ).toBeInTheDocument();
    expect(
      screen.getByText('Probability Conservation Sum (F_k + S_all)'),
    ).toBeInTheDocument();
    expect(screen.getByText('100.00%')).toBeInTheDocument();
    expect(screen.getByText('49.0%')).toBeInTheDocument();
    expect(
      screen.getByRole('button', { name: /720h \(30d\) · Unsupported/i }),
    ).toBeDisabled();
    expect(
      screen.getByRole('button', { name: /2160h \(90d\) · Unsupported/i }),
    ).toBeDisabled();

    // Switching horizon updates displayed readout
    await user.click(screen.getByRole('button', { name: /24h \(1d\)/i }));
    expect(screen.getByText('8.0%')).toBeInTheDocument();

    // Switching prediction mode re-fetches with requested_mode=intake
    await user.click(screen.getByRole('button', { name: /^intake$/i }));
    await waitFor(() => {
      expect(requestedModes.some((u) => u.includes('requested_mode=intake'))).toBe(true);
    });

    const axeResults = await axe.run(container, {
      rules: { 'color-contrast': { enabled: false } },
    });
    expect(axeResults.violations).toEqual([]);
  });

  it('hides research preview cleanly when backend disables endpoint with 404', async () => {
    const authWithPreview = makeAuthResponse();
    (
      authWithPreview.user.permissions as Record<string, boolean>
    ).can_view_research_preview = true;

    vi.stubGlobal(
      'fetch',
      vi.fn((input: RequestInfo | URL) => {
        const url = extractUrl(input);
        if (url.endsWith('/api/v1/auth/me')) {
          return Promise.resolve(jsonResponse(authWithPreview));
        }
        const common = matchCommonMock(url);
        if (common) return Promise.resolve(common);
        if (url.includes('/resolution-prediction/research-preview')) {
          return Promise.resolve(
            jsonResponse(
              {
                error: {
                  code: 'RESEARCH_PREVIEW_NOT_FOUND',
                  title: 'Disabled',
                  message: 'Synthetic research preview is not enabled.',
                },
              },
              404,
            ),
          );
        }
        if (url.endsWith('/resolution-prediction')) {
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
      await screen.findByText(
        /isolated synthetic research previews are restricted to authorized evaluators/i,
      ),
    ).toBeInTheDocument();
    expect(
      screen.queryByRole('region', {
        name: /Authorized Synthetic Research Prediction Preview/i,
      }),
    ).not.toBeInTheDocument();
  });
});
