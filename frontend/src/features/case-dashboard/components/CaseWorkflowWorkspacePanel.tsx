import { useState, type ReactNode } from 'react';
import {
  Check,
  ClipboardCheck,
  FilePlus2,
  GitBranch,
  MessageSquarePlus,
  Send,
  ShieldAlert,
  Sparkles,
  UserPlus,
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
  EditorialFacts,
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
} from '@/shared/utils/grievance-presentation';
import { CaseAssignmentControl } from './CaseAssignmentControl';

function StageChip({
  tone,
  children,
}: {
  tone: 'success' | 'info' | 'warning' | 'neutral';
  children: ReactNode;
}) {
  const toneClass =
    tone === 'success'
      ? 'border-[var(--cipher-success-border)] bg-[var(--cipher-success-bg)] text-[var(--cipher-success)]'
      : tone === 'warning'
        ? 'border-[var(--cipher-notice-border)] bg-[var(--cipher-notice-bg)] text-[var(--cipher-notice-text)]'
        : tone === 'info'
          ? 'border-[var(--cipher-info)]/35 bg-[var(--cipher-info-subtle)] text-[var(--cipher-info)]'
          : 'border-[var(--cipher-editorial-line)] bg-[var(--cipher-bg)] text-[var(--cipher-text-secondary)]';
  return (
    <span
      className={`inline-flex items-center rounded-[var(--cipher-radius-xs)] border px-1.5 py-0.5 font-mono text-[10px] font-semibold ${toneClass}`}
    >
      {children}
    </span>
  );
}

function taskTone(status: string): 'success' | 'info' | 'warning' | 'neutral' {
  if (status === 'COMPLETED') return 'success';
  if (status === 'IN_PROGRESS') return 'info';
  if (status === 'CANCELLED') return 'warning';
  return 'neutral';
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
  | null;

type ActiveWorkflowDrawer =
  'assign' | 'task' | 'note' | 'coordination' | 'info' | 'resolution' | null;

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
  isMutating = false,
  actionFeedback = null,
  actionError = null,
}: CaseWorkflowWorkspacePanelProps) {
  const [activeDrawer, setActiveDrawer] = useState<ActiveWorkflowDrawer>(null);
  const [pendingConfirm, setPendingConfirm] = useState<PendingWorkflowConfirmation>(null);
  const [confirmRationale, setConfirmRationale] = useState('');
  const [confirmValidationError, setConfirmValidationError] = useState<string | null>(
    null,
  );

  const [transitionReason, setTransitionReason] = useState('');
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
    return <LoadingSkeleton lines={5} label="Loading dynamic investigation workflow" />;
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
  const allowedNextStages = currentStage?.allowed_next_stages ?? [];
  const openTasks = tasks.filter(
    (t) => t.status === 'PENDING' || t.status === 'IN_PROGRESS',
  );
  const openRequiredTasks = openTasks.filter((t) => t.is_required);

  function openConfirmation(
    next: NonNullable<PendingWorkflowConfirmation>,
    initialNote = '',
  ) {
    setConfirmValidationError(null);
    setConfirmRationale(initialNote);
    setPendingConfirm(next);
  }

  function handleExecuteConfirm() {
    if (!pendingConfirm) return;
    const trimmed = confirmRationale.trim();
    if (trimmed.length < 10) {
      setConfirmValidationError(
        'Provide an officer rationale of at least 10 characters.',
      );
      return;
    }

    if (pendingConfirm.kind === 'transition' && onTransitionStage && workflow) {
      onTransitionStage({
        target_stage_id: pendingConfirm.stageId,
        reason: trimmed,
        expected_record_version: workflow.record_version,
      });
      setTransitionReason('');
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
    }

    setConfirmValidationError(null);
    setConfirmRationale('');
    setPendingConfirm(null);
  }

  return (
    <div className="space-y-2" data-testid="case-workflow-workspace">
      {actionFeedback ? (
        <EditorialNotice tone="success" title="Workflow updated">
          {actionFeedback}
        </EditorialNotice>
      ) : null}

      {actionError ? (
        <EditorialNotice tone="critical" title="Workflow action failed">
          {actionError}
        </EditorialNotice>
      ) : null}

      {/* Snapshot & Primary Brass Next-Action Strip */}
      <EditorialSection
        eyebrow={`${workflow.workflow_label} · ${workflow.workflow_provenance}`}
        title="Investigation Posture & Next Step"
        actions={
          <div className="flex flex-wrap gap-2">
            {detail ? (
              <Button
                size="sm"
                variant="secondary"
                onClick={() => {
                  setActiveDrawer('assign');
                }}
              >
                <UserPlus className="h-3.5 w-3.5" aria-hidden="true" />
                Assign Officer (M16-04)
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
                <ClipboardCheck className="h-3.5 w-3.5" aria-hidden="true" />
                New Task
              </Button>
            ) : null}
            {canMutate && onCreateNote ? (
              <Button
                size="sm"
                variant="outline"
                onClick={() => {
                  setActiveDrawer('note');
                }}
              >
                <FilePlus2 className="h-3.5 w-3.5" aria-hidden="true" />
                Add Note
              </Button>
            ) : null}
          </div>
        }
      >
        <div className="space-y-5">
          <EditorialFacts
            columns={4}
            items={[
              {
                label: 'Stage Progress',
                value: `${String(Math.round(workflow.progress_pct))}%`,
                hint: `${String(completedCount)} of ${String(activeStages.length)} active stages`,
              },
              {
                label: 'Current Stage',
                value: formatStageLabel(workflow.current_stage_id),
                hint: `Stage #${String(currentStage?.order ?? 1)} · v${String(workflow.record_version)}`,
              },
              {
                label: 'Open Tasks',
                value: String(openTasks.length),
                tone: openRequiredTasks.length > 0 ? 'warning' : 'default',
                hint:
                  openRequiredTasks.length > 0
                    ? `${String(openRequiredTasks.length)} required for exit`
                    : `${String(tasks.length)} total recorded`,
              },
              {
                label: 'Advisory Guidance',
                value: String(recommendations.length),
                hint: 'Human review required',
              },
            ]}
          />

          <div className="cipher-editorial-next space-y-3">
            <div className="flex flex-wrap items-start justify-between gap-2">
              <div className="space-y-0.5">
                <p className="text-[11px] font-semibold uppercase tracking-[0.07em] text-[var(--cipher-brass-link)]">
                  Recommended Next Investigation Action
                </p>
                <p className="text-sm font-medium text-[var(--cipher-text-primary)]">
                  {workflow.next_recommended_action}
                </p>
              </div>
              <span className="font-mono text-[11px] text-[var(--cipher-text-muted)]">
                {workflow.workflow_id} ({workflow.workflow_version})
              </span>
            </div>

            {canMutate && allowedNextStages.length > 0 && onTransitionStage ? (
              <div className="flex flex-col gap-2 border-t border-[var(--cipher-notice-border)] pt-3 sm:flex-row sm:items-center">
                <Input
                  type="text"
                  value={transitionReason}
                  onChange={(e) => {
                    setTransitionReason(e.target.value);
                  }}
                  aria-label="Stage transition rationale"
                  placeholder="Enter transition rationale (min 10 chars) before advancing stage..."
                  className="flex-1 bg-[var(--cipher-surface)] text-xs"
                />
                <div className="flex flex-wrap gap-2">
                  {allowedNextStages.map((nextStageId) => {
                    const nextLabel = formatStageLabel(nextStageId);
                    return (
                      <Button
                        key={nextStageId}
                        size="sm"
                        variant="primary"
                        disabled={isMutating}
                        onClick={() => {
                          openConfirmation(
                            {
                              kind: 'transition',
                              stageId: nextStageId,
                              stageLabel: nextLabel,
                            },
                            transitionReason,
                          );
                        }}
                      >
                        Advance to {nextStageId}
                      </Button>
                    );
                  })}
                </div>
              </div>
            ) : !canMutate ? (
              <p className="inline-flex items-center gap-1.5 text-xs text-[var(--cipher-info)]">
                <ShieldAlert className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                Read-only inspection role — stage transitions and workflow edits are
                disabled.
              </p>
            ) : null}
          </div>

          <p className="text-xs text-[var(--cipher-text-muted)]">
            {workflow.provenance_notice}
          </p>
        </div>
      </EditorialSection>

      {/* Circular Editorial Stage Journey */}
      <EditorialSection
        eyebrow="Stage Sequence (M13)"
        title="Workflow Stage Progression"
        description="Dynamic stage sequence resolved for this domain and category."
      >
        <ol className="space-y-3">
          {activeStages.map((stage) => {
            const isDone = stage.is_completed;
            const isCurrent = stage.is_current;
            return (
              <li
                key={stage.stage_id}
                className="flex flex-col gap-2 border-b border-[var(--cipher-editorial-row)] pb-3 last:border-b-0 sm:flex-row sm:items-center sm:justify-between"
              >
                <div className="flex items-start gap-3">
                  <span
                    aria-hidden="true"
                    className={`mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-full border text-xs font-semibold ${
                      isDone
                        ? 'border-[var(--cipher-success-border)] bg-[var(--cipher-success-bg)] text-[var(--cipher-success)]'
                        : isCurrent
                          ? 'border-[var(--cipher-rail-bg)] bg-[var(--cipher-rail-bg)] text-[var(--cipher-rail-active-icon)]'
                          : 'border-[var(--cipher-editorial-line)] bg-[var(--cipher-surface)] text-[var(--cipher-text-muted)]'
                    }`}
                  >
                    {isDone ? <Check className="h-3.5 w-3.5" /> : String(stage.order)}
                  </span>

                  <div className="min-w-0 space-y-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="text-sm font-semibold text-[var(--cipher-text-primary)]">
                        {stage.label}
                      </span>
                      <StageChip
                        tone={isDone ? 'success' : isCurrent ? 'info' : 'neutral'}
                      >
                        {isDone ? 'COMPLETED' : isCurrent ? 'CURRENT' : 'UPCOMING'}
                      </StageChip>
                      {!stage.required ? (
                        <StageChip tone="info">CONDITIONAL</StageChip>
                      ) : null}
                      {stage.requires_approval ? (
                        <StageChip
                          tone={stage.checkpoint_approved ? 'success' : 'warning'}
                        >
                          {stage.checkpoint_approved
                            ? 'CHECKPOINT APPROVED'
                            : 'APPROVAL REQUIRED'}
                        </StageChip>
                      ) : null}
                    </div>
                  </div>
                </div>

                {stage.requires_approval &&
                !stage.checkpoint_approved &&
                canSupervise &&
                onApproveCheckpoint ? (
                  <Button
                    size="sm"
                    variant="primary"
                    disabled={isMutating}
                    onClick={() => {
                      openConfirmation({
                        kind: 'checkpoint',
                        stageId: stage.stage_id,
                        stageLabel: stage.label,
                      });
                    }}
                  >
                    Approve Checkpoint
                  </Button>
                ) : null}
              </li>
            );
          })}
        </ol>
      </EditorialSection>

      {/* M14 Deterministic Assistive Recommendations */}
      <EditorialSection
        eyebrow="Assistive Intelligence (M14)"
        title="Deterministic Recommendations"
        description="Advisory suggestions requiring explicit human officer review — AI never mutates case state."
      >
        {recommendations.length === 0 ? (
          <p className="text-xs text-[var(--cipher-text-muted)]">
            No active recommendations for the current investigation state.
          </p>
        ) : (
          <div className="divide-y divide-[var(--cipher-editorial-row)]">
            {recommendations.map((rec) => {
              const noteDraft = recDecisionNoteByKey[rec.recommendation_key] ?? '';
              return (
                <div key={rec.recommendation_key} className="space-y-2 py-3 first:pt-0">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex flex-wrap items-center gap-2">
                      <Sparkles
                        className="h-3.5 w-3.5 text-[var(--cipher-brass-link)]"
                        aria-hidden="true"
                      />
                      <span className="text-sm font-semibold text-[var(--cipher-text-primary)]">
                        {rec.suggested_action}
                      </span>
                      <StageChip tone="info">{rec.category}</StageChip>
                      <StageChip tone="neutral">{rec.source_provenance}</StageChip>
                      {rec.review_decision ? (
                        <StageChip
                          tone={
                            rec.review_decision === 'ACCEPTED'
                              ? 'success'
                              : rec.review_decision === 'DISMISSED'
                                ? 'warning'
                                : 'info'
                          }
                        >
                          {rec.review_decision}
                        </StageChip>
                      ) : null}
                    </div>

                    {canMutate && onReviewRecommendation ? (
                      <div className="flex flex-wrap items-center gap-1.5">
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
                    ) : null}
                  </div>
                  <p className="text-xs text-[var(--cipher-text-secondary)]">
                    {rec.reason}
                  </p>
                  {canMutate && onReviewRecommendation ? (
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
                      className="max-w-md text-xs"
                    />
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
      </EditorialSection>

      {/* Tasks & Investigation Notes */}
      <EditorialSection
        eyebrow="Execution Tracking"
        title="Investigation Tasks & Officer Notes"
        actions={
          canMutate ? (
            <div className="flex flex-wrap gap-2">
              {onCreateTask ? (
                <Button
                  size="sm"
                  variant="secondary"
                  onClick={() => {
                    setActiveDrawer('task');
                  }}
                >
                  Add Task
                </Button>
              ) : null}
              {onCreateNote ? (
                <Button
                  size="sm"
                  variant="secondary"
                  onClick={() => {
                    setActiveDrawer('note');
                  }}
                >
                  Add Note
                </Button>
              ) : null}
            </div>
          ) : null
        }
      >
        <div className="grid gap-6 lg:grid-cols-2">
          <div className="space-y-2.5">
            <h3 className="text-xs font-semibold uppercase tracking-[0.07em] text-[var(--cipher-text-muted)]">
              Stage Checklist ({String(tasks.length)})
            </h3>
            {tasks.length === 0 ? (
              <p className="text-xs italic text-[var(--cipher-text-muted)]">
                No stage tasks created yet.
              </p>
            ) : (
              <div className="divide-y divide-[var(--cipher-editorial-row)]">
                {tasks.map((task) => (
                  <div key={task.task_id} className="space-y-1.5 py-2.5 first:pt-0">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex flex-wrap items-center gap-1.5">
                        <span className="text-xs font-semibold text-[var(--cipher-text-primary)]">
                          {task.title}
                        </span>
                        <StageChip tone={taskTone(task.status)}>{task.status}</StageChip>
                        {task.is_required ? (
                          <StageChip tone="warning">REQUIRED</StageChip>
                        ) : null}
                      </div>
                      {canMutate &&
                      onUpdateTask &&
                      (task.status === 'PENDING' || task.status === 'IN_PROGRESS') ? (
                        <div className="flex gap-1.5">
                          <Button
                            size="sm"
                            variant="primary"
                            disabled={isMutating}
                            onClick={() => {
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
                            disabled={isMutating}
                            onClick={() => {
                              onUpdateTask(task.task_id, {
                                status: 'CANCELLED',
                                cancelled_reason: 'Superseded during case progression.',
                                expected_record_version: task.record_version,
                              });
                            }}
                          >
                            Cancel
                          </Button>
                        </div>
                      ) : null}
                    </div>
                    <p className="text-xs text-[var(--cipher-text-secondary)]">
                      {formatStageLabel(task.workflow_stage_id)}
                      {task.description ? ` · ${task.description}` : ''}
                    </p>
                    {task.completion_notes ? (
                      <p className="text-xs text-[var(--cipher-text-muted)]">
                        Outcome: {task.completion_notes}
                      </p>
                    ) : null}
                  </div>
                ))}
              </div>
            )}
          </div>

          <div className="space-y-2.5">
            <h3 className="text-xs font-semibold uppercase tracking-[0.07em] text-[var(--cipher-text-muted)]">
              Officer Investigation Notes ({String(notes.length)})
            </h3>
            {notes.length === 0 ? (
              <p className="text-xs italic text-[var(--cipher-text-muted)]">
                No officer investigation notes recorded yet.
              </p>
            ) : (
              <div className="divide-y divide-[var(--cipher-editorial-row)]">
                {notes.map((note) => (
                  <div key={note.note_id} className="space-y-1.5 py-2.5 first:pt-0">
                    <div className="flex flex-wrap items-center justify-between gap-1.5">
                      <div className="flex flex-wrap items-center gap-1.5">
                        <StageChip tone="info">{note.note_type}</StageChip>
                        <StageChip tone="neutral">{note.visibility}</StageChip>
                        {(note.revision_history?.length ?? 0) > 0 ? (
                          <StageChip tone="warning">
                            rev {String(note.revision_number)}
                          </StageChip>
                        ) : null}
                      </div>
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
                    <p className="whitespace-pre-wrap text-xs text-[var(--cipher-text-primary)]">
                      {note.body}
                    </p>
                    <p className="text-[11px] text-[var(--cipher-text-muted)]">
                      By {note.author_name} ({note.author_role})
                    </p>
                    {reviseTargetId === note.note_id && onReviseNote ? (
                      <div className="space-y-2 rounded-[var(--cipher-radius-sm)] bg-[var(--cipher-bg)] p-2.5">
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
            )}
          </div>
        </div>
      </EditorialSection>

      {/* M15 Coordination & M16 Info Request / Resolution Proposals */}
      <EditorialSection
        eyebrow="Inter-Unit & Closure Governance (M15 · M16)"
        title="Coordination, Citizen Info Requests & Resolution Proposals"
        actions={
          canMutate ? (
            <div className="flex flex-wrap gap-2">
              {onCreateCoordination ? (
                <Button
                  size="sm"
                  variant="secondary"
                  onClick={() => {
                    setActiveDrawer('coordination');
                  }}
                >
                  <GitBranch className="h-3.5 w-3.5" aria-hidden="true" />
                  Request Coordination
                </Button>
              ) : null}
              {onSubmitInfoRequest ? (
                <Button
                  size="sm"
                  variant="outline"
                  onClick={() => {
                    setActiveDrawer('info');
                  }}
                >
                  <MessageSquarePlus className="h-3.5 w-3.5" aria-hidden="true" />
                  Request Citizen Info
                </Button>
              ) : null}
              {onCreateResolutionProposal ? (
                <Button
                  size="sm"
                  variant="primary"
                  onClick={() => {
                    setActiveDrawer('resolution');
                  }}
                >
                  <Send className="h-3.5 w-3.5" aria-hidden="true" />
                  Propose Resolution
                </Button>
              ) : null}
            </div>
          ) : null
        }
      >
        <div className="grid gap-6 lg:grid-cols-2">
          <div className="space-y-2.5">
            <h3 className="text-xs font-semibold uppercase tracking-[0.07em] text-[var(--cipher-text-muted)]">
              Coordination &amp; Transfers ({String(coordRequests.length)})
            </h3>
            {coordRequests.length === 0 ? (
              <p className="text-xs italic text-[var(--cipher-text-muted)]">
                No coordination or transfer requests open.
              </p>
            ) : (
              <div className="divide-y divide-[var(--cipher-editorial-row)]">
                {coordRequests.map((req) => (
                  <div key={req.request_id} className="space-y-1.5 py-2.5 first:pt-0">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex flex-wrap items-center gap-1.5">
                        <StageChip tone="info">{req.request_type}</StageChip>
                        <StageChip
                          tone={
                            req.status === 'APPROVED' || req.status === 'COMPLETED'
                              ? 'success'
                              : req.status === 'REJECTED'
                                ? 'warning'
                                : 'neutral'
                          }
                        >
                          {req.status}
                        </StageChip>
                      </div>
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
                    <p className="text-xs text-[var(--cipher-text-primary)]">
                      {req.reason}
                    </p>
                    {req.target_department_id ? (
                      <p className="text-[11px] text-[var(--cipher-text-muted)]">
                        Target: {formatDepartmentLabel(req.target_department_id)} (
                        <span className="font-mono">{req.target_department_id}</span>)
                      </p>
                    ) : null}
                  </div>
                ))}
              </div>
            )}
          </div>

          <div className="space-y-2.5">
            <h3 className="text-xs font-semibold uppercase tracking-[0.07em] text-[var(--cipher-text-muted)]">
              Resolution Proposals ({String(resolutionProposals.length)})
            </h3>
            {resolutionProposals.length === 0 ? (
              <p className="text-xs italic text-[var(--cipher-text-muted)]">
                No case resolution proposals submitted yet.
              </p>
            ) : (
              <div className="divide-y divide-[var(--cipher-editorial-row)]">
                {resolutionProposals.map((prop) => (
                  <div key={prop.proposal_id} className="space-y-1.5 py-2.5 first:pt-0">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex flex-wrap items-center gap-1.5">
                        <StageChip tone="info">{prop.outcome_category}</StageChip>
                        <StageChip
                          tone={
                            prop.status === 'APPROVED'
                              ? 'success'
                              : prop.status === 'REJECTED'
                                ? 'warning'
                                : 'neutral'
                          }
                        >
                          {prop.status}
                        </StageChip>
                      </div>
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
                            Approve Resolution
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
                    <p className="text-xs font-medium text-[var(--cipher-text-primary)]">
                      {prop.findings_summary}
                    </p>
                    <p className="text-xs text-[var(--cipher-text-secondary)]">
                      Action: {prop.action_taken}
                    </p>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      </EditorialSection>

      {/* Contextual Action Drawers */}
      <EditorialDrawer
        open={activeDrawer === 'assign' && Boolean(detail)}
        onOpenChange={(open) => {
          if (!open) setActiveDrawer(null);
        }}
        title="Assign Investigating Officer"
        description={
          detail
            ? `${detail.case_reference} · ${formatDepartmentLabel(detail.department_id)}`
            : undefined
        }
      >
        {detail ? (
          <div className="space-y-4">
            <EditorialLine
              label="Current Officer"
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
      </EditorialDrawer>

      <EditorialDrawer
        open={activeDrawer === 'task'}
        onOpenChange={(open) => {
          if (!open) setActiveDrawer(null);
        }}
        title="Add Investigation Task"
        description={`Current stage: ${formatStageLabel(workflow.current_stage_id)}`}
      >
        {onCreateTask ? (
          <div className="space-y-3 text-xs">
            <div className="space-y-1.5">
              <Label htmlFor="wf-new-task-title">Task Title</Label>
              <Input
                id="wf-new-task-title"
                value={taskTitle}
                onChange={(e) => {
                  setTaskTitle(e.target.value);
                }}
                placeholder="e.g., Verify merchant UPI KYC"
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
              Required before exiting current stage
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
        title="Add Officer Note"
        description="Structured investigation notes are preserved in the case audit trail."
      >
        {onCreateNote ? (
          <div className="space-y-3 text-xs">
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
                  setNoteVisibility(v as InvestigationNoteCreateRequestApi['visibility']);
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
      </EditorialDrawer>

      <EditorialDrawer
        open={activeDrawer === 'coordination'}
        onOpenChange={(open) => {
          if (!open) setActiveDrawer(null);
        }}
        title="Request Coordination / Transfer (M15)"
        description="Specify target department and formal justification."
      >
        {onCreateCoordination ? (
          <div className="space-y-3 text-xs">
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
              <Label htmlFor="wf-coord-dept">Target Department Code</Label>
              <Input
                id="wf-coord-dept"
                value={coordTargetDept}
                onChange={(e) => {
                  setCoordTargetDept(e.target.value);
                }}
                placeholder="e.g., DEPT_CYBER_FORENSICS"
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
      </EditorialDrawer>

      <EditorialDrawer
        open={activeDrawer === 'info'}
        onOpenChange={(open) => {
          if (!open) setActiveDrawer(null);
        }}
        title="Request Additional Citizen Information"
        description="Creates an official clarification request on the workflow and citizen communication channel."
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
        title="Propose Case Resolution (M16)"
        description="Submit findings and action taken for supervisory approval."
      >
        {onCreateResolutionProposal ? (
          <div className="space-y-3 text-xs">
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
      </EditorialDrawer>

      {/* Supervisory / Stage Transition Confirmation Dialog (M22-07) */}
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
            ? `Advance workflow to ${pendingConfirm.stageLabel}?`
            : pendingConfirm?.kind === 'checkpoint'
              ? `Approve checkpoint for ${pendingConfirm.stageLabel}?`
              : pendingConfirm?.kind === 'coord'
                ? `${pendingConfirm.decision === 'APPROVED' ? 'Approve' : 'Reject'} coordination request?`
                : pendingConfirm?.kind === 'resolution'
                  ? `${pendingConfirm.decision === 'APPROVED' ? 'Approve' : 'Return'} resolution proposal?`
                  : 'Confirm workflow action'
        }
        description="This action writes a permanent workflow and audit ledger record. Provide explicit justification below."
        confirmLabel="Confirm Action"
        destructive={
          pendingConfirm?.kind === 'coord' && pendingConfirm.decision === 'REJECTED'
        }
        onConfirm={handleExecuteConfirm}
      >
        <div className="space-y-1.5">
          <Label htmlFor="wf-confirm-rationale">Officer Rationale (Min 10 chars)</Label>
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
