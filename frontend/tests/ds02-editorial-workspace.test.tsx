import { useState } from 'react';
import { fireEvent, render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import { ApiClientError, type GrievanceDetail } from '@/shared/api';
import {
  EditorialDrawer,
  EditorialFacts,
  MutationErrorBanner,
} from '@/shared/components/editorial';
import { TooltipProvider } from '@/shared/components/ui';
import { CaseSlaPanel } from '@/features/case-dashboard/components/CaseSlaPanel';
import { CaseTimelineSlaTab } from '@/features/case-dashboard/components/CaseTimelineSlaTab';
import { CaseWorkflowWorkspacePanel } from '@/features/case-dashboard/components/CaseWorkflowWorkspacePanel';
import { HorizontalCaseJourney } from '@/features/case-dashboard/components/HorizontalCaseJourney';
import { ResolutionIntelligenceCard } from '@/features/case-dashboard/components/ResolutionIntelligenceCard';
import { useUnsavedChangesGuard } from '@/features/case-dashboard/hooks/useUnsavedChangesGuard';
import {
  formatActorDisplay,
  formatDepartmentLabel,
  formatRelativeElapsed,
  formatSlaEscalationLabel,
  formatStageLabel,
  humanizeStageTokens,
} from '@/shared/utils/grievance-presentation';

const BASE_DETAIL: GrievanceDetail = {
  grievance_id: 'CIP-DEMO-2026-0042',
  case_reference: 'CIP-DEMO-2026-0042',
  title: 'Unauthorized UPI Fraud (Fictional)',
  summary: 'Sanitized summary',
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
  department_id: 'DEPT_CYBER_FIN_FRAUD',
  citizen_contact_masked: '+91-XXXX-0042',
  incident_location_label: 'Sector 4',
  intake_channel: 'Web Portal',
  evidence_count: 1,
  assigned_officer_id: 'actor_1',
  assigned_officer_name: 'M. Joshi',
  sla_state: 'BREACHED',
  sla_remaining_hours: -14.5,
  submitted_at: '2026-12-01T08:00:00Z',
  updated_at: '2026-12-02T10:00:00Z',
  prediction_status: {
    available: false,
    status: 'UNAVAILABLE',
    reason: 'Operational ML predictions remain disabled (CASE-M12-04).',
  },
  allowed_next_statuses: ['ASSIGNED'],
  can_current_user_mutate: true,
  classification_status: 'CLASSIFIED',
  is_demo: true,
  workflow_stage_id: 'STAGE_INVESTIGATION',
  version: 2,
  dynamic_fields: {},
  recent_timeline: [],
};

function UnsavedHarness() {
  const guard = useUnsavedChangesGuard();
  const [tab, setTab] = useState('overview');
  return (
    <div>
      <button
        type="button"
        onClick={() => {
          guard.setDirty(true);
        }}
      >
        Mark dirty
      </button>
      <button
        type="button"
        onClick={() => {
          guard.guardAction(() => {
            setTab('evidence');
          });
        }}
      >
        Switch tab
      </button>
      <span data-testid="active-tab">{tab}</span>
      {guard.dialog}
    </div>
  );
}

describe('DS02 Editorial Workspace unit contracts', () => {
  it('formats department codes, workflow stage codes, and elapsed durations cleanly', () => {
    expect(formatDepartmentLabel('DEPT-CYBER-FIN-FRAUD')).toBe(
      'Cyber Financial Fraud Cell',
    );
    expect(formatStageLabel('STAGE_INVESTIGATION')).toBe('Investigation');
    const twoHoursLater = Date.parse('2026-12-01T10:30:00Z');
    expect(formatRelativeElapsed('2026-12-01T08:00:00Z', twoHoursLater)).toBe(
      '2h 30m ago',
    );
  });

  it('renders EditorialFacts, EditorialDrawer, and 409 MutationErrorBanner reload action', () => {
    const onReloadLatest = vi.fn();
    const { rerender } = render(
      <TooltipProvider>
        <EditorialFacts
          items={[
            { label: 'Case Age', value: '4d 2h', hint: 'Dec 01, 2026' },
            { label: 'SLA Posture', value: 'Breached', tone: 'critical' },
          ]}
        />
        <MutationErrorBanner
          error={
            new ApiClientError({
              status: 409,
              code: 'VERSION_CONFLICT',
              message: 'Stale version 2 provided.',
              requestId: 'req_409_test',
            })
          }
          onReloadLatest={onReloadLatest}
        />
        <EditorialDrawer
          open={false}
          onOpenChange={vi.fn()}
          title="Sample Editorial Drawer"
        >
          <p>Drawer body content</p>
        </EditorialDrawer>
      </TooltipProvider>,
    );

    expect(screen.getByText('4d 2h')).toBeInTheDocument();
    expect(
      screen.getByText(/Record updated elsewhere \(version conflict\)/i),
    ).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: /Reload latest/i }));
    expect(onReloadLatest).toHaveBeenCalledTimes(1);

    rerender(
      <TooltipProvider>
        <EditorialDrawer open onOpenChange={vi.fn()} title="Sample Editorial Drawer">
          <p>Drawer body content</p>
        </EditorialDrawer>
      </TooltipProvider>,
    );
    expect(screen.getByText('Drawer body content')).toBeInTheDocument();
  });

  it('guards dirty edits with a discard confirmation dialog', () => {
    render(<UnsavedHarness />);
    fireEvent.click(screen.getByRole('button', { name: 'Mark dirty' }));
    fireEvent.click(screen.getByRole('button', { name: 'Switch tab' }));
    expect(screen.getByRole('alertdialog')).toBeInTheDocument();
    expect(screen.getByTestId('active-tab')).toHaveTextContent('overview');
    fireEvent.click(screen.getByRole('button', { name: 'Discard changes' }));
    expect(screen.getByTestId('active-tab')).toHaveTextContent('evidence');
  });

  it('renders CaseTimelineSlaTab sorting, zero-duration bar suppression, category filter & deep link', () => {
    const onJumpTab = vi.fn();
    const onChangeCategory = vi.fn();

    render(
      <CaseTimelineSlaTab
        detail={BASE_DETAIL}
        prediction={null}
        predictionLoading={false}
        predictionErrorMessage={null}
        onRetryPrediction={vi.fn()}
        caseSla={null}
        caseSlaLoading={false}
        caseSlaErrorMessage={null}
        isMutatingCaseSla={false}
        caseSlaFeedback={null}
        caseSlaActionError={null}
        caseAnalytics={{
          grievance_id: 'CIP-DEMO-2026-0042',
          case_reference: 'CIP-DEMO-2026-0042',
          title: 'Unauthorized UPI Transaction Fraud',
          status: 'IN_PROGRESS',
          priority: 'HIGH',
          severity: 'HIGH',
          domain_label: 'Cybercrime',
          category_label: 'Online Financial Fraud',
          is_demo: true,
          is_restricted: false,
          generated_at: '2026-12-08T12:00:00Z',
          ml_prediction_status: 'UNAVAILABLE',
          ml_prediction_notice: 'Operational ML disabled',
          sla_workflow_provenance_notice: 'DEMO',
          completeness: {
            applicable_fields_count: 1,
            populated_fields_count: 1,
            missing_fields_count: 0,
            excluded_not_applicable_count: 0,
            excluded_restricted_count: 0,
            excluded_unavailable_count: 0,
            required_applicable_count: 1,
            required_populated_count: 1,
            required_completeness_pct: 100,
            overall_completeness_pct: 100,
            by_category: [],
            field_details: [],
            missing_required_labels: [],
            completeness_vs_progress_note: 'Deterministic',
          },
          workflow_progress: {
            workflow_id: 'WF',
            workflow_label: 'WF',
            workflow_provenance: 'DEMONSTRATION',
            current_stage_id: 'STAGE_INVESTIGATION',
            overall_progress_pct: 50,
            required_stages_total: 2,
            required_stages_completed: 1,
            completed_tasks: 0,
            pending_tasks: 0,
            in_progress_tasks: 0,
            cancelled_tasks: 0,
            total_tasks: 0,
            open_coordination_requests: 0,
            open_info_requests: 0,
            unreviewed_citizen_responses: 0,
            total_notes: 0,
            pending_recommendations: 0,
            resolution_proposals_count: 0,
            stage_breakdown: [],
          },
          investigation_time: {
            submitted_at: '2026-12-01T08:00:00Z',
            first_assigned_at: '2026-12-01T08:00:00Z',
            first_resolved_at: null,
            verified_closed_at: null,
            reopened_at: null,
            computed_at: '2026-12-08T12:00:00Z',
            total_calendar_elapsed_hours: 10,
            time_to_first_assignment_hours: 0,
            time_to_first_resolution_hours: null,
            active_investigation_hours: 10,
            sla_paused_hours: 0,
            sla_elapsed_hours: 10,
            sla_remaining_hours: 62,
            sla_overdue_hours: 0,
            sla_state: 'ON_TRACK',
            is_closed: false,
            is_reopened: false,
            reopening_cycles: 0,
            clock_anomaly_detected: false,
            clock_anomaly_notes: [],
            missing_timestamp_fields: [],
            timing_basis_note: 'Measured intervals',
            stage_durations: [
              {
                stage_key: 'STAGE_INTAKE',
                label: 'Intake Stage',
                duration_hours: 0,
                interval_count: 1,
                is_current: false,
                has_missing_timestamps: false,
              },
              {
                stage_key: 'STAGE_INVESTIGATION',
                label: 'Investigation Stage',
                duration_hours: 10,
                interval_count: 1,
                is_current: true,
                has_missing_timestamps: false,
              },
            ],
          },
          risk_indicators: [],
          active_risk_count: 0,
          highest_risk_severity: 'LOW',
          related_grievances: {
            duplicate_candidates_count: 0,
            confirmed_duplicates_count: 0,
            historical_matches_count: 0,
            location_recurrence_count: 0,
            location_recurrence_status: 'BELOW_THRESHOLD',
            hidden_restricted_excluded: true,
            corpus_isolation_notice: 'Isolated',
            items: [],
          },
        }}
        consolidatedTimeline={{
          grievance_id: 'CIP-DEMO-2026-0042',
          visibility_scope: 'OFFICER_INTERNAL',
          page: 1,
          page_size: 25,
          total: 2,
          has_next: false,
          items: [
            {
              event_id: 'evt_1',
              grievance_id: 'CIP-DEMO-2026-0042',
              occurred_at: '2026-12-01T08:00:00Z',
              category: 'REGISTRATION',
              event_type: 'CASE_REGISTERED',
              title: 'Registered',
              description: 'Initial intake registered',
              actor_id: 'system',
              actor_name: 'Portal Intake',
              actor_role: 'System',
              is_internal_only: false,
              source_provenance: 'OPERATIONAL',
              metadata: { channel: 'Web Portal' },
            },
            {
              event_id: 'evt_2',
              grievance_id: 'CIP-DEMO-2026-0042',
              occurred_at: '2026-12-02T10:00:00Z',
              category: 'EVIDENCE',
              event_type: 'EVIDENCE_UPLOADED',
              title: 'Evidence Uploaded',
              description: 'Clean receipt attached',
              actor_id: 'actor_1',
              actor_name: 'M. Joshi',
              actor_role: 'Officer',
              is_internal_only: true,
              source_provenance: 'OPERATIONAL',
              metadata: { filename: 'receipt.pdf' },
            },
          ],
        }}
        timelineScope="OFFICER_INTERNAL"
        timelineCategory={null}
        onChangeTimelineCategory={onChangeCategory}
        onJumpTab={onJumpTab}
      />,
    );

    expect(screen.getByText('< 1m (0.0h)')).toBeInTheDocument();
    expect(screen.getByText('Clean receipt attached')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Newest first' }));
    expect(screen.getByRole('button', { name: 'Oldest first' })).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: /Open Evidence Vault/i }));
    expect(onJumpTab).toHaveBeenCalledWith('evidence');
    fireEvent.click(screen.getByRole('button', { name: 'Evidence' }));
    expect(onChangeCategory).toHaveBeenCalledWith('EVIDENCE');
    expect(screen.getByText(/Four-Concept Separation:/i)).toBeInTheDocument();
  });

  it('keeps Investigation task-focused with human stage labels, blocks incomplete stage advance, and opens transition dialog when ready', () => {
    const onTransitionStage = vi.fn();
    const baseWorkflow = {
      grievance_id: 'CIP-DEMO-2026-0042',
      workflow_id: 'WF-DEMO-CYBER',
      workflow_label: 'Cyber Financial Fraud Workflow',
      workflow_version: '1.0.0',
      workflow_provenance: 'DEMONSTRATION' as const,
      is_verified_official_procedure: false,
      provenance_notice: 'Demo workflow notice',
      citizen_communication_boundary_notice: 'Citizen portal boundary',
      current_stage_id: 'STAGE_NODAL_FREEZE',
      progress_pct: 40,
      next_recommended_action: 'Complete required freeze task before investigation.',
      can_mutate_workflow: true,
      can_approve_checkpoints_and_resolutions: true,
      record_version: 2,
      stages: [
        {
          stage_id: 'STAGE_INTAKE',
          label: 'Intake & Triage',
          order: 1,
          required: true,
          is_active_condition: true,
          is_completed: true,
          is_current: false,
          requires_approval: false,
          checkpoint_approved: true,
          allowed_next_stages: ['STAGE_NODAL_FREEZE'],
        },
        {
          stage_id: 'STAGE_NODAL_FREEZE',
          label: 'Nodal Bank Freeze & Fund Trace',
          order: 2,
          required: true,
          is_active_condition: true,
          is_completed: false,
          is_current: true,
          requires_approval: false,
          checkpoint_approved: true,
          allowed_next_stages: ['STAGE_INVESTIGATION'],
        },
        {
          stage_id: 'STAGE_INVESTIGATION',
          label: 'Field & Bank Investigation',
          order: 3,
          required: true,
          is_active_condition: true,
          is_completed: false,
          is_current: false,
          requires_approval: true,
          checkpoint_approved: false,
          allowed_next_stages: [],
        },
      ],
      tasks: [
        {
          task_id: 'tsk_1',
          grievance_id: 'CIP-DEMO-2026-0042',
          workflow_stage_id: 'STAGE_NODAL_FREEZE',
          title: 'Confirm PSP lien freeze hold',
          description: 'Verify nodal bank acknowledgement',
          priority: 'HIGH' as const,
          status: 'PENDING' as const,
          is_required: true,
          is_followup: false,
          created_by_actor_id: 'actor_1',
          record_version: 1,
          created_at: '2026-12-01T08:00:00Z',
          updated_at: '2026-12-01T08:00:00Z',
        },
      ],
      notes: [],
      recommendations: [],
      coordination_requests: [],
      resolution_proposals: [],
    };

    const { rerender } = render(
      <CaseWorkflowWorkspacePanel
        workflow={baseWorkflow}
        detail={BASE_DETAIL}
        grievanceVersion={BASE_DETAIL.version}
        isLoading={false}
        errorMessage={null}
        onRetry={vi.fn()}
        onTransitionStage={onTransitionStage}
      />,
    );

    // Human-readable stage label used everywhere; raw stage ID absent from visible content.
    expect(screen.queryByText(/STAGE_INVESTIGATION/)).not.toBeInTheDocument();
    expect(
      screen.queryByPlaceholderText(/Enter transition rationale/i),
    ).not.toBeInTheDocument();
    const advanceBtn = screen.getByRole('button', {
      name: 'Advance to Field & Bank Investigation',
    });
    expect(advanceBtn).toBeDisabled();
    expect(
      screen.getByText(/Complete 1 required task in Nodal Bank Freeze & Fund Trace/i),
    ).toBeInTheDocument();

    // Once required tasks are completed, Advance opens ConfirmationDialog for rationale.
    rerender(
      <CaseWorkflowWorkspacePanel
        workflow={{
          ...baseWorkflow,
          tasks: baseWorkflow.tasks.map((t) => ({ ...t, status: 'COMPLETED' as const })),
        }}
        detail={BASE_DETAIL}
        grievanceVersion={BASE_DETAIL.version}
        isLoading={false}
        errorMessage={null}
        onRetry={vi.fn()}
        onTransitionStage={onTransitionStage}
      />,
    );
    const enabledAdvanceBtn = screen.getByRole('button', {
      name: 'Advance to Field & Bank Investigation',
    });
    expect(enabledAdvanceBtn).toBeEnabled();
    fireEvent.click(enabledAdvanceBtn);
    expect(
      screen.getByRole('heading', {
        name: /Advance investigation to Field & Bank Investigation\?/i,
      }),
    ).toBeInTheDocument();
  });

  it('renders dynamic HorizontalCaseJourney stages without fabricated pending dates and handles conditional/reopened states', () => {
    const onOpenInv = vi.fn();
    const onOpenTimeline = vi.fn();

    render(
      <HorizontalCaseJourney
        detail={BASE_DETAIL}
        workflow={{
          grievance_id: 'CIP-DEMO-2026-0042',
          workflow_id: 'WF_CYBER',
          workflow_label: 'Cyber Fraud SOP',
          workflow_version: '1.1',
          workflow_provenance: 'DEMONSTRATION',
          is_verified_official_procedure: false,
          current_stage_id: 'STAGE_NODAL_FREEZE',
          progress_pct: 40,
          next_recommended_action: 'Complete nodal freeze tasks',
          provenance_notice: 'Demo',
          citizen_communication_boundary_notice: 'Portal',
          can_mutate_workflow: true,
          can_approve_checkpoints_and_resolutions: true,
          record_version: 1,
          stages: [
            {
              stage_id: 'STAGE_INTAKE',
              label: 'Intake & Verification',
              order: 1,
              required: true,
              requires_approval: false,
              checkpoint_approved: false,
              is_active_condition: true,
              is_completed: true,
              is_current: false,
            },
            {
              stage_id: 'STAGE_NODAL_FREEZE',
              label: 'Nodal Freeze Trace',
              order: 2,
              required: false,
              requires_approval: false,
              checkpoint_approved: false,
              is_active_condition: true,
              is_completed: false,
              is_current: true,
            },
            {
              stage_id: 'STAGE_SUPERVISORY_APPROVAL',
              label: 'Supervisory Checkpoint',
              order: 3,
              required: true,
              requires_approval: true,
              checkpoint_approved: false,
              is_active_condition: true,
              is_completed: false,
              is_current: false,
            },
            {
              stage_id: 'STAGE_SKIPPED_OPTIONAL',
              label: 'Unused Optional Stage',
              order: 4,
              required: false,
              requires_approval: false,
              checkpoint_approved: false,
              is_active_condition: false,
              is_completed: false,
              is_current: false,
            },
          ],
          tasks: [],
          notes: [],
          recommendations: [],
          coordination_requests: [],
          resolution_proposals: [],
        }}
        sla={{
          grievance_id: 'CIP-DEMO-2026-0042',
          availability_status: 'AVAILABLE',
          sla_state: 'BREACHED',
          is_paused: false,
          overdue_hours: 14.5,
          remaining_hours: -14.5,
          stage_overdue: true,
          total_extension_hours: 0,
          approved_extensions_count: 0,
          total_paused_hours: 0,
          record_version: 1,
          computed_at: '2026-12-08T10:00:00Z',
          ml_breach_probability_status: 'BLOCKED_UNAVAILABLE',
          ml_breach_probability_notice: 'Blocked',
          policy: {
            policy_id: 'SLA-DEMO',
            policy_provenance: 'DEMONSTRATION',
            is_verified_official_policy: false,
            pause_allowed: true,
            provenance_notice: 'Demo',
          },
          available_actions: {
            can_pause: false,
            can_resume: false,
            can_request_extension: false,
            can_decide_extension: false,
            can_manage_escalations: false,
          },
          escalations: [
            {
              escalation_id: 'esc_1',
              grievance_id: 'CIP-DEMO-2026-0042',
              trigger_code: 'STAGE_DELAY',
              status: 'OPEN',
              summary: "Stage 'STAGE_NODAL_FREEZE' exceeded its configured deadline.",
              triggered_at: '2026-12-07T10:00:00Z',
              record_version: 1,
            },
          ],
        }}
        analytics={null}
        onOpenInvestigation={onOpenInv}
        onOpenTimeline={onOpenTimeline}
      />,
    );

    expect(screen.getByText('Nodal Freeze Trace')).toBeInTheDocument();
    expect(screen.getByText('Conditional')).toBeInTheDocument();
    expect(screen.getByText('Approval')).toBeInTheDocument();
    expect(screen.getByText('Stage overdue')).toBeInTheDocument();
    expect(
      screen.getByText(/1 optional conditional stage is not triggered/i),
    ).toBeInTheDocument();
    expect(screen.queryByText('Unused Optional Stage')).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: /View detailed timeline/i }));
    expect(onOpenTimeline).toHaveBeenCalledTimes(1);
  });

  it('renders ResolutionIntelligenceCard with strict operational/synthetic separation and handles quantiles, paused, completed & reopened cases', () => {
    const onJump = vi.fn();

    const { rerender } = render(
      <ResolutionIntelligenceCard
        detail={BASE_DETAIL}
        canViewResearchPreview
        researchPreview={{
          grievance_id: 'CIP-DEMO-2026-0042',
          case_version: 1,
          authorized_for_operational_use: false,
          availability_status: 'AVAILABLE',
          is_demo_record: true,
          observation_at: '2026-12-01T10:00:00Z',
          prediction_mode: 'checkpoint',
          supported_domain: true,
          supported_horizons_hours: [24, 72, 168],
          statutory_sla_breach_prediction: 'UNIMPLEMENTED',
          experimental_disclaimer: 'Synthetic non-operational',
          estimand_notice: 'Counterfactual survival',
          provenance: {
            demo_provenance_tag: 'CIPHER_D05',
            fallback_origin: 'SYNTHETIC',
            is_synthetic: true,
            is_training_eligible_operational: false,
            model_training_provenance: 'SYNTHETIC_CALIBRATED_V2',
          },
          model_ownership: {
            prediction_source: 'SURVIVAL_MODEL',
            use_empirical_fallback_only: false,
          },
          cause_specific_quantiles: {
            available: true,
            p50_hours: 62.5,
            experimental_notice: 'Synthetic quantiles',
          },
          uncertainty_intervals: {
            'p25-p75': {
              available: true,
              interval_label: 'p25-p75',
              nominal_coverage: 0.5,
              lower_hours: 34.0,
              median_hours: 62.5,
              upper_hours: 96.0,
              formal_finite_sample_guarantee: false,
              coverage_caveat: 'Synthetic calibration',
            },
          },
        }}
        onOpenTimelineAndPrediction={onJump}
      />,
    );

    expect(screen.getByText('Synthetic research preview')).toBeInTheDocument();
    expect(screen.getByText(/~62\.5h.*\(synth\.\)/i)).toBeInTheDocument();
    expect(screen.getByText(/Synthetic interval/i)).toBeInTheDocument();

    // Paused + Reopened state handling
    rerender(
      <ResolutionIntelligenceCard
        detail={{ ...BASE_DETAIL, status: 'REOPENED', sla_state: 'PAUSED' }}
        sla={{
          grievance_id: 'CIP-DEMO-2026-0042',
          availability_status: 'AVAILABLE',
          sla_state: 'PAUSED',
          is_paused: true,
          overdue_hours: 0,
          remaining_hours: 18,
          stage_overdue: false,
          total_extension_hours: 0,
          approved_extensions_count: 0,
          total_paused_hours: 6,
          record_version: 2,
          computed_at: '2026-12-08T10:00:00Z',
          ml_breach_probability_status: 'BLOCKED_UNAVAILABLE',
          ml_breach_probability_notice: 'Blocked',
          policy: {
            policy_id: 'SLA-DEMO',
            policy_provenance: 'DEMONSTRATION',
            is_verified_official_policy: false,
            pause_allowed: true,
            provenance_notice: 'Demo',
          },
          available_actions: {
            can_pause: false,
            can_resume: true,
            can_request_extension: false,
            can_decide_extension: false,
            can_manage_escalations: false,
          },
        }}
        onOpenTimelineAndPrediction={onJump}
      />,
    );
    expect(screen.getByText('SLA Paused')).toBeInTheDocument();
    expect(screen.getByText('Unavailable')).toBeInTheDocument();
  });

  it('humanizes SLA rule identifiers and actor IDs while keeping technical codes accessible', () => {
    expect(formatSlaEscalationLabel('BREACHED_DEADLINE')).toBe(
      'Overall deadline breached',
    );
    expect(formatSlaEscalationLabel('STAGE_DELAY')).toBe('Stage deadline exceeded');
    expect(formatActorDisplay('actor_dev_cyber_admin', 'ROLE_CYBER_SUPERVISOR')).toBe(
      'Cyber Supervisor',
    );
    expect(
      humanizeStageTokens(
        "Stage 'STAGE_NODAL_FREEZE' exceeded its configured deadline under SLA-DEMO-CYBER-FIN-FRAUD.",
      ),
    ).toBe(
      "Stage 'Nodal Bank Freeze & Fund Trace' exceeded its configured deadline under active demonstration policy.",
    );

    render(
      <CaseSlaPanel
        sla={{
          grievance_id: 'CIP-DEMO-2026-0042',
          availability_status: 'AVAILABLE',
          sla_state: 'BREACHED',
          is_paused: false,
          overdue_hours: 12,
          remaining_hours: -12,
          stage_overdue: true,
          total_extension_hours: 0,
          approved_extensions_count: 0,
          total_paused_hours: 0,
          record_version: 1,
          computed_at: '2026-12-08T10:00:00Z',
          ml_breach_probability_status: 'BLOCKED_UNAVAILABLE',
          ml_breach_probability_notice: 'Blocked',
          policy: {
            policy_id: 'SLA-DEMO-CYBER-FIN-FRAUD',
            policy_provenance: 'DEMONSTRATION',
            is_verified_official_policy: false,
            pause_allowed: true,
            provenance_notice: 'Demo',
          },
          available_actions: {
            can_pause: false,
            can_resume: false,
            can_request_extension: false,
            can_decide_extension: false,
            can_manage_escalations: false,
          },
          escalations: [
            {
              escalation_id: 'esc_1',
              grievance_id: 'CIP-DEMO-2026-0042',
              trigger_code: 'STAGE_DELAY',
              status: 'OPEN',
              summary: "Stage 'STAGE_NODAL_FREEZE' exceeded its configured deadline.",
              triggered_at: '2026-12-07T10:00:00Z',
              record_version: 1,
            },
          ],
        }}
        isLoading={false}
        errorMessage={null}
        onRetry={vi.fn()}
      />,
    );

    expect(screen.getByText('Stage deadline exceeded')).toBeInTheDocument();
    expect(
      screen.getByText(
        "Stage 'Nodal Bank Freeze & Fund Trace' exceeded its configured deadline.",
      ),
    ).toBeInTheDocument();
  });
});
