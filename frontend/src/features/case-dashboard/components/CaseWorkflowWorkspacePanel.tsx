import { useState } from 'react';
import {
  Check,
  Compass,
  FileText,
  ListChecks,
  ListPlus,
  MessageSquarePlus,
  MoreHorizontal,
  ShieldCheck,
  Users,
} from 'lucide-react';
import type {
  CaseWorkflowWorkspaceApiResponse,
  CoordinationRequestCreateApi,
  CoordinationRequestDecisionApi,
  GrievanceDetail,
  InfoRequestCreateApi,
  InvestigationNoteCreateRequestApi,
  InvestigationNoteReviseRequestApi,
  InvestigationTaskCreateRequestApi,
  InvestigationTaskUpdateRequestApi,
  RecommendationReviewRequestApi,
  ResolutionProposalCreateApi,
  ResolutionProposalDecisionApi,
  WorkflowCheckpointApprovalRequestApi,
  WorkflowStageTransitionRequestApi,
} from '@/shared/api';
import {
  EditorialDrawer,
  EditorialLine,
  EditorialNotice,
  EditorialSection,
} from '@/shared/components/editorial';
import {
  resolveAdministratorName,
  useAdminNameOverrides,
} from '@/shared/auth/administratorAliases';
import { ErrorState, LoadingSkeleton } from '@/shared/components/feedback';
import {
  Button,
  ConfirmationDialog,
  Input,
  Label,
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
  Textarea,
} from '@/shared/components/ui';
import {
  formatDepartmentLabel,
  formatStageLabel,
} from '@/shared/utils/grievance-presentation';
import { CaseAssignmentControl } from './CaseAssignmentControl';
import { CaseResolutionSection } from './CaseResolutionSection';
import { deriveWorkflowGuidance, formatHumanLabel } from './CaseWorkflowHelpers';
import type { EvidenceMetadataItem } from './evidenceContracts';

type PendingWorkflowConfirmation =
  | { kind: 'transition'; stageId: string; stageLabel: string }
  | { kind: 'checkpoint'; stageId: string; stageLabel: string }
  | { kind: 'coord'; requestId: string; decision: 'APPROVED' | 'REJECTED' }
  | {
      kind: 'resolution';
      proposalId: string;
      decision: 'APPROVED' | 'REJECTED';
      recordVersion: number;
    }
  | {
      kind: 'case_status';
      newStatus: string;
      statusLabel: string;
    }
  | {
      kind: 'cancel_task';
      taskId: string;
      taskTitle: string;
      recordVersion: number;
    }
  | null;

type ActiveWorkflowDrawer =
  | 'assign'
  | 'task'
  | 'complete_task'
  | 'status'
  | 'note'
  | 'recommendations'
  | 'coordination'
  | 'info'
  | 'resolution'
  | null;

export interface CaseWorkflowWorkspacePanelProps {
  workflow: CaseWorkflowWorkspaceApiResponse | null;
  detail?: GrievanceDetail;
  grievanceVersion: number;
  evidenceItems?: EvidenceMetadataItem[];
  isLoading: boolean;
  errorMessage: string | null;
  onRetry: () => void;
  onTransitionStage?: (payload: WorkflowStageTransitionRequestApi) => void;
  onApproveCheckpoint?: (
    stageId: string,
    payload: WorkflowCheckpointApprovalRequestApi,
  ) => void;
  onCreateTask?: (payload: InvestigationTaskCreateRequestApi) => void;
  onUpdateTask?: (taskId: string, payload: InvestigationTaskUpdateRequestApi) => void;
  onCreateNote?: (payload: InvestigationNoteCreateRequestApi) => void;
  onReviseNote?: (noteId: string, payload: InvestigationNoteReviseRequestApi) => void;
  onReviewRecommendation?: (payload: RecommendationReviewRequestApi) => void;
  onCreateCoordination?: (payload: CoordinationRequestCreateApi) => void;
  onDecideCoordination?: (
    requestId: string,
    payload: CoordinationRequestDecisionApi,
  ) => void;
  onSubmitInfoRequest?: (payload: InfoRequestCreateApi) => void;
  onCreateResolutionProposal?: (payload: ResolutionProposalCreateApi) => void;
  onDecideResolutionProposal?: (
    proposalId: string,
    payload: ResolutionProposalDecisionApi,
  ) => void;
  onQuickUpdateStatus?: (newStatus: string, transitionReason: string) => void;
  isUpdatingStatus?: boolean;
  isMutating?: boolean;
  actionFeedback?: string | null;
  actionError?: string | null;
}

export function CaseWorkflowWorkspacePanel({
  workflow,
  detail,
  grievanceVersion,
  evidenceItems = [],
  isLoading,
  errorMessage,
  onRetry,
  onTransitionStage,
  onApproveCheckpoint,
  onCreateTask,
  onUpdateTask,
  onCreateNote,
  onReviseNote,
  onReviewRecommendation,
  onCreateCoordination,
  onDecideCoordination,
  onSubmitInfoRequest,
  onCreateResolutionProposal,
  onDecideResolutionProposal,
  onQuickUpdateStatus,
  isUpdatingStatus = false,
  isMutating = false,
  actionFeedback = null,
  actionError = null,
}: CaseWorkflowWorkspacePanelProps) {
  useAdminNameOverrides();
  const [activeDrawer, setActiveDrawer] = useState<ActiveWorkflowDrawer>(null);
  const [resolutionDrawerMode, setResolutionDrawerMode] = useState<
    'list' | 'propose' | 'review' | 'outcome'
  >('list');
  const [taskScope, setTaskScope] = useState<'current' | 'all'>('current');
  const [selectedNextStageId, setSelectedNextStageId] = useState<string>('');
  const [openTaskActionsId, setOpenTaskActionsId] = useState<string | null>(null);
  const [pendingConfirm, setPendingConfirm] = useState<PendingWorkflowConfirmation>(null);
  const [confirmRationale, setConfirmRationale] = useState('');
  const [confirmValidationError, setConfirmValidationError] = useState<string | null>(
    null,
  );

  // Task completion drawer state (allows meaningful officer findings rather than generic filler)
  const [completingTask, setCompletingTask] = useState<{
    taskId: string;
    title: string;
    recordVersion: number;
  } | null>(null);
  const [completionNotes, setCompletionNotes] = useState('');
  const [completionEvidenceIds, setCompletionEvidenceIds] = useState<string[]>([]);

  // Status management drawer state
  const [statusTarget, setStatusTarget] = useState('');
  const [statusReason, setStatusReason] = useState('');

  const [taskTitle, setTaskTitle] = useState('');
  const [taskDescription, setTaskDescription] = useState('');
  const [taskRequired, setTaskRequired] = useState(false);

  const [noteType, setNoteType] =
    useState<InvestigationNoteCreateRequestApi['note_type']>('OBSERVATION');
  const [noteVisibility, setNoteVisibility] =
    useState<InvestigationNoteCreateRequestApi['visibility']>('INTERNAL_ONLY');
  const [noteBody, setNoteBody] = useState('');

  const [reviseTargetId, setReviseTargetId] = useState<string | null>(null);
  const [reviseAddendum, setReviseAddendum] = useState('');

  const [recDecisionNoteByKey, setRecDecisionNoteByKey] = useState<
    Record<string, string>
  >({});

  const [coordType, setCoordType] = useState<
    CoordinationRequestCreateApi['request_type']
  >('INTERDEPARTMENTAL_COORDINATION');
  const [coordTargetDept, setCoordTargetDept] = useState('');
  const [coordReason, setCoordReason] = useState('');

  const [infoRequestedItems, setInfoRequestedItems] = useState('');
  const [infoReason, setInfoReason] = useState('');

  const [resOutcome, setResOutcome] = useState<
    ResolutionProposalCreateApi['outcome_category']
  >('SUBSTANTIVE_RESOLUTION');
  const [resFindings, setResFindings] = useState('');
  const [resActionTaken, setResActionTaken] = useState('');
  const [resEvidenceIds, setResEvidenceIds] = useState<string[]>([]);

  if (isLoading && !workflow) {
    return <LoadingSkeleton lines={5} label="Loading investigation workflow" />;
  }

  if (errorMessage && !workflow) {
    return (
      <ErrorState
        title="Unable to load investigation workflow"
        description={errorMessage}
        onRetry={onRetry}
      />
    );
  }

  if (!workflow) {
    return null;
  }

  const canMutate = workflow.can_mutate_workflow;
  const canSupervise = workflow.can_approve_checkpoints_and_resolutions;
  const stages = [...(workflow.stages ?? [])].sort((a, b) => a.order - b.order);
  const tasks = workflow.tasks ?? [];
  const notes = workflow.notes ?? [];
  const recommendations = workflow.recommendations ?? [];
  const coordRequests = workflow.coordination_requests ?? [];
  const resolutionProposals = workflow.resolution_proposals ?? [];

  const activeStages = stages.filter((s) => s.is_active_condition);
  const completedStagesCount = activeStages.filter((s) => s.is_completed).length;
  const currentStage = stages.find((s) => s.is_current);
  const currentStageLabel =
    currentStage?.label ?? formatStageLabel(workflow.current_stage_id);
  const allowedNextStages = currentStage?.allowed_next_stages ?? [];
  const stageLabelById = new Map(stages.map((s) => [s.stage_id, s.label]));
  const evidenceNameById = new Map(
    evidenceItems.map((e) => [e.evidence_id, e.original_display_filename]),
  );

  const openTasks = tasks.filter(
    (t) => t.status === 'PENDING' || t.status === 'IN_PROGRESS',
  );
  const currentStageTasks = tasks.filter(
    (t) => t.workflow_stage_id === workflow.current_stage_id,
  );
  const currentStageCompletedCount = currentStageTasks.filter(
    (t) => t.status === 'COMPLETED',
  ).length;
  const currentStageOpenCount = currentStageTasks.filter(
    (t) => t.status === 'PENDING' || t.status === 'IN_PROGRESS',
  ).length;
  const currentStageTaskPct =
    currentStageTasks.length > 0
      ? Math.round((currentStageCompletedCount / currentStageTasks.length) * 100)
      : 100;

  const visibleTasks = taskScope === 'current' ? currentStageTasks : tasks;
  const effectiveNextStageId =
    selectedNextStageId && allowedNextStages.includes(selectedNextStageId)
      ? selectedNextStageId
      : (allowedNextStages[0] ?? '');

  const guidance = deriveWorkflowGuidance(workflow, detail);
  const checkpointBlocking = Boolean(
    currentStage?.requires_approval && !currentStage.checkpoint_approved,
  );

  const pendingRecsCount = recommendations.filter((r) => !r.review_decision).length;
  const openCoordCount = coordRequests.filter((r) => r.status === 'OPEN').length;
  const infoDraftsCount = notes.filter(
    (n) => n.visibility === 'CITIZEN_PREPARED_DRAFT',
  ).length;
  const proposedResCount = resolutionProposals.filter(
    (r) => r.status === 'PROPOSED',
  ).length;
  const approvedResCount = resolutionProposals.filter(
    (r) => r.status === 'APPROVED',
  ).length;

  const allowedNextStatuses = detail?.allowed_next_statuses ?? [];
  const canManageStatus = Boolean(
    detail?.can_current_user_mutate &&
    allowedNextStatuses.length > 0 &&
    onQuickUpdateStatus,
  );

  function openConfirmation(
    next: NonNullable<PendingWorkflowConfirmation>,
    initialRationale = '',
  ) {
    setConfirmValidationError(null);
    setConfirmRationale(initialRationale);
    setPendingConfirm(next);
  }

  function openResolutionDrawer(mode: 'list' | 'propose' | 'review' | 'outcome') {
    setResolutionDrawerMode(mode);
    setActiveDrawer('resolution');
  }

  function handleExecuteConfirm() {
    if (!pendingConfirm) return;
    const trimmed = confirmRationale.trim();
    const minLen =
      pendingConfirm.kind === 'case_status' || pendingConfirm.kind === 'cancel_task'
        ? 5
        : 10;
    if (trimmed.length < minLen) {
      setConfirmValidationError(
        `Provide an officer rationale of at least ${String(minLen)} characters.`,
      );
      return;
    }

    if (pendingConfirm.kind === 'transition' && onTransitionStage && workflow) {
      onTransitionStage({
        target_stage_id: pendingConfirm.stageId,
        reason: trimmed,
        expected_record_version: workflow.record_version,
      });
    } else if (pendingConfirm.kind === 'checkpoint' && onApproveCheckpoint && workflow) {
      onApproveCheckpoint(pendingConfirm.stageId, {
        reason: trimmed,
        expected_record_version: workflow.record_version,
      });
    } else if (pendingConfirm.kind === 'coord' && onDecideCoordination) {
      const targetReq = coordRequests.find(
        (r) => r.request_id === pendingConfirm.requestId,
      );
      if (targetReq) {
        onDecideCoordination(pendingConfirm.requestId, {
          decision: pendingConfirm.decision,
          decision_note: trimmed,
          expected_record_version: targetReq.record_version,
        });
      }
    } else if (pendingConfirm.kind === 'resolution' && onDecideResolutionProposal) {
      onDecideResolutionProposal(pendingConfirm.proposalId, {
        decision: pendingConfirm.decision,
        review_note: trimmed,
        expected_record_version: pendingConfirm.recordVersion,
        expected_grievance_version: grievanceVersion,
      });
    } else if (pendingConfirm.kind === 'case_status' && onQuickUpdateStatus) {
      onQuickUpdateStatus(pendingConfirm.newStatus, trimmed);
    } else if (pendingConfirm.kind === 'cancel_task' && onUpdateTask) {
      onUpdateTask(pendingConfirm.taskId, {
        status: 'CANCELLED',
        cancelled_reason: trimmed,
        expected_record_version: pendingConfirm.recordVersion,
      });
    }

    setConfirmValidationError(null);
    setConfirmRationale('');
    setPendingConfirm(null);
  }

  return (
    <div className="space-y-3" data-testid="case-workflow-workspace">
      {actionFeedback ? (
        <EditorialNotice tone="success" title="Investigation updated">
          {actionFeedback}
        </EditorialNotice>
      ) : null}

      {actionError ? (
        <EditorialNotice tone="critical" title="Investigation update failed">
          {actionError}
        </EditorialNotice>
      ) : null}

      {/* Top Supervisor Priority Notice when pending proposal awaits review */}
      {canSupervise && proposedResCount > 0 ? (
        <EditorialNotice
          tone="warning"
          title={`${String(proposedResCount)} pending resolution proposal${
            proposedResCount === 1 ? '' : 's'
          } awaiting your review`}
        >
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span>
              An investigator submitted a resolution outcome requiring supervisory
              decision.
            </span>
            <Button
              size="sm"
              variant="primary"
              onClick={() => {
                openResolutionDrawer('review');
              }}
            >
              Review resolution
            </Button>
          </div>
        </EditorialNotice>
      ) : null}

      {/* 1. Investigation Journey + State-Aware Guidance + Current-Stage Checklist */}
      <EditorialSection
        title="Investigation journey"
        description={`Stages: ${String(completedStagesCount)} of ${String(
          activeStages.length,
        )} completed · Current stage tasks: ${String(
          currentStageCompletedCount,
        )} of ${String(currentStageTasks.length)} completed`}
      >
        <div className="space-y-5">
          {workflow.workflow_provenance === 'DEMONSTRATION' ? (
            <p className="rounded-[var(--cipher-radius-sm)] bg-[var(--cipher-notice-bg)] px-3.5 py-2 text-xs text-[var(--cipher-notice-text)]">
              Demonstration workflow — follow verified departmental procedures before
              operational sign-off.
            </p>
          ) : null}

          {/* Dynamic Stage Progression Indicator (handles 3, 5, or any N configured active stages) */}
          <ol
            aria-label="Investigation stage progression"
            data-testid="investigation-stage-journey"
            className="grid grid-cols-1 gap-2 sm:grid-cols-2 lg:grid-cols-5"
          >
            {activeStages.map((stage) => {
              const isDone = stage.is_completed;
              const isCurrent = stage.is_current;
              const isConditional = !stage.required;
              const stageTaskList = tasks.filter(
                (t) => t.workflow_stage_id === stage.stage_id,
              );
              const stageTaskDone = stageTaskList.filter(
                (t) => t.status === 'COMPLETED',
              ).length;

              return (
                <li
                  key={stage.stage_id}
                  aria-current={isCurrent ? 'step' : undefined}
                  className={`min-w-0 rounded-[var(--cipher-radius-sm)] border px-3 py-2.5 text-xs ${
                    isCurrent
                      ? 'border-[var(--cipher-brass)] bg-[var(--cipher-brass-soft)]'
                      : isDone
                        ? 'border-[var(--cipher-success-border)] bg-[var(--cipher-success-bg)]'
                        : 'border-[var(--cipher-editorial-line)] bg-[var(--cipher-bg)]'
                  }`}
                >
                  <div className="flex items-start gap-2">
                    <span
                      aria-hidden="true"
                      className={`mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center rounded-full text-[11px] font-semibold ${
                        isDone
                          ? 'bg-[var(--cipher-success)] text-[var(--cipher-text-inverse)]'
                          : isCurrent
                            ? 'bg-[var(--cipher-rail-bg)] text-[var(--cipher-rail-active-icon)]'
                            : 'border border-[var(--cipher-editorial-line)] bg-[var(--cipher-surface)] text-[var(--cipher-text-muted)]'
                      }`}
                    >
                      {isDone ? <Check className="h-3 w-3" /> : String(stage.order)}
                    </span>
                    <div className="min-w-0 space-y-0.5">
                      <p
                        className={`leading-snug ${
                          isCurrent
                            ? 'font-semibold text-[var(--cipher-text-primary)]'
                            : 'font-medium text-[var(--cipher-text-primary)]'
                        }`}
                      >
                        {stage.label}
                      </p>
                      <p className="text-[11px] text-[var(--cipher-text-secondary)]">
                        {isDone ? 'Completed' : isCurrent ? 'Current' : 'Pending'}
                        {stageTaskList.length > 0
                          ? ` · ${String(stageTaskDone)}/${String(stageTaskList.length)} tasks`
                          : ''}
                      </p>
                      {isConditional || stage.requires_approval ? (
                        <p className="flex flex-wrap items-center gap-1.5 text-[11px] text-[var(--cipher-text-muted)]">
                          {isConditional ? <span>Conditional</span> : null}
                          {stage.requires_approval ? (
                            <span className="inline-flex items-center gap-0.5">
                              <ShieldCheck className="h-3 w-3" aria-hidden="true" />
                              {stage.checkpoint_approved
                                ? 'Checkpoint approved'
                                : 'Approval checkpoint'}
                            </span>
                          ) : null}
                        </p>
                      ) : null}
                    </div>
                  </div>
                </li>
              );
            })}
          </ol>

          {/* State-Aware Next Action + Separate Case Status Bar */}
          <div className="cipher-editorial-next space-y-3">
            <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
              <div className="min-w-0 space-y-1">
                <p className="text-xs font-semibold text-[var(--cipher-brass-link)]">
                  Next action · {currentStageLabel}
                </p>
                <p className="text-sm font-semibold text-[var(--cipher-text-primary)]">
                  {guidance.headline}
                </p>
                <p className="text-xs text-[var(--cipher-text-secondary)]">
                  {guidance.detailText}
                </p>
              </div>

              <div className="flex shrink-0 flex-wrap items-center gap-2">
                {checkpointBlocking &&
                canSupervise &&
                onApproveCheckpoint &&
                currentStage ? (
                  <Button
                    size="sm"
                    variant="primary"
                    disabled={isMutating}
                    onClick={() => {
                      openConfirmation({
                        kind: 'checkpoint',
                        stageId: currentStage.stage_id,
                        stageLabel: currentStage.label,
                      });
                    }}
                  >
                    Approve checkpoint
                  </Button>
                ) : null}

                {allowedNextStages.length > 0 && onTransitionStage ? (
                  allowedNextStages.length === 1 ? (
                    allowedNextStages.map((nextStageId) => {
                      const nextLabel =
                        stageLabelById.get(nextStageId) ?? formatStageLabel(nextStageId);
                      return (
                        <Button
                          key={nextStageId}
                          size="sm"
                          variant="primary"
                          disabled={isMutating || Boolean(guidance.blockedReason)}
                          onClick={() => {
                            openConfirmation({
                              kind: 'transition',
                              stageId: nextStageId,
                              stageLabel: nextLabel,
                            });
                          }}
                        >
                          Advance to {nextLabel}
                        </Button>
                      );
                    })
                  ) : (
                    <>
                      <Select
                        value={effectiveNextStageId}
                        onValueChange={setSelectedNextStageId}
                      >
                        <SelectTrigger
                          aria-label="Select next workflow stage"
                          className="h-8 min-w-[180px] text-xs"
                        >
                          <SelectValue placeholder="Choose stage" />
                        </SelectTrigger>
                        <SelectContent>
                          {allowedNextStages.map((nextStageId) => (
                            <SelectItem key={nextStageId} value={nextStageId}>
                              {stageLabelById.get(nextStageId) ??
                                formatStageLabel(nextStageId)}
                            </SelectItem>
                          ))}
                        </SelectContent>
                      </Select>
                      <Button
                        size="sm"
                        variant="primary"
                        disabled={
                          isMutating ||
                          Boolean(guidance.blockedReason) ||
                          !effectiveNextStageId
                        }
                        onClick={() => {
                          if (!effectiveNextStageId) return;
                          const nextLabel =
                            stageLabelById.get(effectiveNextStageId) ??
                            formatStageLabel(effectiveNextStageId);
                          openConfirmation({
                            kind: 'transition',
                            stageId: effectiveNextStageId,
                            stageLabel: nextLabel,
                          });
                        }}
                      >
                        Advance stage
                      </Button>
                    </>
                  )
                ) : null}

                {allowedNextStages.length === 0 && guidance.readyForResolution ? (
                  proposedResCount > 0 && canSupervise && onDecideResolutionProposal ? (
                    <Button
                      size="sm"
                      variant="primary"
                      onClick={() => {
                        openResolutionDrawer('review');
                      }}
                    >
                      Review resolution
                    </Button>
                  ) : canMutate && onCreateResolutionProposal ? (
                    <Button
                      size="sm"
                      variant="primary"
                      onClick={() => {
                        openResolutionDrawer('propose');
                      }}
                    >
                      Propose resolution
                    </Button>
                  ) : null
                ) : null}
              </div>
            </div>

            {/* Case status and investigation stage kept distinct — no Escalated->In Review nudge */}
            {detail ? (
              <div className="flex flex-wrap items-center justify-between gap-2 border-t border-[var(--cipher-notice-border)] pt-2.5 text-xs text-[var(--cipher-text-secondary)]">
                <span>
                  Case status:{' '}
                  <strong className="font-semibold text-[var(--cipher-text-primary)]">
                    {formatHumanLabel(detail.status)}
                  </strong>{' '}
                  · Stage:{' '}
                  <strong className="font-semibold text-[var(--cipher-text-primary)]">
                    {currentStageLabel}
                  </strong>{' '}
                  (managed separately)
                </span>
                {canManageStatus ? (
                  <Button
                    size="sm"
                    variant="outline"
                    disabled={isUpdatingStatus}
                    onClick={() => {
                      setStatusTarget('');
                      setStatusReason('');
                      setActiveDrawer('status');
                    }}
                  >
                    Manage status
                  </Button>
                ) : null}
              </div>
            ) : null}
          </div>

          {/* Current-Stage Checklist (Primary Working Area) */}
          <div
            id="wf-task-checklist"
            className="space-y-3 border-t border-[var(--cipher-editorial-line)] pt-4"
          >
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="space-y-0.5">
                <h3 className="text-sm font-semibold text-[var(--cipher-text-primary)]">
                  Current-stage checklist
                </h3>
                <p className="text-xs text-[var(--cipher-text-muted)]">
                  {taskScope === 'current'
                    ? `${currentStageLabel} · ${String(currentStageCompletedCount)} of ${String(
                        currentStageTasks.length,
                      )} completed · ${String(currentStageOpenCount)} outstanding`
                    : `All stages · ${String(
                        tasks.filter((t) => t.status === 'COMPLETED').length,
                      )} of ${String(tasks.length)} completed · ${String(
                        openTasks.length,
                      )} outstanding`}
                </p>
              </div>
              {tasks.length > 0 ? (
                <div
                  className="inline-flex items-center rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-editorial-line)] bg-[var(--cipher-bg)] p-0.5 text-xs"
                  role="group"
                  aria-label="Filter investigation tasks by stage"
                >
                  <button
                    type="button"
                    aria-pressed={taskScope === 'current'}
                    onClick={() => {
                      setTaskScope('current');
                    }}
                    className={`cursor-pointer rounded-[var(--cipher-radius-xs)] px-2.5 py-1 font-medium transition-colors ${
                      taskScope === 'current'
                        ? 'bg-[var(--cipher-surface)] text-[var(--cipher-text-primary)] shadow-[var(--cipher-shadow-sm)]'
                        : 'text-[var(--cipher-text-muted)] hover:text-[var(--cipher-text-primary)]'
                    }`}
                  >
                    Current stage ({String(currentStageTasks.length)})
                  </button>
                  <button
                    type="button"
                    aria-pressed={taskScope === 'all'}
                    onClick={() => {
                      setTaskScope('all');
                    }}
                    className={`cursor-pointer rounded-[var(--cipher-radius-xs)] px-2.5 py-1 font-medium transition-colors ${
                      taskScope === 'all'
                        ? 'bg-[var(--cipher-surface)] text-[var(--cipher-text-primary)] shadow-[var(--cipher-shadow-sm)]'
                        : 'text-[var(--cipher-text-muted)] hover:text-[var(--cipher-text-primary)]'
                    }`}
                  >
                    All tasks ({String(tasks.length)})
                  </button>
                </div>
              ) : null}
            </div>

            {currentStageTasks.length > 0 ? (
              <div
                className="cipher-editorial-bar"
                role="progressbar"
                aria-label="Current-stage task completion"
                aria-valuenow={currentStageTaskPct}
                aria-valuemin={0}
                aria-valuemax={100}
              >
                <i style={{ width: `${String(currentStageTaskPct)}%` }} />
              </div>
            ) : null}

            {tasks.length === 0 ? (
              <p className="text-sm text-[var(--cipher-text-muted)]">
                No tasks have been created for this investigation yet.
              </p>
            ) : visibleTasks.length === 0 ? (
              <div className="flex flex-wrap items-center justify-between gap-2 rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-editorial-line)] bg-[var(--cipher-bg)] px-3.5 py-2.5 text-xs text-[var(--cipher-text-secondary)]">
                <span>No open or completed tasks assigned to {currentStageLabel}.</span>
                <button
                  type="button"
                  onClick={() => {
                    setTaskScope('all');
                  }}
                  className="cursor-pointer font-medium text-[var(--cipher-brass-link)] underline underline-offset-3"
                >
                  View all {String(tasks.length)} tasks
                </button>
              </div>
            ) : (
              <div className="divide-y divide-[var(--cipher-editorial-line)]">
                {visibleTasks.map((task) => {
                  const isOpen =
                    task.status === 'PENDING' || task.status === 'IN_PROGRESS';
                  const stageName =
                    stageLabelById.get(task.workflow_stage_id) ??
                    formatStageLabel(task.workflow_stage_id);
                  const conciseState =
                    task.status === 'COMPLETED'
                      ? 'Completed'
                      : task.status === 'CANCELLED'
                        ? 'Cancelled'
                        : task.is_required
                          ? `${formatHumanLabel(task.status)} · Required`
                          : formatHumanLabel(task.status);
                  const isBoilerplateDesc =
                    task.description.trim() === `Required stage task for ${stageName}.`;
                  const showDescription =
                    Boolean(task.description && !isBoilerplateDesc) ||
                    taskScope === 'all';
                  const menuOpen = openTaskActionsId === task.task_id;
                  return (
                    <div
                      key={task.task_id}
                      className="flex flex-col gap-2 py-3 first:pt-0 last:pb-0 sm:flex-row sm:items-start sm:justify-between"
                    >
                      <div className="min-w-0 space-y-0.5">
                        <div className="flex flex-wrap items-baseline gap-2">
                          <span className="text-sm font-medium text-[var(--cipher-text-primary)]">
                            {task.title}
                          </span>
                          <span
                            className={`text-xs font-medium ${
                              task.status === 'COMPLETED'
                                ? 'text-[var(--cipher-success)]'
                                : task.is_required && isOpen
                                  ? 'text-[var(--cipher-notice-text)]'
                                  : 'text-[var(--cipher-text-muted)]'
                            }`}
                          >
                            {conciseState}
                          </span>
                        </div>
                        {showDescription ? (
                          <p className="text-xs text-[var(--cipher-text-secondary)]">
                            {taskScope === 'all' ? stageName : ''}
                            {taskScope === 'all' && task.description && !isBoilerplateDesc
                              ? ' — '
                              : ''}
                            {!isBoilerplateDesc ? task.description : ''}
                          </p>
                        ) : null}
                        {task.completion_notes ? (
                          <p className="text-xs text-[var(--cipher-text-secondary)]">
                            Outcome: {task.completion_notes}
                          </p>
                        ) : null}
                        {task.cancelled_reason ? (
                          <p className="text-xs text-[var(--cipher-text-muted)]">
                            Cancelled: {task.cancelled_reason}
                          </p>
                        ) : null}
                      </div>

                      {canMutate && onUpdateTask && isOpen ? (
                        <div className="relative flex shrink-0 items-center gap-1.5">
                          <Button
                            size="sm"
                            variant="primary"
                            disabled={isMutating}
                            onClick={() => {
                              setOpenTaskActionsId(null);
                              setCompletingTask({
                                taskId: task.task_id,
                                title: task.title,
                                recordVersion: task.record_version,
                              });
                              setCompletionNotes('');
                              setCompletionEvidenceIds([]);
                              setActiveDrawer('complete_task');
                            }}
                          >
                            Complete
                          </Button>
                          <Button
                            size="sm"
                            variant="ghost"
                            aria-label={`More actions for ${task.title}`}
                            aria-expanded={menuOpen}
                            disabled={isMutating}
                            onClick={() => {
                              setOpenTaskActionsId(menuOpen ? null : task.task_id);
                            }}
                          >
                            <MoreHorizontal className="h-3.5 w-3.5" aria-hidden="true" />
                          </Button>
                          {menuOpen ? (
                            <div className="flex items-center gap-1 rounded-[var(--cipher-radius-xs)] border border-[var(--cipher-border-strong)] bg-[var(--cipher-surface)] p-1 shadow-[var(--cipher-shadow-sm)]">
                              <Button
                                size="sm"
                                variant="ghost"
                                disabled={isMutating}
                                onClick={() => {
                                  setOpenTaskActionsId(null);
                                  openConfirmation({
                                    kind: 'cancel_task',
                                    taskId: task.task_id,
                                    taskTitle: task.title,
                                    recordVersion: task.record_version,
                                  });
                                }}
                              >
                                Cancel task
                              </Button>
                            </div>
                          ) : null}
                        </div>
                      ) : null}
                    </div>
                  );
                })}
              </div>
            )}
          </div>

          {/* Full Stage Sequence & Future Requirements Disclosure */}
          <details className="rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-editorial-line)] bg-[var(--cipher-bg)] px-3.5 py-2.5 text-xs">
            <summary className="cursor-pointer select-none font-medium text-[var(--cipher-text-primary)]">
              Stage sequence &amp; requirements ({String(activeStages.length)} stages)
            </summary>
            <ol className="mt-3 space-y-2.5">
              {activeStages.map((stage) => {
                const isDone = stage.is_completed;
                const isCurrent = stage.is_current;
                const stageTasks = tasks.filter(
                  (t) => t.workflow_stage_id === stage.stage_id,
                );
                const stageOpenRequired = stageTasks.filter(
                  (t) =>
                    t.is_required &&
                    (t.status === 'PENDING' || t.status === 'IN_PROGRESS'),
                );
                const stateNote = isDone
                  ? 'Completed'
                  : isCurrent
                    ? stage.requires_approval && !stage.checkpoint_approved
                      ? 'Current stage · Supervisory approval required'
                      : 'Current stage'
                    : stageOpenRequired.length > 0
                      ? `Pending · ${String(stageOpenRequired.length)} required task${
                          stageOpenRequired.length === 1 ? '' : 's'
                        }`
                      : 'Pending';

                return (
                  <li
                    key={stage.stage_id}
                    className="flex flex-col gap-2 py-1 sm:flex-row sm:items-center sm:justify-between"
                  >
                    <div className="flex items-start gap-3">
                      <span
                        aria-hidden="true"
                        className={`flex h-6 w-6 shrink-0 items-center justify-center rounded-full text-[11px] font-semibold ${
                          isDone
                            ? 'bg-[var(--cipher-success-bg)] text-[var(--cipher-success)]'
                            : isCurrent
                              ? 'bg-[var(--cipher-rail-bg)] text-[var(--cipher-rail-active-icon)]'
                              : 'bg-[var(--cipher-surface)] text-[var(--cipher-text-muted)]'
                        }`}
                      >
                        {isDone ? <Check className="h-3 w-3" /> : String(stage.order)}
                      </span>
                      <div className="min-w-0">
                        <p
                          className={`text-xs ${
                            isCurrent
                              ? 'font-semibold text-[var(--cipher-text-primary)]'
                              : 'font-medium text-[var(--cipher-text-primary)]'
                          }`}
                        >
                          {stage.label}
                          {!stage.required ? ' (Conditional)' : ''}
                        </p>
                        <p className="text-[11px] text-[var(--cipher-text-muted)]">
                          {stateNote}
                          {stage.requires_approval && stage.checkpoint_approved
                            ? ' · Checkpoint approved'
                            : ''}
                        </p>
                      </div>
                    </div>

                    {stage.requires_approval &&
                    !stage.checkpoint_approved &&
                    canSupervise &&
                    onApproveCheckpoint ? (
                      <Button
                        size="sm"
                        variant="secondary"
                        disabled={isMutating}
                        onClick={() => {
                          openConfirmation({
                            kind: 'checkpoint',
                            stageId: stage.stage_id,
                            stageLabel: stage.label,
                          });
                        }}
                      >
                        Approve checkpoint
                      </Button>
                    ) : null}
                  </li>
                );
              })}
            </ol>
          </details>
        </div>
      </EditorialSection>

      {/* 2. Dedicated Case Resolution Section (Separated from Officer tools) */}
      <CaseResolutionSection
        workflow={workflow}
        detail={detail}
        isMutating={isMutating}
        onOpenDrawer={openResolutionDrawer}
        onDecideProposal={
          onDecideResolutionProposal
            ? (proposalId, decision, recordVersion) => {
                openConfirmation({
                  kind: 'resolution',
                  proposalId,
                  decision,
                  recordVersion,
                });
              }
            : undefined
        }
        onOpenManageStatus={
          canManageStatus
            ? () => {
                setStatusTarget('');
                setStatusReason('');
                setActiveDrawer('status');
              }
            : undefined
        }
      />

      {/* 3. Compact Secondary Officer Tools */}
      <EditorialSection
        title="Officer tools"
        description={`${
          detail?.assigned_officer_name
            ? `Assigned: ${resolveAdministratorName(detail.assigned_officer_name, {
                actorId: detail.assigned_officer_id,
              })}`
            : 'Unassigned'
        } · Supporting records, coordination, guidance, and task controls.`}
      >
        <div className="flex flex-wrap items-center gap-2">
          {onCreateNote ? (
            <Button
              size="sm"
              variant="outline"
              onClick={() => {
                setActiveDrawer('note');
              }}
            >
              <FileText className="h-3.5 w-3.5" aria-hidden="true" />
              Officer notes ({String(notes.length)})
            </Button>
          ) : null}

          {detail || onCreateCoordination ? (
            <Button
              size="sm"
              variant="outline"
              onClick={() => {
                setActiveDrawer(detail ? 'assign' : 'coordination');
              }}
            >
              <Users className="h-3.5 w-3.5" aria-hidden="true" />
              Assignment &amp; coordination
              {openCoordCount > 0 ? ` (${String(openCoordCount)} open)` : ''}
            </Button>
          ) : null}

          <Button
            size="sm"
            variant="outline"
            onClick={() => {
              setActiveDrawer('recommendations');
            }}
          >
            <Compass className="h-3.5 w-3.5" aria-hidden="true" />
            Guidance ({String(recommendations.length)})
            {pendingRecsCount > 0 ? ` · ${String(pendingRecsCount)} pending` : ''}
          </Button>

          {canMutate && onSubmitInfoRequest ? (
            <Button
              size="sm"
              variant="outline"
              onClick={() => {
                setActiveDrawer('info');
              }}
            >
              <MessageSquarePlus className="h-3.5 w-3.5" aria-hidden="true" />
              Request info{infoDraftsCount > 0 ? ` (${String(infoDraftsCount)})` : ''}
            </Button>
          ) : null}

          {canMutate && onCreateTask ? (
            <Button
              size="sm"
              variant="outline"
              onClick={() => {
                setActiveDrawer('task');
              }}
            >
              <ListPlus className="h-3.5 w-3.5" aria-hidden="true" />
              Add task
            </Button>
          ) : null}

          {tasks.length > 0 ? (
            <Button
              size="sm"
              variant="outline"
              onClick={() => {
                setTaskScope('all');
                const checklist = document.getElementById('wf-task-checklist');
                if (checklist && typeof checklist.scrollIntoView === 'function') {
                  checklist.scrollIntoView({ behavior: 'smooth', block: 'start' });
                }
              }}
            >
              <ListChecks className="h-3.5 w-3.5" aria-hidden="true" />
              All tasks ({String(tasks.length)})
            </Button>
          ) : null}
        </div>
      </EditorialSection>

      {/* Drawer: Complete Investigation Task (meaningful findings, no generic filler) */}
      <EditorialDrawer
        open={activeDrawer === 'complete_task' && completingTask !== null}
        onOpenChange={(open) => {
          if (!open) {
            setActiveDrawer(null);
            setCompletingTask(null);
          }
        }}
        title="Complete Investigation Task"
        description={
          completingTask
            ? `${completingTask.title} · ${currentStageLabel}`
            : currentStageLabel
        }
      >
        {completingTask && onUpdateTask ? (
          <div className="space-y-4 text-sm">
            <div className="space-y-1.5">
              <Label htmlFor="wf-complete-notes">
                Investigation Findings &amp; Notes
              </Label>
              <Textarea
                id="wf-complete-notes"
                rows={4}
                value={completionNotes}
                onChange={(e) => {
                  setCompletionNotes(e.target.value);
                }}
                placeholder="Record verified findings, account references, or actions completed (optional)..."
              />
            </div>

            {evidenceItems.length > 0 ? (
              <div className="space-y-2">
                <p className="text-xs font-medium text-[var(--cipher-text-primary)]">
                  Link supporting evidence (optional)
                </p>
                <div className="max-h-40 space-y-1.5 overflow-y-auto rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-editorial-line)] bg-[var(--cipher-bg)] p-2.5 text-xs">
                  {evidenceItems.map((ev) => {
                    const checked = completionEvidenceIds.includes(ev.evidence_id);
                    return (
                      <label
                        key={ev.evidence_id}
                        className="flex cursor-pointer items-center gap-2 text-[var(--cipher-text-primary)]"
                      >
                        <input
                          type="checkbox"
                          checked={checked}
                          onChange={(e) => {
                            setCompletionEvidenceIds((prev) =>
                              e.target.checked
                                ? [...prev, ev.evidence_id]
                                : prev.filter((id) => id !== ev.evidence_id),
                            );
                          }}
                        />
                        <span className="truncate">{ev.original_display_filename}</span>
                      </label>
                    );
                  })}
                </div>
              </div>
            ) : null}

            <div className="flex flex-wrap gap-2">
              <Button
                size="sm"
                variant="primary"
                disabled={isMutating}
                onClick={() => {
                  const trimmedNotes = completionNotes.trim();
                  onUpdateTask(completingTask.taskId, {
                    status: 'COMPLETED',
                    completion_notes: trimmedNotes.length > 0 ? trimmedNotes : undefined,
                    evidence_ids:
                      completionEvidenceIds.length > 0
                        ? completionEvidenceIds
                        : undefined,
                    expected_record_version: completingTask.recordVersion,
                  });
                  setCompletingTask(null);
                  setCompletionNotes('');
                  setCompletionEvidenceIds([]);
                  setActiveDrawer(null);
                }}
              >
                Save &amp; Complete Task
              </Button>
              <Button
                size="sm"
                variant="ghost"
                onClick={() => {
                  setActiveDrawer(null);
                  setCompletingTask(null);
                }}
              >
                Cancel
              </Button>
            </div>
          </div>
        ) : null}
      </EditorialDrawer>

      {/* Drawer: Manage Case Status (keeps status separate from workflow progression) */}
      <EditorialDrawer
        open={activeDrawer === 'status' && Boolean(detail)}
        onOpenChange={(open) => {
          if (!open) setActiveDrawer(null);
        }}
        title="Manage Case Status"
        description={
          detail
            ? `${detail.case_reference} · Current status: ${formatHumanLabel(detail.status)}`
            : undefined
        }
      >
        {detail && onQuickUpdateStatus ? (
          <div className="space-y-4 text-sm">
            <EditorialNotice tone="info" title="Independent lifecycle tracking">
              {detail.status === 'ESCALATED'
                ? 'This case is currently Escalated. Completing workflow tasks does not clear escalation status unless an authorized officer explicitly transitions it.'
                : 'Case status and investigation workflow stage operate independently. Changes require a recorded justification and audit entry.'}
            </EditorialNotice>

            <div className="space-y-1.5">
              <Label htmlFor="wf-manage-status-select">Target Case Status</Label>
              <Select value={statusTarget} onValueChange={setStatusTarget}>
                <SelectTrigger
                  id="wf-manage-status-select"
                  aria-label="Target Case Status"
                >
                  <SelectValue placeholder="Choose target status" />
                </SelectTrigger>
                <SelectContent>
                  {allowedNextStatuses.map((statusOption) => (
                    <SelectItem key={statusOption} value={statusOption}>
                      {formatHumanLabel(statusOption)}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="wf-manage-status-reason">
                Officer Justification (Min 5 chars)
              </Label>
              <Textarea
                id="wf-manage-status-reason"
                rows={3}
                value={statusReason}
                onChange={(e) => {
                  setStatusReason(e.target.value);
                }}
                placeholder="Document verified basis for updating case status..."
              />
            </div>

            <Button
              size="sm"
              variant="primary"
              disabled={
                isUpdatingStatus || !statusTarget || statusReason.trim().length < 5
              }
              onClick={() => {
                const chosenStatus = statusTarget;
                const rationale = statusReason.trim();
                setActiveDrawer(null);
                openConfirmation(
                  {
                    kind: 'case_status',
                    newStatus: chosenStatus,
                    statusLabel: formatHumanLabel(chosenStatus),
                  },
                  rationale,
                );
              }}
            >
              Review &amp; Confirm Status Change
            </Button>
          </div>
        ) : null}
      </EditorialDrawer>

      {/* Drawer: Assignment & Coordination */}
      <EditorialDrawer
        open={activeDrawer === 'assign' || activeDrawer === 'coordination'}
        onOpenChange={(open) => {
          if (!open) setActiveDrawer(null);
        }}
        title="Assignment & Coordination"
        description={
          detail
            ? `${detail.case_reference} · ${formatDepartmentLabel(detail.department_id)}`
            : undefined
        }
      >
        <div className="space-y-6 text-sm">
          {detail ? (
            <div className="space-y-4 border-b border-[var(--cipher-editorial-line)] pb-5">
              <EditorialLine
                label="Assigned Officer"
                value={
                  detail.assigned_officer_name
                    ? resolveAdministratorName(detail.assigned_officer_name, {
                        actorId: detail.assigned_officer_id,
                      })
                    : 'Unassigned'
                }
              />
              <CaseAssignmentControl
                detail={detail}
                onAssigned={() => {
                  setActiveDrawer(null);
                }}
              />
            </div>
          ) : null}

          <div className="space-y-3">
            <h3 className="text-sm font-semibold text-[var(--cipher-text-primary)]">
              Coordination &amp; Transfers ({String(coordRequests.length)})
            </h3>
            {coordRequests.length === 0 ? (
              <p className="text-xs text-[var(--cipher-text-muted)]">
                No coordination or transfer requests open.
              </p>
            ) : (
              <div className="divide-y divide-[var(--cipher-editorial-line)]">
                {coordRequests.map((req) => (
                  <div key={req.request_id} className="space-y-2 py-3 first:pt-0">
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-xs font-medium text-[var(--cipher-text-primary)]">
                        {formatHumanLabel(req.request_type)} ·{' '}
                        {formatHumanLabel(req.status)}
                      </span>
                      {req.status === 'OPEN' && canSupervise && onDecideCoordination ? (
                        <div className="flex gap-1.5">
                          <Button
                            size="sm"
                            variant="primary"
                            disabled={isMutating}
                            onClick={() => {
                              openConfirmation({
                                kind: 'coord',
                                requestId: req.request_id,
                                decision: 'APPROVED',
                              });
                            }}
                          >
                            Approve
                          </Button>
                          <Button
                            size="sm"
                            variant="outline"
                            disabled={isMutating}
                            onClick={() => {
                              openConfirmation({
                                kind: 'coord',
                                requestId: req.request_id,
                                decision: 'REJECTED',
                              });
                            }}
                          >
                            Reject
                          </Button>
                        </div>
                      ) : null}
                    </div>
                    <p className="text-xs text-[var(--cipher-text-secondary)]">
                      {req.reason}
                    </p>
                    {req.target_department_id ? (
                      <p className="text-xs text-[var(--cipher-text-muted)]">
                        Target: {formatDepartmentLabel(req.target_department_id)}
                      </p>
                    ) : null}
                  </div>
                ))}
              </div>
            )}

            {canMutate && onCreateCoordination ? (
              <div className="space-y-3 border-t border-[var(--cipher-editorial-line)] pt-4 text-xs">
                <p className="text-sm font-semibold text-[var(--cipher-text-primary)]">
                  New coordination or transfer request
                </p>
                <div className="space-y-1.5">
                  <Label htmlFor="wf-coord-type">Request Type</Label>
                  <Select
                    value={coordType}
                    onValueChange={(v) => {
                      setCoordType(v as CoordinationRequestCreateApi['request_type']);
                    }}
                  >
                    <SelectTrigger id="wf-coord-type">
                      <SelectValue />
                    </SelectTrigger>
                    <SelectContent>
                      <SelectItem value="INTERDEPARTMENTAL_COORDINATION">
                        Interdepartmental Coordination
                      </SelectItem>
                      <SelectItem value="REASSIGNMENT_REQUEST">
                        Officer Reassignment Request
                      </SelectItem>
                      <SelectItem value="JURISDICTION_TRANSFER">
                        Jurisdiction Transfer
                      </SelectItem>
                    </SelectContent>
                  </Select>
                </div>
                <div className="space-y-1.5">
                  <Label htmlFor="wf-coord-dept">Target Unit or Department</Label>
                  <Input
                    id="wf-coord-dept"
                    value={coordTargetDept}
                    onChange={(e) => {
                      setCoordTargetDept(e.target.value);
                    }}
                    placeholder="e.g., Cyber Forensics Cell"
                  />
                </div>
                <div className="space-y-1.5">
                  <Label htmlFor="wf-coord-reason">Reason</Label>
                  <Textarea
                    id="wf-coord-reason"
                    rows={3}
                    value={coordReason}
                    onChange={(e) => {
                      setCoordReason(e.target.value);
                    }}
                    placeholder="Coordination or transfer rationale (min 10 chars)..."
                  />
                </div>
                <Button
                  size="sm"
                  variant="primary"
                  disabled={
                    isMutating ||
                    coordTargetDept.trim().length < 3 ||
                    coordReason.trim().length < 10
                  }
                  onClick={() => {
                    onCreateCoordination({
                      request_type: coordType,
                      target_department_id: coordTargetDept.trim(),
                      reason: coordReason.trim(),
                    });
                    setCoordTargetDept('');
                    setCoordReason('');
                    setActiveDrawer(null);
                  }}
                >
                  Submit Request
                </Button>
              </div>
            ) : null}
          </div>
        </div>
      </EditorialDrawer>

      {/* Drawer: Add Task */}
      <EditorialDrawer
        open={activeDrawer === 'task'}
        onOpenChange={(open) => {
          if (!open) setActiveDrawer(null);
        }}
        title="Add Investigation Task"
        description={`Current stage: ${currentStageLabel}`}
      >
        {onCreateTask ? (
          <div className="space-y-3 text-sm">
            <div className="space-y-1.5">
              <Label htmlFor="wf-new-task-title">Task Title</Label>
              <Input
                id="wf-new-task-title"
                value={taskTitle}
                onChange={(e) => {
                  setTaskTitle(e.target.value);
                }}
                placeholder="e.g., Verify merchant account KYC"
              />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="wf-new-task-desc">Description (Optional)</Label>
              <Textarea
                id="wf-new-task-desc"
                rows={3}
                value={taskDescription}
                onChange={(e) => {
                  setTaskDescription(e.target.value);
                }}
                placeholder="Verification checklist details..."
              />
            </div>
            <label className="flex items-center gap-2 text-xs text-[var(--cipher-text-secondary)]">
              <input
                type="checkbox"
                checked={taskRequired}
                onChange={(e) => {
                  setTaskRequired(e.target.checked);
                }}
              />
              Required before advancing current stage
            </label>
            <Button
              size="sm"
              variant="primary"
              disabled={isMutating || taskTitle.trim().length < 3}
              onClick={() => {
                onCreateTask({
                  workflow_stage_id: workflow.current_stage_id,
                  title: taskTitle.trim(),
                  description: taskDescription.trim(),
                  priority: 'MEDIUM',
                  is_required: taskRequired,
                  is_followup: false,
                });
                setTaskTitle('');
                setTaskDescription('');
                setTaskRequired(false);
                setActiveDrawer(null);
              }}
            >
              Create Task
            </Button>
          </div>
        ) : null}
      </EditorialDrawer>

      {/* Drawer: Officer Notes */}
      <EditorialDrawer
        open={activeDrawer === 'note'}
        onOpenChange={(open) => {
          if (!open) setActiveDrawer(null);
        }}
        title="Officer Investigation Notes"
        description="Structured investigation observations recorded in the tamper-evident case audit trail."
      >
        <div className="space-y-5 text-sm">
          {notes.length > 0 ? (
            <div className="divide-y divide-[var(--cipher-editorial-line)] border-b border-[var(--cipher-editorial-line)] pb-4">
              {notes.map((note) => (
                <div key={note.note_id} className="space-y-2 py-3 first:pt-0">
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-xs font-medium text-[var(--cipher-text-muted)]">
                      {formatHumanLabel(note.note_type)} ·{' '}
                      {formatHumanLabel(note.visibility)}
                      {(note.revision_history?.length ?? 0) > 0
                        ? ` · Revision ${String(note.revision_number)}`
                        : ''}
                    </span>
                    {canMutate && onReviseNote ? (
                      <Button
                        size="sm"
                        variant="ghost"
                        disabled={isMutating}
                        onClick={() => {
                          setReviseTargetId(note.note_id);
                          setReviseAddendum('');
                        }}
                      >
                        Add Addendum
                      </Button>
                    ) : null}
                  </div>
                  <p className="whitespace-pre-wrap text-sm text-[var(--cipher-text-primary)]">
                    {note.body}
                  </p>
                  <p className="text-xs text-[var(--cipher-text-muted)]">
                    By{' '}
                    {resolveAdministratorName(note.author_name, {
                      actorId: note.author_actor_id,
                    })}{' '}
                    ({note.author_role})
                  </p>
                  {reviseTargetId === note.note_id && onReviseNote ? (
                    <div className="space-y-2 rounded-[var(--cipher-radius-sm)] bg-[var(--cipher-bg)] p-3">
                      <Textarea
                        rows={2}
                        value={reviseAddendum}
                        onChange={(e) => {
                          setReviseAddendum(e.target.value);
                        }}
                        placeholder="Enter addendum text..."
                      />
                      <div className="flex gap-2">
                        <Button
                          size="sm"
                          variant="primary"
                          disabled={isMutating || reviseAddendum.trim().length < 5}
                          onClick={() => {
                            onReviseNote(note.note_id, {
                              body: `${note.body}\n[Addendum]: ${reviseAddendum.trim()}`,
                              expected_record_version: note.record_version,
                            });
                            setReviseTargetId(null);
                            setReviseAddendum('');
                          }}
                        >
                          Save Addendum
                        </Button>
                        <Button
                          size="sm"
                          variant="ghost"
                          onClick={() => {
                            setReviseTargetId(null);
                          }}
                        >
                          Cancel
                        </Button>
                      </div>
                    </div>
                  ) : null}
                </div>
              ))}
            </div>
          ) : null}

          {canMutate && onCreateNote ? (
            <div className="space-y-3 text-xs">
              <p className="text-sm font-semibold text-[var(--cipher-text-primary)]">
                Add Officer Note
              </p>
              <div className="space-y-1.5">
                <Label htmlFor="wf-note-type">Note Type</Label>
                <Select
                  value={noteType}
                  onValueChange={(v) => {
                    setNoteType(v as InvestigationNoteCreateRequestApi['note_type']);
                  }}
                >
                  <SelectTrigger id="wf-note-type">
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="OBSERVATION">Observation</SelectItem>
                    <SelectItem value="INTERNAL">Internal Note</SelectItem>
                    <SelectItem value="ACTION_RECORD">Action Record</SelectItem>
                    <SelectItem value="FOLLOW_UP">Follow-up Reminder</SelectItem>
                  </SelectContent>
                </Select>
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="wf-note-vis">Visibility</Label>
                <Select
                  value={noteVisibility}
                  onValueChange={(v) => {
                    setNoteVisibility(
                      v as InvestigationNoteCreateRequestApi['visibility'],
                    );
                  }}
                >
                  <SelectTrigger id="wf-note-vis">
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="INTERNAL_ONLY">Internal Only</SelectItem>
                    <SelectItem value="SUPERVISOR_ONLY">Supervisor Only</SelectItem>
                    <SelectItem value="CITIZEN_PREPARED_DRAFT">
                      Citizen Prepared Draft
                    </SelectItem>
                  </SelectContent>
                </Select>
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="wf-note-body">Note Content</Label>
                <Textarea
                  id="wf-note-body"
                  rows={4}
                  value={noteBody}
                  onChange={(e) => {
                    setNoteBody(e.target.value);
                  }}
                  placeholder="Record factual investigation observation (min 5 chars)..."
                />
              </div>
              <Button
                size="sm"
                variant="primary"
                disabled={isMutating || noteBody.trim().length < 5}
                onClick={() => {
                  onCreateNote({
                    note_type: noteType,
                    visibility: noteVisibility,
                    body: noteBody.trim(),
                  });
                  setNoteBody('');
                  setActiveDrawer(null);
                }}
              >
                Save Note
              </Button>
            </div>
          ) : null}
        </div>
      </EditorialDrawer>

      {/* Drawer: Advisory Guidance */}
      <EditorialDrawer
        open={activeDrawer === 'recommendations'}
        onOpenChange={(open) => {
          if (!open) setActiveDrawer(null);
        }}
        title="Advisory Guidance"
        description="Suggestions require explicit officer review and never alter case state automatically."
      >
        {recommendations.length === 0 ? (
          <p className="text-sm text-[var(--cipher-text-muted)]">
            No active recommendations for the current investigation state.
          </p>
        ) : (
          <div className="divide-y divide-[var(--cipher-editorial-line)] text-sm">
            {recommendations.map((rec) => {
              const noteDraft = recDecisionNoteByKey[rec.recommendation_key] ?? '';
              return (
                <div key={rec.recommendation_key} className="space-y-2.5 py-4 first:pt-0">
                  <div className="space-y-1">
                    <p className="font-semibold text-[var(--cipher-text-primary)]">
                      {rec.suggested_action}
                    </p>
                    <p className="text-xs text-[var(--cipher-text-muted)]">
                      {formatHumanLabel(rec.category)}
                      {rec.review_decision
                        ? ` · ${formatHumanLabel(rec.review_decision)}`
                        : ''}
                    </p>
                    <p className="text-sm leading-relaxed text-[var(--cipher-text-secondary)]">
                      {rec.reason}
                    </p>
                  </div>
                  {canMutate && onReviewRecommendation ? (
                    <div className="space-y-2">
                      <Input
                        value={noteDraft}
                        onChange={(e) => {
                          setRecDecisionNoteByKey((prev) => ({
                            ...prev,
                            [rec.recommendation_key]: e.target.value,
                          }));
                        }}
                        placeholder="Optional officer review note..."
                        aria-label={`Review note for ${rec.suggested_action}`}
                        className="text-xs"
                      />
                      <div className="flex flex-wrap gap-1.5">
                        <Button
                          size="sm"
                          variant="secondary"
                          disabled={isMutating}
                          onClick={() => {
                            onReviewRecommendation({
                              recommendation_key: rec.recommendation_key,
                              suggested_action: rec.suggested_action,
                              decision: 'ACCEPTED',
                              reason:
                                noteDraft.trim().length >= 5
                                  ? noteDraft.trim()
                                  : 'Accepted by reviewing officer.',
                            });
                          }}
                        >
                          Accept
                        </Button>
                        <Button
                          size="sm"
                          variant="outline"
                          disabled={isMutating}
                          onClick={() => {
                            onReviewRecommendation({
                              recommendation_key: rec.recommendation_key,
                              suggested_action: rec.suggested_action,
                              decision: 'MODIFIED',
                              reason:
                                noteDraft.trim().length >= 5
                                  ? noteDraft.trim()
                                  : 'Adapted by reviewing officer to case context.',
                            });
                          }}
                        >
                          Modify
                        </Button>
                        <Button
                          size="sm"
                          variant="ghost"
                          disabled={isMutating}
                          onClick={() => {
                            onReviewRecommendation({
                              recommendation_key: rec.recommendation_key,
                              suggested_action: rec.suggested_action,
                              decision: 'DISMISSED',
                              reason:
                                noteDraft.trim().length >= 5
                                  ? noteDraft.trim()
                                  : 'Dismissed after officer verification.',
                            });
                          }}
                        >
                          Dismiss
                        </Button>
                      </div>
                    </div>
                  ) : null}
                  {rec.review_note ? (
                    <p className="text-xs text-[var(--cipher-text-muted)]">
                      Reviewed by {resolveAdministratorName(rec.reviewed_by_name)}:{' '}
                      {rec.review_note}
                    </p>
                  ) : null}
                </div>
              );
            })}
          </div>
        )}
      </EditorialDrawer>

      {/* Drawer: Request Information */}
      <EditorialDrawer
        open={activeDrawer === 'info'}
        onOpenChange={(open) => {
          if (!open) setActiveDrawer(null);
        }}
        title="Request Additional Citizen Information"
        description="Records an official clarification request on the investigation and citizen communication channel."
      >
        {onSubmitInfoRequest ? (
          <div className="space-y-3 text-xs">
            <div className="space-y-1.5">
              <Label htmlFor="wf-info-items">Requested Items / Documents</Label>
              <Textarea
                id="wf-info-items"
                rows={3}
                value={infoRequestedItems}
                onChange={(e) => {
                  setInfoRequestedItems(e.target.value);
                }}
                placeholder="Specify documents or transaction details needed (min 10 chars)..."
              />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="wf-info-reason">Clarification Reason</Label>
              <Textarea
                id="wf-info-reason"
                rows={3}
                value={infoReason}
                onChange={(e) => {
                  setInfoReason(e.target.value);
                }}
                placeholder="Reason for citizen clarification (min 10 chars)..."
              />
            </div>
            <Button
              size="sm"
              variant="primary"
              disabled={
                isMutating ||
                infoRequestedItems.trim().length < 10 ||
                infoReason.trim().length < 10
              }
              onClick={() => {
                onSubmitInfoRequest({
                  requested_items: infoRequestedItems.trim(),
                  reason: infoReason.trim(),
                  expected_grievance_version: grievanceVersion,
                });
                setInfoRequestedItems('');
                setInfoReason('');
                setActiveDrawer(null);
              }}
            >
              Record Info Request
            </Button>
          </div>
        ) : null}
      </EditorialDrawer>

      {/* Drawer: Case Resolution Proposals, Review & Outcome */}
      <EditorialDrawer
        open={activeDrawer === 'resolution'}
        onOpenChange={(open) => {
          if (!open) setActiveDrawer(null);
        }}
        title={
          resolutionDrawerMode === 'propose'
            ? 'Propose Case Resolution'
            : resolutionDrawerMode === 'review'
              ? 'Review Pending Resolution Proposal'
              : resolutionDrawerMode === 'outcome'
                ? 'Case Resolution Outcome'
                : 'Case Resolution Proposals'
        }
        description="Record factual findings, supporting evidence references, and supervisory resolution decisions."
      >
        <div className="space-y-5 text-sm">
          {resolutionProposals.length > 0 && resolutionDrawerMode !== 'propose' ? (
            <div className="divide-y divide-[var(--cipher-editorial-line)] border-b border-[var(--cipher-editorial-line)] pb-4">
              {resolutionProposals
                .filter((prop) => {
                  if (resolutionDrawerMode === 'outcome') {
                    return prop.status === 'APPROVED';
                  }
                  return true;
                })
                .map((prop) => (
                  <div key={prop.proposal_id} className="space-y-2 py-3 first:pt-0">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="text-xs font-medium text-[var(--cipher-text-muted)]">
                        {formatHumanLabel(prop.outcome_category)} ·{' '}
                        {prop.status === 'PROPOSED'
                          ? 'Pending Review'
                          : prop.status === 'APPROVED'
                            ? 'Accepted'
                            : 'Returned'}
                      </span>
                      {prop.status === 'PROPOSED' &&
                      canSupervise &&
                      onDecideResolutionProposal ? (
                        <div className="flex gap-1.5">
                          <Button
                            size="sm"
                            variant="primary"
                            disabled={isMutating}
                            onClick={() => {
                              openConfirmation({
                                kind: 'resolution',
                                proposalId: prop.proposal_id,
                                decision: 'APPROVED',
                                recordVersion: prop.record_version,
                              });
                            }}
                          >
                            Approve
                          </Button>
                          <Button
                            size="sm"
                            variant="outline"
                            disabled={isMutating}
                            onClick={() => {
                              openConfirmation({
                                kind: 'resolution',
                                proposalId: prop.proposal_id,
                                decision: 'REJECTED',
                                recordVersion: prop.record_version,
                              });
                            }}
                          >
                            Return
                          </Button>
                        </div>
                      ) : null}
                    </div>
                    <p className="text-sm font-medium text-[var(--cipher-text-primary)]">
                      {prop.findings_summary}
                    </p>
                    <p className="text-xs text-[var(--cipher-text-secondary)]">
                      Action taken: {prop.action_taken}
                    </p>
                    <p className="text-xs text-[var(--cipher-text-muted)]">
                      Proposed by{' '}
                      {resolveAdministratorName(prop.proposed_by_name, {
                        actorId: prop.proposed_by_actor_id,
                      })}
                      {prop.reviewed_by_name
                        ? ` · Reviewed by ${resolveAdministratorName(
                            prop.reviewed_by_name,
                            { actorId: prop.reviewed_by_actor_id },
                          )}`
                        : ''}
                    </p>
                    {(prop.evidence_ids?.length ?? 0) > 0 ? (
                      <p className="text-xs text-[var(--cipher-text-muted)]">
                        Evidence:{' '}
                        {(prop.evidence_ids ?? [])
                          .map((eid) => evidenceNameById.get(eid) ?? eid)
                          .join(', ')}
                      </p>
                    ) : null}
                    {prop.review_note ? (
                      <p className="text-xs text-[var(--cipher-text-secondary)]">
                        Review note: {prop.review_note}
                      </p>
                    ) : null}
                  </div>
                ))}
              {resolutionDrawerMode === 'outcome' && approvedResCount === 0 ? (
                <p className="text-xs text-[var(--cipher-text-muted)]">
                  No approved resolution proposal record is attached yet.
                </p>
              ) : null}
            </div>
          ) : null}

          {canMutate &&
          onCreateResolutionProposal &&
          resolutionDrawerMode !== 'outcome' &&
          resolutionDrawerMode !== 'review' ? (
            <div className="space-y-3 text-xs">
              <p className="text-sm font-semibold text-[var(--cipher-text-primary)]">
                Propose Case Resolution
              </p>
              <div className="space-y-1.5">
                <Label htmlFor="wf-res-outcome">Outcome Category</Label>
                <Select
                  value={resOutcome}
                  onValueChange={(v) => {
                    setResOutcome(v as ResolutionProposalCreateApi['outcome_category']);
                  }}
                >
                  <SelectTrigger id="wf-res-outcome">
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="SUBSTANTIVE_RESOLUTION">
                      Substantive Resolution
                    </SelectItem>
                    <SelectItem value="ADMINISTRATIVE_DISPOSAL">
                      Administrative Disposal
                    </SelectItem>
                    <SelectItem value="DUPLICATE_LINKAGE">Duplicate Linkage</SelectItem>
                    <SelectItem value="CITIZEN_WITHDRAWAL">Citizen Withdrawal</SelectItem>
                    <SelectItem value="JURISDICTION_TRANSFER">
                      Jurisdiction Transfer
                    </SelectItem>
                  </SelectContent>
                </Select>
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="wf-res-findings">Findings Summary</Label>
                <Textarea
                  id="wf-res-findings"
                  rows={3}
                  value={resFindings}
                  onChange={(e) => {
                    setResFindings(e.target.value);
                  }}
                  placeholder="Verified factual findings (min 15 chars)..."
                />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="wf-res-action">Action Taken</Label>
                <Textarea
                  id="wf-res-action"
                  rows={3}
                  value={resActionTaken}
                  onChange={(e) => {
                    setResActionTaken(e.target.value);
                  }}
                  placeholder="Enforcement or resolution action executed (min 10 chars)..."
                />
              </div>
              {evidenceItems.length > 0 ? (
                <div className="space-y-1.5">
                  <p className="font-medium text-[var(--cipher-text-primary)]">
                    Supporting Evidence References (Optional)
                  </p>
                  <div className="max-h-36 space-y-1.5 overflow-y-auto rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-editorial-line)] bg-[var(--cipher-bg)] p-2.5">
                    {evidenceItems.map((ev) => {
                      const checked = resEvidenceIds.includes(ev.evidence_id);
                      return (
                        <label
                          key={ev.evidence_id}
                          className="flex cursor-pointer items-center gap-2 text-[var(--cipher-text-primary)]"
                        >
                          <input
                            type="checkbox"
                            checked={checked}
                            onChange={(e) => {
                              setResEvidenceIds((prev) =>
                                e.target.checked
                                  ? [...prev, ev.evidence_id]
                                  : prev.filter((id) => id !== ev.evidence_id),
                              );
                            }}
                          />
                          <span className="truncate">{ev.original_display_filename}</span>
                        </label>
                      );
                    })}
                  </div>
                </div>
              ) : null}
              <Button
                size="sm"
                variant="primary"
                disabled={
                  isMutating ||
                  resFindings.trim().length < 15 ||
                  resActionTaken.trim().length < 10
                }
                onClick={() => {
                  onCreateResolutionProposal({
                    outcome_category: resOutcome,
                    findings_summary: resFindings.trim(),
                    action_taken: resActionTaken.trim(),
                    evidence_ids: resEvidenceIds,
                  });
                  setResFindings('');
                  setResActionTaken('');
                  setResEvidenceIds([]);
                  setActiveDrawer(null);
                }}
              >
                Submit Proposal
              </Button>
            </div>
          ) : null}
        </div>
      </EditorialDrawer>

      {/* Supervisory / Transition / Task Cancellation / Status Confirmation Dialog */}
      <ConfirmationDialog
        open={pendingConfirm !== null}
        onOpenChange={(open) => {
          if (!open) {
            setPendingConfirm(null);
            setConfirmValidationError(null);
          }
        }}
        title={
          pendingConfirm?.kind === 'transition'
            ? `Advance investigation to ${pendingConfirm.stageLabel}?`
            : pendingConfirm?.kind === 'checkpoint'
              ? `Approve checkpoint for ${pendingConfirm.stageLabel}?`
              : pendingConfirm?.kind === 'coord'
                ? `${pendingConfirm.decision === 'APPROVED' ? 'Approve' : 'Reject'} coordination request?`
                : pendingConfirm?.kind === 'resolution'
                  ? `${pendingConfirm.decision === 'APPROVED' ? 'Approve' : 'Return'} resolution proposal?`
                  : pendingConfirm?.kind === 'case_status'
                    ? `Update case status to ${pendingConfirm.statusLabel}?`
                    : pendingConfirm?.kind === 'cancel_task'
                      ? `Cancel task "${pendingConfirm.taskTitle}"?`
                      : 'Confirm workflow action'
        }
        description="This action updates investigation state and writes a tamper-evident audit entry."
        confirmLabel="Confirm"
        destructive={
          (pendingConfirm?.kind === 'coord' && pendingConfirm.decision === 'REJECTED') ||
          pendingConfirm?.kind === 'cancel_task'
        }
        onConfirm={handleExecuteConfirm}
      >
        <div className="space-y-1.5">
          <Label htmlFor="wf-confirm-rationale">
            Officer Rationale (Min{' '}
            {pendingConfirm?.kind === 'case_status' ||
            pendingConfirm?.kind === 'cancel_task'
              ? '5'
              : '10'}{' '}
            chars)
          </Label>
          <Textarea
            id="wf-confirm-rationale"
            rows={3}
            value={confirmRationale}
            onChange={(e) => {
              setConfirmRationale(e.target.value);
              if (confirmValidationError) setConfirmValidationError(null);
            }}
            placeholder="Document verification or supervisory decision basis..."
          />
          {confirmValidationError ? (
            <p role="alert" className="text-xs text-[var(--cipher-critical)]">
              {confirmValidationError}
            </p>
          ) : null}
        </div>
      </ConfirmationDialog>
    </div>
  );
}
