import { useState } from 'react';
import { InformationCard, MetricCard } from '@/shared/components/data-display';
import { ErrorState, LoadingSkeleton } from '@/shared/components/feedback';
import { ContentGrid } from '@/shared/components/layout';
import { Button } from '@/shared/components/ui';

function StatusBadge({
  tone,
  children,
}: {
  tone: 'success' | 'info' | 'warning' | 'neutral';
  children: React.ReactNode;
}) {
  const toneClass =
    tone === 'success'
      ? 'border-[var(--cipher-status-success-border)] bg-[var(--cipher-status-success-bg)] text-[var(--cipher-status-success-text)]'
      : tone === 'warning'
        ? 'border-[var(--cipher-status-warning-border)] bg-[var(--cipher-status-warning-bg)] text-[var(--cipher-status-warning-text)]'
        : tone === 'info'
          ? 'border-[var(--cipher-status-info-border)] bg-[var(--cipher-status-info-bg)] text-[var(--cipher-status-info-text)]'
          : 'border-[var(--cipher-border)] bg-[var(--cipher-surface)] text-[var(--cipher-text-secondary)]';
  return (
    <span
      className={`inline-flex items-center rounded-[var(--cipher-radius-sm)] border px-1.5 py-0.5 font-mono text-[10px] font-semibold ${toneClass}`}
    >
      {children}
    </span>
  );
}
import type {
  CaseWorkflowWorkspaceApiResponse,
  CoordinationRequestCreateApi,
  CoordinationRequestDecisionApi,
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

export interface CaseWorkflowWorkspacePanelProps {
  workflow: CaseWorkflowWorkspaceApiResponse | null;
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

function taskTone(status: string): 'success' | 'info' | 'warning' | 'neutral' {
  if (status === 'COMPLETED') return 'success';
  if (status === 'IN_PROGRESS') return 'info';
  if (status === 'CANCELLED') return 'warning';
  return 'neutral';
}

export function CaseWorkflowWorkspacePanel({
  workflow,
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
  const [transitionReason, setTransitionReason] = useState(
    'Stage requirements verified and ready to advance.',
  );
  const [checkpointReason, setCheckpointReason] = useState(
    'Supervisory checkpoint verified for continued investigation.',
  );
  const [taskTitle, setTaskTitle] = useState('');
  const [taskDescription, setTaskDescription] = useState('');
  const [taskRequired, setTaskRequired] = useState(false);

  const [noteType, setNoteType] =
    useState<InvestigationNoteCreateRequestApi['note_type']>('OBSERVATION');
  const [noteVisibility, setNoteVisibility] =
    useState<InvestigationNoteCreateRequestApi['visibility']>('INTERNAL_ONLY');
  const [noteBody, setNoteBody] = useState('');

  const [coordType, setCoordType] = useState<
    CoordinationRequestCreateApi['request_type']
  >('INTERDEPARTMENTAL_COORDINATION');
  const [coordTargetDept, setCoordTargetDept] = useState('DEPT_CYBER_FORENSICS');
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

  return (
    <div className="space-y-4" data-testid="case-workflow-workspace">
      {actionFeedback ? (
        <div
          role="status"
          className="rounded-[var(--cipher-radius-md)] border border-[var(--cipher-status-success-border)] bg-[var(--cipher-status-success-bg)] px-3 py-2 text-xs text-[var(--cipher-status-success-text)]"
        >
          <strong>Workflow updated:</strong> {actionFeedback}
        </div>
      ) : null}
      {actionError ? (
        <div
          role="alert"
          className="rounded-[var(--cipher-radius-md)] border border-[var(--cipher-status-danger-border)] bg-[var(--cipher-status-danger-bg)] px-3 py-2 text-xs text-[var(--cipher-status-danger-text)]"
        >
          <strong>Workflow action failed:</strong> {actionError}
        </div>
      ) : null}

      {/* M13: Workflow Progress & Stage Transitions */}
      <InformationCard
        title={`Dynamic Investigation Workflow — ${workflow.workflow_label} (M13)`}
        description={`Provenance: ${workflow.workflow_provenance} · ${workflow.workflow_id} (${workflow.workflow_version}) · Next: ${workflow.next_recommended_action}`}
      >
        <div className="space-y-4">
          <ContentGrid columns={4}>
            <MetricCard
              label="Progress"
              value={`${String(Math.round(workflow.progress_pct))}%`}
              helperText={`${String(completedCount)} / ${String(activeStages.length)} active stages`}
              tone="info"
            />
            <MetricCard
              label="Current Stage"
              value={`Stage #${String(currentStage?.order ?? 1)}`}
              helperText={`${workflow.current_stage_id} · v${String(workflow.record_version)}`}
              tone="neutral"
            />
            <MetricCard
              label="Open Tasks"
              value={String(
                tasks.filter((t) => t.status === 'PENDING' || t.status === 'IN_PROGRESS')
                  .length,
              )}
              helperText={`${String(tasks.length)} total tasks`}
              tone="neutral"
            />
            <MetricCard
              label="Recommendations"
              value={String(recommendations.length)}
              helperText="Assistive only · Human sign-off"
              tone="success"
            />
          </ContentGrid>

          <p className="text-xs text-[var(--cipher-text-muted)]">
            {workflow.provenance_notice}
          </p>

          <div className="space-y-2">
            {stages
              .filter((s) => s.is_active_condition)
              .map((stage) => (
                <div
                  key={stage.stage_id}
                  className="flex flex-col gap-2 rounded-[var(--cipher-radius-md)] border border-[var(--cipher-border)] bg-[var(--cipher-surface-alt)] p-3 sm:flex-row sm:items-center sm:justify-between"
                >
                  <div className="space-y-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-mono text-xs text-[var(--cipher-text-muted)]">
                        #{String(stage.order)}
                      </span>
                      <span className="text-sm font-semibold text-[var(--cipher-text-primary)]">
                        {stage.label}
                      </span>
                      <StatusBadge
                        tone={
                          stage.is_completed
                            ? 'success'
                            : stage.is_current
                              ? 'info'
                              : 'neutral'
                        }
                      >
                        {stage.is_completed
                          ? 'COMPLETED'
                          : stage.is_current
                            ? 'CURRENT'
                            : 'UPCOMING'}
                      </StatusBadge>
                      {!stage.required ? (
                        <StatusBadge tone="info">CONDITIONAL</StatusBadge>
                      ) : null}
                      {stage.requires_approval ? (
                        <StatusBadge
                          tone={stage.checkpoint_approved ? 'success' : 'warning'}
                        >
                          {stage.checkpoint_approved
                            ? 'CHECKPOINT APPROVED'
                            : 'APPROVAL REQUIRED'}
                        </StatusBadge>
                      ) : null}
                    </div>
                  </div>

                  {stage.requires_approval &&
                  !stage.checkpoint_approved &&
                  canSupervise &&
                  onApproveCheckpoint ? (
                    <div className="flex flex-wrap items-center gap-2">
                      <input
                        type="text"
                        value={checkpointReason}
                        onChange={(e) => {
                          setCheckpointReason(e.target.value);
                        }}
                        aria-label={`Checkpoint approval rationale for ${stage.stage_id}`}
                        className="rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-border)] bg-[var(--cipher-surface)] px-2 py-1 text-xs text-[var(--cipher-text-primary)]"
                      />
                      <Button
                        size="sm"
                        variant="primary"
                        disabled={isMutating || checkpointReason.trim().length < 10}
                        onClick={() => {
                          onApproveCheckpoint(stage.stage_id, {
                            reason: checkpointReason.trim(),
                            expected_record_version: workflow.record_version,
                          });
                        }}
                      >
                        Approve Checkpoint
                      </Button>
                    </div>
                  ) : null}
                </div>
              ))}
          </div>

          {canMutate && allowedNextStages.length > 0 && onTransitionStage ? (
            <div className="flex flex-col gap-2 rounded-[var(--cipher-radius-md)] border border-[var(--cipher-border)] bg-[var(--cipher-surface)] p-3 sm:flex-row sm:items-center">
              <input
                type="text"
                value={transitionReason}
                onChange={(e) => {
                  setTransitionReason(e.target.value);
                }}
                aria-label="Stage transition rationale"
                placeholder="Transition rationale (min 10 chars)"
                className="flex-1 rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-border)] bg-[var(--cipher-surface-alt)] px-2.5 py-1.5 text-xs text-[var(--cipher-text-primary)]"
              />
              <div className="flex flex-wrap gap-2">
                {allowedNextStages.map((nextStageId) => (
                  <Button
                    key={nextStageId}
                    size="sm"
                    variant="primary"
                    disabled={isMutating || transitionReason.trim().length < 10}
                    onClick={() => {
                      onTransitionStage({
                        target_stage_id: nextStageId,
                        reason: transitionReason.trim(),
                        expected_record_version: workflow.record_version,
                      });
                    }}
                  >
                    Advance to {nextStageId}
                  </Button>
                ))}
              </div>
            </div>
          ) : null}
        </div>
      </InformationCard>

      {/* M14: Deterministic Assistive Recommendations */}
      <InformationCard
        title="Assistive Investigation Recommendations (M14)"
        description="Deterministic, explainable guidance derived from case classification, stage, SLA, and duplicates. Human officer sign-off required — AI never auto-executes."
      >
        <div className="space-y-2">
          {recommendations.length === 0 ? (
            <p className="text-xs text-[var(--cipher-text-muted)]">
              No active recommendations for the current case state.
            </p>
          ) : (
            recommendations.map((rec) => (
              <div
                key={rec.recommendation_key}
                className="flex flex-col gap-2 rounded-[var(--cipher-radius-md)] border border-[var(--cipher-border)] bg-[var(--cipher-surface-alt)] p-3"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="text-sm font-semibold text-[var(--cipher-text-primary)]">
                      {rec.suggested_action}
                    </span>
                    <StatusBadge tone="info">{rec.category}</StatusBadge>
                    <StatusBadge tone="neutral">{rec.source_provenance}</StatusBadge>
                    {rec.review_decision ? (
                      <StatusBadge
                        tone={
                          rec.review_decision === 'ACCEPTED'
                            ? 'success'
                            : rec.review_decision === 'DISMISSED'
                              ? 'warning'
                              : 'info'
                        }
                      >
                        {rec.review_decision}
                      </StatusBadge>
                    ) : null}
                  </div>
                  {canMutate && onReviewRecommendation ? (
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
                              'Accepted by reviewing officer for investigation checklist.',
                          });
                        }}
                      >
                        Accept
                      </Button>
                      <Button
                        size="sm"
                        variant="secondary"
                        disabled={isMutating}
                        onClick={() => {
                          onReviewRecommendation({
                            recommendation_key: rec.recommendation_key,
                            suggested_action: rec.suggested_action,
                            decision: 'MODIFIED',
                            reason: 'Adapted by reviewing officer to local case context.',
                          });
                        }}
                      >
                        Modify
                      </Button>
                      <Button
                        size="sm"
                        variant="secondary"
                        disabled={isMutating}
                        onClick={() => {
                          onReviewRecommendation({
                            recommendation_key: rec.recommendation_key,
                            suggested_action: rec.suggested_action,
                            decision: 'DISMISSED',
                            reason:
                              'Not applicable based on current officer verification.',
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
                {rec.review_note ? (
                  <p className="text-xs text-[var(--cipher-text-muted)]">
                    Officer feedback ({rec.reviewed_by_name}): {rec.review_note}
                  </p>
                ) : null}
              </div>
            ))
          )}
        </div>
      </InformationCard>

      {/* Investigation Tasks & Officer Notes */}
      <ContentGrid columns={2}>
        <InformationCard
          title="Investigation Tasks"
          description="Persistent stage tasks with dependency checks and non-destructive cancellation."
        >
          <div className="space-y-3">
            <div className="space-y-2">
              {tasks.map((task) => (
                <div
                  key={task.task_id}
                  className="rounded-[var(--cipher-radius-md)] border border-[var(--cipher-border)] bg-[var(--cipher-surface-alt)] p-2.5"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex flex-wrap items-center gap-1.5">
                      <span className="text-xs font-semibold text-[var(--cipher-text-primary)]">
                        {task.title}
                      </span>
                      <StatusBadge tone={taskTone(task.status)}>
                        {task.status}
                      </StatusBadge>
                      {task.is_required ? (
                        <StatusBadge tone="warning">REQUIRED</StatusBadge>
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
                                'Completed and verified by assigned officer.',
                              expected_record_version: task.record_version,
                            });
                          }}
                        >
                          Complete
                        </Button>
                        <Button
                          size="sm"
                          variant="secondary"
                          disabled={isMutating}
                          onClick={() => {
                            onUpdateTask(task.task_id, {
                              status: 'CANCELLED',
                              cancelled_reason:
                                'Cancelled as superseded with audit record.',
                              expected_record_version: task.record_version,
                            });
                          }}
                        >
                          Cancel
                        </Button>
                      </div>
                    ) : null}
                  </div>
                  <p className="mt-1 text-xs text-[var(--cipher-text-secondary)]">
                    Stage: <span className="font-mono">{task.workflow_stage_id}</span>
                    {task.description ? ` · ${task.description}` : ''}
                  </p>
                  {task.completion_notes ? (
                    <p className="mt-1 text-xs text-[var(--cipher-text-muted)]">
                      Outcome: {task.completion_notes}
                    </p>
                  ) : null}
                </div>
              ))}
            </div>

            {canMutate && onCreateTask ? (
              <div className="space-y-2 rounded-[var(--cipher-radius-md)] border border-[var(--cipher-border)] bg-[var(--cipher-surface)] p-2.5">
                <p className="text-xs font-semibold text-[var(--cipher-text-primary)]">
                  Add Investigation Task
                </p>
                <input
                  type="text"
                  value={taskTitle}
                  onChange={(e) => {
                    setTaskTitle(e.target.value);
                  }}
                  placeholder="Task title (e.g., Verify merchant UPI KYC)"
                  aria-label="New investigation task title"
                  className="w-full rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-border)] bg-[var(--cipher-surface-alt)] px-2 py-1 text-xs text-[var(--cipher-text-primary)]"
                />
                <input
                  type="text"
                  value={taskDescription}
                  onChange={(e) => {
                    setTaskDescription(e.target.value);
                  }}
                  placeholder="Optional description"
                  aria-label="New investigation task description"
                  className="w-full rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-border)] bg-[var(--cipher-surface-alt)] px-2 py-1 text-xs text-[var(--cipher-text-primary)]"
                />
                <div className="flex items-center justify-between gap-2">
                  <label className="flex items-center gap-1.5 text-xs text-[var(--cipher-text-secondary)]">
                    <input
                      type="checkbox"
                      checked={taskRequired}
                      onChange={(e) => {
                        setTaskRequired(e.target.checked);
                      }}
                    />
                    Required for stage exit
                  </label>
                  <Button
                    size="sm"
                    variant="secondary"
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
                    }}
                  >
                    Add Task
                  </Button>
                </div>
              </div>
            ) : null}
          </div>
        </InformationCard>

        <InformationCard
          title="Officer Investigation Notes"
          description="Append-only revision history. Notes are never silently deleted or overwritten."
        >
          <div className="space-y-3">
            <div className="space-y-2">
              {notes.length === 0 ? (
                <p className="text-xs text-[var(--cipher-text-muted)]">
                  No investigation notes recorded yet.
                </p>
              ) : (
                notes.map((note) => (
                  <div
                    key={note.note_id}
                    className="rounded-[var(--cipher-radius-md)] border border-[var(--cipher-border)] bg-[var(--cipher-surface-alt)] p-2.5"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-1.5">
                      <div className="flex flex-wrap items-center gap-1.5">
                        <StatusBadge tone="info">{note.note_type}</StatusBadge>
                        <StatusBadge tone="neutral">{note.visibility}</StatusBadge>
                        {(note.revision_history?.length ?? 0) > 0 ? (
                          <StatusBadge tone="warning">
                            rev {String(note.revision_number)}
                          </StatusBadge>
                        ) : null}
                      </div>
                      {canMutate && onReviseNote ? (
                        <Button
                          size="sm"
                          variant="secondary"
                          disabled={isMutating}
                          onClick={() => {
                            onReviseNote(note.note_id, {
                              body: `${note.body}\n[Updated observation verified by officer.]`,
                              expected_record_version: note.record_version,
                            });
                          }}
                        >
                          Append Addendum
                        </Button>
                      ) : null}
                    </div>
                    <p className="mt-1.5 whitespace-pre-wrap text-xs text-[var(--cipher-text-primary)]">
                      {note.body}
                    </p>
                    <p className="mt-1 text-[11px] text-[var(--cipher-text-muted)]">
                      By {note.author_name} ({note.author_role})
                    </p>
                  </div>
                ))
              )}
            </div>

            {canMutate && onCreateNote ? (
              <div className="space-y-2 rounded-[var(--cipher-radius-md)] border border-[var(--cipher-border)] bg-[var(--cipher-surface)] p-2.5">
                <div className="flex flex-wrap gap-2">
                  <select
                    value={noteType}
                    onChange={(e) => {
                      setNoteType(
                        e.target.value as InvestigationNoteCreateRequestApi['note_type'],
                      );
                    }}
                    aria-label="Investigation note type"
                    className="rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-border)] bg-[var(--cipher-surface-alt)] px-2 py-1 text-xs text-[var(--cipher-text-primary)]"
                  >
                    <option value="OBSERVATION">Observation</option>
                    <option value="INTERNAL">Internal Note</option>
                    <option value="ACTION_RECORD">Action Record</option>
                    <option value="FOLLOW_UP">Follow-up Reminder</option>
                  </select>
                  <select
                    value={noteVisibility}
                    onChange={(e) => {
                      setNoteVisibility(
                        e.target.value as InvestigationNoteCreateRequestApi['visibility'],
                      );
                    }}
                    aria-label="Investigation note visibility"
                    className="rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-border)] bg-[var(--cipher-surface-alt)] px-2 py-1 text-xs text-[var(--cipher-text-primary)]"
                  >
                    <option value="INTERNAL_ONLY">Internal Only</option>
                    <option value="SUPERVISOR_ONLY">Supervisor Only</option>
                    <option value="CITIZEN_PREPARED_DRAFT">Citizen Prepared Draft</option>
                  </select>
                </div>
                <textarea
                  rows={2}
                  value={noteBody}
                  onChange={(e) => {
                    setNoteBody(e.target.value);
                  }}
                  placeholder="Record factual investigation observation (min 5 chars)"
                  aria-label="Investigation note content"
                  className="w-full rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-border)] bg-[var(--cipher-surface-alt)] px-2 py-1 text-xs text-[var(--cipher-text-primary)]"
                />
                <Button
                  size="sm"
                  variant="secondary"
                  disabled={isMutating || noteBody.trim().length < 5}
                  onClick={() => {
                    onCreateNote({
                      note_type: noteType,
                      visibility: noteVisibility,
                      body: noteBody.trim(),
                    });
                    setNoteBody('');
                  }}
                >
                  Save Note
                </Button>
              </div>
            ) : null}
          </div>
        </InformationCard>
      </ContentGrid>

      {/* M15 Coordination & M16 Info Request / Resolution Proposals */}
      <ContentGrid columns={2}>
        <InformationCard
          title="Coordination, Reassignment & Transfers (M15)"
          description="Request interdepartmental coordination, reassignment, or authorized jurisdiction transfer."
        >
          <div className="space-y-3">
            {coordRequests.map((req) => (
              <div
                key={req.request_id}
                className="rounded-[var(--cipher-radius-md)] border border-[var(--cipher-border)] bg-[var(--cipher-surface-alt)] p-2.5"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex flex-wrap items-center gap-1.5">
                    <StatusBadge tone="info">{req.request_type}</StatusBadge>
                    <StatusBadge
                      tone={
                        req.status === 'APPROVED' || req.status === 'COMPLETED'
                          ? 'success'
                          : req.status === 'REJECTED'
                            ? 'warning'
                            : 'neutral'
                      }
                    >
                      {req.status}
                    </StatusBadge>
                  </div>
                  {req.status === 'OPEN' && canSupervise && onDecideCoordination ? (
                    <div className="flex gap-1.5">
                      <Button
                        size="sm"
                        variant="primary"
                        disabled={isMutating}
                        onClick={() => {
                          onDecideCoordination(req.request_id, {
                            decision: 'APPROVED',
                            decision_note:
                              'Approved by supervisor for interdepartmental action.',
                            expected_record_version: req.record_version,
                          });
                        }}
                      >
                        Approve
                      </Button>
                      <Button
                        size="sm"
                        variant="secondary"
                        disabled={isMutating}
                        onClick={() => {
                          onDecideCoordination(req.request_id, {
                            decision: 'REJECTED',
                            decision_note:
                              'Rejected by supervisor after workload review.',
                            expected_record_version: req.record_version,
                          });
                        }}
                      >
                        Reject
                      </Button>
                    </div>
                  ) : null}
                </div>
                <p className="mt-1 text-xs text-[var(--cipher-text-primary)]">
                  {req.reason}
                </p>
                {req.target_department_id ? (
                  <p className="text-[11px] text-[var(--cipher-text-muted)]">
                    Target department:{' '}
                    <span className="font-mono">{req.target_department_id}</span>
                  </p>
                ) : null}
              </div>
            ))}

            {canMutate && onCreateCoordination ? (
              <div className="space-y-2 rounded-[var(--cipher-radius-md)] border border-[var(--cipher-border)] bg-[var(--cipher-surface)] p-2.5">
                <select
                  value={coordType}
                  onChange={(e) => {
                    setCoordType(
                      e.target.value as CoordinationRequestCreateApi['request_type'],
                    );
                  }}
                  aria-label="Coordination request type"
                  className="w-full rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-border)] bg-[var(--cipher-surface-alt)] px-2 py-1 text-xs text-[var(--cipher-text-primary)]"
                >
                  <option value="INTERDEPARTMENTAL_COORDINATION">
                    Interdepartmental Coordination
                  </option>
                  <option value="REASSIGNMENT_REQUEST">
                    Officer Reassignment Request
                  </option>
                  <option value="JURISDICTION_TRANSFER">Jurisdiction Transfer</option>
                </select>
                <input
                  type="text"
                  value={coordTargetDept}
                  onChange={(e) => {
                    setCoordTargetDept(e.target.value);
                  }}
                  placeholder="Target department ID"
                  aria-label="Target department ID"
                  className="w-full rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-border)] bg-[var(--cipher-surface-alt)] px-2 py-1 text-xs text-[var(--cipher-text-primary)]"
                />
                <input
                  type="text"
                  value={coordReason}
                  onChange={(e) => {
                    setCoordReason(e.target.value);
                  }}
                  placeholder="Coordination rationale (min 10 chars)"
                  aria-label="Coordination rationale"
                  className="w-full rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-border)] bg-[var(--cipher-surface-alt)] px-2 py-1 text-xs text-[var(--cipher-text-primary)]"
                />
                <Button
                  size="sm"
                  variant="secondary"
                  disabled={isMutating || coordReason.trim().length < 10}
                  onClick={() => {
                    onCreateCoordination({
                      request_type: coordType,
                      target_department_id: coordTargetDept.trim() || undefined,
                      reason: coordReason.trim(),
                    });
                    setCoordReason('');
                  }}
                >
                  Submit Request
                </Button>
              </div>
            ) : null}
          </div>
        </InformationCard>

        <InformationCard
          title="Info Request & Resolution Proposals (M16)"
          description={workflow.citizen_communication_boundary_notice}
        >
          <div className="space-y-4">
            {resolutionProposals.map((prop) => (
              <div
                key={prop.proposal_id}
                className="rounded-[var(--cipher-radius-md)] border border-[var(--cipher-border)] bg-[var(--cipher-surface-alt)] p-2.5"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex flex-wrap items-center gap-1.5">
                    <StatusBadge tone="info">{prop.outcome_category}</StatusBadge>
                    <StatusBadge
                      tone={
                        prop.status === 'APPROVED'
                          ? 'success'
                          : prop.status === 'REJECTED'
                            ? 'warning'
                            : 'neutral'
                      }
                    >
                      {prop.status}
                    </StatusBadge>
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
                          onDecideResolutionProposal(prop.proposal_id, {
                            decision: 'APPROVED',
                            review_note:
                              'Supervisory review approved resolution proposal.',
                            expected_record_version: prop.record_version,
                            expected_grievance_version: grievanceVersion,
                          });
                        }}
                      >
                        Approve Resolution
                      </Button>
                      <Button
                        size="sm"
                        variant="secondary"
                        disabled={isMutating}
                        onClick={() => {
                          onDecideResolutionProposal(prop.proposal_id, {
                            decision: 'REJECTED',
                            review_note:
                              'Returned to officer for additional evidence verification.',
                            expected_record_version: prop.record_version,
                            expected_grievance_version: grievanceVersion,
                          });
                        }}
                      >
                        Return
                      </Button>
                    </div>
                  ) : null}
                </div>
                <p className="mt-1 text-xs font-medium text-[var(--cipher-text-primary)]">
                  {prop.findings_summary}
                </p>
                <p className="text-xs text-[var(--cipher-text-secondary)]">
                  Action: {prop.action_taken}
                </p>
              </div>
            ))}

            {canMutate && onCreateResolutionProposal ? (
              <div className="space-y-2 rounded-[var(--cipher-radius-md)] border border-[var(--cipher-border)] bg-[var(--cipher-surface)] p-2.5">
                <p className="text-xs font-semibold text-[var(--cipher-text-primary)]">
                  Propose Case Resolution
                </p>
                <select
                  value={resOutcome}
                  onChange={(e) => {
                    setResOutcome(
                      e.target.value as ResolutionProposalCreateApi['outcome_category'],
                    );
                  }}
                  aria-label="Resolution outcome category"
                  className="w-full rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-border)] bg-[var(--cipher-surface-alt)] px-2 py-1 text-xs text-[var(--cipher-text-primary)]"
                >
                  <option value="SUBSTANTIVE_RESOLUTION">Substantive Resolution</option>
                  <option value="ADMINISTRATIVE_DISPOSAL">Administrative Disposal</option>
                  <option value="DUPLICATE_LINKAGE">Duplicate Linkage</option>
                  <option value="CITIZEN_WITHDRAWAL">Citizen Withdrawal</option>
                  <option value="JURISDICTION_TRANSFER">Jurisdiction Transfer</option>
                </select>
                <input
                  type="text"
                  value={resFindings}
                  onChange={(e) => {
                    setResFindings(e.target.value);
                  }}
                  placeholder="Findings summary (min 15 chars)"
                  aria-label="Resolution findings summary"
                  className="w-full rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-border)] bg-[var(--cipher-surface-alt)] px-2 py-1 text-xs text-[var(--cipher-text-primary)]"
                />
                <input
                  type="text"
                  value={resActionTaken}
                  onChange={(e) => {
                    setResActionTaken(e.target.value);
                  }}
                  placeholder="Action taken (min 10 chars)"
                  aria-label="Resolution action taken"
                  className="w-full rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-border)] bg-[var(--cipher-surface-alt)] px-2 py-1 text-xs text-[var(--cipher-text-primary)]"
                />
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
                  }}
                >
                  Submit Proposal
                </Button>
              </div>
            ) : null}

            {canMutate && onSubmitInfoRequest ? (
              <div className="space-y-2 rounded-[var(--cipher-radius-md)] border border-[var(--cipher-border)] bg-[var(--cipher-surface)] p-2.5">
                <p className="text-xs font-semibold text-[var(--cipher-text-primary)]">
                  Request Additional Information (Workflow &amp; Citizen Communication)
                </p>
                <input
                  type="text"
                  value={infoRequestedItems}
                  onChange={(e) => {
                    setInfoRequestedItems(e.target.value);
                  }}
                  placeholder="Requested documents/details (min 10 chars)"
                  aria-label="Information request items"
                  className="w-full rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-border)] bg-[var(--cipher-surface-alt)] px-2 py-1 text-xs text-[var(--cipher-text-primary)]"
                />
                <input
                  type="text"
                  value={infoReason}
                  onChange={(e) => {
                    setInfoReason(e.target.value);
                  }}
                  placeholder="Reason for clarification (min 10 chars)"
                  aria-label="Information request reason"
                  className="w-full rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-border)] bg-[var(--cipher-surface-alt)] px-2 py-1 text-xs text-[var(--cipher-text-primary)]"
                />
                <Button
                  size="sm"
                  variant="secondary"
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
                  }}
                >
                  Record Info Request
                </Button>
              </div>
            ) : null}
          </div>
        </InformationCard>
      </ContentGrid>
    </div>
  );
}
