import { useState, type SyntheticEvent } from 'react';
import { AlertTriangle, Clock, PauseCircle, PlayCircle, ShieldAlert } from 'lucide-react';
import type { CaseSlaStatusApiResponse } from '@/shared/api';
import { useAdminNameOverrides } from '@/shared/auth/administratorAliases';
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
  KeyValueList,
} from '@/shared/components/data-display';
import { EditorialDrawer } from '@/shared/components/editorial';
import {
  ErrorState,
  LoadingSkeleton,
  UnavailableState,
} from '@/shared/components/feedback';
import { Button, Input, Label } from '@/shared/components/ui';
import { cn } from '@/shared/utils/cn';
import {
  formatActorDisplay,
  formatSlaEscalationLabel,
  formatStageLabel,
  humanizeStageTokens,
} from '@/shared/utils/grievance-presentation';
import { formatCaseTimestamp } from './formatCaseDate';

function formatStatusLabelHuman(raw: string): string {
  return raw
    .replace(/[_-]+/g, ' ')
    .toLowerCase()
    .replace(/\b\w/g, (ch) => ch.toUpperCase());
}

export interface CaseSlaPanelProps {
  sla: CaseSlaStatusApiResponse | null;
  isLoading: boolean;
  errorMessage: string | null;
  onRetry: () => void;
  onPause?: (reason: string, expectedVersion: number) => void;
  onResume?: (reason: string, expectedVersion: number) => void;
  onRequestExtension?: (hours: number, reason: string, expectedVersion: number) => void;
  onDecideExtension?: (
    eventId: string,
    decision: 'APPROVE' | 'REJECT',
    reason: string,
    expectedVersion: number,
  ) => void;
  onActEscalation?: (
    escalationId: string,
    action: 'ACKNOWLEDGE' | 'RESOLVE',
    reason: string,
    expectedVersion: number,
  ) => void;
  isMutating?: boolean;
  actionFeedback?: string | null;
  actionError?: string | null;
}

function slaStateBadgeClass(state: string): string {
  if (state === 'BREACHED') {
    return 'border-[var(--cipher-critical)]/45 bg-[var(--cipher-critical-subtle)] text-[var(--cipher-critical)]';
  }
  if (state === 'AT_RISK') {
    return 'border-[var(--cipher-warning)]/45 bg-[var(--cipher-warning-subtle)] text-[var(--cipher-warning)]';
  }
  if (state === 'ON_TRACK' || state === 'COMPLETED') {
    return 'border-[var(--cipher-success)]/45 bg-[var(--cipher-success-subtle)] text-[var(--cipher-success)]';
  }
  return 'border-[var(--cipher-border-strong)] bg-[var(--cipher-surface-elevated)] text-[var(--cipher-text-secondary)]';
}

function formatDurationHours(hours: number | null | undefined): string {
  if (typeof hours !== 'number' || !Number.isFinite(hours)) {
    return 'Unavailable';
  }
  const abs = Math.abs(hours);
  if (abs >= 48) {
    return `${hours.toFixed(1)}h (${(hours / 24).toFixed(1)}d)`;
  }
  return `${hours.toFixed(1)}h`;
}

type ActiveSlaDrawer =
  | { kind: 'pause' }
  | { kind: 'resume' }
  | { kind: 'extension' }
  | { kind: 'decide_extension'; decision: 'APPROVE' | 'REJECT' }
  | {
      kind: 'escalation';
      escalationId: string;
      triggerLabel: string;
      action: 'ACKNOWLEDGE' | 'RESOLVE';
      recordVersion: number;
    }
  | null;

export function CaseSlaPanel({
  sla,
  isLoading,
  errorMessage,
  onRetry,
  onPause,
  onResume,
  onRequestExtension,
  onDecideExtension,
  onActEscalation,
  isMutating = false,
  actionFeedback = null,
  actionError = null,
}: CaseSlaPanelProps) {
  useAdminNameOverrides();
  const [activeDrawer, setActiveDrawer] = useState<ActiveSlaDrawer>(null);
  const [reason, setReason] = useState('');
  const [extensionHours, setExtensionHours] = useState('12');

  if (isLoading && !sla) {
    return <LoadingSkeleton lines={5} label="Loading authoritative SLA status" />;
  }
  if (errorMessage && !sla) {
    return (
      <ErrorState
        title="Unable to load SLA monitoring status"
        description={errorMessage}
        onRetry={onRetry}
      />
    );
  }
  if (!sla) {
    return null;
  }

  if (sla.availability_status === 'UNAVAILABLE' || sla.sla_state === 'UNAVAILABLE') {
    return (
      <UnavailableState
        title="SLA Policy Unavailable"
        badgeText="Unavailable"
        reason={
          sla.unavailable_reason ??
          'No verified or demonstration SLA policy is configured for this category.'
        }
      />
    );
  }

  const effectiveTs = sla.effective_deadline_at
    ? formatCaseTimestamp(sla.effective_deadline_at)
    : null;
  const originalTs = sla.original_deadline_at
    ? formatCaseTimestamp(sla.original_deadline_at)
    : null;
  const stageTs = sla.current_stage_deadline_at
    ? formatCaseTimestamp(sla.current_stage_deadline_at)
    : null;
  const reasonTrimmed = reason.trim();
  const reasonValid = reasonTrimmed.length >= 10;
  const parsedExtHours = Number.parseInt(extensionHours, 10);

  return (
    <Card aria-label="SLA Monitoring, Deadlines, and Escalations">
      <CardHeader>
        <div className="space-y-1">
          <div className="flex flex-wrap items-center gap-2">
            <CardTitle className="flex items-center gap-1.5">
              <Clock className="h-4 w-4 text-[var(--cipher-accent)]" aria-hidden="true" />
              Deadline Monitoring &amp; Escalations
            </CardTitle>
            <span
              className={cn(
                'inline-flex items-center rounded-[var(--cipher-radius-xs)] border px-2 py-0.5 text-[11px] font-semibold uppercase tracking-wide',
                slaStateBadgeClass(sla.sla_state),
              )}
            >
              {sla.sla_state.replace('_', ' ')}
            </span>
            {sla.policy.policy_provenance === 'DEMONSTRATION' ? (
              <span className="inline-flex items-center rounded-[var(--cipher-radius-xs)] border border-[var(--cipher-warning)]/45 bg-[var(--cipher-warning-subtle)] px-2 py-0.5 text-[10px] font-semibold uppercase text-[var(--cipher-warning)]">
                Demonstration Policy
              </span>
            ) : null}
          </div>
          <CardDescription>
            Deterministic rule-based deadlines separated from empirical ML resolution
            predictions.
          </CardDescription>
        </div>
      </CardHeader>

      <CardContent className="space-y-4">
        <KeyValueList
          items={[
            {
              label: 'Effective Deadline',
              value: effectiveTs ? effectiveTs.localDisplay : 'Unavailable',
              mono: true,
            },
            {
              label: sla.overdue_hours > 0 ? 'Overdue Duration' : 'Time Remaining',
              value:
                sla.overdue_hours > 0
                  ? `Overdue by ${formatDurationHours(sla.overdue_hours)}`
                  : formatDurationHours(sla.remaining_hours),
              mono: true,
            },
            {
              label: 'Stage Deadline',
              value: stageTs
                ? `${formatStageLabel(sla.current_stage_id)} · ${stageTs.localDisplay}${sla.stage_overdue ? ' (Overdue)' : ''}`
                : 'No stage deadline configured',
            },
            {
              label: 'Time Consumed / Extensions',
              value: `${String(sla.time_consumed_pct ?? 0)}% consumed · +${String(sla.total_extension_hours)}h ext · ${String(sla.total_paused_hours)}h paused`,
              mono: true,
            },
          ]}
        />

        {/* Active Escalations */}
        {(sla.escalations ?? []).length > 0 ? (
          <div className="space-y-2 border-t border-[var(--cipher-border)] pt-3">
            <h4 className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-[var(--cipher-text-primary)]">
              <ShieldAlert
                className="h-3.5 w-3.5 text-[var(--cipher-critical)]"
                aria-hidden="true"
              />
              Rule-Based SLA Escalations ({(sla.escalations ?? []).length})
            </h4>
            <ul className="space-y-2">
              {(sla.escalations ?? []).map((esc) => (
                <li
                  key={esc.escalation_id}
                  className="rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-border)] bg-[var(--cipher-bg)] p-2.5 text-xs"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="font-semibold text-[var(--cipher-text-primary)]">
                      {formatSlaEscalationLabel(esc.trigger_code)}
                    </span>
                    <span className="rounded-[var(--cipher-radius-xs)] border border-[var(--cipher-border-strong)] bg-[var(--cipher-surface)] px-1.5 py-0.5 text-[10px] font-semibold uppercase text-[var(--cipher-text-secondary)]">
                      {formatStatusLabelHuman(esc.status)}
                    </span>
                  </div>
                  <p className="mt-1 text-[var(--cipher-text-secondary)]">
                    {humanizeStageTokens(esc.summary)}
                  </p>
                  {sla.available_actions.can_manage_escalations &&
                  esc.status !== 'RESOLVED' &&
                  onActEscalation ? (
                    <div className="mt-2 flex flex-wrap gap-1.5">
                      {esc.status === 'OPEN' ? (
                        <Button
                          type="button"
                          size="sm"
                          variant="secondary"
                          disabled={isMutating}
                          onClick={() => {
                            setReason('');
                            setActiveDrawer({
                              kind: 'escalation',
                              escalationId: esc.escalation_id,
                              triggerLabel: formatSlaEscalationLabel(esc.trigger_code),
                              action: 'ACKNOWLEDGE',
                              recordVersion: esc.record_version,
                            });
                          }}
                        >
                          Acknowledge
                        </Button>
                      ) : null}
                      <Button
                        type="button"
                        size="sm"
                        variant="outline"
                        disabled={isMutating}
                        onClick={() => {
                          setReason('');
                          setActiveDrawer({
                            kind: 'escalation',
                            escalationId: esc.escalation_id,
                            triggerLabel: formatSlaEscalationLabel(esc.trigger_code),
                            action: 'RESOLVE',
                            recordVersion: esc.record_version,
                          });
                        }}
                      >
                        Resolve Escalation
                      </Button>
                    </div>
                  ) : null}
                </li>
              ))}
            </ul>
          </div>
        ) : null}

        {/* Contextual SLA Control Triggers (H06 — Forms moved out of permanent layout into drawer) */}
        {sla.available_actions.can_pause ||
        sla.available_actions.can_resume ||
        sla.available_actions.can_request_extension ||
        sla.available_actions.can_decide_extension ? (
          <div className="space-y-2 border-t border-[var(--cipher-border)] pt-3">
            <div className="flex flex-wrap gap-2">
              {sla.available_actions.can_pause && onPause ? (
                <Button
                  type="button"
                  size="sm"
                  variant="secondary"
                  disabled={isMutating}
                  onClick={() => {
                    setReason('');
                    setActiveDrawer({ kind: 'pause' });
                  }}
                >
                  <PauseCircle className="h-3.5 w-3.5" aria-hidden="true" />
                  Pause SLA
                </Button>
              ) : null}
              {sla.available_actions.can_resume && onResume ? (
                <Button
                  type="button"
                  size="sm"
                  variant="primary"
                  disabled={isMutating}
                  onClick={() => {
                    setReason('');
                    setActiveDrawer({ kind: 'resume' });
                  }}
                >
                  <PlayCircle className="h-3.5 w-3.5" aria-hidden="true" />
                  Resume SLA
                </Button>
              ) : null}
              {sla.available_actions.can_request_extension && onRequestExtension ? (
                <Button
                  type="button"
                  size="sm"
                  variant="outline"
                  disabled={isMutating}
                  onClick={() => {
                    setReason('');
                    setActiveDrawer({ kind: 'extension' });
                  }}
                >
                  Request Extension
                </Button>
              ) : null}
              {sla.available_actions.can_decide_extension &&
              sla.pending_extension_event_id &&
              onDecideExtension ? (
                <>
                  <Button
                    type="button"
                    size="sm"
                    variant="primary"
                    disabled={isMutating}
                    onClick={() => {
                      setReason('');
                      setActiveDrawer({ kind: 'decide_extension', decision: 'APPROVE' });
                    }}
                  >
                    Approve Pending Extension
                  </Button>
                  <Button
                    type="button"
                    size="sm"
                    variant="destructive"
                    disabled={isMutating}
                    onClick={() => {
                      setReason('');
                      setActiveDrawer({ kind: 'decide_extension', decision: 'REJECT' });
                    }}
                  >
                    Reject Pending Extension
                  </Button>
                </>
              ) : null}
            </div>
            {actionFeedback ? (
              <p
                role="status"
                className="text-xs font-medium text-[var(--cipher-success)]"
              >
                {actionFeedback}
              </p>
            ) : null}
            {actionError ? (
              <p
                role="alert"
                className="text-xs font-medium text-[var(--cipher-critical)]"
              >
                {actionError}
              </p>
            ) : null}
          </div>
        ) : actionFeedback || actionError ? (
          <div className="space-y-1 border-t border-[var(--cipher-border)] pt-3">
            {actionFeedback ? (
              <p
                role="status"
                className="text-xs font-medium text-[var(--cipher-success)]"
              >
                {actionFeedback}
              </p>
            ) : null}
            {actionError ? (
              <p
                role="alert"
                className="text-xs font-medium text-[var(--cipher-critical)]"
              >
                {actionError}
              </p>
            ) : null}
          </div>
        ) : null}

        <EditorialDrawer
          open={activeDrawer !== null}
          onOpenChange={(open) => {
            if (!open) setActiveDrawer(null);
          }}
          title={
            activeDrawer?.kind === 'pause'
              ? 'Pause SLA Clock'
              : activeDrawer?.kind === 'resume'
                ? 'Resume SLA Clock'
                : activeDrawer?.kind === 'extension'
                  ? 'Request Deadline Extension'
                  : activeDrawer?.kind === 'decide_extension'
                    ? `${activeDrawer.decision === 'APPROVE' ? 'Approve' : 'Reject'} Pending Extension`
                    : activeDrawer?.kind === 'escalation'
                      ? `${activeDrawer.action === 'ACKNOWLEDGE' ? 'Acknowledge' : 'Resolve'} Escalation (${activeDrawer.triggerLabel})`
                      : 'SLA Action'
          }
          description="Requires documented supervisory or investigative rationale (minimum 10 characters); recorded in audit history."
        >
          {activeDrawer ? (
            <form
              onSubmit={(event: SyntheticEvent) => {
                event.preventDefault();
                if (!reasonValid || isMutating) return;
                if (activeDrawer.kind === 'pause' && onPause) {
                  onPause(reasonTrimmed, sla.record_version);
                } else if (activeDrawer.kind === 'resume' && onResume) {
                  onResume(reasonTrimmed, sla.record_version);
                } else if (
                  activeDrawer.kind === 'extension' &&
                  onRequestExtension &&
                  Number.isFinite(parsedExtHours) &&
                  parsedExtHours >= 1 &&
                  parsedExtHours <= 240
                ) {
                  onRequestExtension(parsedExtHours, reasonTrimmed, sla.record_version);
                } else if (
                  activeDrawer.kind === 'decide_extension' &&
                  onDecideExtension &&
                  sla.pending_extension_event_id
                ) {
                  onDecideExtension(
                    sla.pending_extension_event_id,
                    activeDrawer.decision,
                    reasonTrimmed,
                    sla.record_version,
                  );
                } else if (activeDrawer.kind === 'escalation' && onActEscalation) {
                  onActEscalation(
                    activeDrawer.escalationId,
                    activeDrawer.action,
                    reasonTrimmed,
                    activeDrawer.recordVersion,
                  );
                }
                setActiveDrawer(null);
              }}
              className="space-y-4"
            >
              {activeDrawer.kind === 'extension' ? (
                <div className="space-y-1">
                  <Label htmlFor="sla-ext-hours">Extension (Hours)</Label>
                  <Input
                    id="sla-ext-hours"
                    type="number"
                    min={1}
                    max={240}
                    value={extensionHours}
                    onChange={(e) => {
                      setExtensionHours(e.target.value);
                    }}
                    className="w-32 font-mono"
                  />
                </div>
              ) : null}

              <div className="space-y-1">
                <Label htmlFor="sla-action-reason">
                  Mandatory Audit Rationale (min 10 characters)
                </Label>
                <Input
                  id="sla-action-reason"
                  value={reason}
                  onChange={(e) => {
                    setReason(e.target.value);
                  }}
                  placeholder="Enter supervisory or investigative rationale for SLA action..."
                />
              </div>

              <div className="flex flex-wrap justify-end gap-2">
                <Button
                  type="button"
                  size="sm"
                  variant="ghost"
                  onClick={() => {
                    setActiveDrawer(null);
                  }}
                >
                  Cancel
                </Button>
                <Button
                  type="submit"
                  size="sm"
                  variant={
                    activeDrawer.kind === 'decide_extension' &&
                    activeDrawer.decision === 'REJECT'
                      ? 'destructive'
                      : 'primary'
                  }
                  disabled={
                    !reasonValid ||
                    isMutating ||
                    (activeDrawer.kind === 'extension' &&
                      (!Number.isFinite(parsedExtHours) ||
                        parsedExtHours < 1 ||
                        parsedExtHours > 240))
                  }
                >
                  {activeDrawer.kind === 'pause'
                    ? 'Confirm Pause SLA'
                    : activeDrawer.kind === 'resume'
                      ? 'Confirm Resume SLA'
                      : activeDrawer.kind === 'extension'
                        ? 'Submit Extension Request'
                        : activeDrawer.kind === 'decide_extension'
                          ? `${activeDrawer.decision === 'APPROVE' ? 'Approve' : 'Reject'} Extension`
                          : activeDrawer.action === 'ACKNOWLEDGE'
                            ? 'Confirm Acknowledge'
                            : 'Confirm Resolve'}
                </Button>
              </div>
            </form>
          ) : null}
        </EditorialDrawer>

        {/* Extension & Pause History */}
        {(sla.events ?? []).length > 0 ? (
          <div className="space-y-1.5 border-t border-[var(--cipher-border)] pt-3">
            <h4 className="text-xs font-semibold uppercase tracking-wider text-[var(--cipher-text-primary)]">
              Extension &amp; Pause History ({(sla.events ?? []).length})
            </h4>
            <ul className="space-y-1.5 text-xs">
              {(sla.events ?? []).slice(0, 6).map((ev) => (
                <li
                  key={ev.event_id}
                  className="flex flex-wrap items-baseline justify-between gap-2 rounded-[var(--cipher-radius-xs)] border border-[var(--cipher-border)] bg-[var(--cipher-bg)] px-2.5 py-1.5"
                >
                  <span className="font-medium text-[var(--cipher-text-primary)]">
                    {formatStatusLabelHuman(ev.event_type)} (
                    {formatStatusLabelHuman(ev.event_status)}) —{' '}
                    {humanizeStageTokens(ev.reason)}
                  </span>
                  <span className="text-[11px] text-[var(--cipher-text-secondary)]">
                    {formatActorDisplay(ev.actor_name)}
                  </span>
                </li>
              ))}
            </ul>
          </div>
        ) : null}

        {/* On-Demand Policy Source & Version + ML Breach Separation */}
        <details className="rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-border)] bg-[var(--cipher-bg)] p-2.5 text-xs">
          <summary className="cursor-pointer font-semibold text-[var(--cipher-text-primary)]">
            Policy Source, Version &amp; ML Breach Separation
          </summary>
          <div className="mt-2 space-y-1.5 text-[var(--cipher-text-secondary)]">
            <p className="font-mono text-[11px]">
              Policy: {sla.policy.policy_id ?? 'None'} · v
              {sla.policy.policy_version ?? 'N/A'} ({sla.policy.policy_provenance})
            </p>
            {originalTs ? (
              <p className="font-mono text-[11px]">
                Original Deadline (Preserved): {originalTs.utcIso}
              </p>
            ) : null}
            {(sla.escalations ?? []).length > 0 ? (
              <p className="font-mono text-[11px]">
                Escalation Rule Codes:{' '}
                {(sla.escalations ?? [])
                  .map((esc) => `${esc.trigger_code} (${esc.escalation_id})`)
                  .join(', ')}
              </p>
            ) : null}
            <p>{sla.policy.provenance_notice}</p>
            <p className="flex items-start gap-1.5 text-[var(--cipher-warning)]">
              <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
              <span>{sla.ml_breach_probability_notice}</span>
            </p>
          </div>
        </details>
      </CardContent>
    </Card>
  );
}
