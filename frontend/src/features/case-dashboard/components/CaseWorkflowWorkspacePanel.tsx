import { useState } from 'react';
import { Check, ClipboardCheck, MoreHorizontal } from 'lucide-react';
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
  humanizeStageTokens,
} from '@/shared/utils/grievance-presentation';
import { CaseAssignmentControl } from './CaseAssignmentControl';

function formatHumanLabel(raw: string): string {
  return raw
    .replace(/[_-]+/g, ' ')
    .toLowerCase()
    .replace(/\b\w/g, (ch) => ch.toUpperCase());
}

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
  | null;

type ActiveWorkflowDrawer =
  | 'assign'
  | 'task'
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
  const [activeDrawer, setActiveDrawer] = useState<ActiveWorkflowDrawer>(null);
  const [taskScope, setTaskScope] = useState<'current' | 'all'>('current');
  const [selectedNextStageId, setSelectedNextStageId] = useState<string>('');
  const [openTaskActionsId, setOpenTaskActionsId] = useState<string | null>(null);
  const [pendingConfirm, setPendingConfirm] = useState<PendingWorkflowConfirmation>(null);
  const [confirmRationale, setConfirmRationale] = useState('');
  const [confirmValidationError, setConfirmValidationError] = useState<string | null>(
    null,
  );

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
  const stages = workflow.stages ?? [];
  const tasks = workflow.tasks ?? [];
  const notes = workflow.notes ?? [];
  const recommendations = workflow.recommendations ?? [];
  const coordRequests = workflow.coordination_requests ?? [];
  const resolutionProposals = workflow.resolution_proposals ?? [];

  const activeStages = stages.filter((s) => s.is_active_condition);
  const completedCount = activeStages.filter((s) => s.is_completed).length;
  const currentStage = stages.find((s) => s.is_current);
  const currentStageLabel =
    currentStage?.label ?? formatStageLabel(workflow.current_stage_id);
  const allowedNextStages = currentStage?.allowed_next_stages ?? [];

  const stageLabelById = new Map(stages.map((s) => [s.stage_id, s.label]));
  const openTasks = tasks.filter(
    (t) => t.status === 'PENDING' || t.status === 'IN_PROGRESS',
  );
  const currentStageTasks = tasks.filter(
    (t) => t.workflow_stage_id === workflow.current_stage_id,
  );
  const visibleTasks = taskScope === 'current' ? currentStageTasks : tasks;
  const currentStageOpenCount = currentStageTasks.filter(
    (t) => t.status === 'PENDING' || t.status === 'IN_PROGRESS',
  ).length;
  const currentStageRequiredOpen = openTasks.filter(
    (t) => t.workflow_stage_id === workflow.current_stage_id && t.is_required,
  );
  const effectiveNextStageId =
    selectedNextStageId && allowedNextStages.includes(selectedNextStageId)
      ? selectedNextStageId
      : (allowedNextStages[0] ?? '');
  const suggestedQuickStatus = detail?.allowed_next_statuses?.includes('IN_REVIEW')
    ? 'IN_REVIEW'
    : (detail?.allowed_next_statuses?.[0] ?? null);
  const checkpointBlocking = Boolean(
    currentStage?.requires_approval && !currentStage.checkpoint_approved,
  );
  const stageAdvanceBlockedReason = !canMutate
    ? 'Stage advancement is unavailable for read-only inspection roles.'
    : currentStageRequiredOpen.length > 0
      ? `Complete ${String(currentStageRequiredOpen.length)} required task${
          currentStageRequiredOpen.length === 1 ? '' : 's'
        } in ${currentStageLabel} before advancing.`
      : checkpointBlocking
        ? `Supervisory checkpoint approval is required for ${currentStageLabel} before advancing.`
        : null;

  const progressPct = Math.max(0, Math.min(100, Math.round(workflow.progress_pct || 0)));
  const pendingRecsCount = recommendations.filter((r) => !r.review_decision).length;
  const openCoordCount = coordRequests.filter((r) => r.status === 'OPEN').length;
  const infoDraftsCount = notes.filter(
    (n) => n.visibility === 'CITIZEN_PREPARED_DRAFT',
  ).length;
  const proposedResCount = resolutionProposals.filter(
    (r) => r.status === 'PROPOSED',
  ).length;

  function openConfirmation(next: NonNullable<PendingWorkflowConfirmation>) {
    setConfirmValidationError(null);
    setConfirmRationale('');
    setPendingConfirm(next);
  }

  function handleExecuteConfirm() {
    if (!pendingConfirm) return;
    const trimmed = confirmRationale.trim();
    const minLen = pendingConfirm.kind === 'case_status' ? 5 : 10;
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
    }

    setConfirmValidationError(null);
    setConfirmRationale('');
    setPendingConfirm(null);
  }

  return (
    <div className="space-y-2" data-testid="case-workflow-workspace">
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

      {/* 1. Unified Current Stage, Next Action, Checkpoint & Current-Stage Tasks (G01-G05, G07) */}
      <EditorialSection
        title={currentStageLabel}
        description={`${String(completedCount)} of ${String(activeStages.length)} stages completed · ${String(
          currentStageOpenCount,
        )} open in stage (${String(openTasks.length)} total)`}
        actions={
          canMutate && onCreateTask ? (
            <Button
              size="sm"
              variant="secondary"
              onClick={() => {
                setActiveDrawer('task');
              }}
            >
              <ClipboardCheck className="h-3.5 w-3.5" aria-hidden="true" />
              Add task
            </Button>
          ) : null
        }
      >
        <div className="space-y-4">
          {workflow.workflow_provenance === 'DEMONSTRATION' ? (
            <p className="rounded-[var(--cipher-radius-sm)] bg-[var(--cipher-notice-bg)] px-3.5 py-2 text-xs text-[var(--cipher-notice-text)]">
              Demonstration workflow — follow verified departmental procedures before
              operational sign-off.
            </p>
          ) : null}

          <div
            className="cipher-editorial-bar"
            role="progressbar"
            aria-label="Investigation progress"
            aria-valuenow={progressPct}
            aria-valuemin={0}
            aria-valuemax={100}
          >
            <i style={{ width: `${String(progressPct)}%` }} />
          </div>

          <div className="cipher-editorial-next space-y-3">
            <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
              <div className="space-y-1">
                <p className="text-xs font-semibold text-[var(--cipher-brass-link)]">
                  Next action
                </p>
                <p className="text-sm font-medium text-[var(--cipher-text-primary)]">
                  {humanizeStageTokens(workflow.next_recommended_action, stageLabelById)}
                </p>
              </div>

              {allowedNextStages.length > 0 && onTransitionStage ? (
                allowedNextStages.length === 1 ? (
                  <div className="flex shrink-0 flex-wrap gap-2">
                    {allowedNextStages.map((nextStageId) => {
                      const nextLabel =
                        stageLabelById.get(nextStageId) ?? formatStageLabel(nextStageId);
                      return (
                        <Button
                          key={nextStageId}
                          size="sm"
                          variant="primary"
                          disabled={isMutating || Boolean(stageAdvanceBlockedReason)}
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
                    })}
                  </div>
                ) : (
                  <div className="flex shrink-0 flex-wrap items-center gap-2">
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
                        Boolean(stageAdvanceBlockedReason) ||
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
                  </div>
                )
              ) : null}
            </div>

            {stageAdvanceBlockedReason ? (
              <p className="border-t border-[var(--cipher-notice-border)] pt-2.5 text-xs text-[var(--cipher-text-secondary)]">
                {stageAdvanceBlockedReason}
              </p>
            ) : null}

            {/* Case status remains distinct from workflow stage (DEF-UAT-011 / G05) */}
            {detail && suggestedQuickStatus && onQuickUpdateStatus ? (
              <div className="flex flex-wrap items-center justify-between gap-2 border-t border-[var(--cipher-notice-border)] pt-2.5 text-xs text-[var(--cipher-text-secondary)]">
                <span>
                  Case status:{' '}
                  <strong className="font-semibold text-[var(--cipher-text-primary)]">
                    {formatHumanLabel(detail.status)}
                  </strong>{' '}
                  (tracked separately from workflow stage)
                </span>
                {detail.can_current_user_mutate ? (
                  <Button
                    size="sm"
                    variant="outline"
                    disabled={isUpdatingStatus}
                    onClick={() => {
                      const statusLabel = formatHumanLabel(suggestedQuickStatus);
                      openConfirmation({
                        kind: 'case_status',
                        newStatus: suggestedQuickStatus,
                        statusLabel,
                      });
                    }}
                  >
                    {suggestedQuickStatus === 'IN_REVIEW'
                      ? 'Move case to In Review'
                      : `Set status: ${formatHumanLabel(suggestedQuickStatus)}`}
                  </Button>
                ) : null}
              </div>
            ) : null}
          </div>

          {/* G07: Supervisory checkpoint notice ONLY when the current stage requires approval */}
          {currentStage?.requires_approval ? (
            <div className="flex flex-wrap items-center justify-between gap-3 rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-editorial-line)] bg-[var(--cipher-bg)] px-3.5 py-2.5 text-xs">
              <div className="space-y-0.5">
                <p className="font-semibold text-[var(--cipher-text-primary)]">
                  {currentStage.checkpoint_approved
                    ? 'Supervisory checkpoint approved'
                    : 'Supervisory checkpoint required'}
                </p>
                <p className="text-[var(--cipher-text-secondary)]">
                  {currentStage.checkpoint_approved
                    ? `Approval recorded for ${currentStage.label}.`
                    : `Authorized supervisor sign-off is required before advancing past ${currentStage.label}.`}
                </p>
              </div>
              {!currentStage.checkpoint_approved &&
              canSupervise &&
              onApproveCheckpoint ? (
                <Button
                  size="sm"
                  variant="secondary"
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
            </div>
          ) : null}

          {/* G01 & G02: Default to current-stage tasks, with toggle for all stages & future requirements */}
          <div className="border-t border-[var(--cipher-editorial-line)] pt-4">
            <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
              <h3 className="text-sm font-semibold text-[var(--cipher-text-primary)]">
                Investigation tasks
              </h3>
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
                        {task.description || taskScope === 'all' ? (
                          <p className="text-xs text-[var(--cipher-text-secondary)]">
                            {taskScope === 'all' ? stageName : ''}
                            {taskScope === 'all' && task.description ? ' — ' : ''}
                            {task.description}
                          </p>
                        ) : null}
                        {task.completion_notes ? (
                          <p className="text-xs text-[var(--cipher-text-muted)]">
                            Outcome: {task.completion_notes}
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
                              onUpdateTask(task.task_id, {
                                status: 'COMPLETED',
                                completion_notes:
                                  'Verified complete by investigating officer.',
                                expected_record_version: task.record_version,
                              });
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
                                  onUpdateTask(task.task_id, {
                                    status: 'CANCELLED',
                                    cancelled_reason: 'Superseded during investigation.',
                                    expected_record_version: task.record_version,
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

          {/* G02: Full stage sequence & future-stage requirements folded into progressive disclosure */}
          <details className="rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-editorial-line)] bg-[var(--cipher-bg)] px-3.5 py-2.5 text-xs">
            <summary className="cursor-pointer select-none font-medium text-[var(--cipher-text-primary)]">
              Stage sequence &amp; requirements ({String(activeStages.length)} stages)
            </summary>
            <ol className="mt-3 space-y-2.5">
              {activeStages.map((stage) => {
                const isDone = stage.is_completed;
                const isCurrent = stage.is_current;
                const stateNote = isDone
                  ? 'Completed'
                  : isCurrent
                    ? stage.requires_approval && !stage.checkpoint_approved
                      ? 'Current stage · Supervisory approval required'
                      : 'Current stage'
                    : 'Upcoming';

                return (
                  <li
                    key={stage.stage_id}
                    className="flex flex-col gap-2 py-1 sm:flex-row sm:items-center sm:justify-between"
                  >
                    <div className="flex items-center gap-3">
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

      {/* 2. G06: Streamlined Officer Tools Strip */}
      <EditorialSection
        title="Officer tools"
        description={`${detail?.assigned_officer_name ? `Assigned: ${detail.assigned_officer_name}` : 'Unassigned'} · Open contextual drawers for notes, coordination, guidance, and closure proposals.`}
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
              Request info{infoDraftsCount > 0 ? ` (${String(infoDraftsCount)})` : ''}
            </Button>
          ) : null}
          <Button
            size="sm"
            variant="outline"
            onClick={() => {
              setActiveDrawer('resolution');
            }}
          >
            Resolution proposals ({String(resolutionProposals.length)})
            {proposedResCount > 0 ? ` · ${String(proposedResCount)} pending` : ''}
          </Button>
        </div>
      </EditorialSection>

      {/* Contextual Action Drawers */}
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
                value={detail.assigned_officer_name ?? 'Unassigned'}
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
                    By {note.author_name} ({note.author_role})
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
                      Reviewed by {rec.reviewed_by_name}: {rec.review_note}
                    </p>
                  ) : null}
                </div>
              );
            })}
          </div>
        )}
      </EditorialDrawer>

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

      <EditorialDrawer
        open={activeDrawer === 'resolution'}
        onOpenChange={(open) => {
          if (!open) setActiveDrawer(null);
        }}
        title="Case Resolution Proposals"
        description="Submit findings and enforcement action for supervisory review."
      >
        <div className="space-y-5 text-sm">
          {resolutionProposals.length > 0 ? (
            <div className="divide-y divide-[var(--cipher-editorial-line)] border-b border-[var(--cipher-editorial-line)] pb-4">
              {resolutionProposals.map((prop) => (
                <div key={prop.proposal_id} className="space-y-2 py-3 first:pt-0">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="text-xs font-medium text-[var(--cipher-text-muted)]">
                      {formatHumanLabel(prop.outcome_category)} ·{' '}
                      {formatHumanLabel(prop.status)}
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
                </div>
              ))}
            </div>
          ) : null}

          {canMutate && onCreateResolutionProposal ? (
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
                    evidence_ids: [],
                  });
                  setResFindings('');
                  setResActionTaken('');
                  setActiveDrawer(null);
                }}
              >
                Submit Proposal
              </Button>
            </div>
          ) : null}
        </div>
      </EditorialDrawer>

      {/* Supervisory / Stage Transition Confirmation Dialog */}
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
                    : 'Confirm workflow action'
        }
        description="This action updates investigation status and writes a tamper-evident audit entry."
        confirmLabel="Confirm"
        destructive={
          pendingConfirm?.kind === 'coord' && pendingConfirm.decision === 'REJECTED'
        }
        onConfirm={handleExecuteConfirm}
      >
        <div className="space-y-1.5">
          <Label htmlFor="wf-confirm-rationale">
            Officer Rationale (Min {pendingConfirm?.kind === 'case_status' ? '5' : '10'}{' '}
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
