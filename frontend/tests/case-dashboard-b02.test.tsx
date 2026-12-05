import axe from 'axe-core';
import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { AiCaseSummaryPanel } from '@/features/case-dashboard/components/AiCaseSummaryPanel';
import {
  type CaseAiIntelligenceResponse,
  type CasePriorityAssessmentResponse,
  validateCaseAiIntelligencePayload,
  validatePriorityAssessmentPayload,
} from '@/features/case-dashboard/components/caseIntelligenceContracts';
import { PriorityAssessmentPanel } from '@/features/case-dashboard/components/PriorityAssessmentPanel';
import type { GrievanceDetail } from '@/shared/api';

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
        name: /AI Case Summary & Entities \(M04\): Unavailable/i,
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

    expect(screen.getByText('Demo Fixture Only')).toBeInTheDocument();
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
    expect(screen.getByText(/78% \(DEMONSTRATION\)/i)).toBeInTheDocument();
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
});
