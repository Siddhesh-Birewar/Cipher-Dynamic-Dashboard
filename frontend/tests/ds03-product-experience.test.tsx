import { useState } from 'react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import axe from 'axe-core';
import { MemoryRouter } from 'react-router-dom';
import { beforeAll, describe, expect, it, vi } from 'vitest';
import {
  AuthProvider,
  getAdminNameOverrides,
  resetAdminNameOverride,
  resolveAdministratorName,
  rewriteAdministratorText,
  setAdminNameOverride,
} from '@/shared/auth';
import { EditorialDrawer } from '@/shared/components/editorial';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/shared/components/ui';
import { LoginPage } from '@/features/auth/LoginPage';
import {
  CaseAuditHistorySection,
  CaseCommunicationAuditPanel,
} from '@/features/case-dashboard/components/CaseCommunicationAuditPanel';
import { CaseSlaPanel } from '@/features/case-dashboard/components/CaseSlaPanel';
import { CaseTabPanels } from '@/features/case-dashboard/components/CaseTabPanels';
import { CaseTimelineSlaTab } from '@/features/case-dashboard/components/CaseTimelineSlaTab';
import { CaseWorkflowWorkspacePanel } from '@/features/case-dashboard/components/CaseWorkflowWorkspacePanel';
import { CitizenProfileSidebar } from '@/features/case-dashboard/components/CitizenProfileSidebar';
import type {
  CaseAuditHistoryApiResponse,
  CaseCommunicationWorkspaceApiResponse,
  CaseSlaStatusApiResponse,
  CaseWorkflowWorkspaceApiResponse,
  ConsolidatedTimelineApiResponse,
  GrievanceDetail,
} from '@/shared/api';
import { groupTimelineEvents } from '@/shared/utils/ds03-presentation';

beforeAll(() => {
  if (typeof Element.prototype.hasPointerCapture !== 'function') {
    Element.prototype.hasPointerCapture = () => false;
  }
  if (typeof Element.prototype.setPointerCapture !== 'function') {
    Element.prototype.setPointerCapture = () => {};
  }
  if (typeof Element.prototype.releasePointerCapture !== 'function') {
    Element.prototype.releasePointerCapture = () => {};
  }
  if (typeof Element.prototype.scrollIntoView !== 'function') {
    Element.prototype.scrollIntoView = () => {};
  }
});

const BASE_DETAIL: GrievanceDetail = {
  grievance_id: 'CIP-EVAL-2026-001',
  case_reference: 'CIP-EVAL-2026-001',
  title: 'UPI refund spoof debit report',
  summary: 'Citizen reported an unauthorized debit after approving a refund prompt.',
  domain_id: 'CYBERCRIME',
  domain_label: 'Cybercrime',
  category_id: 'CYBER_FINANCIAL_FRAUD',
  category_label: 'Financial Fraud',
  classification_status: 'CLASSIFIED',
  status: 'SUBMITTED',
  allowed_next_statuses: ['IN_REVIEW'],
  priority: 'P2',
  severity: 'HIGH',
  is_emergency: false,
  is_restricted: false,
  is_demo: true,
  intake_channel: 'WEB_PORTAL',
  jurisdiction_id: 'DIST-01',
  jurisdiction_label: 'District-01 Metro North',
  incident_location_label: 'Fictional Ward A, Pune',
  department_id: 'DEPT-CYBER-FIN-FRAUD',
  workspace_id: 'CYBERCRIME_WORKSPACE',
  assigned_officer_id: 'actor_fin_1',
  assigned_officer_name: 'M. Joshi',
  sla_state: 'ON_TRACK',
  sla_remaining_hours: 18.5,
  workflow_stage_id: 'STAGE_TRIAGE',
  submitted_at: '2026-12-08T10:05:00Z',
  updated_at: '2026-12-08T10:15:00Z',
  citizen_contact_masked: '+91-****-1234',
  evidence_count: 1,
  can_current_user_mutate: true,
  version: 2,
  dynamic_fields: {},
  prediction_status: {
    status: 'UNAVAILABLE',
    available: false,
    reason: 'OPERATIONAL_PREDICTIONS_DISABLED_PENDING_EMPIRICAL_VALIDATION',
  },
  recent_timeline: [],
};

const SAMPLE_SLA: CaseSlaStatusApiResponse = {
  grievance_id: 'CIP-EVAL-2026-001',
  availability_status: 'AVAILABLE',
  sla_state: 'ON_TRACK',
  is_paused: false,
  overdue_hours: 0,
  remaining_hours: 18.5,
  stage_overdue: false,
  total_extension_hours: 0,
  approved_extensions_count: 0,
  total_paused_hours: 0,
  record_version: 1,
  computed_at: '2026-12-08T12:00:00Z',
  original_deadline_at: '2026-12-09T12:00:00Z',
  effective_deadline_at: '2026-12-09T12:00:00Z',
  current_stage_id: 'STAGE_TRIAGE',
  current_stage_deadline_at: '2026-12-09T04:00:00Z',
  ml_breach_probability_status: 'BLOCKED_UNAVAILABLE',
  ml_breach_probability_notice: 'Statutory SLA prediction remains blocked.',
  time_consumed_pct: 25,
  escalations: [],
  events: [],
  policy: {
    policy_id: 'SLA-DEMO-CYBER-P2',
    policy_version: '1.0',
    policy_provenance: 'DEMONSTRATION',
    is_verified_official_policy: false,
    pause_allowed: true,
    provenance_notice: 'Demonstration SLA policy.',
    resolution_deadline_hours: 24,
  },
  available_actions: {
    can_pause: true,
    can_resume: false,
    can_request_extension: true,
    can_decide_extension: false,
    can_manage_escalations: false,
  },
};

const SAMPLE_COMMS: CaseCommunicationWorkspaceApiResponse = {
  grievance_id: 'CIP-EVAL-2026-001',
  contact_profile: {
    grievance_id: 'CIP-EVAL-2026-001',
    citizen_identifier: 'CIT-EVAL-001',
    display_name_masked: 'A*** S***',
    display_name_authorized: null,
    is_identity_masked: true,
    phone_masked: '+91-****-1234',
    phone_authorized: null,
    phone_verification_status: 'UNVERIFIED',
    email_masked: 'a***@example.invalid',
    email_authorized: null,
    email_verification_status: 'UNVERIFIED',
    preferred_language: 'en',
    preferred_channel: 'INTERNAL_PORTAL',
    allow_portal_messages: true,
    allow_email_messages: false,
    allow_sms_messages: false,
    communication_restriction_note: null,
    contact_provenance: 'CIPHER_DEMO',
    record_version: 1,
    updated_at: '2026-12-08T10:05:00Z',
  },
  provider_statuses: [
    {
      channel: 'INTERNAL_PORTAL',
      available: true,
      mode: 'INTERNAL_PORTAL',
      is_simulated: false,
      provider_label: 'CIPHER Internal Portal Thread',
      reason: 'Always available.',
    },
    {
      channel: 'EMAIL',
      available: false,
      mode: 'UNCONFIGURED',
      is_simulated: false,
      provider_label: 'External Email Provider',
      reason: 'Disabled in test env.',
    },
  ],
  templates: [],
  template_provenance_notice: 'Demonstration templates.',
  citizen_portal_integration_available: false,
  citizen_portal_dependency_notice: 'External portal pending.',
  can_mutate_communications: true,
  can_update_contact_preferences: true,
  messages: [],
};

const SAMPLE_AUDIT: CaseAuditHistoryApiResponse = {
  grievance_id: 'CIP-EVAL-2026-001',
  page: 1,
  page_size: 25,
  has_next: false,
  total: 1,
  chain_verified: true,
  chain_note: 'Verified 1 SHA-256 chained audit entries.',
  items: [
    {
      audit_entry_id: 'aud_ds03_1',
      grievance_id: 'CIP-EVAL-2026-001',
      sequence_number: 1,
      event_type: 'GRIEVANCE_CREATED',
      outcome: 'SUCCESS',
      actor_id: 'system',
      actor_role: 'SYSTEM',
      target_resource: 'grievance:CIP-EVAL-2026-001',
      previous_value: {},
      updated_value: { status: 'SUBMITTED' },
      reason: 'Registered synthetic evaluation case.',
      correlation_id: 'corr_ds03',
      relevant_record_version: 1,
      source_provenance: 'PORTAL',
      prev_entry_hash: 'GENESIS',
      entry_hash: 'deadbeef1234',
      created_at: '2026-12-08T10:05:00Z',
    },
  ],
};

describe('DS03 Product Experience Redesign Acceptance Tests', () => {
  it('losslessly clusters task-init bursts (H02) and routine co-occurring updates (H03) while keeping escalations/approvals/evidence uncollapsed', () => {
    const events = [
      {
        event_id: 'e1',
        occurred_at: '2026-12-08T10:00:00Z',
        category: 'TASK',
        event_type: 'TASK_CREATED',
        title: 'Task Created',
        description: 'Task A initialized',
        actor_name: 'Workflow Engine',
        actor_role: 'SYSTEM',
        is_internal_only: true,
      },
      {
        event_id: 'e2',
        occurred_at: '2026-12-08T10:00:01Z',
        category: 'TASK',
        event_type: 'TASK_CREATED',
        title: 'Task Created',
        description: 'Task B initialized',
        actor_name: 'Workflow Engine',
        actor_role: 'SYSTEM',
        is_internal_only: true,
      },
      {
        event_id: 'e3',
        occurred_at: '2026-12-08T10:00:02Z',
        category: 'TASK',
        event_type: 'TASK_CREATED',
        title: 'Task Created',
        description: 'Task C initialized',
        actor_name: 'Workflow Engine',
        actor_role: 'SYSTEM',
        is_internal_only: true,
      },
      {
        event_id: 'e4',
        occurred_at: '2026-12-08T10:01:00Z',
        category: 'ESCALATION',
        event_type: 'SLA_ESCALATION_TRIGGERED',
        title: 'Escalation Triggered',
        description: 'L1 deadline breach escalated',
        actor_name: 'Workflow Engine',
        actor_role: 'SYSTEM',
        is_internal_only: true,
      },
      {
        event_id: 'e5',
        occurred_at: '2026-12-08T10:01:05Z',
        category: 'EVIDENCE',
        event_type: 'EVIDENCE_UPLOADED',
        title: 'Evidence Uploaded',
        description: 'Bank receipt scanned clean',
        actor_name: 'M. Joshi',
        actor_role: 'OFFICER',
        is_internal_only: false,
      },
      {
        event_id: 'e6',
        occurred_at: '2026-12-08T10:05:00Z',
        category: 'WORKFLOW',
        event_type: 'STAGE_TRANSITIONED',
        title: 'Stage Transitioned',
        description: 'Moved to Investigation',
        actor_name: 'M. Joshi',
        actor_role: 'OFFICER',
        is_internal_only: true,
      },
      {
        event_id: 'e7',
        occurred_at: '2026-12-08T10:05:20Z',
        category: 'LIFECYCLE',
        event_type: 'CASE_UPDATED',
        title: 'Case Updated',
        description: 'Assignment logged',
        actor_name: 'M. Joshi',
        actor_role: 'OFFICER',
        is_internal_only: true,
      },
    ];

    const clusters = groupTimelineEvents(events);
    expect(clusters).toHaveLength(4);
    expect(clusters[0]?.kind).toBe('task_init_burst');
    expect(clusters[0]?.title).toBe('3 investigation tasks initialized');
    expect(clusters[0]?.events.map((e) => e.event_id)).toEqual(['e1', 'e2', 'e3']);

    // Critical events NEVER collapsed
    expect(clusters[1]?.kind).toBe('single');
    expect(clusters[1]?.events[0]?.event_id).toBe('e4');
    expect(clusters[2]?.kind).toBe('single');
    expect(clusters[2]?.events[0]?.event_id).toBe('e5');

    // Routine same-actor co-occurring cluster (H03)
    expect(clusters[3]?.kind).toBe('action_cluster');
    expect(clusters[3]?.events.map((e) => e.event_id)).toEqual(['e6', 'e7']);
  });

  it('expands clustered timeline events and secondary category filters in CaseTimelineSlaTab with zero axe violations (H01-H07)', async () => {
    const user = userEvent.setup();
    const onChangeCategory = vi.fn();
    const timeline: ConsolidatedTimelineApiResponse = {
      grievance_id: 'CIP-EVAL-2026-001',
      visibility_scope: 'OFFICER_INTERNAL',
      page: 1,
      page_size: 25,
      total: 2,
      has_next: false,
      items: [
        {
          event_id: 'evt_t1',
          grievance_id: 'CIP-EVAL-2026-001',
          occurred_at: '2026-12-08T10:05:00Z',
          category: 'TASK',
          event_type: 'TASK_CREATED',
          title: 'Task Created',
          description: 'Freeze bank account trace task',
          actor_id: 'system',
          actor_name: 'System Engine',
          actor_role: 'SYSTEM',
          is_internal_only: true,
          source_provenance: 'WORKFLOW',
          metadata: {},
        },
        {
          event_id: 'evt_t2',
          grievance_id: 'CIP-EVAL-2026-001',
          occurred_at: '2026-12-08T10:05:01Z',
          category: 'TASK',
          event_type: 'TASK_CREATED',
          title: 'Task Created',
          description: 'Verify UTR with PSP task',
          actor_id: 'system',
          actor_name: 'System Engine',
          actor_role: 'SYSTEM',
          is_internal_only: true,
          source_provenance: 'WORKFLOW',
          metadata: {},
        },
      ],
    };

    const { container } = render(
      <CaseTimelineSlaTab
        detail={BASE_DETAIL}
        predictionLoading={false}
        predictionErrorMessage={null}
        onRetryPrediction={vi.fn()}
        caseSla={SAMPLE_SLA}
        caseSlaLoading={false}
        caseSlaErrorMessage={null}
        isMutatingCaseSla={false}
        caseSlaFeedback={null}
        caseSlaActionError={null}
        consolidatedTimeline={timeline}
        timelineScope="OFFICER_INTERNAL"
        timelineCategory={null}
        onChangeTimelineCategory={onChangeCategory}
        onJumpTab={vi.fn()}
      />,
    );

    expect(screen.getByText('2 investigation tasks initialized')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: /Inspect 2 events/i }));
    expect(screen.getByText('Freeze bank account trace task')).toBeInTheDocument();
    expect(screen.getByText('Verify UTR with PSP task')).toBeInTheDocument();

    // H01 More filters exposes all granular categories
    await user.click(screen.getByRole('button', { name: /More filters/i }));
    await user.click(screen.getByRole('button', { name: 'Escalations' }));
    expect(onChangeCategory).toHaveBeenCalledWith('ESCALATION');

    const axeRes = await axe.run(container);
    expect(axeRes.violations).toEqual([]);
  });

  it('defaults Investigation tasks to current stage, hides irrelevant approval banner, and surfaces separate case-status action (G01-G07 / DEF-UAT-011)', async () => {
    const user = userEvent.setup();
    const onQuickStatus = vi.fn();
    const workflow: CaseWorkflowWorkspaceApiResponse = {
      grievance_id: 'CIP-EVAL-2026-001',
      workflow_id: 'WF-CYBER-FIN',
      workflow_label: 'Cyber Financial Fraud SOP',
      workflow_version: '1.0',
      workflow_provenance: 'DEMONSTRATION',
      is_verified_official_procedure: false,
      provenance_notice: 'Demo SOP',
      citizen_communication_boundary_notice: 'Portal only',
      current_stage_id: 'STAGE_TRIAGE',
      progress_pct: 20,
      next_recommended_action: 'Review initial evidence and complete triage task.',
      can_mutate_workflow: true,
      can_approve_checkpoints_and_resolutions: true,
      record_version: 1,
      stages: [
        {
          stage_id: 'STAGE_TRIAGE',
          label: 'Intake & Triage',
          order: 1,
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
          label: 'Financial Investigation',
          order: 2,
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
          task_id: 'tsk_cur',
          grievance_id: 'CIP-EVAL-2026-001',
          workflow_stage_id: 'STAGE_TRIAGE',
          title: 'Current triage verification task',
          description: 'Check submitted UTR details',
          priority: 'HIGH',
          status: 'PENDING',
          is_required: true,
          is_followup: false,
          created_by_actor_id: 'sys',
          record_version: 1,
          created_at: '2026-12-08T10:05:00Z',
          updated_at: '2026-12-08T10:05:00Z',
        },
        {
          task_id: 'tsk_future',
          grievance_id: 'CIP-EVAL-2026-001',
          workflow_stage_id: 'STAGE_INVESTIGATION',
          title: 'Future freeze ledger check',
          description: 'Execute only during Financial Investigation',
          priority: 'MEDIUM',
          status: 'PENDING',
          is_required: false,
          is_followup: false,
          created_by_actor_id: 'sys',
          record_version: 1,
          created_at: '2026-12-08T10:05:00Z',
          updated_at: '2026-12-08T10:05:00Z',
        },
      ],
      notes: [],
      recommendations: [],
      coordination_requests: [],
      resolution_proposals: [],
    };

    render(
      <CaseWorkflowWorkspacePanel
        workflow={workflow}
        detail={BASE_DETAIL}
        grievanceVersion={BASE_DETAIL.version}
        isLoading={false}
        errorMessage={null}
        onRetry={vi.fn()}
        onQuickUpdateStatus={onQuickStatus}
      />,
    );

    // G02: Current-stage tasks shown by default; future task hidden until toggle
    expect(screen.getByText('Current triage verification task')).toBeInTheDocument();
    expect(screen.queryByText('Future freeze ledger check')).not.toBeInTheDocument();

    // G07: Approval checkpoint banner suppressed when current stage requires_approval=false
    expect(
      screen.queryByText(/Supervisory checkpoint required/i),
    ).not.toBeInTheDocument();

    // Toggle All tasks -> future task visible (use group scope cleanly)
    const scopeGroup = screen.getByRole('group', {
      name: /Filter investigation tasks by stage/i,
    });
    await user.click(
      within(scopeGroup).getByRole('button', { name: /All tasks \(2\)/i }),
    );
    expect(screen.getByText('Future freeze ledger check')).toBeInTheDocument();

    // G05 / DEF-UAT-011: Status managed via Manage status drawer without auto-nudging IN_REVIEW
    expect(
      screen.queryByRole('button', { name: /Move case to In Review/i }),
    ).not.toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: /Manage status/i }));
    const statusDrawer = await screen.findByRole('dialog', {
      name: /Manage Case Status/i,
    });
    const statusSelect = within(statusDrawer).getByRole('combobox', {
      name: /Target Case Status/i,
    });
    await user.click(statusSelect);
    await user.click(await screen.findByRole('option', { name: /In Review/i }));
    await user.type(
      within(statusDrawer).getByLabelText(/Officer Justification/i),
      'Beginning triage review of transaction UTR.',
    );
    await user.click(
      within(statusDrawer).getByRole('button', {
        name: /Review & Confirm Status Change/i,
      }),
    );
    const dialog = await screen.findByRole('alertdialog');
    await user.click(within(dialog).getByRole('button', { name: /^Confirm$/i }));
    expect(onQuickStatus).toHaveBeenCalledWith(
      'IN_REVIEW',
      'Beginning triage review of transaction UTR.',
    );
  });

  it('consolidates dual unavailable intelligence states (F01) and preserves RBAC masking across CitizenProfileSidebar collapse (C02/C03)', async () => {
    const user = userEvent.setup();
    const onToggleCollapse = vi.fn();

    const { container } = render(
      <MemoryRouter>
        <CitizenProfileSidebar
          detail={BASE_DETAIL}
          activeTab="intelligence"
          collapsed={false}
          onToggleCollapse={onToggleCollapse}
          onJumpTab={vi.fn()}
        />
        <CaseTabPanels
          activeTab="intelligence"
          onTabChange={vi.fn()}
          detail={BASE_DETAIL}
          canViewSensitiveFields={false}
          canEscalateCases={true}
          aiIntelligence={{
            availability_status: 'UNAVAILABLE',
            unavailable_reason: 'Assistive intelligence disabled.',
          }}
          priorityAssessment={{
            availability_status: 'UNAVAILABLE',
            unavailable_reason: 'Priority scorer disabled.',
          }}
          definition={undefined}
          definitionLoading={false}
          onRetryDefinition={vi.fn()}
          actorContext={{}}
          isSavingFields={false}
          saveFieldError={null}
          saveFieldSuccess={null}
          onSaveFields={vi.fn()}
          effectiveSelectedStatus="SUBMITTED"
          onSelectStatus={vi.fn()}
          reason=""
          onChangeReason={vi.fn()}
          isUpdatingStatus={false}
          mutationFeedback={null}
          mutationError={null}
          onSubmitStatus={vi.fn()}
        />
      </MemoryRouter>,
    );

    expect(
      screen.getByRole('heading', { name: /Automated intelligence unavailable/i }),
    ).toBeInTheDocument();

    // Sidebar collapse button triggers cleanly without exposing raw unmasked data
    expect(screen.getByText(BASE_DETAIL.citizen_contact_masked)).toBeInTheDocument();
    await user.click(
      screen.getByRole('button', { name: /Collapse citizen profile sidebar/i }),
    );
    expect(onToggleCollapse).toHaveBeenCalledTimes(1);

    const axeRes = await axe.run(container);
    expect(axeRes.violations).toEqual([]);
  });

  it('opens and Escape-dismisses relocated SLA, Communication, and Audit drawers cleanly', async () => {
    const user = userEvent.setup();
    render(
      <div>
        <CaseSlaPanel
          sla={SAMPLE_SLA}
          isLoading={false}
          errorMessage={null}
          onRetry={vi.fn()}
          onPause={vi.fn()}
        />
        <CaseCommunicationAuditPanel
          caseReference="CIP-EVAL-2026-001"
          grievanceVersion={2}
          communications={SAMPLE_COMMS}
          communicationsLoading={false}
          communicationsError={null}
          onRetryCommunications={vi.fn()}
          onUpdateContactPreferences={vi.fn()}
          onCreateMessage={vi.fn()}
          timeline={null}
          timelineLoading={false}
          timelineScope="OFFICER_INTERNAL"
          timelineCategory={null}
          onChangeTimelineScope={vi.fn()}
          onChangeTimelineCategory={vi.fn()}
          auditHistory={SAMPLE_AUDIT}
          auditLoading={false}
          mode="communication"
        />
        <CaseAuditHistorySection auditHistory={SAMPLE_AUDIT} auditLoading={false} />
      </div>,
    );

    // 1. SLA Pause drawer
    await user.click(screen.getByRole('button', { name: /Pause SLA/i }));
    expect(screen.getByRole('heading', { name: /Pause SLA Clock/i })).toBeInTheDocument();
    await user.keyboard('{Escape}');
    expect(
      screen.queryByRole('heading', { name: /Pause SLA Clock/i }),
    ).not.toBeInTheDocument();

    // 2. Contact preferences drawer
    await user.click(screen.getByRole('button', { name: /Contact preferences/i }));
    expect(
      screen.getByRole('heading', { name: /Contact preferences/i }),
    ).toBeInTheDocument();
    await user.keyboard('{Escape}');

    // 3. Inspect audit history drawer
    await user.click(screen.getByRole('button', { name: /Inspect audit history/i }));
    expect(
      screen.getByRole('heading', { name: /Authorized Case Audit History/i }),
    ).toBeInTheDocument();
    expect(screen.getByText('Registered synthetic evaluation case.')).toBeInTheDocument();
    fireEvent.keyDown(document, { key: 'Escape' });
  });

  it('layers SelectContent above EditorialDrawer modal z-index and selects options cleanly', async () => {
    const user = userEvent.setup();
    function DrawerSelectFixture() {
      const [officer, setOfficer] = useState('');
      return (
        <EditorialDrawer open={true} onOpenChange={vi.fn()} title="Officer Assignment">
          <Select value={officer} onValueChange={setOfficer}>
            <SelectTrigger aria-label="Assign Investigating Officer">
              <SelectValue placeholder="Choose eligible officer" />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="off_1">A. Deshmukh · District Command Cell</SelectItem>
              <SelectItem value="off_2">
                R. Kulkarni · Cybercrime Investigation Cell
              </SelectItem>
            </SelectContent>
          </Select>
        </EditorialDrawer>
      );
    }

    render(<DrawerSelectFixture />);

    const drawerDialog = screen.getByRole('dialog', { name: /Officer Assignment/i });
    expect(drawerDialog.className).toContain('z-[var(--cipher-z-modal)]');

    const trigger = screen.getByRole('combobox', {
      name: /Assign Investigating Officer/i,
    });
    expect(trigger.className).toContain('[&>span]:truncate');
    await user.click(trigger);

    const listbox = await screen.findByRole('listbox');
    expect(listbox.className).toContain('z-[var(--cipher-z-tooltip)]');
    expect(listbox.className).toContain('w-[var(--radix-select-trigger-width)]');

    await user.click(
      screen.getByRole('option', {
        name: /R\. Kulkarni · Cybercrime Investigation Cell/i,
      }),
    );
    expect(trigger).toHaveTextContent('R. Kulkarni · Cybercrime Investigation Cell');
  });

  it('guides investigation progression cleanly: dynamic journey, ready-to-advance state, meaningful task notes, Escalated safety, and supervisor resolution discovery', async () => {
    const user = userEvent.setup();
    const onUpdateTask = vi.fn();
    const onDecideResolution = vi.fn();
    const onTransitionStage = vi.fn();

    const completedTasksWorkflow: CaseWorkflowWorkspaceApiResponse = {
      grievance_id: 'CIP-EVAL-2026-002',
      workflow_id: 'WF-CYBER-FIN',
      workflow_label: 'Cyber Financial Fraud Workflow',
      workflow_version: '1.0.0',
      workflow_provenance: 'DEMONSTRATION',
      is_verified_official_procedure: false,
      provenance_notice: 'Demo notice',
      citizen_communication_boundary_notice: 'Portal boundary',
      current_stage_id: 'STAGE_INVESTIGATION',
      progress_pct: 40,
      // Deliberately stale backend instruction to verify state-aware frontend guidance overrides it
      next_recommended_action:
        "Complete required tasks in 'Digital Evidence & Account Trail Analysis', then transition to 'STAGE_SUPERVISORY_APPROVAL'.",
      can_mutate_workflow: true,
      can_approve_checkpoints_and_resolutions: true,
      record_version: 3,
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
          allowed_next_stages: ['STAGE_NODAL_FREEZE', 'STAGE_INVESTIGATION'],
        },
        {
          stage_id: 'STAGE_NODAL_FREEZE',
          label: 'Nodal Bank Freeze',
          order: 2,
          required: false,
          is_active_condition: true,
          is_completed: true,
          is_current: false,
          requires_approval: false,
          checkpoint_approved: true,
          allowed_next_stages: ['STAGE_INVESTIGATION'],
        },
        {
          stage_id: 'STAGE_INVESTIGATION',
          label: 'Digital Evidence & Account Trail Analysis',
          order: 3,
          required: true,
          is_active_condition: true,
          is_completed: false,
          is_current: true,
          requires_approval: false,
          checkpoint_approved: false,
          allowed_next_stages: ['STAGE_SUPERVISORY_APPROVAL'],
        },
        {
          stage_id: 'STAGE_SUPERVISORY_APPROVAL',
          label: 'Supervisory Review Checkpoint',
          order: 4,
          required: true,
          is_active_condition: true,
          is_completed: false,
          is_current: false,
          requires_approval: true,
          checkpoint_approved: false,
          allowed_next_stages: ['STAGE_RESOLUTION'],
        },
        {
          stage_id: 'STAGE_RESOLUTION',
          label: 'Case Resolution & Citizen Closure',
          order: 5,
          required: true,
          is_active_condition: true,
          is_completed: false,
          is_current: false,
          requires_approval: false,
          checkpoint_approved: false,
          allowed_next_stages: [],
        },
      ],
      tasks: [
        {
          task_id: 'tsk_done_1',
          grievance_id: 'CIP-EVAL-2026-002',
          workflow_stage_id: 'STAGE_INVESTIGATION',
          title: 'Review uploaded financial statements',
          description:
            'Required stage task for Digital Evidence & Account Trail Analysis.',
          priority: 'HIGH',
          status: 'COMPLETED',
          is_required: true,
          is_followup: false,
          created_by_actor_id: 'sys',
          record_version: 2,
          created_at: '2026-12-08T10:05:00Z',
          updated_at: '2026-12-08T10:15:00Z',
        },
        {
          task_id: 'tsk_opt_open',
          grievance_id: 'CIP-EVAL-2026-002',
          workflow_stage_id: 'STAGE_INVESTIGATION',
          title: 'Log supplementary call detail trace',
          description: 'Optional follow-up verification',
          priority: 'LOW',
          status: 'PENDING',
          is_required: false,
          is_followup: true,
          created_by_actor_id: 'sys',
          record_version: 1,
          created_at: '2026-12-08T10:05:00Z',
          updated_at: '2026-12-08T10:05:00Z',
        },
      ],
      notes: [],
      recommendations: [],
      coordination_requests: [],
      resolution_proposals: [
        {
          proposal_id: 'rsp_pending_002',
          grievance_id: 'CIP-EVAL-2026-002',
          outcome_category: 'ADMINISTRATIVE_DISPOSAL',
          findings_summary: 'Bank lien confirmed and beneficiary account frozen.',
          action_taken: 'Escalated lien reference to nodal cell.',
          evidence_ids: [],
          status: 'PROPOSED',
          proposed_by_actor_id: 'actor_fin',
          proposed_by_name: 'M. Joshi (Demo Financial Fraud Officer)',
          proposed_at: '2026-12-08T12:00:00Z',
          record_version: 1,
        },
      ],
    };

    const escalatedDetail: GrievanceDetail = {
      ...BASE_DETAIL,
      grievance_id: 'CIP-EVAL-2026-002',
      case_reference: 'CIP-EVAL-2026-002',
      status: 'ESCALATED',
      allowed_next_statuses: ['IN_REVIEW', 'ASSIGNED', 'RESOLVED', 'CLOSED'],
    };

    const { rerender } = render(
      <CaseWorkflowWorkspacePanel
        workflow={completedTasksWorkflow}
        detail={escalatedDetail}
        grievanceVersion={escalatedDetail.version}
        isLoading={false}
        errorMessage={null}
        onRetry={vi.fn()}
        onUpdateTask={onUpdateTask}
        onTransitionStage={onTransitionStage}
        onDecideResolutionProposal={onDecideResolution}
        onCreateResolutionProposal={vi.fn()}
        onQuickUpdateStatus={vi.fn()}
      />,
    );

    // 1. Dynamic 5-stage visual journey renders Conditional & Approval checkpoint markers
    const journey = screen.getByTestId('investigation-stage-journey');
    expect(within(journey).getAllByRole('listitem')).toHaveLength(5);
    expect(within(journey).getByText('Conditional')).toBeInTheDocument();
    expect(within(journey).getByText('Approval checkpoint')).toBeInTheDocument();

    // 2. State-aware next action shows Ready to advance & suppresses stale instruction
    expect(
      screen.getByText('Required tasks completed. Ready to advance.'),
    ).toBeInTheDocument();
    expect(
      screen.queryByText(/Complete required tasks in 'Digital Evidence/i),
    ).not.toBeInTheDocument();
    expect(
      screen.getByRole('button', { name: 'Advance to Supervisory Review Checkpoint' }),
    ).toBeEnabled();
    expect(
      screen.queryByRole('combobox', { name: /Select next workflow stage/i }),
    ).not.toBeInTheDocument();

    // 3. Escalated status stays visible & does NOT nudge Move case to In Review
    expect(screen.getByText('Escalated')).toBeInTheDocument();
    expect(
      screen.queryByRole('button', { name: /Move case to In Review/i }),
    ).not.toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Manage status/i })).toBeInTheDocument();

    // 4. Dedicated Case Resolution section & Supervisor Pending Review discovery (outside Officer tools)
    const resSection = screen.getByTestId('case-resolution-section');
    expect(
      within(resSection).getByText(
        /Pending supervisory review · Administrative Disposal/i,
      ),
    ).toBeInTheDocument();
    expect(
      within(resSection).getByRole('button', { name: /Approve resolution/i }),
    ).toBeInTheDocument();

    // Verify Officer tools no longer owns Resolution proposals (moved into Case resolution section)
    expect(
      screen.queryByRole('button', { name: /^Resolution proposals/i }),
    ).not.toBeInTheDocument();
    expect(
      within(resSection).getByRole('button', {
        name: /Open resolution proposals \(1\)/i,
      }),
    ).toBeInTheDocument();

    // 5. Meaningful task completion opens drawer instead of auto-sending generic verification text
    await user.click(screen.getByRole('button', { name: /^Complete$/i }));
    const completeDrawer = await screen.findByRole('dialog', {
      name: /Complete Investigation Task/i,
    });
    const findingsBox = within(completeDrawer).getByLabelText(
      /Investigation Findings & Notes/i,
    );
    expect(findingsBox).toHaveValue('');
    await user.type(findingsBox, 'Call trace confirmed spoofed VoIP relay ID.');
    await user.click(
      within(completeDrawer).getByRole('button', { name: /Save & Complete Task/i }),
    );
    expect(onUpdateTask).toHaveBeenCalledWith('tsk_opt_open', {
      status: 'COMPLETED',
      completion_notes: 'Call trace confirmed spoofed VoIP relay ID.',
      evidence_ids: undefined,
      expected_record_version: 1,
    });

    // 6. Investigator view (can_approve_checkpoints_and_resolutions=false) hides supervisor approval controls
    rerender(
      <CaseWorkflowWorkspacePanel
        workflow={{
          ...completedTasksWorkflow,
          can_approve_checkpoints_and_resolutions: false,
        }}
        detail={escalatedDetail}
        grievanceVersion={escalatedDetail.version}
        isLoading={false}
        errorMessage={null}
        onRetry={vi.fn()}
        onUpdateTask={onUpdateTask}
        onTransitionStage={onTransitionStage}
        onDecideResolutionProposal={onDecideResolution}
        onCreateResolutionProposal={vi.fn()}
      />,
    );
    expect(
      screen.queryByRole('button', { name: /Approve resolution/i }),
    ).not.toBeInTheDocument();
    expect(
      screen.getByRole('button', { name: /Propose resolution/i }),
    ).toBeInTheDocument();
  });

  it('resolves administrator display name overrides across IDs, prefixes, and activity descriptions', () => {
    try {
      setAdminNameOverride('DEV_FIN_FRAUD_OFFICER', 'Meera Joshi (Lead Fraud Officer)');

      expect(resolveAdministratorName('M. Joshi (Demo Financial Fraud Officer)')).toBe(
        'Meera Joshi (Lead Fraud Officer)',
      );
      expect(resolveAdministratorName('M. Joshi')).toBe(
        'Meera Joshi (Lead Fraud Officer)',
      );
      expect(
        resolveAdministratorName('Fallback Name', { personaId: 'DEV_FIN_FRAUD_OFFICER' }),
      ).toBe('Meera Joshi (Lead Fraud Officer)');
      expect(
        resolveAdministratorName('Fallback Name', {
          actorId: 'actor_dev_fin_fraud_officer',
        }),
      ).toBe('Meera Joshi (Lead Fraud Officer)');
      expect(
        rewriteAdministratorText(
          'Assigned to M. Joshi (Demo Financial Fraud Officer). Tasks initialized by M. Joshi.',
        ),
      ).toBe(
        'Assigned to Meera Joshi (Lead Fraud Officer). Tasks initialized by Meera Joshi (Lead Fraud Officer).',
      );

      resetAdminNameOverride('DEV_FIN_FRAUD_OFFICER');
      expect(resolveAdministratorName('M. Joshi (Demo Financial Fraud Officer)')).toBe(
        'M. Joshi (Demo Financial Fraud Officer)',
      );
    } finally {
      resetAdminNameOverride('DEV_FIN_FRAUD_OFFICER');
    }
  });

  it('lets users rename and reset each administrator from the LoginPage 3-dot menu', async () => {
    const user = userEvent.setup();
    const originalFetch = globalThis.fetch;
    const mockFetch = vi.fn((input: RequestInfo | URL) => {
      const url =
        typeof input === 'string'
          ? input
          : input instanceof URL
            ? input.toString()
            : input.url;
      if (url.endsWith('/api/v1/auth/me')) {
        return Promise.resolve(
          new Response(JSON.stringify({ detail: 'Not authenticated' }), {
            status: 401,
            headers: { 'Content-Type': 'application/json' },
          }),
        );
      }
      if (url.endsWith('/api/v1/auth/personas')) {
        return Promise.resolve(
          new Response(
            JSON.stringify({
              auth_mode: 'development',
              dev_warning: 'Dev personas only',
              personas: [
                {
                  persona_id: 'DEV_FIN_FRAUD_OFFICER',
                  display_name: 'M. Joshi (Demo Financial Fraud Officer)',
                  role_label: 'Financial Fraud Investigator',
                  roles: ['ROLE_OFFICER'],
                  department_id: 'DEPT-CYBER-FIN-FRAUD',
                  department_name: 'Online Financial Fraud Unit',
                  workspace_ids: ['CYBERCRIME_WORKSPACE'],
                  allowed_domains: ['CYBERCRIME'],
                  jurisdiction_scopes: ['DIST-01'],
                  sensitive_clearance: false,
                  is_active: true,
                  summary: 'Financial fraud officer.',
                  permissions: {
                    can_view_cases: true,
                    can_update_status: true,
                    can_assign_cases: false,
                    can_escalate_cases: false,
                    can_view_sensitive_fields: false,
                    can_export_masked: false,
                    can_edit_location: false,
                    can_review_location_recurrence: false,
                    can_review_duplicates: false,
                  },
                },
              ],
            }),
            { status: 200, headers: { 'Content-Type': 'application/json' } },
          ),
        );
      }
      return Promise.resolve(new Response('{}', { status: 404 }));
    });

    globalThis.fetch = mockFetch;
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });

    try {
      render(
        <QueryClientProvider client={client}>
          <MemoryRouter initialEntries={['/login']}>
            <AuthProvider>
              <LoginPage />
            </AuthProvider>
          </MemoryRouter>
        </QueryClientProvider>,
      );

      const menuBtn = await screen.findByRole('button', {
        name: /Administrator options for M\. Joshi \(Demo Financial Fraud Officer\)/i,
      });
      await user.click(menuBtn);
      await user.click(
        await screen.findByRole('menuitem', { name: /Rename administrator/i }),
      );

      const input = await screen.findByLabelText(/Administrator Display Name/i);
      await user.clear(input);
      await user.type(input, 'Meera Joshi (Lead Fraud Officer)');
      await user.click(screen.getByRole('button', { name: /Save name/i }));

      expect(
        await screen.findByRole('heading', { name: 'Meera Joshi (Lead Fraud Officer)' }),
      ).toBeInTheDocument();
      expect(
        screen.getByRole('button', {
          name: 'Sign in as Meera Joshi (Lead Fraud Officer)',
        }),
      ).toBeInTheDocument();
      expect(getAdminNameOverrides()).toEqual({
        DEV_FIN_FRAUD_OFFICER: 'Meera Joshi (Lead Fraud Officer)',
      });

      // Reset to default via 3-dot menu
      await user.click(
        screen.getByRole('button', {
          name: /Administrator options for Meera Joshi \(Lead Fraud Officer\)/i,
        }),
      );
      await user.click(
        await screen.findByRole('menuitem', { name: /Reset to default name/i }),
      );
      expect(
        await screen.findByRole('heading', {
          name: 'M. Joshi (Demo Financial Fraud Officer)',
        }),
      ).toBeInTheDocument();
    } finally {
      resetAdminNameOverride('DEV_FIN_FRAUD_OFFICER');
      globalThis.fetch = originalFetch;
    }
  });
});
