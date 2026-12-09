import axe from 'axe-core';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { evaluateCondition } from '@/engine/conditions';
import { DashboardRenderer } from '@/engine/renderer';
import type { CaseDashboardDefinition } from '@/engine/types';
import { AppRoutes } from '@/routes/AppRoutes';
import { AuthProvider } from '@/shared/auth';
import { ConfirmationDialog } from '@/shared/components/ui';
import parityVectors from '../../shared/test-vectors/condition-evaluator-parity.json';

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  });
}

describe('D06 Foundation Acceptance, Parity & Accessibility Checks', () => {
  afterEach(() => {
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
  });

  it('matches backend Python condition evaluator across all shared parity vectors', () => {
    const context = parityVectors.context as Record<string, unknown>;
    for (const vec of parityVectors.vectors) {
      const actual = evaluateCondition(vec.rule, context);
      expect(actual, `Parity vector failed: ${vec.id}`).toBe(vec.expected_result);
    }
  });

  it('renders an extended schema field cleanly without editing DashboardRenderer/SectionRenderer', async () => {
    const user = userEvent.setup();
    const extendedDef: CaseDashboardDefinition = {
      grievance_id: 'CIP-DEMO-2026-0071',
      config_id: 'CASE_CYBER_OTHER_DEFAULT',
      dashboard_type: 'CASE_DETAIL',
      schema_version: '1.1.0',
      display_name: 'General Cybercrime Case Intelligence',
      domain_id: 'CYBERCRIME',
      category_id: 'CYBER_OTHER',
      workspace_id: 'CYBERCRIME_WORKSPACE',
      is_fallback: false,
      provenance: {
        resolution_strategy: 'DOMAIN_AND_CATEGORY',
        source_filename: 'case_cyber_other.v1_1.json',
        registry_version: '1.1.0',
        taxonomy_version: '1.0.0',
      },
      sensitivity_restrictions: ['STANDARD_PII_MASKING'],
      sections: [
        {
          section_id: 'sec_cyber_other_ext',
          title: 'General Cyber Intake (Extended Config)',
          currently_visible: true,
          fields: [
            {
              field_id: 'isp_ticket_reference',
              label: 'ISP / Telecom Escalation Ticket',
              field_type: 'text',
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
      widgets: [],
      workflow: {
        workflow_id: 'WF_CYBER_OTHER',
        display_name: 'Cyber Other Workflow',
        is_demo_workflow: true,
        current_stage_id: 'STAGE_TRIAGE',
        stages: [
          {
            stage_id: 'STAGE_TRIAGE',
            label: 'Triage & Validation',
            sequence: 1,
            required_tasks: ['Confirm extended schema field'],
            applicable: true,
            completion_state: 'ACTIVE',
            permitted_for_current_user: true,
          },
        ],
      },
      allowed_actions: ['VIEW', 'UPDATE_STATUS'],
      feature_availability: { dynamic_form_editing: true },
    };

    render(
      <DashboardRenderer
        definition={extendedDef}
        grievance={{
          grievance_id: 'CIP-DEMO-2026-0071',
          case_reference: 'CIP-DEMO-2026-0071',
          title: 'Cyber Other Extended Field Demo',
          summary: 'Summary text',
          domain_id: 'CYBERCRIME',
          domain_label: 'Cybercrime',
          category_id: 'CYBER_OTHER',
          category_label: 'Other Cybercrime',
          workspace_id: 'CYBERCRIME_WORKSPACE',
          status: 'TRIAGE',
          priority: 'P2',
          severity: 'MEDIUM',
          is_emergency: false,
          is_restricted: false,
          jurisdiction_id: 'DIST-01',
          jurisdiction_label: 'District-01',
          department_id: 'DEPT-CYBER',
          citizen_contact_masked: '+91-XXXX-0071',
          incident_location_label: 'Sector 2',
          intake_channel: 'Web',
          evidence_count: 0,
          assigned_officer_id: 'actor_1',
          assigned_officer_name: 'R. Kulkarni',
          sla_state: 'ON_TRACK',
          sla_remaining_hours: 12,
          submitted_at: '2026-12-01T00:00:00Z',
          updated_at: '2026-12-01T00:00:00Z',
          prediction_status: {
            available: false,
            status: 'UNAVAILABLE',
            reason: 'Unavailable',
          },
          allowed_next_statuses: ['IN_REVIEW'],
          can_current_user_mutate: true,
          classification_status: 'CLASSIFIED',
          is_demo: true,
          workflow_stage_id: 'STAGE_TRIAGE',
          version: 1,
          dynamic_fields: {},
        }}
        actorContext={{ sensitive_clearance: false }}
        onSaveFields={vi.fn()}
      />,
    );

    await user.click(screen.getByText(/1 optional field not recorded/i));
    expect(screen.getByText('Not provided')).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: /Edit details/i }));
    expect(
      screen.getByLabelText(/ISP \/ Telecom Escalation Ticket/i),
    ).toBeInTheDocument();
  });

  it('passes automated axe-core structural checks across login and confirmation dialog', async () => {
    const queryClient = new QueryClient({
      defaultOptions: { queries: { retry: false } },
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
          return Promise.resolve(jsonResponse({ status: 'alive' }));
        if (url.endsWith('/health/ready')) {
          return Promise.resolve(
            jsonResponse({
              status: 'ready',
              dependencies: { database: 'ok', frozen_configs: 'ok' },
            }),
          );
        }
        if (url.endsWith('/api/v1/system/info')) {
          return Promise.resolve(
            jsonResponse({
              service_name: 'cipher-backend',
              version: '0.1.0',
              environment: 'test',
              auth_mode: 'development',
            }),
          );
        }
        if (url.endsWith('/api/v1/auth/me')) {
          return Promise.resolve(jsonResponse({ error: { code: 'UNAUTHORIZED' } }, 401));
        }
        if (url.endsWith('/api/v1/auth/personas')) {
          return Promise.resolve(
            jsonResponse({
              auth_mode: 'development',
              dev_warning: 'Dev personas only',
              personas: [
                {
                  persona_id: 'DEV_CYBER_ADMIN',
                  display_name: 'R. Kulkarni',
                  role_label: 'Cybercrime Supervisor',
                  department_id: 'DEPT-CYBER',
                  department_name: 'Cybercrime Cell',
                  summary: 'Supervisor access',
                  workspace_ids: ['CYBERCRIME_WORKSPACE'],
                  sensitive_clearance: false,
                  permissions: { can_view_cases: true, can_update_status: true },
                },
              ],
            }),
          );
        }
        return Promise.resolve(jsonResponse({}));
      }),
    );

    const { container } = render(
      <QueryClientProvider client={queryClient}>
        <AuthProvider>
          <MemoryRouter initialEntries={['/login']}>
            <AppRoutes />
          </MemoryRouter>
        </AuthProvider>
      </QueryClientProvider>,
    );

    expect(
      await screen.findByRole('heading', { name: /CIPHER Development Sign-In/i }),
    ).toBeInTheDocument();

    const loginAxe = await axe.run(container, {
      rules: { 'color-contrast': { enabled: false } },
    });
    expect(loginAxe.violations).toEqual([]);

    const dialogView = render(
      <ConfirmationDialog
        open
        onOpenChange={() => {}}
        title="Confirm Case Transition"
        description="Provide confirmation before mutating workflow state."
        confirmLabel="Confirm"
        onConfirm={() => {}}
      />,
    );
    await waitFor(() => {
      expect(screen.getByRole('alertdialog')).toBeInTheDocument();
    });
    const dialogAxe = await axe.run(dialogView.baseElement, {
      rules: {
        'color-contrast': { enabled: false },
        // Testing multiple roots side by side triggers region/landmark rules on portal wrapper.
        region: { enabled: false },
      },
    });
    expect(dialogAxe.violations).toEqual([]);
  });
});
