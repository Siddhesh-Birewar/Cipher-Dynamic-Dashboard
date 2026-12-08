import { ArrowRight, FlaskConical } from 'lucide-react';
import type {
  CaseAnalyticsApiResponse,
  CaseSlaStatusApiResponse,
  GrievanceDetail,
  ResearchPreviewContract,
  ResolutionPredictionContract,
} from '@/shared/api';
import { EditorialFacts, type EditorialFactItem } from '@/shared/components/editorial';
import { cn } from '@/shared/utils/cn';
import { formatDurationCompact } from '@/shared/utils/grievance-presentation';
import { formatCaseTimestamp } from './formatCaseDate';

export interface ResolutionIntelligenceCardProps {
  detail: GrievanceDetail;
  sla?: CaseSlaStatusApiResponse | null;
  slaLoading?: boolean;
  analytics?: CaseAnalyticsApiResponse | null;
  prediction?: ResolutionPredictionContract | null;
  canViewResearchPreview?: boolean;
  researchPreview?: ResearchPreviewContract | null;
  researchPreviewLoading?: boolean;
  researchPreviewHiddenOrDisabled?: boolean;
  onOpenTimelineAndPrediction: () => void;
  className?: string;
}

function clampPct(value: number): number {
  return Math.max(0, Math.min(100, value));
}

function humanizeResearchReason(code: string | undefined): string {
  switch (code) {
    case 'TERMINAL_CASE_CLOSED_OR_RESOLVED':
      return 'Terminal closed or resolved case';
    case 'UNKNOWN_INTAKE_CHANNEL_UNSUPPORTED':
      return 'Intake channel outside validated research cohort';
    case 'COVARIATE_INTERVALS_SUPPRESSED_MISSING_PRIOR':
      return 'Uncertainty intervals suppressed (incomplete historical covariate)';
    case 'MISSING_POLICE_PRIOR_EMPIRICAL_FALLBACK':
      return 'Empirical fallback only (prior data missing)';
    default:
      return code
        ? code
            .replace(/[_-]+/g, ' ')
            .toLowerCase()
            .replace(/\b\w/g, (c) => c.toUpperCase())
        : 'Pending validation';
  }
}

export function ResolutionIntelligenceCard({
  detail,
  sla,
  analytics,
  prediction,
  canViewResearchPreview = false,
  researchPreview,
  researchPreviewLoading = false,
  researchPreviewHiddenOrDisabled = false,
  onOpenTimelineAndPrediction,
  className,
}: ResolutionIntelligenceCardProps) {
  const validSla = sla && 'policy' in sla ? sla : null;
  const validAnalytics =
    analytics && 'investigation_time' in analytics ? analytics : null;
  const validResearch =
    canViewResearchPreview &&
    detail.is_demo &&
    !researchPreviewHiddenOrDisabled &&
    researchPreview &&
    'availability_status' in researchPreview
      ? researchPreview
      : null;

  const invTime = validAnalytics?.investigation_time;
  const isCompleted = detail.status === 'RESOLVED' || detail.status === 'CLOSED';
  const isReopened = detail.status === 'REOPENED' || Boolean(invTime?.is_reopened);

  const submittedMs = Date.parse(detail.submitted_at);
  const resolvedIso = invTime?.verified_closed_at ?? invTime?.first_resolved_at ?? null;
  const resolvedMs = resolvedIso ? Date.parse(resolvedIso) : Number.NaN;
  const endMs =
    isCompleted && !Number.isNaN(resolvedMs)
      ? resolvedMs
      : Date.parse(invTime?.computed_at ?? detail.updated_at);
  const fallbackElapsedHours =
    !Number.isNaN(submittedMs) && !Number.isNaN(endMs)
      ? Math.max(0, (endMs - submittedMs) / 3_600_000)
      : 0;

  const actualElapsedHours =
    typeof invTime?.active_investigation_hours === 'number'
      ? invTime.active_investigation_hours
      : fallbackElapsedHours;

  const slaState = validSla?.sla_state ?? detail.sla_state;
  const isPaused = slaState === 'PAUSED' || Boolean(validSla?.is_paused);
  const pausedHours = invTime?.sla_paused_hours ?? validSla?.total_paused_hours ?? 0;

  const overdueHours =
    validSla?.overdue_hours ?? Math.max(0, -detail.sla_remaining_hours);
  const remainingHours =
    typeof validSla?.remaining_hours === 'number'
      ? validSla.remaining_hours
      : Math.max(0, detail.sla_remaining_hours);
  const isOverdue = !isCompleted && (slaState === 'BREACHED' || overdueHours > 0);

  const deadlineMs = validSla?.effective_deadline_at
    ? Date.parse(validSla.effective_deadline_at)
    : validSla?.original_deadline_at
      ? Date.parse(validSla.original_deadline_at)
      : Number.NaN;
  const deadlineHoursFromSubmit =
    !Number.isNaN(submittedMs) && !Number.isNaN(deadlineMs)
      ? Math.max(0.1, (deadlineMs - submittedMs) / 3_600_000)
      : null;

  const elapsedAxisH = Math.max(
    0,
    !Number.isNaN(submittedMs) && !Number.isNaN(endMs)
      ? (endMs - submittedMs) / 3_600_000
      : actualElapsedHours,
  );
  const completedExceededH =
    deadlineHoursFromSubmit !== null
      ? Math.max(0, elapsedAxisH - deadlineHoursFromSubmit)
      : overdueHours;

  // Metric 1: Actual elapsed time
  const elapsedHintParts = [
    isCompleted
      ? `Closed / resolved ${resolvedIso ? formatCaseTimestamp(resolvedIso).localDisplay : ''}`.trim()
      : `Since ${formatCaseTimestamp(detail.submitted_at).localDisplay}`,
  ];
  if (pausedHours > 0) {
    elapsedHintParts.push(`${pausedHours.toFixed(1)}h paused excluded`);
  }
  if (isReopened && invTime) {
    elapsedHintParts.push(`Reopened (${String(invTime.reopening_cycles)}×)`);
  }

  // Metric 2: Policy SLA remaining or overdue
  let slaMetricValue: string;
  let slaMetricTone: EditorialFactItem['tone'] = 'default';
  let slaMetricHint: string;

  if (slaState === 'COMPLETED' || isCompleted) {
    slaMetricValue = 'Completed';
    slaMetricTone = 'success';
    slaMetricHint =
      completedExceededH > 0.05
        ? `Closed after policy deadline (+${formatDurationCompact(completedExceededH)})`
        : 'Completed within policy window';
  } else if (isPaused) {
    slaMetricValue = 'SLA Paused';
    slaMetricTone = 'brass';
    slaMetricHint = `Clock paused · ${formatDurationCompact(remainingHours)} remaining before pause`;
  } else if (slaState === 'UNAVAILABLE') {
    slaMetricValue = 'No policy';
    slaMetricHint =
      validSla?.unavailable_reason ?? 'No active SLA deadline rule configured';
  } else if (isOverdue) {
    slaMetricValue = `${formatDurationCompact(overdueHours)} overdue`;
    slaMetricTone = 'critical';
    slaMetricHint = validSla?.effective_deadline_at
      ? `Policy deadline passed ${formatCaseTimestamp(validSla.effective_deadline_at).localDisplay}`
      : 'Exceeds active policy target';
  } else {
    slaMetricValue = `${formatDurationCompact(remainingHours)} left`;
    slaMetricTone = slaState === 'AT_RISK' ? 'warning' : 'success';
    slaMetricHint = validSla?.effective_deadline_at
      ? `Policy target ${formatCaseTimestamp(validSla.effective_deadline_at).localDisplay}`
      : 'Within active policy window';
  }

  // Metric 3: Forecast (Operational boundary + authorized synthetic research preview separation)
  const opAvailable =
    prediction?.availability_status === 'AVAILABLE' &&
    typeof prediction.estimated_remaining_duration_hours === 'number';
  const quantiles = validResearch?.cause_specific_quantiles;
  const iqrInterval = validResearch?.uncertainty_intervals?.['p25-p75'];
  const p80Interval = validResearch?.uncertainty_intervals?.['p10-p90'];
  const hasResearchNumericInterval = Boolean(
    validResearch &&
    validResearch.availability_status !== 'UNAVAILABLE' &&
    ((quantiles?.available && typeof quantiles.p50_hours === 'number') ||
      (iqrInterval?.available && typeof iqrInterval.upper_hours === 'number') ||
      (p80Interval?.available && typeof p80Interval.upper_hours === 'number')),
  );

  let forecastValue = 'Unavailable';
  let forecastHint =
    'Operational numerical forecasts disabled pending prospective validation.';
  let forecastTone: EditorialFactItem['tone'] = 'default';

  if (opAvailable && typeof prediction.estimated_remaining_duration_hours === 'number') {
    forecastValue = formatDurationCompact(prediction.estimated_remaining_duration_hours);
    forecastHint = 'Authorized operational duration estimate';
    forecastTone = 'brass';
  } else if (isCompleted) {
    forecastValue = 'Terminal';
    forecastHint = 'Forecast not applicable after case resolution or closure.';
  } else if (
    canViewResearchPreview &&
    detail.is_demo &&
    !researchPreviewHiddenOrDisabled
  ) {
    if (researchPreviewLoading && !validResearch) {
      forecastValue = 'Loading…';
      forecastHint = 'Evaluating non-operational synthetic research preview.';
    } else if (validResearch) {
      if (hasResearchNumericInterval) {
        const medianHours =
          quantiles?.p50_hours ??
          iqrInterval?.median_hours ??
          p80Interval?.median_hours ??
          null;
        const lowH = iqrInterval?.lower_hours ?? p80Interval?.lower_hours ?? null;
        const highH = iqrInterval?.upper_hours ?? p80Interval?.upper_hours ?? null;
        forecastValue =
          typeof medianHours === 'number'
            ? `~${formatDurationCompact(medianHours)} (synth.)`
            : 'Interval available';
        forecastHint =
          typeof lowH === 'number' && typeof highH === 'number'
            ? `Synthetic 50% band ${formatDurationCompact(lowH)} – ${formatDurationCompact(highH)} · non-operational`
            : 'Non-operational synthetic research quantile estimate';
        forecastTone = 'brass';
      } else if (validResearch.availability_status === 'LIMITED') {
        const supportedH = validResearch.max_supported_horizon_hours;
        const survAtMax =
          typeof supportedH === 'number'
            ? validResearch.cause_specific_survival_probs?.[String(supportedH)]
            : null;
        forecastValue = 'Intervals suppressed';
        forecastHint =
          typeof supportedH === 'number' && typeof survAtMax === 'number'
            ? `Synthetic survival horizon ${String(supportedH)}h (${String(Math.round((1 - survAtMax) * 100))}% exited) · ${humanizeResearchReason(quantiles?.unavailable_reason ?? validResearch.reason_codes?.[0])}`
            : humanizeResearchReason(
                quantiles?.unavailable_reason ?? validResearch.reason_codes?.[0],
              );
      } else {
        forecastValue = 'Abstained';
        forecastHint = humanizeResearchReason(validResearch.reason_codes?.[0]);
      }
    }
  }

  // Genuinely proportional horizontal time-axis computation (in hours from submitted_at)
  const reopenedMs = invTime?.reopened_at ? Date.parse(invTime.reopened_at) : Number.NaN;
  const reopenedHoursFromSubmit =
    !Number.isNaN(submittedMs) && !Number.isNaN(reopenedMs)
      ? Math.max(0, (reopenedMs - submittedMs) / 3_600_000)
      : null;

  // Research interval anchor relative to observation time or intake
  const obsMs = validResearch?.observation_at
    ? Date.parse(validResearch.observation_at)
    : submittedMs;
  const obsOffsetH =
    !Number.isNaN(submittedMs) && !Number.isNaN(obsMs)
      ? Math.max(0, (obsMs - submittedMs) / 3_600_000)
      : 0;
  const bandLowHours = iqrInterval?.available
    ? iqrInterval.lower_hours
    : p80Interval?.available
      ? p80Interval.lower_hours
      : null;
  const bandHighHours = iqrInterval?.available
    ? iqrInterval.upper_hours
    : p80Interval?.available
      ? p80Interval.upper_hours
      : null;
  const forecastStartAxisH =
    hasResearchNumericInterval && typeof bandLowHours === 'number'
      ? obsOffsetH + bandLowHours
      : null;
  const forecastEndAxisH =
    hasResearchNumericInterval && typeof bandHighHours === 'number'
      ? obsOffsetH + bandHighHours
      : null;

  const rawMaxAxisH = Math.max(
    1,
    elapsedAxisH,
    deadlineHoursFromSubmit ?? 0,
    forecastEndAxisH ?? 0,
  );
  const axisMaxH = rawMaxAxisH * 1.06;

  const elapsedPct = clampPct((elapsedAxisH / axisMaxH) * 100);
  const deadlinePct =
    deadlineHoursFromSubmit !== null
      ? clampPct((deadlineHoursFromSubmit / axisMaxH) * 100)
      : null;
  const withinDeadlinePct =
    deadlinePct !== null ? Math.min(elapsedPct, deadlinePct) : elapsedPct;
  const overduePct =
    isOverdue && deadlinePct !== null && elapsedPct > deadlinePct
      ? elapsedPct - deadlinePct
      : 0;
  const reopenedPct =
    reopenedHoursFromSubmit !== null
      ? clampPct((reopenedHoursFromSubmit / axisMaxH) * 100)
      : null;
  const bandLeftPct =
    forecastStartAxisH !== null ? clampPct((forecastStartAxisH / axisMaxH) * 100) : null;
  const bandRightPct =
    forecastEndAxisH !== null ? clampPct((forecastEndAxisH / axisMaxH) * 100) : null;

  return (
    <section
      aria-label="Resolution intelligence"
      className={cn('cipher-editorial-section space-y-5', className)}
    >
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <div className="space-y-0.5">
          <div className="flex flex-wrap items-center gap-2">
            <h2 className="text-base font-semibold tracking-tight text-[var(--cipher-text-primary)]">
              Resolution intelligence
            </h2>
            {validResearch && validResearch.availability_status !== 'UNAVAILABLE' ? (
              <span className="inline-flex items-center gap-1 rounded-[var(--cipher-radius-xs)] bg-[var(--cipher-notice-bg)] px-2 py-0.5 text-[11px] font-medium text-[var(--cipher-notice-text)]">
                <FlaskConical className="h-3 w-3" aria-hidden="true" />
                Synthetic research preview
              </span>
            ) : null}
          </div>
          <p className="text-xs text-[var(--cipher-text-muted)]">
            Actual elapsed time, administrative policy deadline, and forecast posture kept
            strictly separate
          </p>
        </div>

        <button
          type="button"
          onClick={onOpenTimelineAndPrediction}
          className="inline-flex cursor-pointer items-center gap-1 text-xs font-medium text-[var(--cipher-brass-link)] hover:underline focus-visible:outline-2 focus-visible:outline-[var(--cipher-focus-ring)]"
        >
          <span>Prediction &amp; SLA details</span>
          <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
        </button>
      </div>

      {/* Three Compact Authoritative Metrics */}
      <EditorialFacts
        columns={3}
        items={[
          {
            label: 'Actual elapsed time',
            value: formatDurationCompact(actualElapsedHours),
            hint: elapsedHintParts.join(' · '),
            tone: 'default',
          },
          {
            label: 'SLA policy posture',
            value: slaMetricValue,
            hint: slaMetricHint,
            tone: slaMetricTone,
          },
          {
            label: 'Estimated remaining time',
            value: forecastValue,
            hint: forecastHint,
            tone: forecastTone,
          },
        ]}
      />

      {/* Genuinely Proportional Time Axis */}
      <div
        aria-label="Proportional time axis from registration"
        className="space-y-2 rounded-[var(--cipher-radius-md)] border border-[var(--cipher-editorial-line)] bg-[var(--cipher-bg)] px-4 py-3"
      >
        <div className="flex flex-wrap items-center justify-between gap-2 text-[11px] text-[var(--cipher-text-muted)]">
          <span>
            Proportional time scale (0h – {formatDurationCompact(axisMaxH)} since
            registration)
          </span>
          <span>
            {hasResearchNumericInterval
              ? 'Synthetic prediction band shown relative to observation point'
              : isCompleted
                ? 'Terminal case — closure time fixed'
                : 'No active numeric forecast interval'}
          </span>
        </div>

        <div
          className="relative h-5 w-full overflow-hidden rounded-full bg-[var(--cipher-surface-elevated)]"
          role="img"
          aria-label={`Proportional timeline: elapsed ${formatDurationCompact(elapsedAxisH)}, ${slaMetricValue}`}
        >
          {/* Forecast interval band (only when numeric interval is supported & authorized) */}
          {bandLeftPct !== null && bandRightPct !== null && bandRightPct > bandLeftPct ? (
            <div
              title="Authorized synthetic forecast uncertainty band"
              className="absolute inset-y-0 border-x border-dashed border-[var(--cipher-brass)] bg-[var(--cipher-brass-soft)]"
              style={{
                left: `${bandLeftPct.toFixed(2)}%`,
                width: `${Math.max(1.5, bandRightPct - bandLeftPct).toFixed(2)}%`,
              }}
            />
          ) : null}

          {/* Elapsed time within deadline */}
          <div
            className={cn(
              'absolute inset-y-0 left-0 transition-all',
              isPaused
                ? 'bg-[var(--cipher-brass)]'
                : isCompleted
                  ? 'bg-[var(--cipher-success)]'
                  : 'bg-[var(--cipher-accent)]',
            )}
            style={{ width: `${withinDeadlinePct.toFixed(2)}%` }}
          />

          {/* Overdue segment beyond SLA deadline */}
          {overduePct > 0 && deadlinePct !== null ? (
            <div
              className="absolute inset-y-0 bg-[var(--cipher-critical)]"
              style={{
                left: `${deadlinePct.toFixed(2)}%`,
                width: `${overduePct.toFixed(2)}%`,
              }}
            />
          ) : null}

          {/* SLA policy deadline marker */}
          {deadlinePct !== null ? (
            <span
              aria-hidden="true"
              className="absolute inset-y-0 w-0.5 bg-[var(--cipher-warning-accent)]"
              style={{ left: `${deadlinePct.toFixed(2)}%` }}
            />
          ) : null}

          {/* Reopened marker */}
          {reopenedPct !== null ? (
            <span
              aria-hidden="true"
              className="absolute inset-y-0 w-0.5 bg-[var(--cipher-brass)]"
              style={{ left: `${reopenedPct.toFixed(2)}%` }}
            />
          ) : null}
        </div>

        <div className="flex flex-wrap items-center gap-x-5 gap-y-1 text-[11px] text-[var(--cipher-text-secondary)]">
          <span className="inline-flex items-center gap-1.5">
            <span
              aria-hidden="true"
              className={cn(
                'h-2 w-2 rounded-full',
                isPaused
                  ? 'bg-[var(--cipher-brass)]'
                  : isCompleted
                    ? 'bg-[var(--cipher-success)]'
                    : 'bg-[var(--cipher-accent)]',
              )}
            />
            Registered 0h → {isCompleted ? 'Completed' : 'Now'}{' '}
            {formatDurationCompact(elapsedAxisH)}
          </span>

          {deadlineHoursFromSubmit !== null ? (
            <span className="inline-flex items-center gap-1.5">
              <span
                aria-hidden="true"
                className="h-2 w-2 rounded-full bg-[var(--cipher-warning-accent)]"
              />
              SLA Deadline at +{formatDurationCompact(deadlineHoursFromSubmit)}
            </span>
          ) : null}

          {reopenedHoursFromSubmit !== null ? (
            <span className="inline-flex items-center gap-1.5">
              <span
                aria-hidden="true"
                className="h-2 w-2 rounded-full bg-[var(--cipher-brass)]"
              />
              Reopened at +{formatDurationCompact(reopenedHoursFromSubmit)}
            </span>
          ) : null}

          {overduePct > 0 ? (
            <span className="inline-flex items-center gap-1.5 font-medium text-[var(--cipher-critical-text)]">
              <span
                aria-hidden="true"
                className="h-2 w-2 rounded-full bg-[var(--cipher-critical)]"
              />
              Overdue interval (+{formatDurationCompact(overdueHours)})
            </span>
          ) : null}

          {forecastStartAxisH !== null && forecastEndAxisH !== null ? (
            <span className="inline-flex items-center gap-1.5 text-[var(--cipher-brass-link)]">
              <span
                aria-hidden="true"
                className="h-2 w-2 rounded-full border border-[var(--cipher-brass)] bg-[var(--cipher-brass-soft)]"
              />
              Synthetic interval +{formatDurationCompact(forecastStartAxisH)} to +
              {formatDurationCompact(forecastEndAxisH)}
            </span>
          ) : null}
        </div>
      </div>
    </section>
  );
}
