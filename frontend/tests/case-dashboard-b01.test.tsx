import { useState } from 'react';
import axe from 'axe-core';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';
import type { CaseDashboardDefinition } from '@/engine/types';
import { CasePersistentHeader } from '@/features/case-dashboard/components/CasePersistentHeader';
import { ComplainantInformation } from '@/features/case-dashboard/components/ComplainantInformation';
import { OriginalGrievance } from '@/features/case-dashboard/components/OriginalGrievance';
import { AppRoutes } from '@/routes/AppRoutes';
import { AuthProvider } from '@/shared/auth';
import type { GrievanceDetail } from '@/shared/api';

function buildDetail(overrides?: Partial<GrievanceDetail>): GrievanceDetail {
  return {
    grievance_id: 'CIP-DEMO-2026-0042',
    case_reference: 'CIP-DEMO-2026-0042',
    title: 'Unauthorized UPI Collect Request Fraud (Demo Bank Ref 9081)',
    summary:
      'Fictional complainant reported multiple unauthorized UPI debit authorizations totalling INR 42,500.',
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
    citizen_contact_masked: 'Citizen-Demo-0042 (+91-XXXX-XX4210)',
    incident_location_label: 'District-01 · Sector 7',
    intake_channel: 'Web Portal',
    evidence_count: 3,
    assigned_officer_id: 'actor_fin_01',
    assigned_officer_name: 'M. Joshi',
    sla_state: 'AT_RISK',
    sla_remaining_hours: 4,
    submitted_at: '2026-12-01T09:00:00Z',
    updated_at: '2026-12-02T11:30:00Z',
    version: 5,
    dynamic_fields: { reported_loss_inr: 42500 },
    is_demo: true,
    workflow_stage_id: 'STAGE_NODAL_FREEZE',
    classification_status: 'CLASSIFIED',
    config_id: 'CASE_CYBER_FINANCIAL_FRAUD',
    prediction_status: {
      available: false,
      status: 'DISABLED_BY_FEATURE_FLAG',
      reason: 'Prediction disabled.',
    },
    allowed_next_statuses: ['IN_REVIEW', 'ESCALATED'],
    can_current_user_mutate: true,
    recent_timeline: [],
    ...overrides,
  };
}

function buildDefinition(isRestricted = false): CaseDashboardDefinition {
  return {
    grievance_id: isRestricted ? 'CIP-DEMO-2026-0084' : 'CIP-DEMO-2026-0042',
    config_id: isRestricted ? 'CASE_WOMEN_SAFETY' : 'CASE_CYBER_FINANCIAL_FRAUD',
    schema_version: '1.1.0',
    dashboard_type: 'CASE_DETAIL',
    display_name: isRestricted
      ? 'Women Safety Restricted Case Intelligence'
      : 'Online Financial Fraud Case Intelligence',
    domain_id: isRestricted ? 'WOMEN_SAFETY' : 'CYBERCRIME',
    category_id: isRestricted
      ? 'RESTRICTED_WOMEN_HARASSMENT_ONLINE'
      : 'CYBER_FINANCIAL_FRAUD',
    workspace_id: isRestricted ? 'WOMEN_SAFETY' : 'CYBERCRIME_WORKSPACE',
    is_fallback: false,
    provenance: {
      resolution_strategy: 'DOMAIN_AND_CATEGORY',
      source_filename: 'test.json',
      registry_version: '1.1.0',
      taxonomy_version: '1.0.0-frozen',
    },
    sensitivity_restrictions: isRestricted
      ? ['RESTRICTED_ACCESS', 'NO_PUBLIC_EXPORT']
      : ['STANDARD_PII_MASKING'],
    sections: [],
    widgets: isRestricted
      ? [
          {
            widget_id: 'CASE_WIDGET_RESTRICTED_NOTICE',
            title: 'Restricted Special Cell Safeguards',
            widget_type: 'RESTRICTED_NOTICE',
            status: 'IMPLEMENTED',
            data_source_tier: 'POLICY_CONFIG',
            enabled: true,
            empty_state_message: 'Restricted',
          },
        ]
      : [],
    workflow: {
      workflow_id: 'WF_TEST',
      display_name: 'Domain Workflow',
      is_demo_workflow: true,
      current_stage_id: 'STAGE_NODAL_FREEZE',
      stages: [],
    },
    allowed_actions: ['VIEW', 'UPDATE_STATUS'],
    feature_availability: { dynamic_form_editing: true },
  };
}

describe('B01 Case Header, Complainant Information & Original Grievance', () => {
  afterEach(() => {
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
  });

  it('renders complete M01 header fields including UTC/local registration timestamps, emergency alert, and short description', () => {
    const detail = buildDetail();
    render(
      <MemoryRouter>
        <CasePersistentHeader
          detail={detail}
          definition={buildDefinition(false)}
          backTarget="/dashboard/admin"
        />
      </MemoryRouter>,
    );

    expect(
      screen.getByRole('heading', {
        level: 1,
        name: /CIP-DEMO-2026-0042 — Unauthorized UPI Collect Request Fraud/i,
      }),
    ).toBeInTheDocument();
    expect(
      screen.getByText(/Fictional complainant reported multiple unauthorized UPI debit/i),
    ).toBeInTheDocument();
    expect(screen.getByText('Cybercrime')).toBeInTheDocument();
    expect(screen.getByText('· Online Financial Fraud')).toBeInTheDocument();
    expect(screen.getByText('Clarification')).toBeInTheDocument();
    expect(screen.getByText('P1')).toBeInTheDocument();
    expect(screen.getByText('Critical')).toBeInTheDocument();
    expect(
      screen.getByRole('status', { name: /Emergency alert: Emergency/i }),
    ).toBeInTheDocument();
    expect(screen.getByText('DEPT-CYBER-FIN-FRAUD')).toBeInTheDocument();
    expect(screen.getByText('M. Joshi')).toBeInTheDocument();
    expect(screen.getByText(/UTC: 2026-12-01T09:00:00Z/i)).toBeInTheDocument();
  });

  it('displays missing officer assignment honestly and renders standard non-emergency indicator when not emergency', () => {
    const unassignedDetail = buildDetail({
      grievance_id: 'CIP-DEMO-2026-0043',
      case_reference: 'CIP-DEMO-2026-0043',
      assigned_officer_id: null,
      assigned_officer_name: null,
      is_emergency: false,
      priority: 'P3',
      severity: 'MEDIUM',
    });

    render(
      <MemoryRouter>
        <CasePersistentHeader
          detail={unassignedDetail}
          definition={buildDefinition(false)}
          backTarget="/dashboard/admin"
        />
      </MemoryRouter>,
    );

    expect(screen.getByText(/Unassigned \(No officer allocated\)/i)).toBeInTheDocument();
    expect(screen.getByText('Awaiting Allocation')).toBeInTheDocument();
    expect(screen.getByLabelText(/Emergency status: Standard/i)).toBeInTheDocument();
  });

  it('enforces masked complainant presentation when unauthorized and only renders authorized details when permission is granted', () => {
    const detail = buildDetail();
    const { rerender } = render(
      <ComplainantInformation
        detail={detail}
        canViewSensitiveFields={false}
        intake={{
          complainant_reference: 'Citizen-Demo-0042',
          complainant_display_name: 'Fictional Citizen Asha R.',
          is_identity_masked: false,
          contact_authorized_detail: '+91-98000-04210 · citizen-demo@example.invalid',
          preferred_language: null,
        }}
      />,
    );

    // Must never display authorized identity/contact without backend permission.
    expect(screen.queryByText('Fictional Citizen Asha R.')).not.toBeInTheDocument();
    expect(screen.queryByText(/\+91-98000-04210/)).not.toBeInTheDocument();
    expect(screen.getByText('Citizen-Demo-0042')).toBeInTheDocument();
    expect(screen.getByText('Masked Server-Side')).toBeInTheDocument();
    expect(
      screen.getByText(/Unavailable — preferred language awaits intake contract/i),
    ).toBeInTheDocument();
    expect(screen.getByText(/District-01 Metro North \(DIST-01\)/i)).toBeInTheDocument();

    // No unrestricted frontend reveal button should exist.
    expect(screen.queryByRole('button', { name: /Reveal/i })).not.toBeInTheDocument();

    // Re-render when backend clearance + projected fields are authorized.
    rerender(
      <ComplainantInformation
        detail={detail}
        canViewSensitiveFields={true}
        intake={{
          complainant_reference: 'Citizen-Demo-0042',
          complainant_display_name: 'Fictional Citizen Asha R.',
          is_identity_masked: false,
          contact_authorized_detail: '+91-98000-04210 · citizen-demo@example.invalid',
          preferred_language: 'Marathi (mr)',
        }}
      />,
    );

    expect(screen.getByText('Authorized Identity')).toBeInTheDocument();
    expect(screen.getByText('Fictional Citizen Asha R.')).toBeInTheDocument();
    expect(screen.getByText(/\+91-98000-04210/)).toBeInTheDocument();
    expect(screen.getByText('Marathi (mr)')).toBeInTheDocument();
  });

  it('preserves immutable original complaint integrity and renders honest unavailable states for missing translation, audio, and transcript', () => {
    const detail = buildDetail();
    render(<OriginalGrievance detail={detail} />);

    expect(
      screen.getByText(/Fictional complainant reported multiple unauthorized UPI debit/i),
    ).toBeInTheDocument();
    expect(screen.getByText('Web Portal')).toBeInTheDocument();
    expect(screen.getByText('2026-12-01T09:00:00Z')).toBeInTheDocument();
    expect(
      screen.getByRole('status', {
        name: /Translated Complaint \(M03-02\): Unavailable/i,
      }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole('status', {
        name: /Original Voice Recording \(M03-03\): Deferred/i,
      }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole('status', {
        name: /Voice Transcription \(M03-04\): Unavailable/i,
      }),
    ).toBeInTheDocument();
    expect(
      screen.getByText(/strictly separate from B02 AI-generated summaries/i),
    ).toBeInTheDocument();
    expect(
      screen.queryByRole('button', { name: /Translation/i }),
    ).not.toBeInTheDocument();
  });

  it('supports accessible translation toggling and authorized media playback only when intake data exists', async () => {
    const user = userEvent.setup();
    const detail = buildDetail();

    render(
      <OriginalGrievance
        detail={detail}
        intake={{
          original_complaint_text: 'मदत हवी आहे — माझ्या खात्यातून रक्कम गेली.',
          original_language: 'Marathi (mr)',
          translated_complaint_text:
            'Assistance needed — funds were debited from my account.',
          translation_target_language: 'English (en)',
          translation_method: 'Human Intake Translation',
          voice_recording_available: true,
          voice_media_stream_url: '/api/v1/grievances/CIP-DEMO-2026-0042/audio/stream',
          voice_recording_duration_seconds: 85,
          voice_transcript_text: 'Caller stated UPI collect alert appeared at 08:45 IST.',
          voice_transcript_language: 'English (en)',
        }}
      />,
    );

    expect(screen.getByText('मदत हवी आहे — माझ्या खात्यातून रक्कम गेली.')).toBeInTheDocument();
    expect(screen.getByLabelText('Original citizen voice recording')).toBeInTheDocument();
    expect(screen.getByText('1m 25s')).toBeInTheDocument();
    expect(
      screen.getByText(/Caller stated UPI collect alert appeared at 08:45 IST/i),
    ).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: /Translation/i }));
    expect(
      screen.getByText('Assistance needed — funds were debited from my account.'),
    ).toBeInTheDocument();
    expect(
      screen.queryByText('मदत हवी आहे — माझ्या खात्यातून रक्कम गेली.'),
    ).not.toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: /Side-by-Side/i }));
    expect(screen.getByText('मदत हवी आहे — माझ्या खात्यातून रक्कम गेली.')).toBeInTheDocument();
    expect(
      screen.getByText('Assistance needed — funds were debited from my account.'),
    ).toBeInTheDocument();
  });

  it('integrates M01-M03 intake views inside CaseDetailPage overview tab including restricted access and axe-core checks', async () => {
    const json = (body: unknown, status = 200) =>
      new Response(JSON.stringify(body), {
        status,
        headers: { 'Content-Type': 'application/json' },
      });

    const restrictedDetail = buildDetail({
      grievance_id: 'CIP-DEMO-2026-0084',
      case_reference: 'CIP-DEMO-2026-0084',
      title: 'Restricted Safeguarding Escalation',
      summary: 'Sanitized restricted intake narrative.',
      domain_id: 'WOMEN_SAFETY',
      domain_label: 'Women Safety',
      category_id: 'RESTRICTED_WOMEN_HARASSMENT_ONLINE',
      category_label: 'Restricted Online Harassment',
      workspace_id: 'WOMEN_SAFETY',
      department_id: 'DEPT-WOMEN-SAFETY',
      is_restricted: true,
      incident_location_label: 'District-01 · Protected Address Masked',
      citizen_contact_masked: 'Citizen-Demo-0084 (+91-XXXX-XX8401)',
      config_id: 'CASE_WOMEN_SAFETY',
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
        if (url.endsWith('/health/live')) return Promise.resolve(json({ status: 'ok' }));
        if (url.endsWith('/health/ready')) {
          return Promise.resolve(
            json({
              status: 'ready',
              dependencies: {
                database: { status: 'ok', detail: 'ok' },
                frozen_configs: { status: 'ok', detail: 'ok' },
              },
            }),
          );
        }
        if (url.endsWith('/api/v1/system/info')) {
          return Promise.resolve(json({ taxonomy_version: '1.0.0-frozen' }));
        }
        if (url.endsWith('/api/v1/auth/me')) {
          return Promise.resolve(
            json({
              authenticated: true,
              auth_mode: 'development',
              session_expires_at: '2026-12-05T02:00:00Z',
              csrf_token: 'csrf_b01',
              dev_warning: 'dev',
              user: {
                actor_id: 'actor_ws_01',
                persona_id: 'DEV_WOMEN_SAFETY_OFFICER',
                display_name: 'A. Deshmukh',
                role_label: 'Women Safety Officer',
                roles: ['ROLE_WOMEN_SAFETY_OFFICER'],
                department_id: 'DEPT-WOMEN-SAFETY',
                department_name: 'Women Safety Special Cell',
                workspace_ids: ['WOMEN_SAFETY'],
                allowed_domains: ['WOMEN_SAFETY'],
                allowed_categories: ['RESTRICTED_WOMEN_HARASSMENT_ONLINE'],
                jurisdiction_scopes: ['DIST-01'],
                sensitive_clearance: true,
                is_active: true,
                permissions: {
                  can_view_cases: true,
                  can_update_status: true,
                  can_assign_cases: true,
                  can_escalate_cases: true,
                  can_view_sensitive_fields: true,
                  can_export_masked: false,
                },
              },
            }),
          );
        }
        if (url.endsWith('/api/v1/grievances/CIP-DEMO-2026-0084/dashboard-definition')) {
          return Promise.resolve(json(buildDefinition(true)));
        }
        if (url.endsWith('/api/v1/grievances/CIP-DEMO-2026-0084/resolution-prediction')) {
          return Promise.resolve(
            json({
              grievance_id: 'CIP-DEMO-2026-0084',
              availability_status: 'UNAVAILABLE',
              prediction_source: 'NONE',
              supported_domain: false,
              prediction_timestamp: '2026-12-05T00:00:00Z',
              unavailable_reason: 'Off',
              is_demo: true,
            }),
          );
        }
        if (url.endsWith('/api/v1/grievances/CIP-DEMO-2026-0084')) {
          return Promise.resolve(json(restrictedDetail));
        }
        return Promise.resolve(json({}));
      }),
    );

    function Harness() {
      const [qc] = useState(
        () =>
          new QueryClient({
            defaultOptions: { queries: { retry: false } },
          }),
      );
      return (
        <QueryClientProvider client={qc}>
          <MemoryRouter initialEntries={['/dashboard/cases/CIP-DEMO-2026-0084']}>
            <AuthProvider>
              <AppRoutes />
            </AuthProvider>
          </MemoryRouter>
        </QueryClientProvider>
      );
    }

    const { container } = render(<Harness />);

    expect(
      await screen.findByText('Complainant & Jurisdiction Information'),
    ).toBeInTheDocument();
    expect(screen.getByText('Original Citizen Grievance Record')).toBeInTheDocument();
    expect(
      screen.getByText(/Protected Address Masked · Coarse privacy scope/i),
    ).toBeInTheDocument();
    expect(screen.getByText(/Restricted Special Cell Safeguards/i)).toBeInTheDocument();

    const axeResults = await axe.run(container, {
      rules: { 'color-contrast': { enabled: false } },
    });
    expect(axeResults.violations).toEqual([]);
  });
});
