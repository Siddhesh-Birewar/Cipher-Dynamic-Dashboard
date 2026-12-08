import { useState } from 'react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';
import {
  DynamicFormRenderer,
  evaluateCondition,
  FieldRenderer,
  WidgetRenderer,
  type AuthorizedDynamicFieldDescriptor,
} from '@/engine';
import { AppRoutes } from '@/routes/AppRoutes';
import { AuthProvider } from '@/shared/auth';
import { TooltipProvider } from '@/shared/components/ui';

afterEach(() => {
  vi.restoreAllMocks();
});

describe('D05 Dynamic Dashboard Engine primitives', () => {
  it('evaluates declarative conditions safely and blocks invalid or deeply nested rules', () => {
    const ctx = {
      case: { status: 'IN_REVIEW', priority: 'P1' },
      dynamic_fields: { freeze_requested: true, count: 2 },
    };

    expect(
      evaluateCondition(
        {
          op: 'all',
          rules: [
            { op: 'eq', field: 'dynamic_fields.freeze_requested', value: true },
            { op: 'in', field: 'case.priority', values: ['P1', 'P2'] },
            { op: 'exists', field: 'dynamic_fields.count' },
            { op: 'not', rule: { op: 'neq', field: 'case.status', value: 'IN_REVIEW' } },
          ],
        },
        ctx,
      ),
    ).toBe(true);

    expect(
      evaluateCondition({ op: 'exists', field: 'dynamic_fields.missing_opt' }, ctx),
    ).toBe(false);

    // Unsafe path and malformed operator fail closed.
    expect(
      evaluateCondition({ op: 'eq', field: 'case.__proto__', value: 'x' }, ctx),
    ).toBe(false);
    expect(evaluateCondition({ op: 'eval', field: 'case.status' }, ctx)).toBe(false);

    let deep: Record<string, unknown> = {
      op: 'eq',
      field: 'case.status',
      value: 'IN_REVIEW',
    };
    for (let i = 0; i < 6; i += 1) {
      deep = { op: 'not', rule: deep };
    }
    expect(evaluateCondition(deep, ctx)).toBe(false);
  });

  it('renders typed dynamic fields, missing values, and masked placeholders safely', () => {
    const baseField: AuthorizedDynamicFieldDescriptor = {
      field_id: 'reported_loss_inr',
      label: 'Reported Loss',
      field_type: 'currency',
      required: true,
      editable_for_current_user: true,
      is_verified_only: false,
      pii_sensitive: false,
      sensitivity_level: 'STANDARD',
      currently_visible: true,
      is_masked_for_current_user: false,
      validation: { currency_code: 'INR' },
    };

    const { rerender } = render(<FieldRenderer field={baseField} value={42500} />);
    expect(screen.getByText(/INR 42,500/)).toBeInTheDocument();

    rerender(<FieldRenderer field={baseField} value={null} />);
    expect(screen.getByText('Not provided')).toBeInTheDocument();

    rerender(
      <FieldRenderer
        field={{
          ...baseField,
          field_id: 'transaction_ref',
          label: 'UTR Reference',
          field_type: 'reference_id',
          pii_sensitive: true,
          is_masked_for_current_user: true,
        }}
        value="[REDACTED]"
      />,
    );
    expect(screen.getByText('[REDACTED]')).toBeInTheDocument();

    rerender(
      <FieldRenderer
        field={{
          ...baseField,
          field_type: 'boolean',
        }}
        value={true}
      />,
    );
    expect(screen.getByText('Yes')).toBeInTheDocument();
  });

  it('isolates unsupported widgets without crashing the dashboard', () => {
    const dummyGrievance = {
      grievance_id: 'CIP-DEMO-2026-0042',
      case_reference: 'CIP-DEMO-2026-0042',
      title: 'Test',
      summary: 'Summary',
      domain_id: 'CYBERCRIME',
      domain_label: 'Cybercrime',
      category_id: 'CYBER_FINANCIAL_FRAUD',
      category_label: 'Online Financial Fraud',
      workspace_id: 'CYBERCRIME_WORKSPACE',
      status: 'IN_REVIEW' as const,
      priority: 'P1' as const,
      severity: 'CRITICAL' as const,
      is_emergency: true,
      is_restricted: false,
      jurisdiction_id: 'DIST-01',
      jurisdiction_label: 'District-01',
      department_id: 'DEPT-CYBER',
      citizen_contact_masked: '+91-XXXX',
      incident_location_label: 'Sector 1',
      intake_channel: 'Portal',
      evidence_count: 1,
      sla_state: 'AT_RISK' as const,
      sla_remaining_hours: 4,
      submitted_at: '2026-12-01T09:00:00Z',
      updated_at: '2026-12-01T10:00:00Z',
      version: 1,
      classification_status: 'CLASSIFIED',
      workflow_stage_id: 'STAGE_1',
      is_demo: true,
      can_current_user_mutate: true,
      prediction_status: {
        available: false,
        status: 'UNAVAILABLE' as const,
        reason: 'Off',
      },
    };

    render(
      <WidgetRenderer
        widget={{
          widget_id: 'CUSTOM_EXPERIMENTAL',
          title: 'Experimental Widget',
          widget_type: 'UNKNOWN_FUTURE_WIDGET',
          status: 'IMPLEMENTED',
          data_source_tier: 'LIVE_PORTAL',
          enabled: true,
          empty_state_message: 'Missing',
        }}
        grievance={dummyGrievance}
      />,
    );

    expect(screen.getByText('Unsupported Widget Type')).toBeInTheDocument();
    expect(screen.getByText(/safely isolated/i)).toBeInTheDocument();
  });

  it('supports conditional visibility and typed validation in DynamicFormRenderer', async () => {
    const user = userEvent.setup();
    const onSubmit = vi.fn();

    const fields: AuthorizedDynamicFieldDescriptor[] = [
      {
        field_id: 'reported_loss_inr',
        label: 'Reported Loss',
        field_type: 'currency',
        required: true,
        editable_for_current_user: true,
        is_verified_only: false,
        pii_sensitive: false,
        sensitivity_level: 'STANDARD',
        validation: { min_value: 0, max_value: 100000 },
        currently_visible: true,
        is_masked_for_current_user: false,
      },
      {
        field_id: 'freeze_requested',
        label: 'Freeze Requested',
        field_type: 'boolean',
        required: false,
        editable_for_current_user: true,
        is_verified_only: false,
        pii_sensitive: false,
        sensitivity_level: 'STANDARD',
        currently_visible: true,
        is_masked_for_current_user: false,
      },
      {
        field_id: 'verified_recovered_inr',
        label: 'Verified Recovery',
        field_type: 'currency',
        required: false,
        editable_for_current_user: true,
        is_verified_only: true,
        pii_sensitive: false,
        sensitivity_level: 'STANDARD',
        visibility_condition: {
          op: 'eq',
          field: 'dynamic_fields.freeze_requested',
          value: true,
        },
        currently_visible: false,
        is_masked_for_current_user: false,
      },
    ];

    render(
      <DynamicFormRenderer
        fields={fields}
        initialValues={{ reported_loss_inr: 1500, freeze_requested: false }}
        caseContext={{ status: 'IN_REVIEW' }}
        actorContext={{ sensitive_clearance: false }}
        onSubmitValues={onSubmit}
      />,
    );

    expect(screen.queryByLabelText(/Verified Recovery/i)).not.toBeInTheDocument();

    // Toggling boolean Switch dynamically reveals conditional Verified Recovery input.
    await user.click(screen.getByRole('switch', { name: /Freeze Requested/i }));
    expect(screen.getByLabelText(/Verified Recovery/i)).toBeInTheDocument();

    // Entering negative value triggers typed client validation before submission.
    const lossInput = screen.getByLabelText(/Reported Loss/i);
    await user.clear(lossInput);
    await user.type(lossInput, '-10');
    await user.click(screen.getByRole('button', { name: /Save Domain Fields/i }));
    expect(screen.getByText(/Reported Loss must be at least 0/i)).toBeInTheDocument();
    expect(onSubmit).not.toHaveBeenCalled();

    // Valid values submit cleanly without protected status/owner keys.
    await user.clear(lossInput);
    await user.type(lossInput, '2500');
    await user.click(screen.getByRole('button', { name: /Save Domain Fields/i }));
    expect(onSubmit).toHaveBeenCalledWith({
      reported_loss_inr: 2500,
      freeze_requested: true,
      verified_recovered_inr: null,
    });
  });

  it('renders category-specific dynamic dashboard and generic fallback on CaseDetailPage', async () => {
    function Harness({ path }: { path: string }) {
      const [qc] = useState(
        () =>
          new QueryClient({
            defaultOptions: { queries: { retry: false } },
          }),
      );
      return (
        <QueryClientProvider client={qc}>
          <TooltipProvider>
            <MemoryRouter initialEntries={[path]}>
              <AuthProvider>
                <AppRoutes />
              </AuthProvider>
            </MemoryRouter>
          </TooltipProvider>
        </QueryClientProvider>
      );
    }

    const json = (body: unknown, status = 200) =>
      new Response(JSON.stringify(body), {
        status,
        headers: { 'Content-Type': 'application/json' },
      });

    vi.stubGlobal(
      'fetch',
      vi.fn((input: RequestInfo | URL) => {
        const url =
          typeof input === 'string'
            ? input
            : input instanceof URL
              ? input.toString()
              : input.url;
        if (url.endsWith('/health/live'))
          return Promise.resolve(
            json({ status: 'ok', service: 'x', timestamp: '2026-12-04T00:00:00Z' }),
          );
        if (url.endsWith('/health/ready')) {
          return Promise.resolve(
            json({
              status: 'ready',
              dependencies: {
                database: { status: 'ok', detail: 'ok' },
                frozen_configs: { status: 'ok', detail: 'ok' },
              },
              timestamp: '2026-12-04T00:00:00Z',
            }),
          );
        }
        if (url.endsWith('/api/v1/system/info')) {
          return Promise.resolve(
            json({ taxonomy_version: '1.0.0-frozen', implemented_endpoints: [] }),
          );
        }
        if (url.endsWith('/api/v1/auth/me')) {
          return Promise.resolve(
            json({
              authenticated: true,
              auth_mode: 'development',
              session_expires_at: '2026-12-05T00:00:00Z',
              csrf_token: 'csrf_abc',
              dev_warning: 'dev',
              user: {
                actor_id: 'actor_1',
                persona_id: 'DEV_GENERAL_ADMIN',
                display_name: 'P. Gokhale',
                role_label: 'Intake Admin',
                roles: ['ROLE_INTAKE_TRIAGE_OFFICER'],
                department_id: 'DEPT-GENERAL-TRIAGE',
                department_name: 'General Desk',
                workspace_ids: ['GENERAL_GRIEVANCES'],
                allowed_domains: ['PROPERTY_THEFT', 'CYBERCRIME'],
                allowed_categories: ['UNCLASSIFIED'],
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
            }),
          );
        }
        if (url.endsWith('/api/v1/grievances/CIP-DEMO-2026-0115/dashboard-definition')) {
          return Promise.resolve(
            json({
              grievance_id: 'CIP-DEMO-2026-0115',
              config_id: 'DEFAULT_GENERIC_CASE',
              schema_version: '1.1.0',
              dashboard_type: 'CASE_DETAIL',
              display_name: 'Generic Case Intelligence Fallback',
              domain_id: 'CYBERCRIME',
              category_id: 'UNCLASSIFIED',
              workspace_id: 'GENERAL_GRIEVANCES',
              is_fallback: true,
              fallback_reason: 'Classification UNCLASSIFIED uses safe fallback.',
              provenance: {
                resolution_strategy: 'GENERIC_FALLBACK',
                source_filename: 'case_generic_fallback.v1_1.json',
                registry_version: '1.1.0',
                taxonomy_version: '1.0.0-frozen',
              },
              sensitivity_restrictions: ['STANDARD_PII_MASKING'],
              sections: [
                {
                  section_id: 'sec_generic',
                  title: 'Ambiguous / Unclassified Intake Triage',
                  currently_visible: true,
                  fields: [
                    {
                      field_id: 'triage_notes',
                      label: 'Intake Desk Clarification Note',
                      field_type: 'multiline_text',
                      required: false,
                      editable_for_current_user: true,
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
                {
                  widget_id: 'CASE_WIDGET_PREDICTION',
                  title: 'Resolution Time Prediction (M11)',
                  widget_type: 'PREDICTION_AVAILABILITY',
                  status: 'UNAVAILABLE',
                  data_source_tier: 'POLICY_CONFIG',
                  enabled: false,
                  empty_state_message: 'Unavailable.',
                },
              ],
              workflow: {
                workflow_id: 'WF_GENERIC',
                display_name: 'Manual Intake Workflow (Demonstration)',
                is_demo_workflow: true,
                current_stage_id: 'STAGE_1',
                stages: [],
              },
              allowed_actions: ['UPDATE_STATUS', 'EDIT_DYNAMIC_FIELDS'],
              feature_availability: { fallback_mode: true },
            }),
          );
        }
        if (url.endsWith('/api/v1/grievances/CIP-DEMO-2026-0115/resolution-prediction')) {
          return Promise.resolve(
            json({
              grievance_id: 'CIP-DEMO-2026-0115',
              availability_status: 'UNAVAILABLE',
              prediction_source: 'NONE',
              supported_domain: false,
              prediction_timestamp: '2026-12-04T00:00:00Z',
              unavailable_reason: 'No validated dataset for unclassified triage.',
              is_demo: true,
            }),
          );
        }
        if (url.endsWith('/api/v1/grievances/CIP-DEMO-2026-0115')) {
          return Promise.resolve(
            json({
              grievance_id: 'CIP-DEMO-2026-0115',
              case_reference: 'CIP-DEMO-2026-0115',
              title: 'Ambiguous Intake Submission',
              summary: 'Ambiguous wording.',
              domain_id: 'CYBERCRIME',
              domain_label: 'Cybercrime',
              category_id: 'UNCLASSIFIED',
              category_label: 'Unclassified Intake',
              workspace_id: 'GENERAL_GRIEVANCES',
              status: 'TRIAGE',
              priority: 'P4',
              severity: 'UNKNOWN',
              is_emergency: false,
              is_restricted: false,
              jurisdiction_id: 'DIST-01',
              jurisdiction_label: 'District-01',
              department_id: 'DEPT-GENERAL-TRIAGE',
              citizen_contact_masked: '+91-XXXX',
              incident_location_label: 'Unspecified',
              intake_channel: 'Email',
              evidence_count: 0,
              sla_state: 'ON_TRACK',
              sla_remaining_hours: 44,
              submitted_at: '2026-12-01T09:00:00Z',
              updated_at: '2026-12-01T10:00:00Z',
              version: 1,
              dynamic_fields: { triage_notes: 'Needs desk review' },
              prediction_status: {
                available: false,
                status: 'UNAVAILABLE',
                reason: 'Off',
              },
              allowed_next_statuses: ['IN_REVIEW'],
              can_current_user_mutate: true,
              recent_timeline: [],
            }),
          );
        }
        return Promise.resolve(json({}));
      }),
    );

    render(<Harness path="/dashboard/cases/CIP-DEMO-2026-0115" />);

    expect(
      await screen.findByText(/Ambiguous \/ Unclassified Intake Triage/i),
    ).toBeInTheDocument();
    await waitFor(() => {
      expect(
        screen.getByRole('button', { name: /Technical details/i }),
      ).toBeInTheDocument();
    });
    const user = userEvent.setup();
    await user.click(screen.getByRole('button', { name: /Technical details/i }));
    expect(
      await screen.findByText(/Classification UNCLASSIFIED uses safe fallback/i),
    ).toBeInTheDocument();
  });
});
