import axe from 'axe-core';
import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { useState } from 'react';
import { MemoryRouter } from 'react-router-dom';
import { describe, expect, it, vi } from 'vitest';
import { DuplicateDetectionPanel } from '@/features/case-dashboard/components/DuplicateDetectionPanel';
import { HistoricalCaseMemoryPanel } from '@/features/case-dashboard/components/HistoricalCaseMemoryPanel';
import {
  type CaseDuplicateDetectionPayload,
  type CaseHistoricalMemoryPayload,
  type DuplicateReviewDecisionInput,
  validateDuplicateDetectionPayload,
  validateHistoricalMemoryPayload,
} from '@/features/case-dashboard/components/historicalDuplicateContracts';
import type { GrievanceDetail } from '@/shared/api';

function buildFixtureDetail(overrides?: Partial<GrievanceDetail>): GrievanceDetail {
  return {
    grievance_id: 'CIP-DEMO-2026-0042',
    case_reference: 'CIP-DEMO-2026-0042',
    title: 'Unauthorized UPI Collect Request Fraud',
    summary: 'Operational synopsis.',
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
    citizen_contact_masked: 'Citizen-Demo-0042',
    incident_location_label: 'Sector 7 Approximate',
    intake_channel: 'Web Portal',
    evidence_count: 1,
    assigned_officer_id: 'actor_fin',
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
      reason: 'Prediction disabled.',
    },
    allowed_next_statuses: ['ESCALATED', 'RESOLVED'],
    can_current_user_mutate: true,
    recent_timeline: [],
    ...overrides,
  };
}

function buildHistoricalPayload(
  detail: GrievanceDetail,
  overrides?: Partial<CaseHistoricalMemoryPayload>,
): CaseHistoricalMemoryPayload {
  return {
    grievance_id: detail.grievance_id,
    availability_status: 'AVAILABLE',
    unavailable_reason: null,
    provider_id: 'FICTIONAL_RAG_FIXTURE',
    model_version: 'rag-eval-v0',
    retrieved_at: '2026-12-05T12:00:00Z',
    data_provenance: 'DEMONSTRATION',
    is_demo: true,
    opa_workspace_enforced: true,
    corpus_resolution_limitation_note:
      'CIPHER V1 case_memory_corpus.parquet contains narrative texts only without verified closure records.',
    applied_filters: {
      domain_id: null,
      category_id: null,
      source_kind: 'ALL',
      verified_resolution_only: false,
      time_window_days: null,
      jurisdiction_scope: 'ALL_AUTHORIZED',
      limit: 10,
    },
    matches: [
      {
        match_id: 'm_op_0010',
        source_record_id: 'CIP-DEMO-2026-0010',
        source_kind: 'OPERATIONAL_CASE',
        source_dataset_or_system: 'cipher_postgres_operational',
        data_provenance: 'DEMONSTRATION',
        domain_id: 'CYBERCRIME',
        category_id: 'CYBER_FINANCIAL_FRAUD',
        workspace_id: 'CYBERCRIME_WORKSPACE',
        jurisdiction_id: 'DIST-01',
        relevant_excerpt:
          'Historical UPI impersonation ticket resolved via nodal bank lien.',
        excerpt_is_redacted: false,
        similarity: {
          score: 0.872,
          score_semantics: 'COSINE_EMBEDDING_SIMILARITY',
          model_version: 'rag-eval-v0',
          retrieved_at: '2026-12-05T12:00:00Z',
          is_probability_of_correctness: false,
          interpretation_note:
            'Vector cosine closeness only; not a duplicate or correctness probability.',
        },
        outcome_available: true,
        resolution_status: 'VERIFIED_OPERATIONAL_RESOLUTION',
        resolution_summary: 'Frozen funds recovered through CFCFRMS lien workflow.',
        resolution_provenance: 'OFFICER_CLOSED_VERIFIED',
        precedent_notes: 'Matches CYBER_FINANCIAL_FRAUD bank hold flow.',
        referenced_grievance_id: 'CIP-DEMO-2026-0010',
        referenced_case_reference: 'CIP-DEMO-2026-0010',
        can_open_reference: true,
        sensitivity_flags: [],
        recorded_at: '2026-11-15T10:00:00Z',
        comparison_rows: [
          {
            field_label: 'Domain & Category',
            active_case_value: 'CYBERCRIME / Online Financial Fraud',
            active_claim_status: 'SYSTEM_METADATA',
            candidate_value: 'CYBERCRIME / CYBER_FINANCIAL_FRAUD',
            candidate_provenance: 'VERIFIED_OPERATIONAL',
            comparison_note: 'Exact taxonomy alignment.',
          },
        ],
      },
      {
        match_id: 'm_corpus_9901',
        source_record_id: 'P01_009901',
        source_kind: 'DATASET_CORPUS',
        source_dataset_or_system: 'case_memory_corpus.parquet',
        data_provenance: 'SYNTHETIC',
        domain_id: 'CYBERCRIME',
        category_id: 'ONLINE_FINANCIAL_FRAUD',
        workspace_id: 'CYBERCRIME_WORKSPACE',
        jurisdiction_id: 'DIST-02',
        relevant_excerpt:
          'Corpus narrative fixture describing fake customer support callback.',
        excerpt_is_redacted: false,
        similarity: {
          score: 0.741,
          score_semantics: 'LEXICAL_BM25_RANK',
          model_version: 'bm25-fixture',
          retrieved_at: '2026-12-05T12:00:00Z',
          is_probability_of_correctness: false,
          interpretation_note: 'Lexical term score only; no resolution history attached.',
        },
        outcome_available: false,
        resolution_status: 'UNAVAILABLE_CORPUS_TEXT_ONLY',
        resolution_summary: null,
        resolution_provenance: null,
        precedent_notes: null,
        referenced_grievance_id: null,
        referenced_case_reference: null,
        can_open_reference: false,
        sensitivity_flags: [],
        recorded_at: null,
        comparison_rows: [],
      },
    ],
    sop_references: [
      {
        doc_id: 'SOP_004',
        domain: 'cybercrime',
        filename: 'CFCFRMS_SOP.pdf',
        relative_path: 'docs/sops/cybercrime/CFCFRMS_SOP.pdf',
        section_or_clause: 'Section 4.2',
        excerpt: 'Place immediate temporary lien hold on recipient account.',
        intended_use: 'RAG_POLICY_AND_OPA_GROUNDING',
        similarity: null,
      },
    ],
    ...overrides,
  };
}

function buildDuplicatePayload(
  detail: GrievanceDetail,
  overrides?: Partial<CaseDuplicateDetectionPayload>,
): CaseDuplicateDetectionPayload {
  return {
    grievance_id: detail.grievance_id,
    source_grievance_version: detail.version,
    availability_status: 'AVAILABLE',
    unavailable_reason: null,
    provider_id: 'FICTIONAL_DUP_FIXTURE',
    model_version: 'dup-signals-v0',
    retrieved_at: '2026-12-05T12:00:00Z',
    data_provenance: 'DEMONSTRATION',
    is_demo: true,
    original_records_preserved: true,
    auto_mutation_prohibited: true,
    confirmed_duplicate_cluster_id: null,
    confirmed_duplicate_cluster_size: 1,
    b04_recurrence_deduplication_note:
      'Confirmed duplicate clusters collapse in B04 recurrence counts once B05 persistence is approved.',
    candidates: [
      {
        link_id: null,
        canonical_low_grievance_id: 'CIP-DEMO-2026-0010',
        canonical_high_grievance_id: detail.grievance_id,
        target_grievance_id: 'CIP-DEMO-2026-0010',
        target_case_reference: 'CIP-DEMO-2026-0010',
        target_title: 'Parallel UPI Collect Complaint at Sector 7',
        target_domain_id: 'CYBERCRIME',
        target_category_label: 'Online Financial Fraud',
        target_status: 'IN_REVIEW',
        target_priority: 'P1',
        target_jurisdiction_id: 'DIST-01',
        target_version: 3,
        excerpt_redacted: 'Sanitized candidate summary within DIST-01.',
        excerpt_is_redacted: false,
        relationship_type: 'POTENTIAL_DUPLICATE',
        review_status: 'UNREVIEWED_CANDIDATE',
        candidate_provenance: 'RULE_BASED_SIGNALS',
        link_version: 1,
        cluster_id: null,
        signals: {
          exact_normalized_text_match: false,
          shared_authorized_references: ['UTR-FIXTURE-77'],
          semantic_similarity: {
            score: 0.85,
            score_semantics: 'COSINE_EMBEDDING_SIMILARITY',
            model_version: 'fixture-embed-v0',
            retrieved_at: '2026-12-05T12:00:00Z',
          },
          temporal_proximity: {
            delta_hours: 3.5,
            time_basis: 'INCIDENT_OCCURRED_AT',
            within_window: true,
          },
          geographic_proximity: {
            distance_meters: 410.0,
            precision_a: 'APPROXIMATE_LOCALITY',
            precision_b: 'COARSE_GRID',
            is_uncertain_distance_match: true,
            uncertainty_note: 'Approximate geometry',
          },
          domain_category_compatibility: 'EXACT_CATEGORY_MATCH',
          no_composite_probability_note:
            'Signals are presented separately without blended synthetic duplicate probabilities.',
        },
        last_reviewed_by_actor_id: null,
        last_reviewed_at: null,
        last_review_reason: null,
        can_open_target: true,
      },
    ],
    review_history: [],
    ...overrides,
  };
}

describe('B05 Historical Case Memory & Duplicate Detection UI + Validators', () => {
  it('renders honest unavailable states cleanly when no retrieval or duplicate provider is active', () => {
    const detail = buildFixtureDetail();
    render(
      <MemoryRouter>
        <div>
          <HistoricalCaseMemoryPanel detail={detail} />
          <DuplicateDetectionPanel detail={detail} canMutate={true} />
        </div>
      </MemoryRouter>,
    );

    expect(
      screen.getByText('Historical Case Memory Retrieval Unavailable'),
    ).toBeInTheDocument();
    expect(
      screen.getByText('Duplicate & Related Detection Unavailable'),
    ).toBeInTheDocument();
  });

  it('rejects out-of-range similarity scores, corpus verified-resolution claims, and self-links safely', () => {
    const detail = buildFixtureDetail();

    const forgedCorpus = buildHistoricalPayload(detail);
    const corpusRow = forgedCorpus.matches[1];
    if (!corpusRow) throw new Error('Expected corpus fixture row');
    forgedCorpus.matches[1] = {
      ...corpusRow,
      outcome_available: true,
      resolution_status: 'VERIFIED_OPERATIONAL_RESOLUTION',
    };
    expect(validateHistoricalMemoryPayload(forgedCorpus, detail.grievance_id).valid).toBe(
      false,
    );

    const nanSim = buildHistoricalPayload(detail);
    const simMatch = nanSim.matches[0];
    if (!simMatch) throw new Error('Expected operational match fixture row');
    simMatch.similarity.score = Number.NaN;
    expect(validateHistoricalMemoryPayload(nanSim, detail.grievance_id).valid).toBe(
      false,
    );

    const selfLink = buildDuplicatePayload(detail);
    const dupCand = selfLink.candidates[0];
    if (!dupCand) throw new Error('Expected duplicate candidate fixture row');
    dupCand.target_grievance_id = detail.grievance_id;
    expect(validateDuplicateDetectionPayload(selfLink, detail.grievance_id).valid).toBe(
      false,
    );

    render(
      <MemoryRouter>
        <HistoricalCaseMemoryPanel detail={detail} rawHistoricalMemory={forgedCorpus} />
        <DuplicateDetectionPanel
          detail={detail}
          canMutate={true}
          rawDuplicateDetection={selfLink}
        />
      </MemoryRouter>,
    );
    expect(screen.getByText('Historical Provider Blocked Safely')).toBeInTheDocument();
    expect(screen.getByText('Duplicate Provider Blocked Safely')).toBeInTheDocument();
  });

  it('supports retrieval filters, side-by-side comparison, SOP precedents, and distinct fixture outputs', async () => {
    const user = userEvent.setup();
    const detailA = buildFixtureDetail();
    const payloadA = buildHistoricalPayload(detailA);

    const { rerender } = render(
      <MemoryRouter>
        <HistoricalCaseMemoryPanel detail={detailA} rawHistoricalMemory={payloadA} />
      </MemoryRouter>,
    );

    expect(screen.getByText('COSINE_EMBEDDING_SIMILARITY: 0.872')).toBeInTheDocument();
    expect(
      screen.getByText('No Verified Resolution (Corpus Text Only)'),
    ).toBeInTheDocument();
    expect(screen.getByText('Verified Operational Resolution')).toBeInTheDocument();
    expect(screen.getByText('Open Authorized Case')).toBeInTheDocument();
    expect(
      screen.getByText('Citation only (no navigable system case link)'),
    ).toBeInTheDocument();
    expect(screen.getByText('SOP_004 · CFCFRMS_SOP.pdf')).toBeInTheDocument();
    const compareButtons = screen.getAllByRole('button', {
      name: /Compare Side-by-Side/i,
    });
    expect(compareButtons[0]).toBeDefined();
    if (compareButtons[0]) {
      await user.click(compareButtons[0]);
    }
    expect(
      await screen.findByLabelText('Side-by-side historical case comparison'),
    ).toBeInTheDocument();
    await user.keyboard('{Escape}');

    // Expand filters and toggle Verified Resolutions Only -> removes P01_009901 corpus entry
    await user.click(screen.getByText(/Filter matches & resolution availability/i));
    await user.click(screen.getByLabelText('Verified Resolutions Only'));
    expect(screen.queryByText('P01_009901')).not.toBeInTheDocument();
    expect(screen.getByText('CIP-DEMO-2026-0010')).toBeInTheDocument();

    // Different fixture record produces different UI output (no hardcoded values)
    const detailB = buildFixtureDetail({
      grievance_id: 'CIP-DEMO-2026-0088',
      case_reference: 'CIP-DEMO-2026-0088',
      domain_id: 'PROPERTY_CRIME',
      domain_label: 'Property Crime',
      jurisdiction_id: 'DIST-02',
    });
    const templateMatch = payloadA.matches[0];
    if (!templateMatch) throw new Error('Expected template operational match');
    const payloadB = buildHistoricalPayload(detailB, {
      matches: [
        {
          ...templateMatch,
          match_id: 'm_prop_99',
          source_record_id: 'CIP-DEMO-2026-0081',
          domain_id: 'PROPERTY_CRIME',
          category_id: 'PROPERTY_THEFT_MOBILE',
          jurisdiction_id: 'DIST-02',
          relevant_excerpt: 'Unique property theft handset IMEI recovery precedent.',
          referenced_grievance_id: 'CIP-DEMO-2026-0081',
          referenced_case_reference: 'CIP-DEMO-2026-0081',
          comparison_rows: [],
        },
      ],
      sop_references: [],
    });

    await user.click(screen.getByLabelText('Verified Resolutions Only'));
    rerender(
      <MemoryRouter>
        <HistoricalCaseMemoryPanel detail={detailB} rawHistoricalMemory={payloadB} />
      </MemoryRouter>,
    );
    expect(
      screen.getByText('Unique property theft handset IMEI recovery precedent.'),
    ).toBeInTheDocument();
    expect(screen.queryByText('CIP-DEMO-2026-0010')).not.toBeInTheDocument();
  });

  it('enforces read-only gating, decoupled signals, human review & reversal, and zero axe violations', async () => {
    const user = userEvent.setup();
    const detail = buildFixtureDetail();

    // Read-only viewer cannot access human duplicate review form
    const readOnlyDetail = buildFixtureDetail({ can_current_user_mutate: false });
    const readOnlyDup = buildDuplicatePayload(readOnlyDetail);
    const { rerender, container } = render(
      <MemoryRouter>
        <DuplicateDetectionPanel
          detail={readOnlyDetail}
          canMutate={false}
          rawDuplicateDetection={readOnlyDup}
          onSubmitDuplicateReview={vi.fn()}
        />
      </MemoryRouter>,
    );
    expect(
      screen.queryByLabelText('Human duplicate relationship review'),
    ).not.toBeInTheDocument();
    expect(
      screen.getByText('Original Records Preserved · Zero Auto-Merge or Auto-Close'),
    ).toBeInTheDocument();
    expect(screen.getByText('410m (COARSE_GRID)')).toBeInTheDocument();
    expect(screen.getByText('3.5h (INCIDENT_OCCURRED_AT)')).toBeInTheDocument();

    // Authorized officer can confirm duplicate and see updated review history
    function InteractiveReviewHarness() {
      const [state, setState] = useState<CaseDuplicateDetectionPayload>(() =>
        buildDuplicatePayload(detail),
      );
      const handleReview = (input: DuplicateReviewDecisionInput) => {
        setState((prev) => ({
          ...prev,
          confirmed_duplicate_cluster_id:
            input.target_relationship_type === 'CONFIRMED_DUPLICATE'
              ? 'CLUSTER:CIP-DEMO-2026-0010'
              : null,
          confirmed_duplicate_cluster_size:
            input.target_relationship_type === 'CONFIRMED_DUPLICATE' ? 2 : 1,
          candidates: prev.candidates.map((c) => ({
            ...c,
            link_id: 'lnk_demo_1',
            relationship_type: input.target_relationship_type,
            review_status:
              input.target_relationship_type === 'CONFIRMED_DUPLICATE'
                ? 'CONFIRMED_DUPLICATE'
                : 'REVERSED',
            link_version: c.link_version + 1,
          })),
          review_history: [
            {
              review_id: `drw_${String(prev.review_history.length + 1)}`,
              link_id: 'lnk_demo_1',
              previous_relationship_type:
                prev.candidates[0]?.relationship_type ?? 'POTENTIAL_DUPLICATE',
              new_relationship_type: input.target_relationship_type,
              actor_id: 'actor_cyber_admin',
              actor_name: 'S. Nair',
              actor_role: 'ROLE_CYBER_SUPERVISOR',
              reason: input.reason,
              source_version_at_review: input.expected_source_version,
              target_version_at_review: input.expected_target_version,
              link_version_after: (prev.candidates[0]?.link_version ?? 1) + 1,
              reviewed_at: '2026-12-05T12:15:00Z',
            },
            ...prev.review_history,
          ],
        }));
      };
      return (
        <div>
          <HistoricalCaseMemoryPanel
            detail={detail}
            rawHistoricalMemory={buildHistoricalPayload(detail)}
          />
          <DuplicateDetectionPanel
            detail={detail}
            canMutate={true}
            canReviewDuplicates={true}
            rawDuplicateDetection={state}
            onSubmitDuplicateReview={handleReview}
          />
        </div>
      );
    }

    rerender(
      <MemoryRouter>
        <InteractiveReviewHarness />
      </MemoryRouter>,
    );

    await user.click(screen.getByRole('button', { name: /Review Candidate/i }));
    await user.type(
      screen.getByPlaceholderText(/Document factual verification/i),
      'Verified identical bank UTR reference and timestamp across both tickets.',
    );
    await user.click(
      screen.getByRole('button', { name: /Submit Relationship Decision/i }),
    );

    expect(screen.getByText('Confirmed Duplicate')).toBeInTheDocument();
    expect(screen.getByText('CLUSTER:CIP-DEMO-2026-0010 (2 cases)')).toBeInTheDocument();
    expect(
      screen.getByText('POTENTIAL_DUPLICATE -> CONFIRMED_DUPLICATE'),
    ).toBeInTheDocument();

    const axeResults = await axe.run(container);
    expect(axeResults.violations).toEqual([]);
  });

  it('displays loading, empty, restricted, and insufficient-information states cleanly', () => {
    const detail = buildFixtureDetail();

    const { rerender } = render(
      <MemoryRouter>
        <HistoricalCaseMemoryPanel detail={detail} isLoading={true} />
        <DuplicateDetectionPanel detail={detail} canMutate={true} isLoading={true} />
      </MemoryRouter>,
    );
    expect(
      screen.getByText('Retrieving authorized historical cases and SOP precedents'),
    ).toBeInTheDocument();
    expect(
      screen.getByText('Loading authorized duplicate and related incident signals'),
    ).toBeInTheDocument();

    rerender(
      <MemoryRouter>
        <HistoricalCaseMemoryPanel
          detail={detail}
          rawHistoricalMemory={buildHistoricalPayload(detail, {
            availability_status: 'RESTRICTED_REDACTION',
            unavailable_reason: 'Clearance gate active for special-cell record.',
          })}
        />
        <DuplicateDetectionPanel
          detail={detail}
          canMutate={false}
          rawDuplicateDetection={buildDuplicatePayload(detail, {
            availability_status: 'INSUFFICIENT_INFORMATION',
            unavailable_reason:
              'Missing timestamps and narrative for candidate signal check.',
          })}
        />
      </MemoryRouter>,
    );
    expect(screen.getByText('Restricted Case Historical Isolation')).toBeInTheDocument();
    expect(screen.getByText('Insufficient Information for Matching')).toBeInTheDocument();

    rerender(
      <MemoryRouter>
        <HistoricalCaseMemoryPanel
          detail={detail}
          rawHistoricalMemory={buildHistoricalPayload(detail, {
            matches: [],
            sop_references: [],
          })}
        />
        <DuplicateDetectionPanel
          detail={detail}
          canMutate={true}
          rawDuplicateDetection={buildDuplicatePayload(detail, { candidates: [] })}
        />
      </MemoryRouter>,
    );
    expect(
      screen.getByText('No Historical Matches Match Current Filters'),
    ).toBeInTheDocument();
    expect(
      screen.getByText('No Authorized Duplicate or Related Candidates'),
    ).toBeInTheDocument();
  });
});
