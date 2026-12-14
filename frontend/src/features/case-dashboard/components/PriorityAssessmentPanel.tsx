import { type SyntheticEvent, useId, useState } from 'react';
import { Gauge, ShieldAlert } from 'lucide-react';
import type { GrievanceDetail } from '@/shared/api';
import {
  resolveAdministratorName,
  useAdminNameOverrides,
} from '@/shared/auth/administratorAliases';
import { InformationCard, KeyValueList } from '@/shared/components/data-display';
import { EditorialDrawer } from '@/shared/components/editorial';
import {
  ErrorState,
  LoadingSkeleton,
  UnavailableState,
} from '@/shared/components/feedback';
import {
  EmergencyIndicator,
  PriorityBadge,
  SeverityBadge,
} from '@/shared/components/grievance';
import { Button, Input } from '@/shared/components/ui';
import {
  buildUnavailablePriorityAssessment,
  type CasePriorityAssessmentResponse,
  type PriorityOverrideInput,
  validatePriorityAssessmentPayload,
} from './caseIntelligenceContracts';
import { formatCaseTimestamp } from './formatCaseDate';
import { EmergencyEscalationDialog } from './EmergencyEscalationDialog';

export interface PriorityAssessmentPanelProps {
  detail: GrievanceDetail;
  canMutate: boolean;
  canEscalate: boolean;
  rawPriorityAssessment?: unknown;
  isLoading?: boolean;
  errorMessage?: string | null;
  onRetry?: () => void;
  onSubmitPriorityOverride?: (input: PriorityOverrideInput) => void;
  isSubmittingOverride?: boolean;
  overrideFeedback?: string | null;
  overrideError?: string | null;
  onEscalateEmergency?: (reason: string) => void;
  isEscalatingEmergency?: boolean;
  suppressUnavailablePanel?: boolean;
  className?: string;
}

const PRIORITIES: GrievanceDetail['priority'][] = ['P1', 'P2', 'P3', 'P4'];

export function PriorityAssessmentPanel({
  detail,
  canMutate,
  canEscalate,
  rawPriorityAssessment,
  isLoading = false,
  errorMessage = null,
  onRetry,
  onSubmitPriorityOverride,
  isSubmittingOverride = false,
  overrideFeedback = null,
  overrideError: serverOverrideError = null,
  onEscalateEmergency,
  isEscalatingEmergency = false,
  suppressUnavailablePanel = false,
  className,
}: PriorityAssessmentPanelProps) {
  useAdminNameOverrides();
  const reasonInputId = useId();
  const [overrideDrawerOpen, setOverrideDrawerOpen] = useState(false);
  const assessment: CasePriorityAssessmentResponse =
    rawPriorityAssessment !== undefined && rawPriorityAssessment !== null
      ? validatePriorityAssessmentPayload(rawPriorityAssessment, detail)
      : buildUnavailablePriorityAssessment(detail);

  const [selectedPriority, setSelectedPriority] = useState<GrievanceDetail['priority']>(
    assessment.recommended_priority ?? detail.priority,
  );
  const [overrideReason, setOverrideReason] = useState('');
  const [overrideError, setOverrideError] = useState<string | null>(null);

  const assessedTs = formatCaseTimestamp(assessment.assessed_at);
  const canOverride = canMutate && canEscalate;

  function handleOverrideSubmit(event: SyntheticEvent) {
    event.preventDefault();
    if (!canOverride || !onSubmitPriorityOverride || isSubmittingOverride) {
      return;
    }
    if (selectedPriority === detail.priority) {
      setOverrideError(
        `Select a different priority than current operational priority (${detail.priority}).`,
      );
      return;
    }
    const reason = overrideReason.trim();
    if (reason.length < 5) {
      setOverrideError('Provide a mandatory override rationale (at least 5 characters).');
      return;
    }
    setOverrideError(null);
    onSubmitPriorityOverride({
      new_priority: selectedPriority,
      reason,
      expected_version: detail.version,
    });
    setOverrideDrawerOpen(false);
  }

  return (
    <InformationCard
      className={className}
      title="Priority & Severity Intelligence"
      description="Operational priority remains distinct from advisory recommendations and requires human override authorization"
      headerAction={
        <div className="flex flex-wrap items-center gap-1.5">
          <PriorityBadge priority={assessment.current_priority} />
          <SeverityBadge severity={assessment.current_severity} />
          <EmergencyIndicator
            active={assessment.is_emergency}
            label={assessment.is_emergency ? 'Emergency' : 'Standard'}
          />
        </div>
      }
      footer={
        <span>
          AI or policy models never alter official grievance priority or trigger emergency
          escalation autonomously.
        </span>
      }
    >
      <div className="space-y-4">
        {isLoading ? (
          <LoadingSkeleton lines={3} label="Loading priority assessment contract" />
        ) : errorMessage ? (
          <ErrorState
            title="Priority Assessment Provider Error"
            description={errorMessage}
            onRetry={onRetry}
          />
        ) : assessment.availability_status === 'PROVIDER_ERROR' ? (
          <ErrorState
            title="Priority Assessment Validation Failed"
            description={
              assessment.unavailable_reason ??
              'Priority assessment failed validation; recorded operational priority stays authoritative.'
            }
            onRetry={onRetry}
          />
        ) : assessment.availability_status !== 'AVAILABLE' ? (
          suppressUnavailablePanel ? null : (
            <UnavailableState
              title="Advisory Priority Recommendation"
              badgeText={
                assessment.availability_status === 'NOT_ASSESSED'
                  ? 'Not Assessed'
                  : 'Unavailable'
              }
              reason={
                assessment.unavailable_reason ??
                'No validated official priority policy model is active; no synthetic urgency score is computed.'
              }
            />
          )
        ) : (
          <div className="space-y-3 rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-info)]/35 bg-[var(--cipher-surface)] p-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-[var(--cipher-text-primary)]">
                <Gauge
                  className="h-3.5 w-3.5 text-[var(--cipher-info)]"
                  aria-hidden="true"
                />
                Advisory Recommendation ({assessment.review_status})
              </span>
              {assessment.recommended_priority ? (
                <PriorityBadge priority={assessment.recommended_priority} />
              ) : null}
            </div>

            {assessment.urgency_assessment ? (
              <p className="text-xs text-[var(--cipher-text-primary)]">
                {assessment.urgency_assessment.level} —{' '}
                {assessment.urgency_assessment.summary}
              </p>
            ) : null}

            <details className="pt-1">
              <summary className="cursor-pointer select-none text-[11px] font-medium text-[var(--cipher-text-muted)] hover:text-[var(--cipher-text-primary)]">
                Model &amp; assessment provenance
              </summary>
              <div className="mt-2 space-y-2">
                <KeyValueList
                  items={[
                    {
                      label: 'Recommended Priority',
                      value: assessment.recommended_priority ? (
                        <PriorityBadge priority={assessment.recommended_priority} />
                      ) : (
                        'None'
                      ),
                    },
                    {
                      label: 'Recommended Severity',
                      value: assessment.recommended_severity ? (
                        <SeverityBadge severity={assessment.recommended_severity} />
                      ) : (
                        'None'
                      ),
                    },
                    {
                      label: 'Affected Population',
                      value: assessment.affected_population
                        ? `${assessment.affected_population.scope_label}${
                            assessment.affected_population.estimated_count_note
                              ? ` (${assessment.affected_population.estimated_count_note})`
                              : ''
                          }`
                        : 'Not known / Not provided',
                    },
                    {
                      label: 'Source & Model Version',
                      value: `${assessment.assessment_source ?? 'Policy'} · ${assessment.policy_or_model_version ?? 'Unversioned'}`,
                    },
                    {
                      label: 'Assessed',
                      value: assessment.assessed_at
                        ? assessedTs.localDisplay
                        : 'Not recorded',
                    },
                    {
                      label: 'Data Provenance',
                      value: assessment.data_provenance,
                    },
                  ]}
                />
                {assessment.assessment_explanation ? (
                  <p className="text-xs text-[var(--cipher-text-secondary)]">
                    Policy Rationale: {assessment.assessment_explanation}
                  </p>
                ) : null}
              </div>
            </details>

            {assessment.is_stale ? (
              <p
                role="status"
                className="rounded-[var(--cipher-radius-xs)] border border-[var(--cipher-warning)]/45 bg-[var(--cipher-warning-subtle)] px-2.5 py-1.5 text-xs text-[var(--cipher-warning)]"
              >
                Stale Assessment Notice:{' '}
                {assessment.stale_reason ??
                  'Operational grievance record changed since this advisory assessment.'}
              </p>
            ) : null}
          </div>
        )}

        {assessment.latest_override ? (
          <div className="rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-border)] bg-[var(--cipher-bg)] p-2.5 text-xs">
            <span className="font-semibold text-[var(--cipher-text-primary)]">
              Latest Authorized Override:
            </span>{' '}
            {assessment.latest_override.previous_priority} {'->'}{' '}
            {assessment.latest_override.updated_priority} · Reason:{' '}
            {assessment.latest_override.reason} (v
            {String(assessment.latest_override.record_version)})
          </div>
        ) : null}

        {suppressUnavailablePanel ? null : (
          <div className="space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-[var(--cipher-text-secondary)]">
              <span>
                Operational priority:{' '}
                <strong className="text-[var(--cipher-text-primary)]">
                  {assessment.current_priority}
                </strong>{' '}
                · Severity:{' '}
                <strong className="text-[var(--cipher-text-primary)]">
                  {assessment.current_severity}
                </strong>
              </span>
              {canOverride && onSubmitPriorityOverride ? (
                <Button
                  type="button"
                  size="sm"
                  variant="outline"
                  onClick={() => {
                    setOverrideDrawerOpen(true);
                  }}
                >
                  Change priority
                </Button>
              ) : null}
            </div>
          </div>
        )}
        <div className="space-y-3">
          {!canOverride ? (
            <p className="inline-flex items-center gap-1.5 text-xs text-[var(--cipher-info)]">
              <ShieldAlert className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
              Read-only or non-escalating roles cannot override operational priority.
            </p>
          ) : !onSubmitPriorityOverride ? (
            <p className="text-xs text-[var(--cipher-text-secondary)]">
              Manual priority override requires an authorized supervisor mutation handler
              (PATCH /api/v1/grievances/{detail.grievance_id}/priority).
            </p>
          ) : (
            <div className="flex flex-wrap items-center justify-between gap-2">
              {suppressUnavailablePanel ? (
                <Button
                  type="button"
                  size="sm"
                  variant="outline"
                  onClick={() => {
                    setOverrideDrawerOpen(true);
                  }}
                >
                  Change priority
                </Button>
              ) : null}
              {overrideFeedback ? (
                <p role="status" className="text-xs text-[var(--cipher-success)]">
                  {overrideFeedback}
                </p>
              ) : null}
              {serverOverrideError ? (
                <p role="alert" className="text-xs text-[var(--cipher-critical)]">
                  {serverOverrideError}
                </p>
              ) : null}
            </div>
          )}

          {canOverride && onSubmitPriorityOverride ? (
            <EditorialDrawer
              open={overrideDrawerOpen}
              onOpenChange={setOverrideDrawerOpen}
              title={`Change Priority (${detail.case_reference})`}
              description="Adjust operational priority with mandatory policy justification. Original intake and model history remain intact."
            >
              <form onSubmit={handleOverrideSubmit} className="space-y-3">
                <div className="flex flex-wrap gap-2">
                  {PRIORITIES.map((p) => (
                    <Button
                      key={p}
                      type="button"
                      size="sm"
                      variant={selectedPriority === p ? 'primary' : 'outline'}
                      aria-pressed={selectedPriority === p}
                      onClick={() => {
                        setSelectedPriority(p);
                      }}
                    >
                      {p}
                    </Button>
                  ))}
                </div>
                <div>
                  <label
                    htmlFor={reasonInputId}
                    className="mb-1 block text-xs font-medium text-[var(--cipher-text-secondary)]"
                  >
                    Mandatory Override Reason
                  </label>
                  <Input
                    id={reasonInputId}
                    value={overrideReason}
                    onChange={(e) => {
                      setOverrideReason(e.target.value);
                    }}
                    placeholder="Document verified policy basis for priority adjustment..."
                  />
                </div>
                {overrideError ? (
                  <p role="alert" className="text-xs text-[var(--cipher-critical)]">
                    {overrideError}
                  </p>
                ) : null}
                {serverOverrideError ? (
                  <p role="alert" className="text-xs text-[var(--cipher-critical)]">
                    {serverOverrideError}
                  </p>
                ) : null}
                <div className="flex flex-wrap items-center gap-2 pt-1">
                  <Button
                    type="submit"
                    variant="primary"
                    size="sm"
                    disabled={isSubmittingOverride}
                  >
                    {isSubmittingOverride
                      ? 'Applying Override...'
                      : 'Apply Authorized Priority Override'}
                  </Button>
                  {onEscalateEmergency &&
                  detail.allowed_next_statuses?.includes('ESCALATED') ? (
                    <EmergencyEscalationDialog
                      caseReference={detail.case_reference}
                      isSubmitting={isEscalatingEmergency}
                      onConfirmEscalate={onEscalateEmergency}
                    />
                  ) : null}
                </div>
              </form>
            </EditorialDrawer>
          ) : null}

          {(assessment.override_history?.length ?? 0) > 0 ? (
            <div className="border-t border-[var(--cipher-border)]/70 pt-2.5">
              <p className="mb-1.5 text-[11px] font-semibold uppercase tracking-wider text-[var(--cipher-text-secondary)]">
                Override Audit Trail ({String(assessment.override_history?.length ?? 0)})
              </p>
              <ul className="space-y-1 text-xs text-[var(--cipher-text-secondary)]">
                {assessment.override_history?.map((ovr, idx) => (
                  <li key={ovr.override_id ?? `ovr-${String(idx)}`}>
                    {ovr.previous_priority} {'->'} {ovr.updated_priority} by{' '}
                    {resolveAdministratorName(ovr.actor_name, {
                      actorId: ovr.actor_id,
                    }) || ovr.actor_id}{' '}
                    (v{String(ovr.record_version)}) · {ovr.reason}
                  </li>
                ))}
              </ul>
            </div>
          ) : null}
        </div>
      </div>
    </InformationCard>
  );
}
