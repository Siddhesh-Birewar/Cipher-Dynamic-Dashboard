import { useState } from 'react';
import {
  AlertTriangle,
  ArrowRight,
  Check,
  Clock,
  RotateCcw,
  ShieldCheck,
} from 'lucide-react';
import type {
  CaseAnalyticsApiResponse,
  CaseSlaStatusApiResponse,
  CaseWorkflowWorkspaceApiResponse,
  ConsolidatedTimelineApiResponse,
  GrievanceDetail,
} from '@/shared/api';
import { LoadingSkeleton } from '@/shared/components/feedback';
import {
  resolveAdministratorName,
  useAdminNameOverrides,
} from '@/shared/auth/administratorAliases';
import { Button } from '@/shared/components/ui';
import { cn } from '@/shared/utils/cn';
import {
  formatDepartmentLabel,
  formatDurationCompact,
  formatStageLabel,
} from '@/shared/utils/grievance-presentation';
import { formatCaseTimestamp } from './formatCaseDate';

export interface HorizontalCaseJourneyProps {
  detail: GrievanceDetail;
  workflow?: CaseWorkflowWorkspaceApiResponse | null;
  workflowLoading?: boolean;
  sla?: CaseSlaStatusApiResponse | null;
  analytics?: CaseAnalyticsApiResponse | null;
  consolidatedTimeline?: ConsolidatedTimelineApiResponse | null;
  onOpenInvestigation: () => void;
  onOpenTimeline: () => void;
  className?: string;
}

type JourneyNodeState = 'completed' | 'current' | 'pending' | 'delayed';

interface JourneyNode {
  id: string;
  kind: 'lifecycle' | 'stage';
  kindLabel: string;
  label: string;
  state: JourneyNodeState;
  statusText: string;
  timestampIso?: string | null;
  durationHours?: number | null;
  detailNote?: string;
  isConditional?: boolean;
  requiresApproval?: boolean;
  checkpointApproved?: boolean;
  stageTasksTotal?: number;
  stageTasksDone?: number;
  orderNumber?: number;
}

function findTimelineTimestampForKeyword(
  detail: GrievanceDetail,
  consolidatedTimeline: ConsolidatedTimelineApiResponse | null | undefined,
  category: string,
  stageId?: string,
  stageLabel?: string,
): string | null {
  const serverItems = consolidatedTimeline?.items ?? [];
  const stageNeedle = stageId?.toLowerCase() ?? '';
  const labelNeedle = stageLabel?.toLowerCase() ?? '';

  for (const item of serverItems) {
    if (category && item.category !== category && item.category !== 'WORKFLOW') {
      continue;
    }
    const desc = item.description.toLowerCase();
    const metaValues = Object.values(item.metadata ?? {})
      .join(' ')
      .toLowerCase();
    if (
      (stageNeedle && (desc.includes(stageNeedle) || metaValues.includes(stageNeedle))) ||
      (labelNeedle && desc.includes(labelNeedle))
    ) {
      return item.occurred_at;
    }
  }

  for (const evt of detail.recent_timeline ?? []) {
    const desc = `${evt.title} ${evt.description}`.toLowerCase();
    if (
      (stageNeedle && desc.includes(stageNeedle)) ||
      (labelNeedle && desc.includes(labelNeedle))
    ) {
      return evt.created_at;
    }
  }

  return null;
}

function nodeRingClass(state: JourneyNodeState, isLifecycle: boolean): string {
  const shape = isLifecycle ? 'rounded-[var(--cipher-radius-sm)]' : 'rounded-full';
  switch (state) {
    case 'completed':
      return `${shape} border border-[var(--cipher-success-border)] bg-[var(--cipher-success-bg)] text-[var(--cipher-success)]`;
    case 'current':
      return `${shape} border-2 border-[var(--cipher-brass)] bg-[var(--cipher-brass-soft)] text-[var(--cipher-brass-text)]`;
    case 'delayed':
      return `${shape} border border-[var(--cipher-critical)]/45 bg-[var(--cipher-critical-bg)] text-[var(--cipher-critical-text)]`;
    default:
      return `${shape} border border-[var(--cipher-editorial-line)] bg-[var(--cipher-surface-elevated)] text-[var(--cipher-text-muted)]`;
  }
}

function stateBadgeText(state: JourneyNodeState): string {
  switch (state) {
    case 'completed':
      return 'Completed';
    case 'current':
      return 'Current stage';
    case 'delayed':
      return 'Delayed';
    default:
      return 'Pending';
  }
}

export function HorizontalCaseJourney({
  detail,
  workflow,
  workflowLoading = false,
  sla,
  analytics,
  consolidatedTimeline,
  onOpenInvestigation,
  onOpenTimeline,
  className,
}: HorizontalCaseJourneyProps) {
  useAdminNameOverrides();
  const validWorkflow =
    workflow && 'stages' in workflow && Array.isArray(workflow.stages) ? workflow : null;
  const validAnalytics =
    analytics && 'investigation_time' in analytics ? analytics : null;
  const validSla = sla && 'policy' in sla ? sla : null;

  const invTime = validAnalytics?.investigation_time;
  const isResolvedOrClosed = detail.status === 'RESOLVED' || detail.status === 'CLOSED';
  const isReopened = detail.status === 'REOPENED' || Boolean(invTime?.is_reopened);

  const stageDurationsByKey = new Map(
    (invTime?.stage_durations ?? []).map((entry) => [entry.stage_key, entry] as const),
  );
  const openEscalations = (validSla?.escalations ?? []).filter(
    (esc) => esc.status !== 'RESOLVED',
  );

  const nodes: JourneyNode[] = [];

  // 1. Lifecycle Milestone: Registration (always present, distinct from workflow stages)
  nodes.push({
    id: 'milestone-registration',
    kind: 'lifecycle',
    kindLabel: 'Milestone',
    label: 'Submitted',
    state: 'completed',
    statusText: 'Recorded',
    timestampIso: invTime?.submitted_at ?? detail.submitted_at,
    detailNote: `Registered via ${detail.intake_channel} under ${detail.domain_label}.`,
  });

  // 2. Lifecycle Milestone: Assignment (when assigned, historical assignment exists, or unassigned backlog)
  const hasAssignmentRecord = Boolean(
    detail.assigned_officer_id ||
    detail.assigned_officer_name ||
    invTime?.first_assigned_at,
  );
  if (hasAssignmentRecord || !isResolvedOrClosed) {
    const unassignedDelay =
      !hasAssignmentRecord &&
      openEscalations.some(
        (e) =>
          e.trigger_code === 'UNASSIGNED_APPROACHING' ||
          e.trigger_code === 'BREACHED_DEADLINE',
      );
    const assignmentTs =
      invTime?.first_assigned_at ??
      findTimelineTimestampForKeyword(detail, consolidatedTimeline, 'ASSIGNMENT');
    const resolvedOfficerName = detail.assigned_officer_name
      ? resolveAdministratorName(detail.assigned_officer_name, {
          actorId: detail.assigned_officer_id,
        })
      : '';
    nodes.push({
      id: 'milestone-assignment',
      kind: 'lifecycle',
      kindLabel: 'Milestone',
      label: hasAssignmentRecord ? 'Assigned' : 'Assignment',
      state: hasAssignmentRecord ? 'completed' : unassignedDelay ? 'delayed' : 'pending',
      statusText: hasAssignmentRecord
        ? resolvedOfficerName || formatDepartmentLabel(detail.department_id)
        : unassignedDelay
          ? 'Unassigned · delayed'
          : 'Awaiting officer',
      timestampIso: hasAssignmentRecord ? assignmentTs : null,
      detailNote: hasAssignmentRecord
        ? `Assigned to ${resolvedOfficerName || 'unit officer'} (${formatDepartmentLabel(detail.department_id)}).`
        : `Pending officer assignment within ${formatDepartmentLabel(detail.department_id)}.`,
    });
  }

  // 3. Configured dynamic investigation stages (not hardcoded)
  const allConfiguredStages = [...(validWorkflow?.stages ?? [])].sort(
    (a, b) => a.order - b.order,
  );
  const activeStages = allConfiguredStages.filter((st) => st.is_active_condition);
  const inactiveConditionalCount = allConfiguredStages.length - activeStages.length;
  const tasks = validWorkflow?.tasks ?? [];

  for (const st of activeStages) {
    const stageTasks = tasks.filter((t) => t.workflow_stage_id === st.stage_id);
    const doneTasks = stageTasks.filter((t) => t.status === 'COMPLETED').length;
    const durationMatch = stageDurationsByKey.get(st.stage_id);

    const hasStageEscalation = openEscalations.some(
      (esc) =>
        esc.summary.includes(st.stage_id) ||
        (st.is_current && esc.trigger_code === 'STAGE_DELAY'),
    );
    const isStageDelayed =
      !isResolvedOrClosed &&
      !st.is_completed &&
      ((st.is_current && Boolean(validSla?.stage_overdue)) || hasStageEscalation);

    let nodeState: JourneyNodeState = 'pending';
    const stageCompleted =
      st.is_completed ||
      (isResolvedOrClosed && st.is_current && st.stage_id === 'STAGE_RESOLUTION');
    if (stageCompleted) {
      nodeState = 'completed';
    } else if (isStageDelayed) {
      nodeState = 'delayed';
    } else if (st.is_current) {
      nodeState = 'current';
    }

    const recordedTs =
      nodeState === 'pending'
        ? null
        : findTimelineTimestampForKeyword(
            detail,
            consolidatedTimeline,
            'WORKFLOW',
            st.stage_id,
            st.label,
          );

    const statusLabel =
      nodeState === 'completed'
        ? st.requires_approval && st.checkpoint_approved
          ? 'Approved'
          : 'Completed'
        : nodeState === 'delayed'
          ? 'Stage overdue'
          : nodeState === 'current'
            ? 'In progress'
            : st.requires_approval
              ? 'Approval gate'
              : 'Pending';

    nodes.push({
      id: `stage-${st.stage_id}`,
      kind: 'stage',
      kindLabel: `Stage ${String(st.order)}`,
      label: st.label || formatStageLabel(st.stage_id),
      state: nodeState,
      statusText: statusLabel,
      timestampIso: recordedTs,
      durationHours: nodeState === 'pending' ? null : durationMatch?.duration_hours,
      isConditional: !st.required,
      requiresApproval: st.requires_approval,
      checkpointApproved: st.checkpoint_approved,
      stageTasksTotal: stageTasks.length,
      stageTasksDone: doneTasks,
      orderNumber: st.order,
      detailNote:
        nodeState === 'pending'
          ? st.requires_approval
            ? 'Requires authorized supervisory checkpoint approval before closure.'
            : 'Pending stage execution once prior requirements complete.'
          : stageTasks.length > 0
            ? `${String(doneTasks)} of ${String(stageTasks.length)} stage tasks completed.`
            : undefined,
    });
  }

  // Fallback stage node only when workflow endpoint is unavailable/empty
  if (activeStages.length === 0 && !workflowLoading) {
    nodes.push({
      id: `stage-fallback-${detail.workflow_stage_id}`,
      kind: 'stage',
      kindLabel: 'Stage',
      label: formatStageLabel(detail.workflow_stage_id),
      state: isResolvedOrClosed
        ? 'completed'
        : validSla?.sla_state === 'BREACHED'
          ? 'delayed'
          : 'current',
      statusText: isResolvedOrClosed ? 'Completed' : 'Current stage',
    });
  }

  // 4. Terminal / Reopened Lifecycle Milestone (avoid duplicating active Resolution stage)
  const hasResolutionStage = activeStages.some(
    (s) => s.stage_id === 'STAGE_RESOLUTION' || /\bclosure\b/i.test(s.label),
  );
  if (isReopened) {
    const reopenedBreached = validSla?.sla_state === 'BREACHED';
    nodes.push({
      id: 'milestone-reopened',
      kind: 'lifecycle',
      kindLabel: 'Milestone',
      label: 'Reopened',
      state: reopenedBreached ? 'delayed' : 'current',
      statusText:
        invTime && invTime.reopening_cycles > 1
          ? `Cycle #${String(invTime.reopening_cycles)}`
          : 'Reopened review',
      timestampIso: invTime?.reopened_at ?? detail.updated_at,
      detailNote: `Disputed or reopened case (${String(invTime?.reopening_cycles ?? 1)} cycle(s)). Investigation continues under active stage controls.`,
    });
  } else if (isResolvedOrClosed) {
    const terminalTs =
      invTime?.verified_closed_at ?? invTime?.first_resolved_at ?? detail.updated_at;
    nodes.push({
      id: 'milestone-resolved',
      kind: 'lifecycle',
      kindLabel: 'Milestone',
      label: detail.status === 'CLOSED' ? 'Closed' : 'Resolved',
      state: 'completed',
      statusText: detail.status === 'CLOSED' ? 'Verified closure' : 'Outcome recorded',
      timestampIso: terminalTs,
      durationHours: invTime?.time_to_first_resolution_hours ?? null,
      detailNote:
        detail.status === 'CLOSED'
          ? 'Formal closure verified.'
          : 'Case marked resolved and awaiting final verification/closure audit.',
    });
  } else if (!hasResolutionStage) {
    nodes.push({
      id: 'milestone-resolution-pending',
      kind: 'lifecycle',
      kindLabel: 'Milestone',
      label: 'Resolution',
      state: 'pending',
      statusText: 'Pending',
      detailNote: 'Pending investigation completion and closure.',
    });
  }

  const defaultSelectedId =
    nodes.find((n) => n.state === 'delayed' || n.state === 'current')?.id ??
    nodes[nodes.length - 1]?.id ??
    null;
  const [selectedNodeId, setSelectedNodeId] = useState<string | null>(null);
  const effectiveSelectedId =
    selectedNodeId && nodes.some((n) => n.id === selectedNodeId)
      ? selectedNodeId
      : defaultSelectedId;
  const selectedNode = nodes.find((n) => n.id === effectiveSelectedId) ?? null;

  return (
    <section
      aria-label="Horizontal case journey"
      className={cn('cipher-editorial-section space-y-4', className)}
    >
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <div className="space-y-0.5">
          <h2 className="text-base font-semibold tracking-tight text-[var(--cipher-text-primary)]">
            Case journey
          </h2>
          <p className="text-xs text-[var(--cipher-text-muted)]">
            Lifecycle milestones &amp; investigation stages
          </p>
        </div>

        <button
          type="button"
          onClick={onOpenTimeline}
          className="inline-flex cursor-pointer items-center gap-1 text-xs font-medium text-[var(--cipher-brass-link)] hover:underline focus-visible:outline-2 focus-visible:outline-[var(--cipher-focus-ring)]"
        >
          <span>View detailed timeline</span>
          <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
        </button>
      </div>

      {workflowLoading && !validWorkflow ? (
        <LoadingSkeleton lines={2} label="Loading configured case journey" />
      ) : (
        <>
          <div className="overflow-x-auto pb-1">
            <ol
              aria-label="Case lifecycle milestones and workflow stages"
              className="flex flex-col gap-3 md:w-full md:flex-row md:items-start md:gap-0"
            >
              {nodes.map((node, idx) => {
                const isSelected = selectedNode?.id === node.id;
                const isLast = idx === nodes.length - 1;
                const ts = node.timestampIso
                  ? formatCaseTimestamp(node.timestampIso)
                  : null;

                return (
                  <li
                    key={node.id}
                    className="relative flex flex-1 md:min-w-0 md:flex-1 md:flex-col md:items-stretch"
                  >
                    {/* Desktop connector line to next node */}
                    {!isLast ? (
                      <span
                        aria-hidden="true"
                        className="hidden md:block md:absolute md:top-4 md:left-[calc(50%+16px)] md:right-[calc(-50%+16px)] md:h-[1.5px] md:bg-[var(--cipher-editorial-line)]"
                      />
                    ) : null}

                    <button
                      type="button"
                      aria-pressed={isSelected}
                      onClick={() => {
                        setSelectedNodeId(node.id);
                      }}
                      className={cn(
                        'group flex w-full cursor-pointer items-start gap-3 rounded-[var(--cipher-radius-md)] px-1.5 py-2 text-left transition-colors focus-visible:outline-2 focus-visible:outline-[var(--cipher-focus-ring)] md:flex-col md:items-center md:gap-1.5 md:text-center',
                        isSelected
                          ? 'bg-[var(--cipher-bg)] ring-1 ring-[var(--cipher-editorial-line)]'
                          : 'hover:bg-[var(--cipher-bg)]/60',
                      )}
                    >
                      <span
                        aria-hidden="true"
                        className={cn(
                          'relative z-[1] flex h-8 w-8 shrink-0 items-center justify-center text-xs font-semibold transition-colors',
                          nodeRingClass(node.state, node.kind === 'lifecycle'),
                        )}
                      >
                        {node.state === 'completed' ? (
                          <Check className="h-4 w-4" />
                        ) : node.state === 'delayed' ? (
                          <AlertTriangle className="h-3.5 w-3.5" />
                        ) : node.id === 'milestone-reopened' ? (
                          <RotateCcw className="h-3.5 w-3.5" />
                        ) : node.state === 'current' ? (
                          <Clock className="h-3.5 w-3.5" />
                        ) : node.orderNumber ? (
                          String(node.orderNumber)
                        ) : (
                          '•'
                        )}
                      </span>

                      <div className="min-w-0 flex-1 space-y-0.5 md:w-full">
                        {node.isConditional || node.requiresApproval ? (
                          <div className="flex flex-wrap items-center gap-1 md:justify-center">
                            {node.isConditional ? (
                              <span className="rounded-[var(--cipher-radius-xs)] bg-[var(--cipher-surface-elevated)] px-1 py-0.2 text-[10px] font-medium text-[var(--cipher-text-secondary)]">
                                Conditional
                              </span>
                            ) : null}
                            {node.requiresApproval ? (
                              <span className="inline-flex items-center gap-0.5 text-[10px] font-medium text-[var(--cipher-brass-link)]">
                                <ShieldCheck className="h-3 w-3" aria-hidden="true" />
                                Approval
                              </span>
                            ) : null}
                          </div>
                        ) : null}

                        <p
                          className={cn(
                            'text-xs leading-snug',
                            node.state === 'current' || node.state === 'delayed'
                              ? 'font-semibold text-[var(--cipher-text-primary)]'
                              : node.state === 'completed'
                                ? 'font-medium text-[var(--cipher-text-primary)]'
                                : 'font-medium text-[var(--cipher-text-muted)]',
                          )}
                        >
                          {node.label}
                        </p>

                        <p
                          className={cn(
                            'text-[11px]',
                            node.state === 'delayed'
                              ? 'font-semibold text-[var(--cipher-critical-text)]'
                              : node.state === 'current'
                                ? 'font-medium text-[var(--cipher-brass-link)]'
                                : node.state === 'completed'
                                  ? 'text-[var(--cipher-success)]'
                                  : 'text-[var(--cipher-text-muted)]',
                          )}
                        >
                          {node.statusText}
                        </p>

                        {node.state !== 'pending' &&
                        typeof node.durationHours === 'number' ? (
                          <p className="tabular-nums text-[11px] text-[var(--cipher-text-muted)]">
                            {formatDurationCompact(node.durationHours)}
                          </p>
                        ) : ts ? (
                          <p className="text-[11px] text-[var(--cipher-text-muted)]">
                            <time dateTime={ts.utcIso}>
                              {ts.localDisplay.replace(/,\s*\d{2}:\d{2}:\d{2}.*$/, '')}
                            </time>
                          </p>
                        ) : null}
                      </div>
                    </button>
                  </li>
                );
              })}
            </ol>
          </div>

          {selectedNode ? (
            <div className="flex flex-col justify-between gap-3 rounded-[var(--cipher-radius-md)] border border-[var(--cipher-editorial-line)] bg-[var(--cipher-bg)] px-4 py-3 sm:flex-row sm:items-center">
              <div className="min-w-0 space-y-1 text-xs">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="font-semibold text-[var(--cipher-text-primary)]">
                    {selectedNode.kindLabel}: {selectedNode.label}
                  </span>
                  <span className="text-[var(--cipher-text-muted)]">·</span>
                  <span
                    className={cn(
                      'font-medium',
                      selectedNode.state === 'delayed'
                        ? 'text-[var(--cipher-critical-text)]'
                        : selectedNode.state === 'current'
                          ? 'text-[var(--cipher-brass-link)]'
                          : selectedNode.state === 'completed'
                            ? 'text-[var(--cipher-success)]'
                            : 'text-[var(--cipher-text-muted)]',
                    )}
                  >
                    {stateBadgeText(selectedNode.state)}
                  </span>
                  {selectedNode.timestampIso ? (
                    <span className="text-[var(--cipher-text-muted)]">
                      ·{' '}
                      <time
                        dateTime={formatCaseTimestamp(selectedNode.timestampIso).utcIso}
                        title={
                          formatCaseTimestamp(selectedNode.timestampIso).localDisplay
                        }
                      >
                        {formatCaseTimestamp(selectedNode.timestampIso).conciseDisplay}
                      </time>
                    </span>
                  ) : null}
                  {selectedNode.state !== 'pending' &&
                  typeof selectedNode.durationHours === 'number' ? (
                    <span className="text-[var(--cipher-text-muted)]">
                      · Duration {formatDurationCompact(selectedNode.durationHours)}
                    </span>
                  ) : null}
                </div>
                {selectedNode.detailNote ? (
                  <p className="text-[var(--cipher-text-secondary)]">
                    {selectedNode.detailNote}
                  </p>
                ) : null}
              </div>

              <div className="flex shrink-0 flex-wrap items-center gap-2">
                {selectedNode.kind === 'stage' ? (
                  <Button
                    type="button"
                    size="sm"
                    variant="outline"
                    onClick={onOpenInvestigation}
                  >
                    Open investigation stage
                  </Button>
                ) : (
                  <Button
                    type="button"
                    size="sm"
                    variant="outline"
                    onClick={onOpenTimeline}
                  >
                    View milestone history
                  </Button>
                )}
              </div>
            </div>
          ) : null}

          {inactiveConditionalCount > 0 ? (
            <p className="text-[11px] text-[var(--cipher-text-muted)]">
              {String(inactiveConditionalCount)} optional conditional stage
              {inactiveConditionalCount === 1 ? ' is' : 's are'} not triggered for this
              grievance profile.
            </p>
          ) : null}
        </>
      )}
    </section>
  );
}
