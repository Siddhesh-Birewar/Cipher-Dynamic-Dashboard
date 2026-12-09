import { useState } from 'react';
import axe from 'axe-core';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { AiCaseSummaryPanel } from '@/features/case-dashboard/components/AiCaseSummaryPanel';
import {
  type CaseAiIntelligenceResponse,
  type CasePriorityAssessmentResponse,
  validateCaseAiIntelligencePayload,
  validatePriorityAssessmentPayload,
} from '@/features/case-dashboard/components/caseIntelligenceContracts';
import { PriorityAssessmentPanel } from '@/features/case-dashboard/components/PriorityAssessmentPanel';
import { AppRoutes } from '@/routes/AppRoutes';
import { AuthProvider, useAuthSession } from '@/shared/auth';
import {
  cipherQueryKeys,
  type GrievanceDetail,
  type OfficerReviewRequestApi,
  type PriorityOverrideRequestApi,
} from '@/shared/api';

function buildDetail(overrides?: Partial<GrievanceDetail>): GrievanceDetail {
  return {
    grievance_id: 'CIP-DEMO-2026-0042',
    case_reference: 'CIP-DEMO-2026-0042',
    title: 'Unauthorized UPI Collect Request Fraud',
    summary: 'Operational case summary.',
    domain_id: 'CYBERCRIME',
    domain_label: 'Cybercrime',
    category_id: 'CYBER_FINANCIAL_FRAUD',
    category_label: 'Online Financial Fraud',
    workspace_id: 'CYBERCRIME_WORKSPACE',
    status: 'IN_REVIEW',
    priority: 'P2',
    severity: 'HIGH',
    is_emergency: false,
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
    dynamic_fields: {},
    is_demo: true,
    workflow_stage_id: 'STAGE_NODAL_FREEZE',
    classification_status: 'CLASSIFIED',
    config_id: 'CASE_CYBER_FINANCIAL_FRAUD',
    prediction_status: {
      available: false,
      status: 'DISABLED_BY_FEATURE_FLAG',
      reason: 'Disabled.',
    },
    allowed_next_statuses: ['ESCALATED', 'RESOLVED'],
    can_current_user_mutate: true,
    recent_timeline: [],
    ...overrides,
  };
}

function buildValidFixtureAi(
  detail: GrievanceDetail,
  overrides?: Partial<CaseAiIntelligenceResponse>,
): CaseAiIntelligenceResponse {
  return {
    grievance_id: detail.grievance_id,
    availability_status: 'AVAILABLE',
    unavailable_reason: null,
    provider_id: 'DEMO_FIXTURE_PROVIDER',
    model_version: 'fixture-v0.1',
    data_provenance: 'DEMONSTRATION',
    is_demo: true,
    assessed_at: '2026-12-05T05:00:00Z',
    record_version: 1,
    suggested_domain_id: detail.domain_id,
    suggested_category_id: detail.category_id,
    summary_text: 'Demonstration summary extracted from complaint A.',
    classification_confidence: null,
    confidence_unavailable_reason: 'Provider did not supply confidence.',
    extracted_facts: [
      {
        fact_id: 'f1',
        statement: 'Citizen reported UPI collect request.',
        claim_type: 'CITIZEN_REPORTED',
        source_reference: {
          source_kind: 'INTAKE_NARRATIVE',
          source_id: 'intake_1',
          excerpt_label: 'Line 1 complaint text',
        },
        is_sensitive_pii: false,
        is_masked: false,
      },
      {
        fact_id: 'f2',
        statement: 'Officer verified PSP hold ticket DEMO-NPCI-42.',
        claim_type: 'OFFICER_VERIFIED',
        source_reference: null,
        is_sensitive_pii: false,
        is_masked: false,
      },
    ],
    extracted_entities: [
      {
        entity_id: 'e1',
        entity_type: 'PERSON_REF',
        display_value: 'Raw Name Should Mask',
        claim_type: 'CITIZEN_REPORTED',
        is_sensitive_pii: true,
        is_masked: true,
      },
    ],
    extracted_events: [
      {
        event_id: 'ev1',
        event_label: 'Reported phishing SMS alert',
        reported_time_note: '08:45 IST (reported)',
        claim_type: 'CITIZEN_REPORTED',
      },
    ],
    missing_information: [
      {
        gap_id: 'g1',
        missing_item: 'Beneficiary VPA verified bank confirmation',
        importance: 'HIGH',
      },
    ],
    source_references: [],
    review_status: 'REVIEW_PENDING',
    officer_review: {
      review_status: 'REVIEW_PENDING',
      record_version: 1,
    },
    ...overrides,
  };
}

describe('B02 AI Case Intelligence, Runtime Validators & Priority Assessment', () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it('defaults to honest unavailable state with zero fabricated confidence, facts, or recommendations', () => {
    const detail = buildDetail();
    render(
      <div>
        <AiCaseSummaryPanel detail={detail} canMutate={true} />
        <PriorityAssessmentPanel detail={detail} canMutate={true} canEscalate={true} />
      </div>,
    );

    expect(
      screen.getByRole('status', {
        name: /Assistive Case Summary: Unavailable/i,
      }),
    ).toBeInTheDocument();
    expect(screen.getByText('No AI provider confidence recorded.')).toBeInTheDocument();
    expect(
      screen.getByRole('status', {
        name: /Advisory Priority Recommendation: Unavailable/i,
      }),
    ).toBeInTheDocument();
  });

  it('rejects malformed, out-of-range confidence, XSS, and fabricated unavailable payloads cleanly', () => {
    const detail = buildDetail();

    const badConfidence = validateCaseAiIntelligencePayload(
      { ...buildValidFixtureAi(detail), classification_confidence: 1.8 },
      detail,
    );
    expect(badConfidence.availability_status).toBe('PROVIDER_ERROR');
    expect(badConfidence.summary_text).toBeNull();

    const xssPayload = validateCaseAiIntelligencePayload(
      {
        ...buildValidFixtureAi(detail),
        summary_text: '<script>alert(1)</script>',
      },
      detail,
    );
    expect(xssPayload.availability_status).toBe('PROVIDER_ERROR');

    const fabricatedUnavailable = validatePriorityAssessmentPayload(
      {
        grievance_id: detail.grievance_id,
        availability_status: 'UNAVAILABLE',
        data_provenance: 'NONE',
        review_status: 'NOT_ASSESSED',
        recommended_priority: 'P1',
      },
      detail,
    );
    expect(fabricatedUnavailable.availability_status).toBe('PROVIDER_ERROR');
    expect(fabricatedUnavailable.recommended_priority).toBeNull();
    // Operational priority always pinned to GrievanceDetail truth.
    expect(fabricatedUnavailable.current_priority).toBe('P2');
  });

  it('renders valid fixture intelligence cleanly without modifying component code across distinct payloads and supports officer correction', async () => {
    const user = userEvent.setup();
    const detailA = buildDetail();
    const onSubmitReview = vi.fn();

    const aiA = buildValidFixtureAi(detailA);
    const { rerender } = render(
      <AiCaseSummaryPanel
        detail={detailA}
        canMutate={true}
        rawIntelligence={aiA}
        onSubmitReview={onSubmitReview}
      />,
    );

    expect(screen.getByText('Demonstration')).toBeInTheDocument();
    expect(screen.getByText('Awaiting Review')).toBeInTheDocument();
    expect(screen.getByText('Reported Claim')).toBeInTheDocument();
    expect(screen.getByText('Officer Verified Fact')).toBeInTheDocument();
    expect(screen.getByText('[REDACTED]')).toBeInTheDocument();
    expect(screen.getByText('Provider did not supply confidence.')).toBeInTheDocument();

    // Officer chooses Corrected without modifying component code.
    await user.click(screen.getByRole('button', { name: /Correct AI Summary/i }));
    await user.type(
      screen.getByLabelText(/Corrected Case Summary/i),
      'Verified officer hold summary.',
    );
    await user.type(
      screen.getByLabelText(/Mandatory Review Reason/i),
      'Verified bank ticket matches.',
    );
    await user.click(screen.getByRole('button', { name: /Submit Review Decision/i }));
    expect(onSubmitReview).toHaveBeenCalledWith({
      decision: 'CORRECTED',
      corrected_summary_text: 'Verified officer hold summary.',
      reason: 'Verified bank ticket matches.',
      expected_version: 1,
    });

    // Different fixture record renders different content dynamically.
    const detailB = buildDetail({
      grievance_id: 'CIP-DEMO-2026-0110',
      case_reference: 'CIP-DEMO-2026-0110',
    });
    const aiB = buildValidFixtureAi(detailB, {
      summary_text: 'Different fixture narrative B extracted cleanly.',
      review_status: 'ACCEPTED',
      classification_confidence: 0.78,
      officer_review: { review_status: 'ACCEPTED', record_version: 2 },
    });
    rerender(
      <AiCaseSummaryPanel detail={detailB} canMutate={true} rawIntelligence={aiB} />,
    );
    expect(
      screen.getByText('Different fixture narrative B extracted cleanly.'),
    ).toBeInTheDocument();
    expect(screen.getByText('Accepted')).toBeInTheDocument();
    expect(screen.getByText(/78% \(Uncalibrated · DEMONSTRATION\)/i)).toBeInTheDocument();
  });

  it('blocks read-only users from review and priority overrides and submits authorized manual override cleanly', async () => {
    const user = userEvent.setup();
    const detail = buildDetail({ priority: 'P2', severity: 'HIGH' });
    const priorityPayload: CasePriorityAssessmentResponse = {
      grievance_id: detail.grievance_id,
      current_priority: 'P2',
      current_severity: 'HIGH',
      is_emergency: false,
      record_version: 5,
      availability_status: 'AVAILABLE',
      recommended_priority: 'P1',
      recommended_severity: 'CRITICAL',
      urgency_assessment: {
        level: 'IMMEDIATE',
        summary: 'Immediate bank freeze threshold',
        basis: 'Cyber SOP',
      },
      affected_population: null,
      assessment_explanation: 'Recommendation separated from operational priority.',
      assessment_source: 'DOCUMENTED_SOP_FIXTURE',
      policy_or_model_version: 'sop-v1',
      data_provenance: 'DEMONSTRATION',
      is_demo: true,
      assessed_at: '2026-12-05T05:00:00Z',
      review_status: 'REVIEW_PENDING',
      latest_override: null,
    };

    const { rerender, container } = render(
      <div>
        <AiCaseSummaryPanel
          detail={detail}
          canMutate={false}
          rawIntelligence={buildValidFixtureAi(detail)}
        />
        <PriorityAssessmentPanel
          detail={detail}
          canMutate={false}
          canEscalate={false}
          rawPriorityAssessment={priorityPayload}
        />
      </div>,
    );

    expect(
      screen.getByText(
        /Read-only role: AI review, acceptance, and correction actions are disabled/i,
      ),
    ).toBeInTheDocument();
    expect(
      screen.getByText(
        /Read-only or non-escalating roles cannot override operational priority/i,
      ),
    ).toBeInTheDocument();
    expect(screen.getByText('Not known / Not provided')).toBeInTheDocument();

    const onSubmitOverride = vi.fn();
    rerender(
      <div>
        <PriorityAssessmentPanel
          detail={detail}
          canMutate={true}
          canEscalate={true}
          rawPriorityAssessment={priorityPayload}
          onSubmitPriorityOverride={onSubmitOverride}
        />
      </div>,
    );

    await user.click(screen.getByRole('button', { name: /Change priority/i }));
    await user.click(screen.getByRole('button', { name: 'P1' }));
    await user.type(
      screen.getByLabelText(/Mandatory Override Reason/i),
      'Verified multi-victim escalation threshold.',
    );
    await user.click(
      screen.getByRole('button', { name: /Apply Authorized Priority Override/i }),
    );
    expect(onSubmitOverride).toHaveBeenCalledWith({
      new_priority: 'P1',
      reason: 'Verified multi-victim escalation threshold.',
      expected_version: 5,
    });
    await user.keyboard('{Escape}');

    const axeResults = await axe.run(container, {
      rules: {
        'color-contrast': { enabled: false },
        'heading-order': { enabled: false },
      },
    });
    expect(axeResults.violations).toEqual([]);
  });

  it('handles loading and provider outage error states with retry recovery cleanly', async () => {
    const user = userEvent.setup();
    const detail = buildDetail();
    const onRetry = vi.fn();

    const { rerender } = render(
      <AiCaseSummaryPanel detail={detail} canMutate={true} isLoading={true} />,
    );
    expect(
      screen.getByLabelText(/Loading AI case intelligence and extraction state/i),
    ).toBeInTheDocument();

    rerender(
      <AiCaseSummaryPanel
        detail={detail}
        canMutate={true}
        errorMessage="Intelligence provider offline"
        onRetry={onRetry}
      />,
    );
    expect(screen.getByText('AI Intelligence Service Error')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: /Retry/i }));
    expect(onRetry).toHaveBeenCalledTimes(1);
  });

  it('connects CaseDetailPage lazily, persists review/override via OpenAPI routes, invalidates caches, and clears on logout', async () => {
    const user = userEvent.setup();
    let currentDetail = buildDetail({ priority: 'P2', severity: 'HIGH', version: 5 });
    let currentAi = buildValidFixtureAi(currentDetail, {
      assessment_id: 'ai_asm_test01',
      assessment_version: 1,
      source_grievance_version: 5,
      review_status: 'REVIEW_PENDING',
      record_version: 1,
    });
    let aiFetchCount = 0;
    let priorityFetchCount = 0;
    const postedReviews: unknown[] = [];
    const patchedPriorities: Array<{ body: unknown; csrf: string | null }> = [];

    const json = (body: unknown, status = 200) =>
      new Response(JSON.stringify(body), {
        status,
        headers: { 'Content-Type': 'application/json' },
      });

    vi.stubGlobal(
      'fetch',
      vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
        const url =
          typeof input === 'string'
            ? input
            : input instanceof URL
              ? input.toString()
              : input.url;
        const method = (init?.method ?? 'GET').toUpperCase();
        if (url.endsWith('/health/live')) {
          return Promise.resolve(json({ status: 'ok' }));
        }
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
          return Promise.resolve(
            json({
              app_name: 'CIPHER',
              app_version: '0.1.0',
              env: 'test',
              auth_mode: 'development',
              dev_auth_enabled: true,
              database_status: 'ok',
            }),
          );
        }
        if (url.endsWith('/api/v1/auth/me')) {
          return Promise.resolve(
            json({
              authenticated: true,
              auth_mode: 'development',
              session_expires_at: '2026-12-06T00:00:00Z',
              csrf_token: 'csrf_b02_token',
              user: {
                actor_id: 'actor_fin',
                persona_id: 'DEV_FIN_FRAUD_OFFICER',
                display_name: 'M. Joshi',
                role_label: 'Financial Fraud Investigator',
                roles: ['ROLE_FINANCIAL_CELL'],
                department_id: 'DEPT-CYBER-FIN-FRAUD',
                department_name: 'Online Financial Fraud Unit',
                workspace_ids: ['CYBERCRIME_WORKSPACE'],
                allowed_domains: ['CYBERCRIME'],
                allowed_categories: ['CYBER_FINANCIAL_FRAUD'],
                jurisdiction_scopes: ['DIST-01'],
                sensitive_clearance: false,
                is_active: true,
                permissions: {
                  can_view_cases: true,
                  can_update_status: true,
                  can_assign_cases: false,
                  can_escalate_cases: true,
                  can_view_sensitive_fields: false,
                  can_export_masked: false,
                },
              },
            }),
          );
        }
        if (url.endsWith('/api/v1/auth/logout')) {
          return Promise.resolve(json({ logged_out: true }));
        }
        if (
          url.endsWith('/api/v1/grievances/CIP-DEMO-2026-0042/ai-intelligence/review')
        ) {
          const bodyStr = typeof init?.body === 'string' ? init.body : '{}';
          const parsedBody = JSON.parse(bodyStr) as OfficerReviewRequestApi;
          postedReviews.push(parsedBody);
          currentAi = {
            ...currentAi,
            review_status: parsedBody.decision,
            record_version: 2,
            officer_review: {
              assessment_id: 'ai_asm_test01',
              assessment_version: 1,
              review_status: parsedBody.decision,
              reviewer_actor_id: 'actor_fin',
              reviewer_name: 'M. Joshi',
              reviewed_at: '2026-12-05T10:00:00Z',
              previous_summary_reference: currentAi.summary_text,
              corrected_summary_text: parsedBody.corrected_summary_text ?? null,
              correction_reason: parsedBody.reason,
              record_version: 2,
            },
            review_history: [
              {
                review_event_id: 'air_test01',
                assessment_id: 'ai_asm_test01',
                assessment_version: 1,
                actor_id: 'actor_fin',
                actor_name: 'M. Joshi',
                actor_role: 'ROLE_FINANCIAL_CELL',
                previous_review_status: 'REVIEW_PENDING',
                updated_review_status: parsedBody.decision,
                correction_reason: parsedBody.reason,
                corrected_summary_text: parsedBody.corrected_summary_text ?? null,
                reviewed_at: '2026-12-05T10:00:00Z',
              },
            ],
          };
          return Promise.resolve(
            json({
              intelligence: currentAi,
              review_event: currentAi.review_history?.[0],
              timeline_event: {
                event_id: 'evt_rev1',
                grievance_id: currentDetail.grievance_id,
                event_type: 'AI_INTELLIGENCE_REVIEWED',
                title: 'AI Summary Accepted',
                description: parsedBody.reason,
                actor_id: 'actor_fin',
                actor_name: 'M. Joshi',
                actor_role: 'ROLE_FINANCIAL_CELL',
                created_at: '2026-12-05T10:00:00Z',
                metadata: {},
              },
              audit_event_id: 'aud_rev_b02',
            }),
          );
        }
        if (url.endsWith('/api/v1/grievances/CIP-DEMO-2026-0042/ai-intelligence')) {
          aiFetchCount += 1;
          return Promise.resolve(json(currentAi));
        }
        if (url.endsWith('/api/v1/grievances/CIP-DEMO-2026-0042/priority-assessment')) {
          priorityFetchCount += 1;
          return Promise.resolve(
            json({
              grievance_id: currentDetail.grievance_id,
              assessment_id: null,
              assessment_version: 0,
              source_grievance_version: currentDetail.version,
              is_active: true,
              is_stale: false,
              current_priority: currentDetail.priority,
              current_severity: currentDetail.severity,
              is_emergency: currentDetail.is_emergency,
              record_version: currentDetail.version,
              availability_status: 'UNAVAILABLE',
              unavailable_reason: 'No validated policy model active.',
              data_provenance: 'NONE',
              is_demo: true,
              review_status: 'NOT_ASSESSED',
              latest_override: null,
              override_history: [],
            }),
          );
        }
        if (
          method === 'PATCH' &&
          url.endsWith('/api/v1/grievances/CIP-DEMO-2026-0042/priority')
        ) {
          const headers = new Headers(init?.headers);
          const bodyStr = typeof init?.body === 'string' ? init.body : '{}';
          const parsedBody = JSON.parse(bodyStr) as PriorityOverrideRequestApi;
          patchedPriorities.push({
            body: parsedBody,
            csrf: headers.get('X-CSRF-Token'),
          });
          currentDetail = buildDetail({
            priority: parsedBody.new_priority,
            version: 6,
          });
          return Promise.resolve(
            json({
              grievance: currentDetail,
              assessment: {
                grievance_id: currentDetail.grievance_id,
                current_priority: parsedBody.new_priority,
                current_severity: currentDetail.severity,
                is_emergency: currentDetail.is_emergency,
                record_version: 6,
                availability_status: 'UNAVAILABLE',
                data_provenance: 'NONE',
                is_demo: true,
                review_status: 'NOT_ASSESSED',
                latest_override: {
                  override_id: 'ovr_01',
                  previous_priority: 'P2',
                  updated_priority: parsedBody.new_priority,
                  actor_id: 'actor_fin',
                  actor_name: 'M. Joshi',
                  reason: parsedBody.reason,
                  overridden_at: '2026-12-05T10:05:00Z',
                  record_version: 6,
                },
                override_history: [
                  {
                    override_id: 'ovr_01',
                    previous_priority: 'P2',
                    updated_priority: parsedBody.new_priority,
                    actor_id: 'actor_fin',
                    actor_name: 'M. Joshi',
                    reason: parsedBody.reason,
                    overridden_at: '2026-12-05T10:05:00Z',
                    record_version: 6,
                  },
                ],
              },
              override_record: {
                override_id: 'ovr_01',
                previous_priority: 'P2',
                updated_priority: parsedBody.new_priority,
                actor_id: 'actor_fin',
                actor_name: 'M. Joshi',
                reason: parsedBody.reason,
                overridden_at: '2026-12-05T10:05:00Z',
                record_version: 6,
              },
              timeline_event: {
                event_id: 'evt_ovr1',
                grievance_id: currentDetail.grievance_id,
                event_type: 'PRIORITY_OVERRIDDEN',
                title: 'Priority Overridden',
                description: parsedBody.reason,
                actor_id: 'actor_fin',
                actor_name: 'M. Joshi',
                actor_role: 'ROLE_FINANCIAL_CELL',
                created_at: '2026-12-05T10:05:00Z',
                metadata: {},
              },
              audit_event_id: 'aud_ovr_b02',
            }),
          );
        }
        if (url.endsWith('/api/v1/grievances/CIP-DEMO-2026-0042/dashboard-definition')) {
          return Promise.resolve(
            json({
              config_id: 'DEFAULT_GENERIC_CASE',
              config_version: '1.1.0',
              is_fallback: true,
              fallback_reason: 'Test fallback',
              provenance: {
                config_id: 'DEFAULT_GENERIC_CASE',
                schema_version: '1.1.0',
                source_file: 'default.json',
                content_hash: 'abc123',
                loaded_at: '2026-12-05T00:00:00Z',
                is_fallback: true,
              },
              sections: [],
              widgets: [],
              workflow: { stages: [], current_stage_id: 'STAGE_INTAKE' },
              feature_availability: [],
              sensitivity_restrictions: [],
            }),
          );
        }
        if (url.endsWith('/api/v1/grievances/CIP-DEMO-2026-0042/intake')) {
          return Promise.resolve(
            json({
              grievance_id: 'CIP-DEMO-2026-0042',
              case_reference: 'CIP-DEMO-2026-0042',
              intake_available: false,
              unavailable_reason: 'Test omitted',
              complainant_reference: null,
              complainant_display_name: null,
              is_identity_masked: true,
              contact_summary_masked: 'Masked',
              contact_authorized_detail: null,
              preferred_language: null,
              jurisdiction_id: 'DIST-01',
              jurisdiction_label: 'District-01',
              incident_location_label: 'Sector 7',
              precise_location_label: null,
              field_masking_policy: 'STANDARD_MASKED',
              field_visibility: {
                complainant_identity: 'MASKED',
                contact_details: 'MASKED',
                precise_location: 'REDACTED',
                original_narrative: 'UNAVAILABLE',
                translation: 'UNAVAILABLE',
                voice_transcript: 'UNAVAILABLE',
                media_reference: 'UNAVAILABLE',
              },
              intake_channel: 'Web',
              submitted_at: '2026-12-01T09:00:00Z',
              original_complaint_text: null,
              voice_recording_available: false,
              voice_media_status: 'UNAVAILABLE',
            }),
          );
        }
        if (url.endsWith('/api/v1/grievances/CIP-DEMO-2026-0042/resolution-prediction')) {
          return Promise.resolve(
            json({
              grievance_id: 'CIP-DEMO-2026-0042',
              availability_status: 'UNAVAILABLE',
              prediction_source: 'NONE',
              supported_domain: false,
              prediction_timestamp: '2026-12-05T00:00:00Z',
              unavailable_reason: 'Off',
              is_demo: true,
            }),
          );
        }
        if (url.endsWith('/api/v1/grievances/CIP-DEMO-2026-0042')) {
          return Promise.resolve(json(currentDetail));
        }
        return Promise.resolve(json({}));
      }),
    );

    const qc = new QueryClient({
      defaultOptions: { queries: { retry: false } },
    });
    const invalidateSpy = vi.spyOn(qc, 'invalidateQueries');
    qc.setQueryData(cipherQueryKeys.grievanceLists, { items: [], total: 0 });
    qc.setQueryData(cipherQueryKeys.overview, { total_authorized: 1 });

    function LogoutBtn() {
      const { logout } = useAuthSession();
      return (
        <button type="button" onClick={() => void logout()}>
          Logout B02 Test
        </button>
      );
    }

    function Harness() {
      const [client] = useState(() => qc);
      return (
        <QueryClientProvider client={client}>
          <MemoryRouter initialEntries={['/dashboard/cases/CIP-DEMO-2026-0042']}>
            <AuthProvider>
              <LogoutBtn />
              <AppRoutes />
            </AuthProvider>
          </MemoryRouter>
        </QueryClientProvider>
      );
    }

    render(<Harness />);

    // Overview tab stays lazy: zero AI or Priority Assessment calls yet.
    expect(
      await screen.findByRole('heading', { name: /Current stage & next action/i }),
    ).toBeInTheDocument();
    expect(aiFetchCount).toBe(0);
    expect(priorityFetchCount).toBe(0);

    // Switch to AI & Intelligence tab -> both endpoints are fetched lazily.
    await user.click(screen.getByRole('tab', { name: /AI & Intelligence/i }));
    expect(
      await screen.findByText('Demonstration summary extracted from complaint A.'),
    ).toBeInTheDocument();
    expect(aiFetchCount).toBeGreaterThanOrEqual(1);
    expect(priorityFetchCount).toBeGreaterThanOrEqual(1);

    // Submit Officer AI Review (ACCEPTED) referencing assessment_id & assessment_version.
    await user.type(
      screen.getByLabelText(/Mandatory Review Reason/i),
      'Summary accurately reflects citizen claim.',
    );
    await user.click(screen.getByRole('button', { name: /Submit Review Decision/i }));
    expect(await screen.findByText(/aud_rev_b02/i)).toBeInTheDocument();
    expect(postedReviews[0]).toMatchObject({
      decision: 'ACCEPTED',
      assessment_id: 'ai_asm_test01',
      expected_assessment_version: 1,
      expected_version: 1,
    });

    // Submit authorized manual priority override -> verifies CSRF + all 5 invalidations.
    await user.click(screen.getByRole('button', { name: /Change priority/i }));
    await user.click(screen.getByRole('button', { name: 'P1' }));
    await user.type(
      screen.getByLabelText(/Mandatory Override Reason/i),
      'Escalated per fraud hold verification.',
    );
    await user.click(
      screen.getByRole('button', { name: /Apply Authorized Priority Override/i }),
    );
    expect(await screen.findByText(/aud_ovr_b02/i)).toBeInTheDocument();
    expect(patchedPriorities[0]?.csrf).toBe('csrf_b02_token');
    expect(patchedPriorities[0]?.body).toEqual({
      new_priority: 'P1',
      reason: 'Escalated per fraud hold verification.',
      expected_version: 5,
    });

    const invalidatedKeys = invalidateSpy.mock.calls.map((c) =>
      JSON.stringify(c[0]?.queryKey ?? []),
    );
    expect(invalidatedKeys).toContain(
      JSON.stringify(cipherQueryKeys.grievanceDetail('CIP-DEMO-2026-0042')),
    );
    expect(invalidatedKeys).toContain(
      JSON.stringify(cipherQueryKeys.grievancePriorityAssessment('CIP-DEMO-2026-0042')),
    );
    expect(invalidatedKeys).toContain(JSON.stringify(cipherQueryKeys.grievanceLists));
    expect(invalidatedKeys).toContain(JSON.stringify(cipherQueryKeys.overview));
    expect(invalidatedKeys).toContain(
      JSON.stringify(cipherQueryKeys.grievanceTimeline('CIP-DEMO-2026-0042')),
    );

    // Logout clears protected AI & priority caches completely.
    await user.click(screen.getByRole('button', { name: 'Logout B02 Test' }));
    await waitFor(() => {
      expect(
        qc.getQueryData(cipherQueryKeys.grievanceAiIntelligence('CIP-DEMO-2026-0042')),
      ).toBeUndefined();
      expect(
        qc.getQueryData(
          cipherQueryKeys.grievancePriorityAssessment('CIP-DEMO-2026-0042'),
        ),
      ).toBeUndefined();
    });
  });
});
