import { useState } from 'react';
import axe from 'axe-core';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';
import type { CaseDashboardDefinition } from '@/engine/types';
import { CasePersistentHeader } from '@/features/case-dashboard/components/CasePersistentHeader';
import { ComplainantInformation } from '@/features/case-dashboard/components/ComplainantInformation';
import { OriginalGrievance } from '@/features/case-dashboard/components/OriginalGrievance';
import { AppRoutes } from '@/routes/AppRoutes';
import { AuthProvider, useAuthSession } from '@/shared/auth';
import {
  cipherQueryKeys,
  type CaseIntakeResponse,
  type GrievanceDetail,
} from '@/shared/api';

function buildDetail(overrides?: Partial<GrievanceDetail>): GrievanceDetail {
  return {
    grievance_id: 'CIP-DEMO-2026-0042',
    case_reference: 'CIP-DEMO-2026-0042',
    title: 'Unauthorized UPI Collect Request Fraud (Demo Bank Ref 9081)',
    summary:
      'Operational case synopsis noting INR 42,500 UPI debit and PSP freeze ticket.',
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
    citizen_contact_masked: 'Citizen-Demo-0042 (+91-XXXX-XX4201)',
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

function buildIntake(overrides?: Partial<CaseIntakeResponse>): CaseIntakeResponse {
  return {
    grievance_id: 'CIP-DEMO-2026-0042',
    case_reference: 'CIP-DEMO-2026-0042',
    intake_available: true,
    unavailable_reason: null,
    data_provenance: 'CIPHER_B01_DEV_FIXTURE',
    complainant_reference: 'Citizen-Demo-0042',
    complainant_display_name: null,
    is_identity_masked: true,
    contact_summary_masked: 'Citizen-Demo-0042 (+91-XXXX-XX4201)',
    contact_authorized_detail: null,
    preferred_language: null,
    jurisdiction_id: 'DIST-01',
    jurisdiction_label: 'District-01 Metro North',
    incident_location_label: 'District-01 · Sector 7',
    precise_location_label: null,
    field_masking_policy: 'STANDARD_MASKED',
    field_visibility: {
      complainant_identity: 'REDACTED',
      contact_details: 'REDACTED',
      precise_location: 'REDACTED',
      original_narrative: 'VISIBLE',
      translation: 'UNAVAILABLE',
      voice_transcript: 'UNAVAILABLE',
      media_reference: 'UNAVAILABLE',
    },
    intake_channel: 'Web Portal',
    submitted_at: '2026-12-01T09:00:00Z',
    original_complaint_text: 'Full verbatim citizen complaint narrative saved at intake.',
    original_language: 'English (en)',
    translated_complaint_text: null,
    translation_target_language: null,
    translation_method: null,
    voice_recording_available: false,
    voice_media_status: 'UNAVAILABLE',
    voice_media_stream_path: null,
    voice_recording_duration_seconds: null,
    voice_transcript_text: null,
    voice_transcript_language: null,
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

describe('B01 Case Header, Complainant Information & Authorized Intake Integration', () => {
  afterEach(() => {
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
  });

  it('renders complete editorial header fields and moves raw department codes & UTC timestamps to technical details', async () => {
    const user = userEvent.setup();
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
        name: /Unauthorized UPI Collect Request Fraud/i,
      }),
    ).toBeInTheDocument();
    expect(screen.getByText('CIP-DEMO-2026-0042')).toBeInTheDocument();
    expect(screen.queryByText(detail.summary)).not.toBeInTheDocument();
    expect(screen.getByText(/Cybercrime/i)).toBeInTheDocument();
    expect(screen.getByText(/Clarification Requested/i)).toBeInTheDocument();
    expect(screen.getByText(/P1 · Critical Priority/i)).toBeInTheDocument();
    expect(
      screen.getByRole('status', { name: /Emergency alert: Emergency/i }),
    ).toBeInTheDocument();
    expect(screen.getByText('M. Joshi')).toBeInTheDocument();

    // Raw codes & UTC timestamps live in the expandable Technical details drawer.
    await user.click(screen.getByRole('button', { name: /Technical details/i }));
    expect(await screen.findByText('DEPT-CYBER-FIN-FRAUD')).toBeInTheDocument();
    expect(screen.getByText(/UTC: 2026-12-01T09:00:00Z/i)).toBeInTheDocument();
  });

  it('displays missing officer assignment honestly and omits noisy standard emergency badge when not emergency', () => {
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

    expect(screen.getByText('Unassigned')).toBeInTheDocument();
    expect(screen.getByText(/P3 · Medium Priority/i)).toBeInTheDocument();
    expect(
      screen.queryByRole('status', { name: /Emergency alert/i }),
    ).not.toBeInTheDocument();
  });

  it('enforces masked/redacted complainant presentation when unauthorized and renders cleared fields only when visible', () => {
    const detail = buildDetail();
    const restrictedPayload = buildIntake({
      complainant_reference: 'Citizen-Demo-0042',
      complainant_display_name: 'Fictional Citizen Asha R.',
      is_identity_masked: false,
      contact_authorized_detail: '+91-98000-04210 · citizen-demo@example.invalid',
      precise_location_label: 'Flat 4B, Demo Residency',
      preferred_language: null,
      field_visibility: {
        complainant_identity: 'VISIBLE',
        contact_details: 'VISIBLE',
        precise_location: 'VISIBLE',
        original_narrative: 'VISIBLE',
        translation: 'UNAVAILABLE',
        voice_transcript: 'UNAVAILABLE',
        media_reference: 'UNAVAILABLE',
      },
    });

    const { rerender } = render(
      <ComplainantInformation
        detail={detail}
        canViewSensitiveFields={false}
        intake={buildIntake()}
      />,
    );

    expect(screen.queryByText('Fictional Citizen Asha R.')).not.toBeInTheDocument();
    expect(screen.queryByText(/\+91-98000-04210/)).not.toBeInTheDocument();
    expect(screen.queryByText('Flat 4B, Demo Residency')).not.toBeInTheDocument();
    expect(screen.getByText('Citizen-Demo-0042')).toBeInTheDocument();
    expect(screen.getByText('Redacted Server-Side')).toBeInTheDocument();
    expect(
      screen.getByText(/Redacted — precise address requires sensitive clearance/i),
    ).toBeInTheDocument();
    expect(
      screen.getByText(/Unavailable — preferred language not recorded/i),
    ).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /Reveal/i })).not.toBeInTheDocument();

    rerender(
      <ComplainantInformation
        detail={detail}
        canViewSensitiveFields={true}
        intake={{ ...restrictedPayload, preferred_language: 'Marathi (mr)' }}
      />,
    );

    expect(screen.getByText('Authorized Identity')).toBeInTheDocument();
    expect(screen.getByText('Fictional Citizen Asha R.')).toBeInTheDocument();
    expect(screen.getByText(/\+91-98000-04210/)).toBeInTheDocument();
    expect(screen.getByText('Flat 4B, Demo Residency')).toBeInTheDocument();
    expect(screen.getByText('Marathi (mr)')).toBeInTheDocument();
  });

  it('never displays detail.summary as original complaint when intake record is missing and shows explicit unavailable states', () => {
    const detail = buildDetail({
      grievance_id: 'CIP-DEMO-2026-0115',
      case_reference: 'CIP-DEMO-2026-0115',
      summary: 'Operational summary that must remain separate from original complaint.',
    });
    const missingIntake = buildIntake({
      grievance_id: 'CIP-DEMO-2026-0115',
      case_reference: 'CIP-DEMO-2026-0115',
      intake_available: false,
      unavailable_reason:
        'No immutable original citizen intake record is stored for this grievance.',
      original_complaint_text: null,
      original_language: null,
      field_visibility: {
        complainant_identity: 'MASKED',
        contact_details: 'MASKED',
        precise_location: 'REDACTED',
        original_narrative: 'UNAVAILABLE',
        translation: 'UNAVAILABLE',
        voice_transcript: 'UNAVAILABLE',
        media_reference: 'UNAVAILABLE',
      },
    });

    render(<OriginalGrievance detail={detail} intake={missingIntake} />);

    // Must show explicit Original Complaint Unavailable AND label summary strictly as Case Summary.
    expect(
      screen.getByRole('status', {
        name: /Original Complaint Unavailable: Unavailable/i,
      }),
    ).toBeInTheDocument();
    expect(
      screen.getByText(
        /Case Summary \(Operational Synopsis · Separate from Original Complaint\)/i,
      ),
    ).toBeInTheDocument();
    expect(screen.getByText(detail.summary)).toBeInTheDocument();
    expect(
      screen.queryByText(/Immutable Original Complaint Narrative/i),
    ).not.toBeInTheDocument();
    expect(
      screen.getByRole('status', {
        name: /Original Voice Recording: Unavailable/i,
      }),
    ).toBeInTheDocument();
  });

  it('supports accessible translation toggle, redacted transcript handling, and deferred voice playback notice without fake audio element', async () => {
    const user = userEvent.setup();
    const detail = buildDetail();

    render(
      <OriginalGrievance
        detail={detail}
        intake={buildIntake({
          original_complaint_text: 'मदत हवी आहे — माझ्या खात्यातून रक्कम गेली.',
          original_language: 'Marathi (mr)',
          translated_complaint_text:
            'Assistance needed — funds were debited from my account.',
          translation_target_language: 'English (en)',
          translation_method: 'Human Intake Translation',
          voice_recording_available: true,
          voice_media_status: 'DEFERRED_MEDIA_INFRA',
          voice_media_stream_path: null,
          voice_recording_duration_seconds: 94,
          voice_transcript_text: null,
          field_visibility: {
            complainant_identity: 'MASKED',
            contact_details: 'REDACTED',
            precise_location: 'REDACTED',
            original_narrative: 'VISIBLE',
            translation: 'VISIBLE',
            voice_transcript: 'REDACTED',
            media_reference: 'DEFERRED',
          },
        })}
      />,
    );

    expect(screen.getByText('मदत हवी आहे — माझ्या खात्यातून रक्कम गेली.')).toBeInTheDocument();
    // Never render a fake <audio> element when stream path is absent.
    expect(
      screen.queryByLabelText('Original citizen voice recording'),
    ).not.toBeInTheDocument();
    expect(
      screen.getByRole('status', {
        name: /Original Voice Recording: Playback Deferred/i,
      }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole('status', {
        name: /Voice Transcription: Redacted/i,
      }),
    ).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: /Translation/i }));
    expect(
      screen.getByText('Assistance needed — funds were debited from my account.'),
    ).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: /Side-by-Side/i }));
    expect(screen.getByText('मदत हवी आहे — माझ्या खात्यातून रक्कम गेली.')).toBeInTheDocument();
    expect(
      screen.getByText('Assistance needed — funds were debited from my account.'),
    ).toBeInTheDocument();
  });

  it('fetches intake lazily only on overview tab, passes axe-core on restricted cases, handles outage recovery, and clears cache on logout', async () => {
    const user = userEvent.setup();
    const json = (body: unknown, status = 200) =>
      new Response(JSON.stringify(body), {
        status,
        headers: { 'Content-Type': 'application/json' },
      });

    const restrictedDetail = buildDetail({
      grievance_id: 'CIP-DEMO-2026-0084',
      case_reference: 'CIP-DEMO-2026-0084',
      title: 'Restricted Safeguarding Escalation',
      summary: 'Sanitized restricted operational summary.',
      domain_id: 'WOMEN_SAFETY',
      domain_label: 'Women Safety',
      category_id: 'RESTRICTED_WOMEN_HARASSMENT_ONLINE',
      category_label: 'Restricted Online Harassment',
      workspace_id: 'WOMEN_SAFETY',
      department_id: 'DEPT-WOMEN-SAFETY',
      is_restricted: true,
      incident_location_label: 'District-01 · Protected Address Masked',
      citizen_contact_masked: 'Protected-Survivor-0084 (Masked)',
      config_id: 'CASE_WOMEN_SAFETY',
    });

    const restrictedIntake = buildIntake({
      grievance_id: 'CIP-DEMO-2026-0084',
      case_reference: 'CIP-DEMO-2026-0084',
      complainant_reference: 'Protected-Survivor-0084',
      complainant_display_name: 'Protected Witness 0084 (Fictional Demo)',
      is_identity_masked: false,
      contact_summary_masked: 'Protected-Survivor-0084 (Masked)',
      contact_authorized_detail: 'Women Safety Liaison Desk Ext-8401 (Demo Only)',
      precise_location_label: 'DIST-01 Safezone Liaison Point 4 (Fictional)',
      preferred_language: 'Hindi (hi)',
      field_masking_policy: 'RESTRICTED_SAFEGUARDED',
      field_visibility: {
        complainant_identity: 'VISIBLE',
        contact_details: 'VISIBLE',
        precise_location: 'VISIBLE',
        original_narrative: 'VISIBLE',
        translation: 'VISIBLE',
        voice_transcript: 'VISIBLE',
        media_reference: 'DEFERRED',
      },
      original_complaint_text: 'Restricted immutable Hindi narrative (demo).',
      original_language: 'Hindi (hi)',
      translated_complaint_text: 'Restricted translated statement (demo).',
      translation_target_language: 'English (en)',
      voice_recording_available: true,
      voice_media_status: 'DEFERRED_MEDIA_INFRA',
      voice_recording_duration_seconds: 118,
      voice_transcript_text: 'Cleared special-cell transcript (fictional).',
      voice_transcript_language: 'English (en)',
    });

    let intakeFetchCount = 0;
    let failIntakeOnce = false;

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
                display_name: 'S. Nair',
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
                  can_assign_cases: false,
                  can_escalate_cases: true,
                  can_view_sensitive_fields: true,
                  can_export_masked: false,
                },
              },
            }),
          );
        }
        if (url.endsWith('/api/v1/auth/logout')) {
          return Promise.resolve(json({ logged_out: true }));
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
        if (url.endsWith('/api/v1/grievances/CIP-DEMO-2026-0084/intake')) {
          intakeFetchCount += 1;
          if (failIntakeOnce) {
            failIntakeOnce = false;
            return Promise.resolve(
              json(
                {
                  error: {
                    code: 'SERVICE_UNAVAILABLE',
                    title: 'Outage',
                    message: 'Intake backend temporarily unavailable.',
                  },
                },
                503,
              ),
            );
          }
          return Promise.resolve(json(restrictedIntake));
        }
        if (url.endsWith('/api/v1/grievances/CIP-DEMO-2026-0084')) {
          return Promise.resolve(json(restrictedDetail));
        }
        return Promise.resolve(json({}));
      }),
    );

    const qc = new QueryClient({
      defaultOptions: { queries: { retry: false } },
    });

    function LogoutTrigger() {
      const { logout } = useAuthSession();
      return (
        <button type="button" onClick={() => void logout()}>
          Test Logout Cleanup
        </button>
      );
    }

    function Harness() {
      const [queryClient] = useState(() => qc);
      return (
        <QueryClientProvider client={queryClient}>
          <MemoryRouter
            initialEntries={['/dashboard/cases/CIP-DEMO-2026-0084?tab=workflow']}
          >
            <AuthProvider>
              <LogoutTrigger />
              <AppRoutes />
            </AuthProvider>
          </MemoryRouter>
        </QueryClientProvider>
      );
    }

    const { container } = render(<Harness />);

    // Opening directly on ?tab=workflow must NOT prefetch /intake.
    expect(
      await screen.findByText(/Restricted Special Cell Safeguards/i),
    ).toBeInTheDocument();
    expect(intakeFetchCount).toBe(0);

    // Triggering overview & opening Full statement drawer with a simulated 503 outage renders ErrorState cleanly on both intake panels.
    failIntakeOnce = true;
    await user.click(screen.getByRole('tab', { name: /Overview/i }));
    await user.click(
      await screen.findByRole('button', { name: /Full statement & provenance/i }),
    );
    expect(
      await screen.findByText('Complainant Intake Service Unavailable'),
    ).toBeInTheDocument();
    expect(screen.getByText('Authorized Intake Record Unavailable')).toBeInTheDocument();
    expect(screen.getAllByText(restrictedDetail.summary).length).toBeGreaterThanOrEqual(
      2,
    );

    // Retry recovers clean authorized restricted intake data.
    const retryButtons = screen.getAllByRole('button', { name: /Retry/i });
    expect(retryButtons[0]).toBeDefined();
    if (retryButtons[0]) {
      await user.click(retryButtons[0]);
    }
    expect(
      await screen.findByText('Restricted immutable Hindi narrative (demo).'),
    ).toBeInTheDocument();
    expect(
      screen.getByText('Protected Witness 0084 (Fictional Demo)'),
    ).toBeInTheDocument();
    expect(
      screen.getByText('Cleared special-cell transcript (fictional).'),
    ).toBeInTheDocument();

    const axeResults = await axe.run(container, {
      rules: { 'color-contrast': { enabled: false } },
    });
    expect(axeResults.violations).toEqual([]);

    // Close drawer before verifying logout cleanup on outer harness button.
    await user.keyboard('{Escape}');

    // Logout clears cached protected grievance and intake query state.
    await user.click(screen.getByRole('button', { name: /Test Logout Cleanup/i }));
    await waitFor(() => {
      expect(
        qc.getQueryData(cipherQueryKeys.grievanceIntake('CIP-DEMO-2026-0084')),
      ).toBeUndefined();
      expect(qc.getQueryCache().findAll({ queryKey: ['grievances'] })).toHaveLength(0);
    });
  });
});
