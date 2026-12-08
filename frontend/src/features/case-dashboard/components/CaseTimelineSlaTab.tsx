import { useMemo, useState } from 'react';
import {
  Activity,
  AlertTriangle,
  ArrowUpDown,
  CalendarClock,
  Check,
  ChevronDown,
  ChevronLeft,
  ChevronRight,
  ChevronUp,
  Clock,
  ExternalLink,
  FileText,
  GitBranch,
  Layers,
  Lock,
  MessageSquare,
  ShieldAlert,
  UserCheck,
} from 'lucide-react';
import {
  WidgetRenderer,
  type CaseDashboardDefinition,
  type ResolutionPredictionContract,
} from '@/engine';
import type {
  CaseAnalyticsApiResponse,
  CaseSlaStatusApiResponse,
  CaseWorkflowWorkspaceApiResponse,
  ConsolidatedTimelineApiResponse,
  GrievanceDetail,
  ResearchPreviewContract,
} from '@/shared/api';
import { KeyValueList } from '@/shared/components/data-display';
import {
  EditorialFacts,
  EditorialLine,
  EditorialNotice,
  EditorialSection,
} from '@/shared/components/editorial';
import { ErrorState, LoadingSkeleton } from '@/shared/components/feedback';
import { ContentGrid } from '@/shared/components/layout';
import { Button } from '@/shared/components/ui';
import {
  formatActorDisplay,
  formatRelativeElapsed,
  formatRoleLabel,
  formatStageLabel,
  humanizeStageTokens,
} from '@/shared/utils/grievance-presentation';
import { CaseSlaPanel } from './CaseSlaPanel';
import { CaseUnavailablePanel } from './CaseUnavailablePanel';
import type { CaseTabId } from './caseTabsMeta';
import { formatCaseTimestamp } from './formatCaseDate';
import { ResearchPredictionPreviewPanel } from './ResearchPredictionPreviewPanel';

const TIMELINE_CATEGORIES = [
  'ALL',
  'REGISTRATION',
  'CLASSIFICATION',
  'PRIORITY',
  'ASSIGNMENT',
  'EVIDENCE',
  'DUPLICATE',
  'SLA',
  'ESCALATION',
  'WORKFLOW',
  'TASK',
  'INFO_REQUEST',
  'COMMUNICATION',
  'RESOLUTION',
  'LIFECYCLE',
] as const;

const TIMELINE_CATEGORY_LABELS: Record<string, string> = {
  ALL: 'All events',
  REGISTRATION: 'Registration',
  CLASSIFICATION: 'Classification',
  PRIORITY: 'Priority',
  ASSIGNMENT: 'Assignment',
  EVIDENCE: 'Evidence',
  DUPLICATE: 'Duplicates',
  SLA: 'Deadlines',
  ESCALATION: 'Escalations',
  WORKFLOW: 'Workflow',
  TASK: 'Tasks',
  INFO_REQUEST: 'Info requests',
  COMMUNICATION: 'Communication',
  RESOLUTION: 'Resolution',
  LIFECYCLE: 'Lifecycle',
};

function formatTimelineLabel(raw: string): string {
  const mapped = TIMELINE_CATEGORY_LABELS[raw];
  if (mapped) return mapped;
  return raw
    .replace(/[_-]+/g, ' ')
    .toLowerCase()
    .replace(/\b\w/g, (ch) => ch.toUpperCase());
}

function resolveDeepLinkTab(category: string): { tab: CaseTabId; label: string } | null {
  switch (category) {
    case 'EVIDENCE':
      return { tab: 'evidence', label: 'Open Evidence Vault' };
    case 'WORKFLOW':
    case 'TASK':
    case 'ASSIGNMENT':
    case 'RESOLUTION':
    case 'INFO_REQUEST':
      return { tab: 'workflow', label: 'Open Investigation' };
    case 'COMMUNICATION':
      return { tab: 'timeline', label: 'Open Communication' };
    case 'PRIORITY':
    case 'DUPLICATE':
      return { tab: 'intelligence', label: 'Open Intelligence' };
    default:
      return null;
  }
}

function renderCategoryIcon(category: string) {
  switch (category) {
    case 'EVIDENCE':
      return <FileText className="h-3.5 w-3.5" aria-hidden="true" />;
    case 'COMMUNICATION':
    case 'INFO_REQUEST':
      return <MessageSquare className="h-3.5 w-3.5" aria-hidden="true" />;
    case 'ASSIGNMENT':
      return <UserCheck className="h-3.5 w-3.5" aria-hidden="true" />;
    case 'WORKFLOW':
    case 'TASK':
    case 'RESOLUTION':
      return <GitBranch className="h-3.5 w-3.5" aria-hidden="true" />;
    case 'SLA':
    case 'ESCALATION':
      return <AlertTriangle className="h-3.5 w-3.5" aria-hidden="true" />;
    default:
      return <Activity className="h-3.5 w-3.5" aria-hidden="true" />;
  }
}

function formatDateHeading(iso: string): string {
  const parsed = new Date(iso);
  if (Number.isNaN(parsed.getTime())) return 'Undated Events';
  return new Intl.DateTimeFormat(undefined, {
    year: 'numeric',
    month: 'short',
    day: '2-digit',
  }).format(parsed);
}

interface UnifiedTimelineEntry {
  event_id: string;
  occurred_at: string;
  category: string;
  event_type: string;
  description: string;
  actor_name: string;
  actor_role: string;
  is_internal_only: boolean;
  source_provenance?: string | null;
  metadata?: Record<string, string>;
}

export interface CaseTimelineSlaTabProps {
  detail: GrievanceDetail;
  definition?: CaseDashboardDefinition;
  predictionWidget?: CaseDashboardDefinition['widgets'][number];
  slaWidget?: CaseDashboardDefinition['widgets'][number];
  prediction?: ResolutionPredictionContract | null;
  predictionLoading: boolean;
  predictionErrorMessage: string | null;
  onRetryPrediction: () => void;
  caseSla?: CaseSlaStatusApiResponse | null;
  caseSlaLoading: boolean;
  caseSlaErrorMessage: string | null;
  onRetryCaseSla?: () => void;
  onPauseCaseSla?: (reason: string, expectedVersion: number) => void;
  onResumeCaseSla?: (reason: string, expectedVersion: number) => void;
  onRequestCaseSlaExtension?: (
    hours: number,
    reason: string,
    expectedVersion: number,
  ) => void;
  onDecideCaseSlaExtension?: (
    eventId: string,
    decision: 'APPROVE' | 'REJECT',
    reason: string,
    expectedVersion: number,
  ) => void;
  onActCaseSlaEscalation?: (
    escalationId: string,
    action: 'ACKNOWLEDGE' | 'RESOLVE',
    reason: string,
    expectedVersion: number,
  ) => void;
  isMutatingCaseSla: boolean;
  caseSlaFeedback: string | null;
  caseSlaActionError: string | null;
  caseWorkflow?: CaseWorkflowWorkspaceApiResponse | null;
  caseAnalytics?: CaseAnalyticsApiResponse | null;
  consolidatedTimeline?: ConsolidatedTimelineApiResponse | null;
  consolidatedTimelineLoading?: boolean;
  timelineScope: 'OFFICER_INTERNAL' | 'CITIZEN_SAFE';
  timelineCategory: string | null;
  timelinePage?: number;
  onChangeTimelineScope?: (scope: 'OFFICER_INTERNAL' | 'CITIZEN_SAFE') => void;
  onChangeTimelineCategory?: (category: string | null) => void;
  onChangeTimelinePage?: (page: number) => void;
  canViewResearchPreview?: boolean;
  researchPreview?: ResearchPreviewContract | null;
  researchPreviewLoading?: boolean;
  researchPreviewHiddenOrDisabled?: boolean;
  researchPreviewErrorMessage?: string | null;
  researchPreviewMode?: 'auto' | 'intake' | 'checkpoint';
  onChangeResearchPreviewMode?: (next: 'auto' | 'intake' | 'checkpoint') => void;
  onRetryResearchPreview?: () => void;
  onJumpTab: (tab: CaseTabId) => void;
}

export function CaseTimelineSlaTab({
  detail,
  definition,
  predictionWidget,
  slaWidget,
  prediction,
  predictionLoading,
  predictionErrorMessage,
  onRetryPrediction,
  caseSla,
  caseSlaLoading,
  caseSlaErrorMessage,
  onRetryCaseSla,
  onPauseCaseSla,
  onResumeCaseSla,
  onRequestCaseSlaExtension,
  onDecideCaseSlaExtension,
  onActCaseSlaEscalation,
  isMutatingCaseSla,
  caseSlaFeedback,
  caseSlaActionError,
  caseWorkflow,
  caseAnalytics,
  consolidatedTimeline,
  consolidatedTimelineLoading = false,
  timelineScope,
  timelineCategory,
  timelinePage = 1,
  onChangeTimelineScope,
  onChangeTimelineCategory,
  onChangeTimelinePage,
  canViewResearchPreview = false,
  researchPreview,
  researchPreviewLoading = false,
  researchPreviewHiddenOrDisabled = false,
  researchPreviewErrorMessage = null,
  researchPreviewMode = 'auto',
  onChangeResearchPreviewMode,
  onRetryResearchPreview,
  onJumpTab,
}: CaseTimelineSlaTabProps) {
  const [sortOrder, setSortOrder] = useState<'desc' | 'asc'>('desc');
  const [expandedEventIds, setExpandedEventIds] = useState<Record<string, boolean>>({});

  const liveTimelineItems: UnifiedTimelineEntry[] = useMemo(() => {
    const serverItems = consolidatedTimeline?.items ?? [];
    if (serverItems.length > 0) {
      return serverItems.map((evt) => ({
        event_id: evt.event_id,
        occurred_at: evt.occurred_at,
        category: evt.category,
        event_type: evt.event_type,
        description: evt.description,
        actor_name: evt.actor_name,
        actor_role: evt.actor_role,
        is_internal_only: evt.is_internal_only,
        source_provenance: evt.source_provenance,
        metadata: evt.metadata,
      }));
    }
    const recent = detail.recent_timeline ?? [];
    return recent.map((evt) => ({
      event_id: evt.event_id,
      occurred_at: evt.created_at,
      category: 'LIFECYCLE',
      event_type: evt.event_type,
      description: evt.description || evt.title,
      actor_name: evt.actor_name,
      actor_role: evt.actor_role,
      is_internal_only: false,
      metadata: evt.metadata,
    }));
  }, [consolidatedTimeline, detail.recent_timeline]);

  const sortedEvents = useMemo(() => {
    const copy = [...liveTimelineItems];
    copy.sort((a, b) => {
      const ta = Date.parse(a.occurred_at);
      const tb = Date.parse(b.occurred_at);
      if (Number.isNaN(ta) || Number.isNaN(tb)) return 0;
      return sortOrder === 'desc' ? tb - ta : ta - tb;
    });
    return copy;
  }, [liveTimelineItems, sortOrder]);

  const groupedEvents = useMemo(() => {
    const groups: { dateLabel: string; events: UnifiedTimelineEntry[] }[] = [];
    for (const evt of sortedEvents) {
      const label = formatDateHeading(evt.occurred_at);
      const last = groups[groups.length - 1];
      if (last && last.dateLabel === label) {
        last.events.push(evt);
      } else {
        groups.push({ dateLabel: label, events: [evt] });
      }
    }
    return groups;
  }, [sortedEvents]);

  const workflowStages = (caseWorkflow?.stages ?? []).filter(
    (s) => s.is_active_condition,
  );
  const stageDurations = caseAnalytics?.investigation_time.stage_durations ?? [];
  const maxStageHours = Math.max(1, ...stageDurations.map((item) => item.duration_hours));
  const activeInvHours = caseAnalytics?.investigation_time.active_investigation_hours;
  const pausedHours = caseAnalytics?.investigation_time.sla_paused_hours ?? 0;

  const effectiveSlaState = caseSla?.sla_state ?? detail.sla_state;
  const effectiveSlaValue =
    effectiveSlaState === 'BREACHED'
      ? `${String(Number((caseSla?.overdue_hours ?? Math.abs(detail.sla_remaining_hours)).toFixed(1)))}h overdue`
      : effectiveSlaState === 'PAUSED'
        ? 'Paused'
        : `${String(Number((caseSla?.remaining_hours ?? detail.sla_remaining_hours).toFixed(1)))}h left`;

  const hasValidSlaPayload =
    caseSla !== null &&
    caseSla !== undefined &&
    typeof caseSla === 'object' &&
    'policy' in caseSla &&
    Boolean(caseSla.policy);

  const totalEventsCount =
    consolidatedTimeline?.total ?? detail.recent_timeline?.length ?? 0;

  function toggleEventDetails(eventId: string) {
    setExpandedEventIds((prev) => ({
      ...prev,
      [eventId]: !prev[eventId],
    }));
  }

  return (
    <div className="space-y-2 pt-2">
      <h2 className="sr-only">Prediction &amp; SLA</h2>

      {/* Persistent Time Awareness Snapshot */}
      <EditorialSection
        title="Case age, active time & deadlines"
        description="Unified timing overview across submission age, active investigation intervals, and SLA deadlines."
      >
        <div className="space-y-4">
          <EditorialFacts
            columns={4}
            items={[
              {
                label: 'Case age',
                value: formatRelativeElapsed(detail.submitted_at),
                hint: formatCaseTimestamp(detail.submitted_at).localDisplay,
              },
              {
                label: 'Active investigation',
                value:
                  typeof activeInvHours === 'number'
                    ? `${activeInvHours.toFixed(1)}h`
                    : formatRelativeElapsed(detail.submitted_at),
                hint:
                  pausedHours > 0
                    ? `${pausedHours.toFixed(1)}h paused excluded`
                    : formatStageLabel(detail.workflow_stage_id),
              },
              {
                label: 'Deadline posture',
                value: effectiveSlaValue,
                tone:
                  effectiveSlaState === 'BREACHED'
                    ? 'critical'
                    : effectiveSlaState === 'AT_RISK'
                      ? 'warning'
                      : effectiveSlaState === 'ON_TRACK' ||
                          effectiveSlaState === 'COMPLETED'
                        ? 'success'
                        : 'default',
                hint: caseSla?.effective_deadline_at
                  ? `Target ${formatCaseTimestamp(caseSla.effective_deadline_at).localDisplay}`
                  : 'Policy deadline active',
              },
              {
                label: 'Timeline events',
                value: String(totalEventsCount),
                hint:
                  timelineScope === 'CITIZEN_SAFE' ? 'Citizen-safe view' : 'Officer view',
              },
            ]}
          />

          {caseAnalytics?.investigation_time.clock_anomaly_detected ? (
            <EditorialNotice tone="warning" title="Clock ordering notice">
              {(caseAnalytics.investigation_time.clock_anomaly_notes ?? []).join(' ') ||
                'Overlapping stage interval adjusted to 0.0h.'}
            </EditorialNotice>
          ) : null}

          {caseAnalytics?.investigation_time.is_reopened ? (
            <EditorialNotice tone="brass" title="Case reopened">
              Reopening cycles:{' '}
              {String(caseAnalytics.investigation_time.reopening_cycles)}
              {caseAnalytics.investigation_time.reopened_at
                ? ` · Latest reopened ${formatCaseTimestamp(caseAnalytics.investigation_time.reopened_at).localDisplay}`
                : ''}
            </EditorialNotice>
          ) : null}
        </div>
      </EditorialSection>

      {/* Dynamic Stage Journey & Deterministic Stage Timing */}
      <EditorialSection
        title="Stage journey & elapsed time per stage"
        description="Dynamic workflow progression paired with measured time spent in each stage."
      >
        <div className="grid gap-6 lg:grid-cols-2">
          <div className="space-y-3">
            <h3 className="text-xs font-medium text-[var(--cipher-text-muted)]">
              Workflow progression
            </h3>
            {workflowStages.length === 0 ? (
              <EditorialLine
                label="Current stage"
                value={formatStageLabel(detail.workflow_stage_id)}
              />
            ) : (
              <ol className="space-y-2.5">
                {workflowStages.map((st) => (
                  <li
                    key={st.stage_id}
                    className="flex items-center justify-between gap-3 py-1 text-sm"
                  >
                    <div className="flex min-w-0 items-center gap-3">
                      <span
                        aria-hidden="true"
                        className={`flex h-6 w-6 shrink-0 items-center justify-center rounded-full text-xs font-semibold ${
                          st.is_completed
                            ? 'bg-[var(--cipher-success-bg)] text-[var(--cipher-success)]'
                            : st.is_current
                              ? 'bg-[var(--cipher-rail-bg)] text-[var(--cipher-rail-active-icon)]'
                              : 'bg-[var(--cipher-ivory,var(--cipher-bg))] text-[var(--cipher-text-muted)]'
                        }`}
                      >
                        {st.is_completed ? (
                          <Check className="h-3 w-3" />
                        ) : (
                          String(st.order)
                        )}
                      </span>
                      <span
                        className={`truncate ${
                          st.is_current
                            ? 'font-semibold text-[var(--cipher-text-primary)]'
                            : 'font-medium text-[var(--cipher-text-primary)]'
                        }`}
                      >
                        {st.label}
                      </span>
                    </div>
                    <span className="shrink-0 text-xs text-[var(--cipher-text-secondary)]">
                      {st.is_completed
                        ? 'Completed'
                        : st.is_current
                          ? 'Current'
                          : 'Upcoming'}
                    </span>
                  </li>
                ))}
              </ol>
            )}
          </div>

          <div className="space-y-3">
            <h3 className="text-xs font-medium text-[var(--cipher-text-muted)]">
              Measured time per stage
            </h3>
            {stageDurations.length === 0 ? (
              <p className="text-sm text-[var(--cipher-text-secondary)]">
                Stage durations will appear as the investigation advances.
              </p>
            ) : (
              <div className="space-y-3">
                {stageDurations.map((st) => {
                  const pct =
                    st.duration_hours < 0.05
                      ? 0
                      : Math.max(
                          4,
                          Math.round((st.duration_hours / maxStageHours) * 100),
                        );
                  return (
                    <div key={st.stage_key} className="space-y-1.5 text-sm">
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-medium text-[var(--cipher-text-primary)]">
                          {st.label}
                          {st.is_current ? ' (Active)' : ''}
                        </span>
                        <span className="tabular-nums text-xs font-semibold text-[var(--cipher-text-secondary)]">
                          {st.duration_hours < 0.05
                            ? '< 1m (0.0h)'
                            : `${st.duration_hours.toFixed(1)}h`}
                        </span>
                      </div>
                      <div className="h-1.5 w-full overflow-hidden rounded-full bg-[var(--cipher-editorial-row)]">
                        {pct > 0 ? (
                          <div
                            className="h-full rounded-full bg-[var(--cipher-teal)]"
                            style={{ width: `${String(pct)}%` }}
                          />
                        ) : null}
                      </div>
                    </div>
                  );
                })}
              </div>
            )}
          </div>
        </div>
      </EditorialSection>

      {/* Complete Chronological Case Event Timeline */}
      <EditorialSection
        title="Case chronology"
        description="Chronological record of lifecycle transitions, evidence updates, deadlines, assignments, and communications."
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <Button
              type="button"
              size="sm"
              variant="outline"
              onClick={() => {
                setSortOrder((prev) => (prev === 'desc' ? 'asc' : 'desc'));
              }}
            >
              <ArrowUpDown className="h-3.5 w-3.5" aria-hidden="true" />
              {sortOrder === 'desc' ? 'Newest first' : 'Oldest first'}
            </Button>

            {onChangeTimelineScope ? (
              <div className="inline-flex rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-editorial-line)] bg-[var(--cipher-bg)] p-0.5">
                <button
                  type="button"
                  onClick={() => {
                    onChangeTimelineScope('OFFICER_INTERNAL');
                    onChangeTimelinePage?.(1);
                  }}
                  className={`cursor-pointer rounded-[var(--cipher-radius-xs)] px-2.5 py-1 text-xs font-medium ${
                    timelineScope === 'OFFICER_INTERNAL'
                      ? 'bg-[var(--cipher-surface)] text-[var(--cipher-text-primary)] shadow-xs'
                      : 'text-[var(--cipher-text-secondary)]'
                  }`}
                >
                  Officer View
                </button>
                <button
                  type="button"
                  onClick={() => {
                    onChangeTimelineScope('CITIZEN_SAFE');
                    onChangeTimelinePage?.(1);
                  }}
                  className={`cursor-pointer rounded-[var(--cipher-radius-xs)] px-2.5 py-1 text-xs font-medium ${
                    timelineScope === 'CITIZEN_SAFE'
                      ? 'bg-[var(--cipher-surface)] text-[var(--cipher-text-primary)] shadow-xs'
                      : 'text-[var(--cipher-text-secondary)]'
                  }`}
                >
                  Citizen-Safe
                </button>
              </div>
            ) : null}
          </div>
        }
      >
        <div className="space-y-4">
          {onChangeTimelineCategory ? (
            <div
              role="group"
              aria-label="Filter timeline by category"
              className="flex flex-wrap gap-1.5"
            >
              {TIMELINE_CATEGORIES.map((cat) => {
                const isActive =
                  cat === 'ALL' ? !timelineCategory : timelineCategory === cat;
                return (
                  <button
                    key={cat}
                    type="button"
                    aria-pressed={isActive}
                    onClick={() => {
                      onChangeTimelineCategory(cat === 'ALL' ? null : cat);
                      onChangeTimelinePage?.(1);
                    }}
                    className={`cursor-pointer rounded-[var(--cipher-radius-xs)] border px-2.5 py-1 text-xs font-medium transition-colors ${
                      isActive
                        ? 'border-[var(--cipher-rail-bg)] bg-[var(--cipher-rail-bg)] text-[var(--cipher-rail-active-icon)]'
                        : 'border-[var(--cipher-editorial-line)] bg-[var(--cipher-surface)] text-[var(--cipher-text-secondary)] hover:text-[var(--cipher-text-primary)]'
                    }`}
                  >
                    {formatTimelineLabel(cat)}
                  </button>
                );
              })}
            </div>
          ) : null}

          {consolidatedTimelineLoading && sortedEvents.length === 0 ? (
            <LoadingSkeleton lines={5} label="Loading timeline events" />
          ) : sortedEvents.length === 0 ? (
            <p className="text-sm italic text-[var(--cipher-text-secondary)]">
              No timeline events match the active view or category filter.
            </p>
          ) : (
            <div className="space-y-6">
              {groupedEvents.map((group) => (
                <div key={group.dateLabel} className="space-y-2.5">
                  <div className="flex items-center gap-2">
                    <CalendarClock
                      className="h-3.5 w-3.5 text-[var(--cipher-brass-link)]"
                      aria-hidden="true"
                    />
                    <span className="text-xs font-medium text-[var(--cipher-text-muted)]">
                      {group.dateLabel}
                    </span>
                  </div>

                  <ol className="divide-y divide-[var(--cipher-editorial-line)] border-l-2 border-[var(--cipher-editorial-line)] pl-4">
                    {group.events.map((evt) => {
                      const ts = formatCaseTimestamp(evt.occurred_at);
                      const deepLink = resolveDeepLinkTab(evt.category);
                      const metadataEntries = Object.entries(evt.metadata ?? {});
                      const isExpanded = Boolean(expandedEventIds[evt.event_id]);

                      return (
                        <li
                          key={evt.event_id}
                          className="py-3 first:pt-1 last:pb-1 text-sm"
                        >
                          <div className="flex flex-wrap items-baseline justify-between gap-2">
                            <div className="flex flex-wrap items-center gap-2">
                              <span className="inline-flex items-center gap-1.5 font-medium text-[var(--cipher-text-primary)]">
                                {renderCategoryIcon(evt.category)}
                                <span>{formatTimelineLabel(evt.event_type)}</span>
                              </span>
                              <span className="text-xs text-[var(--cipher-text-muted)]">
                                {formatTimelineLabel(evt.category)}
                              </span>
                              {evt.is_internal_only ? (
                                <span className="inline-flex items-center gap-1 text-xs font-medium text-[var(--cipher-notice-text)]">
                                  <Lock className="h-3 w-3" aria-hidden="true" />
                                  Internal
                                </span>
                              ) : null}
                            </div>

                            <div className="text-xs text-[var(--cipher-text-muted)]">
                              <time dateTime={evt.occurred_at}>{ts.localDisplay}</time>
                              <span className="ml-1.5">
                                ({formatRelativeElapsed(evt.occurred_at)})
                              </span>
                            </div>
                          </div>

                          <p className="mt-1 text-sm leading-relaxed text-[var(--cipher-text-secondary)]">
                            {humanizeStageTokens(evt.description)}
                          </p>

                          <div className="mt-2 flex flex-wrap items-center justify-between gap-2 text-xs text-[var(--cipher-text-muted)]">
                            <span>
                              {(() => {
                                const actorLabel = formatActorDisplay(
                                  evt.actor_name,
                                  evt.actor_role,
                                );
                                const roleLabel = formatRoleLabel(evt.actor_role);
                                return actorLabel.toLowerCase() ===
                                  roleLabel.toLowerCase()
                                  ? actorLabel
                                  : `${actorLabel} · ${roleLabel}`;
                              })()}
                            </span>

                            <div className="flex flex-wrap items-center gap-3">
                              {deepLink ? (
                                <button
                                  type="button"
                                  onClick={() => {
                                    onJumpTab(deepLink.tab);
                                  }}
                                  className="inline-flex cursor-pointer items-center gap-1 font-medium text-[var(--cipher-brass-link)] hover:underline"
                                >
                                  <span>{deepLink.label}</span>
                                  <ExternalLink className="h-3 w-3" aria-hidden="true" />
                                </button>
                              ) : null}

                              <button
                                type="button"
                                aria-expanded={isExpanded}
                                onClick={() => {
                                  toggleEventDetails(evt.event_id);
                                }}
                                className="inline-flex cursor-pointer items-center gap-1 font-medium text-[var(--cipher-text-secondary)] hover:text-[var(--cipher-text-primary)]"
                              >
                                <span>
                                  {metadataEntries.length > 0
                                    ? `Details (${String(metadataEntries.length)})`
                                    : 'Technical details'}
                                </span>
                                {isExpanded ? (
                                  <ChevronUp className="h-3 w-3" aria-hidden="true" />
                                ) : (
                                  <ChevronDown className="h-3 w-3" aria-hidden="true" />
                                )}
                              </button>
                            </div>
                          </div>

                          {isExpanded ? (
                            <div className="mt-2 space-y-2 border-t border-[var(--cipher-editorial-line)] pt-2.5">
                              {metadataEntries.length > 0 ? (
                                <dl className="grid gap-2 sm:grid-cols-2">
                                  {metadataEntries.map(([k, v]) => (
                                    <div key={k} className="min-w-0">
                                      <dt className="text-xs text-[var(--cipher-text-muted)]">
                                        {k.replace(/_/g, ' ')}
                                      </dt>
                                      <dd className="break-words text-xs font-medium text-[var(--cipher-text-primary)]">
                                        {v}
                                      </dd>
                                    </div>
                                  ))}
                                </dl>
                              ) : null}
                              <p className="font-mono text-[11px] text-[var(--cipher-text-muted)]">
                                ID: {evt.event_id} · Type: {evt.event_type} · Actor:{' '}
                                {evt.actor_name} ({evt.actor_role})
                                {evt.source_provenance
                                  ? ` · Source: ${evt.source_provenance}`
                                  : ''}
                              </p>
                            </div>
                          ) : null}
                        </li>
                      );
                    })}
                  </ol>
                </div>
              ))}
            </div>
          )}

          {consolidatedTimeline && consolidatedTimeline.total > 0 ? (
            <div className="flex flex-wrap items-center justify-between gap-2 border-t border-[var(--cipher-editorial-line)] pt-3 text-xs text-[var(--cipher-text-secondary)]">
              <span>
                Page {String(consolidatedTimeline.page)} · Showing{' '}
                {String(sortedEvents.length)} of {String(consolidatedTimeline.total)}{' '}
                events
              </span>
              <div className="flex gap-2">
                <Button
                  size="sm"
                  variant="outline"
                  disabled={timelinePage <= 1 || !onChangeTimelinePage}
                  onClick={() => {
                    onChangeTimelinePage?.(Math.max(1, timelinePage - 1));
                  }}
                >
                  <ChevronLeft className="h-3.5 w-3.5" aria-hidden="true" />
                  Previous
                </Button>
                <Button
                  size="sm"
                  variant="outline"
                  disabled={!consolidatedTimeline.has_next || !onChangeTimelinePage}
                  onClick={() => {
                    onChangeTimelinePage?.(timelinePage + 1);
                  }}
                >
                  Next
                  <ChevronRight className="h-3.5 w-3.5" aria-hidden="true" />
                </Button>
              </div>
            </div>
          ) : null}
        </div>
      </EditorialSection>

      {/* Authoritative SLA Monitoring + Operational Forecast Separation */}
      <EditorialSection
        title="Deadline monitoring & resolution intelligence"
        description="Administrative deadlines and escalations remain separate from statistical resolution forecasts."
      >
        <div className="space-y-4">
          {predictionLoading && !prediction ? (
            <LoadingSkeleton lines={4} label="Loading resolution prediction status" />
          ) : null}
          {predictionErrorMessage ? (
            <ErrorState
              title="Unable to load resolution prediction status"
              description={predictionErrorMessage}
              onRetry={onRetryPrediction}
            />
          ) : null}

          {!predictionLoading || prediction ? (
            <ContentGrid columns={2}>
              {predictionWidget ? (
                <WidgetRenderer
                  widget={predictionWidget}
                  grievance={detail}
                  workflow={definition?.workflow}
                  prediction={prediction}
                />
              ) : (
                <CaseUnavailablePanel
                  title="Resolution Time Forecast"
                  moduleCode="Forecast"
                  milestone="Unavailable"
                  reason={
                    prediction?.unavailable_reason ?? detail.prediction_status.reason
                  }
                />
              )}

              {hasValidSlaPayload ? (
                <CaseSlaPanel
                  sla={caseSla}
                  isLoading={caseSlaLoading}
                  errorMessage={caseSlaErrorMessage}
                  onRetry={onRetryCaseSla ?? onRetryPrediction}
                  onPause={onPauseCaseSla}
                  onResume={onResumeCaseSla}
                  onRequestExtension={onRequestCaseSlaExtension}
                  onDecideExtension={onDecideCaseSlaExtension}
                  onActEscalation={onActCaseSlaEscalation}
                  isMutating={isMutatingCaseSla}
                  actionFeedback={caseSlaFeedback}
                  actionError={caseSlaActionError}
                />
              ) : slaWidget ? (
                <WidgetRenderer
                  widget={slaWidget}
                  grievance={detail}
                  workflow={definition?.workflow}
                  prediction={prediction}
                />
              ) : caseSlaLoading || caseSlaErrorMessage ? (
                <CaseSlaPanel
                  sla={caseSla ?? null}
                  isLoading={caseSlaLoading}
                  errorMessage={caseSlaErrorMessage}
                  onRetry={onRetryCaseSla ?? onRetryPrediction}
                />
              ) : (
                <CaseUnavailablePanel
                  title="SLA Policy & Escalations"
                  moduleCode="SLA"
                  milestone="Unavailable"
                  reason="SLA monitoring status unavailable."
                />
              )}
            </ContentGrid>
          ) : null}

          <details className="rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-editorial-line)] bg-[var(--cipher-bg)] px-4 py-3 text-xs">
            <summary className="cursor-pointer font-medium text-[var(--cipher-brass-link)] hover:underline">
              Research diagnostics &amp; governance separation
            </summary>
            <div className="mt-4 space-y-4">
              {canViewResearchPreview &&
              detail.is_demo &&
              !researchPreviewHiddenOrDisabled ? (
                <ResearchPredictionPreviewPanel
                  canViewResearchPreview={canViewResearchPreview}
                  preview={researchPreview ?? null}
                  isLoading={researchPreviewLoading}
                  isHiddenOrDisabled={researchPreviewHiddenOrDisabled}
                  errorMessage={researchPreviewErrorMessage}
                  requestedMode={researchPreviewMode}
                  onChangeMode={(next) => onChangeResearchPreviewMode?.(next)}
                  onRetry={() => onRetryResearchPreview?.()}
                />
              ) : (
                <p className="text-xs leading-relaxed text-[var(--cipher-text-secondary)]">
                  Operational numerical forecasts remain unavailable until prospective
                  real-world validation is completed. Isolated synthetic research previews
                  are restricted to authorized evaluators on demonstration cases only.
                </p>
              )}

              <div className="border-t border-[var(--cipher-editorial-line)] pt-3">
                <p className="mb-2 font-medium text-[var(--cipher-text-primary)]">
                  Technical timestamps &amp; separation record
                </p>
                <KeyValueList
                  items={[
                    {
                      label: 'Submitted At (UTC)',
                      value: detail.submitted_at,
                      mono: true,
                    },
                    {
                      label: 'Last Updated (UTC)',
                      value: detail.updated_at,
                      mono: true,
                    },
                    {
                      label: 'Training Eligibility',
                      value: detail.is_demo
                        ? 'False (Demonstration record excluded from ML)'
                        : 'Verified Operational',
                    },
                    {
                      label: 'Current Workflow Stage',
                      value: formatStageLabel(detail.workflow_stage_id),
                    },
                  ]}
                />
              </div>
            </div>
          </details>
        </div>
      </EditorialSection>

      {/* Four-Concept Separation Footnote */}
      <EditorialNotice tone="brass">
        <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs">
          <span className="inline-flex items-center gap-1 font-semibold">
            <Layers className="h-3.5 w-3.5" aria-hidden="true" />
            Four-Concept Separation:
          </span>
          <span>1) Policy SLA deadlines</span>
          <span>2) Measured elapsed investigation time</span>
          <span>3) Operational forecast (Unavailable)</span>
          <span className="inline-flex items-center gap-1">
            <Clock className="h-3 w-3" aria-hidden="true" />
            4) Isolated synthetic research preview
          </span>
          <span className="inline-flex items-center gap-1">
            <ShieldAlert className="h-3 w-3" aria-hidden="true" />
            Research outputs never affect operational queue order.
          </span>
        </div>
      </EditorialNotice>
    </div>
  );
}
