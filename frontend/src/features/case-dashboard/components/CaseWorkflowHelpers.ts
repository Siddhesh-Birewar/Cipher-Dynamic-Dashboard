import type { CaseWorkflowWorkspaceApiResponse, GrievanceDetail } from '@/shared/api';
import {
  formatStageLabel,
  humanizeStageTokens,
} from '@/shared/utils/grievance-presentation';

export function formatHumanLabel(raw: string): string {
  return raw
    .replace(/[_-]+/g, ' ')
    .toLowerCase()
    .replace(/\b\w/g, (ch) => ch.toUpperCase());
}

export interface WorkflowGuidanceState {
  headline: string;
  detailText: string;
  readyToAdvance: boolean;
  readyForResolution: boolean;
  blockedReason: string | null;
}

export function deriveWorkflowGuidance(
  workflow: CaseWorkflowWorkspaceApiResponse,
  detail?: GrievanceDetail,
): WorkflowGuidanceState {
  const canMutate = workflow.can_mutate_workflow;
  const canSupervise = workflow.can_approve_checkpoints_and_resolutions;
  const stages = (workflow.stages ?? []).filter((s) => s.is_active_condition);
  const currentStage = (workflow.stages ?? []).find((s) => s.is_current);
  const currentStageLabel =
    currentStage?.label ?? formatStageLabel(workflow.current_stage_id);
  const allowedNextStages = currentStage?.allowed_next_stages ?? [];
  const stageLabelById = new Map(stages.map((s) => [s.stage_id, s.label]));

  const currentStageTasks = (workflow.tasks ?? []).filter(
    (t) => t.workflow_stage_id === workflow.current_stage_id,
  );
  const currentStageOpenTasks = currentStageTasks.filter(
    (t) => t.status === 'PENDING' || t.status === 'IN_PROGRESS',
  );
  const currentStageRequiredOpen = currentStageOpenTasks.filter((t) => t.is_required);
  const checkpointBlocking = Boolean(
    currentStage?.requires_approval && !currentStage.checkpoint_approved,
  );

  const proposals = workflow.resolution_proposals ?? [];
  const pendingProposalsCount = proposals.filter((p) => p.status === 'PROPOSED').length;
  const approvedProposalsCount = proposals.filter((p) => p.status === 'APPROVED').length;
  const isClosedOrResolved = detail?.status === 'RESOLVED' || detail?.status === 'CLOSED';
  const isReopened = detail?.status === 'REOPENED';

  const blockedReason = !canMutate
    ? 'Stage advancement is unavailable for read-only inspection roles.'
    : currentStageRequiredOpen.length > 0
      ? `Complete ${String(currentStageRequiredOpen.length)} required task${
          currentStageRequiredOpen.length === 1 ? '' : 's'
        } in ${currentStageLabel} before advancing.`
      : checkpointBlocking
        ? `Supervisory checkpoint approval is required for ${currentStageLabel} before advancing.`
        : null;

  if (!canMutate) {
    return {
      headline: 'Read-only workflow view',
      detailText:
        'Your active role allows reviewing stage progress, tasks, and resolution history without modifying investigation state.',
      readyToAdvance: false,
      readyForResolution: false,
      blockedReason,
    };
  }

  if (currentStageRequiredOpen.length > 0) {
    const rawBackendHint = workflow.next_recommended_action
      ? humanizeStageTokens(workflow.next_recommended_action, stageLabelById)
      : '';
    const detailText = rawBackendHint
      ? rawBackendHint
      : `Complete the ${String(currentStageRequiredOpen.length)} required checklist item${
          currentStageRequiredOpen.length === 1 ? '' : 's'
        } below to unlock stage advancement.`;
    return {
      headline: `Complete ${String(currentStageRequiredOpen.length)} required task${
        currentStageRequiredOpen.length === 1 ? '' : 's'
      } in ${currentStageLabel}`,
      detailText,
      readyToAdvance: false,
      readyForResolution: false,
      blockedReason,
    };
  }

  if (checkpointBlocking) {
    return {
      headline: 'Supervisory checkpoint approval required',
      detailText: canSupervise
        ? `All required tasks in ${currentStageLabel} are complete. Approve the checkpoint to unlock the next stage.`
        : `All required tasks in ${currentStageLabel} are complete. An authorized supervisor must approve this checkpoint before advancing.`,
      readyToAdvance: false,
      readyForResolution: false,
      blockedReason,
    };
  }

  if (allowedNextStages.length > 0) {
    const optionalRemainingNote =
      currentStageOpenTasks.length > 0
        ? ` ${String(currentStageOpenTasks.length)} optional task${
            currentStageOpenTasks.length === 1 ? ' remains' : 's remain'
          } open in this stage.`
        : '';
    const singleNextId =
      allowedNextStages.length === 1 ? allowedNextStages[0] : undefined;
    const nextTargetText = singleNextId
      ? `Next stage: ${stageLabelById.get(singleNextId) ?? formatStageLabel(singleNextId)}.`
      : 'Select the appropriate next stage to continue the investigation.';
    return {
      headline: 'Required tasks completed. Ready to advance.',
      detailText: `${nextTargetText}${optionalRemainingNote}`.trim(),
      readyToAdvance: true,
      readyForResolution: false,
      blockedReason: null,
    };
  }

  if (pendingProposalsCount > 0) {
    return {
      headline: canSupervise
        ? 'Pending resolution proposal awaits supervisory review'
        : 'Resolution proposal submitted — awaiting supervisory review',
      detailText: canSupervise
        ? 'Review the proposed findings and action taken in Case resolution below to approve or return the proposal.'
        : 'An authorized supervisor must review the pending proposal before closing the case.',
      readyToAdvance: false,
      readyForResolution: true,
      blockedReason: null,
    };
  }

  if (isClosedOrResolved && approvedProposalsCount > 0) {
    return {
      headline: `Case ${formatHumanLabel(detail.status)} — resolution outcome recorded`,
      detailText:
        'View the approved resolution outcome or review closure options in Case resolution below.',
      readyToAdvance: false,
      readyForResolution: false,
      blockedReason: null,
    };
  }

  if (isReopened) {
    return {
      headline: `Case reopened at ${currentStageLabel}`,
      detailText:
        'Review prior investigation notes or submit an updated resolution proposal in Case resolution below.',
      readyToAdvance: false,
      readyForResolution: true,
      blockedReason: null,
    };
  }

  return {
    headline: 'Ready to propose case resolution',
    detailText:
      'All stage transitions and required tasks are complete. Submit a resolution proposal with findings and evidence below.',
    readyToAdvance: false,
    readyForResolution: true,
    blockedReason: null,
  };
}

export interface ResolutionReadinessSummary {
  totalProposals: number;
  pendingCount: number;
  approvedCount: number;
  rejectedCount: number;
  remainingStagesCount: number;
  remainingRequiredTasksCount: number;
  unapprovedCheckpointsCount: number;
  requirementsSatisfied: boolean;
}

export function computeResolutionReadiness(
  workflow: CaseWorkflowWorkspaceApiResponse,
): ResolutionReadinessSummary {
  const proposals = workflow.resolution_proposals ?? [];
  const activeStages = (workflow.stages ?? []).filter((s) => s.is_active_condition);
  const openTasks = (workflow.tasks ?? []).filter(
    (t) => t.status === 'PENDING' || t.status === 'IN_PROGRESS',
  );
  const remainingRequiredTasksCount = openTasks.filter((t) => t.is_required).length;
  const unapprovedCheckpointsCount = activeStages.filter(
    (s) => s.requires_approval && !s.checkpoint_approved,
  ).length;
  const remainingStagesCount = activeStages.filter((s) => !s.is_completed).length;

  return {
    totalProposals: proposals.length,
    pendingCount: proposals.filter((p) => p.status === 'PROPOSED').length,
    approvedCount: proposals.filter((p) => p.status === 'APPROVED').length,
    rejectedCount: proposals.filter((p) => p.status === 'REJECTED').length,
    remainingStagesCount,
    remainingRequiredTasksCount,
    unapprovedCheckpointsCount,
    requirementsSatisfied:
      remainingRequiredTasksCount === 0 && unapprovedCheckpointsCount === 0,
  };
}
