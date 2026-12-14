import { type SyntheticEvent, useState } from 'react';
import {
  AlertCircle,
  CheckCircle2,
  Cpu,
  Edit3,
  Link2,
  ShieldAlert,
  Sparkles,
  XCircle,
} from 'lucide-react';
import type { GrievanceDetail } from '@/shared/api';
import {
  resolveAdministratorName,
  useAdminNameOverrides,
} from '@/shared/auth/administratorAliases';
import { InformationCard, KeyValueList } from '@/shared/components/data-display';
import {
  ErrorState,
  LoadingSkeleton,
  UnavailableState,
} from '@/shared/components/feedback';
import { Button, Input } from '@/shared/components/ui';
import { cn } from '@/shared/utils/cn';
import {
  buildUnavailableAiIntelligence,
  type CaseAiIntelligenceResponse,
  type ClaimType,
  type DataProvenance,
  type OfficerReviewDecisionInput,
  type IntelligenceReviewStatus,
  validateCaseAiIntelligencePayload,
} from './caseIntelligenceContracts';
import { formatCaseTimestamp } from './formatCaseDate';

export interface AiCaseSummaryPanelProps {
  detail: GrievanceDetail;
  canMutate: boolean;
  rawIntelligence?: unknown;
  isLoading?: boolean;
  errorMessage?: string | null;
  onRetry?: () => void;
  onSubmitReview?: (input: OfficerReviewDecisionInput) => void;
  isSubmittingReview?: boolean;
  reviewFeedback?: string | null;
  reviewError?: string | null;
  className?: string;
}

const REVIEW_BADGE_MAP: Record<
  IntelligenceReviewStatus,
  { label: string; className: string }
> = {
  NOT_ASSESSED: {
    label: 'Not Assessed',
    className:
      'border-[var(--cipher-border-strong)] bg-[var(--cipher-surface-elevated)] text-[var(--cipher-text-secondary)]',
  },
  REVIEW_PENDING: {
    label: 'Awaiting Review',
    className:
      'border-[var(--cipher-warning)]/45 bg-[var(--cipher-warning-subtle)] text-[var(--cipher-warning)]',
  },
  ACCEPTED: {
    label: 'Accepted',
    className:
      'border-[var(--cipher-success)]/45 bg-[var(--cipher-success-subtle)] text-[var(--cipher-success)]',
  },
  CORRECTED: {
    label: 'Corrected',
    className:
      'border-[var(--cipher-info)]/45 bg-[var(--cipher-info-subtle)] text-[var(--cipher-info)]',
  },
  REJECTED: {
    label: 'Rejected',
    className:
      'border-[var(--cipher-critical)]/45 bg-[var(--cipher-critical-subtle)] text-[var(--cipher-critical)]',
  },
};

const CLAIM_TYPE_LABELS: Record<ClaimType, { label: string; tone: string }> = {
  CITIZEN_REPORTED: {
    label: 'Reported Claim',
    tone: 'border-[var(--cipher-warning)]/45 bg-[var(--cipher-warning-subtle)] text-[var(--cipher-warning)]',
  },
  AI_SUGGESTED: {
    label: 'AI Suggested (Unverified)',
    tone: 'border-[var(--cipher-info)]/45 bg-[var(--cipher-info-subtle)] text-[var(--cipher-info)]',
  },
  OFFICER_VERIFIED: {
    label: 'Officer Verified Fact',
    tone: 'border-[var(--cipher-success)]/45 bg-[var(--cipher-success-subtle)] text-[var(--cipher-success)]',
  },
};

const PROVENANCE_LABELS: Record<DataProvenance, string> = {
  NONE: 'No Active Provider',
  DEMONSTRATION: 'DEMONSTRATION · Fictional Provider Output',
  SYNTHETIC: 'SYNTHETIC · Non-Operational Eval',
  VERIFIED_REAL: 'VERIFIED PROVIDER OUTPUT',
};

export function AiCaseSummaryPanel({
  detail,
  canMutate,
  rawIntelligence,
  isLoading = false,
  errorMessage = null,
  onRetry,
  onSubmitReview,
  isSubmittingReview = false,
  reviewFeedback = null,
  reviewError = null,
  className,
}: AiCaseSummaryPanelProps) {
  useAdminNameOverrides();
  const [decision, setDecision] =
    useState<OfficerReviewDecisionInput['decision']>('ACCEPTED');
  const [correctedSummary, setCorrectedSummary] = useState('');
  const [reviewReason, setReviewReason] = useState('');
  const [validationError, setValidationError] = useState<string | null>(null);

  const intelligence: CaseAiIntelligenceResponse =
    rawIntelligence !== undefined && rawIntelligence !== null
      ? validateCaseAiIntelligencePayload(rawIntelligence, detail)
      : buildUnavailableAiIntelligence(detail);

  const reviewMeta = REVIEW_BADGE_MAP[intelligence.review_status];
  const assessedTs = formatCaseTimestamp(intelligence.assessed_at);
  const reviewedTs = formatCaseTimestamp(intelligence.officer_review.reviewed_at);
  const calibrationLabel =
    intelligence.classification_confidence_calibration === 'CALIBRATED'
      ? 'Calibrated'
      : intelligence.classification_confidence_calibration === 'UNCALIBRATED'
        ? 'Uncalibrated'
        : 'Unavailable';

  function handleReviewSubmit(event: SyntheticEvent) {
    event.preventDefault();
    if (!canMutate || !onSubmitReview || isSubmittingReview) {
      return;
    }
    const trimmedReason = reviewReason.trim();
    if (trimmedReason.length < 5) {
      setValidationError('Provide a mandatory audit reason of at least 5 characters.');
      return;
    }
    if (decision === 'CORRECTED' && correctedSummary.trim().length < 5) {
      setValidationError('Provide corrected summary text when choosing Corrected.');
      return;
    }
    setValidationError(null);
    onSubmitReview({
      decision,
      corrected_summary_text:
        decision === 'CORRECTED' ? correctedSummary.trim() : undefined,
      reason: trimmedReason,
      expected_version: intelligence.record_version,
      assessment_id: intelligence.assessment_id ?? undefined,
      expected_assessment_version:
        intelligence.assessment_version && intelligence.assessment_version > 0
          ? intelligence.assessment_version
          : undefined,
    });
  }

  return (
    <InformationCard
      className={className}
      title="Assistive Case Summary &amp; Extracted Facts"
      description="Assistive overview kept strictly separate from the citizen intake record"
      headerAction={
        <div className="flex flex-wrap items-center gap-1.5">
          {intelligence.data_provenance === 'DEMONSTRATION' ? (
            <span className="rounded-[var(--cipher-radius-xs)] border border-[var(--cipher-warning)]/45 bg-[var(--cipher-warning-subtle)] px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wider text-[var(--cipher-warning)]">
              Demonstration
            </span>
          ) : null}
          <span
            className={cn(
              'inline-flex items-center gap-1 rounded-[var(--cipher-radius-xs)] border px-2 py-0.5 text-[11px] font-semibold',
              reviewMeta.className,
            )}
          >
            {reviewMeta.label}
          </span>
        </div>
      }
      footer={
        <span>
          Citizen statements remain separate and read-only; AI suggestions require officer
          review and never grant permissions or mutate case state automatically.
        </span>
      }
    >
      <div className="space-y-4">
        {isLoading ? (
          <LoadingSkeleton
            lines={4}
            label="Loading AI case intelligence and extraction state"
          />
        ) : errorMessage ? (
          <ErrorState
            title="AI Intelligence Service Error"
            description={errorMessage}
            onRetry={onRetry}
          />
        ) : intelligence.availability_status === 'PROVIDER_ERROR' ? (
          <ErrorState
            title="AI Provider Output Blocked by Validation"
            description={
              intelligence.unavailable_reason ??
              'Provider returned invalid or unsafe output and was isolated.'
            }
            onRetry={onRetry}
          />
        ) : intelligence.availability_status === 'RESTRICTED_REDACTION' ? (
          <UnavailableState
            title="Restricted AI Intelligence Redacted"
            badgeText="Restricted"
            reason={
              intelligence.unavailable_reason ??
              'Restricted case AI summarization requires explicit safeguarding clearance and local-only processing.'
            }
          />
        ) : intelligence.availability_status !== 'AVAILABLE' ? (
          <div className="space-y-3">
            <UnavailableState
              title="Assistive Case Summary"
              badgeText={
                intelligence.availability_status === 'NOT_ASSESSED'
                  ? 'Not Assessed'
                  : 'Unavailable'
              }
              reason={
                intelligence.unavailable_reason ??
                'No validated AI classification or summarization provider is active.'
              }
            />
            <KeyValueList
              items={[
                {
                  label: 'Provenance',
                  value: PROVENANCE_LABELS[intelligence.data_provenance],
                },
                {
                  label: 'Classification Confidence',
                  value:
                    intelligence.confidence_unavailable_reason ??
                    'Unavailable (No AI confidence generated)',
                },
              ]}
            />
          </div>
        ) : (
          <div className="space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-[var(--cipher-text-secondary)]">
              <span className="inline-flex flex-wrap items-center gap-1.5">
                <strong>Provenance:</strong>{' '}
                <span>{PROVENANCE_LABELS[intelligence.data_provenance]}</span>
                <span aria-hidden="true">·</span>
                <span>
                  {typeof intelligence.classification_confidence === 'number'
                    ? `${String(Math.round(intelligence.classification_confidence * 100))}% (${calibrationLabel} · ${intelligence.data_provenance})`
                    : (intelligence.confidence_unavailable_reason ??
                      'Unavailable (Not provided by model)')}
                </span>
              </span>
              <details className="w-full sm:w-auto">
                <summary className="cursor-pointer select-none font-medium text-[var(--cipher-text-muted)] hover:text-[var(--cipher-text-primary)]">
                  Model &amp; provenance
                </summary>
                <div className="mt-2">
                  <KeyValueList
                    items={[
                      {
                        label: 'Provider & Model',
                        value: (
                          <span className="inline-flex items-center gap-1.5 font-mono text-xs">
                            <Cpu
                              className="h-3.5 w-3.5 text-[var(--cipher-info)]"
                              aria-hidden="true"
                            />
                            <span>
                              {intelligence.provider_id ?? 'Unspecified'} ·{' '}
                              {intelligence.model_version ?? 'Unversioned'}
                            </span>
                          </span>
                        ),
                      },
                      {
                        label: 'Assessment Version & Integrity',
                        value: intelligence.assessment_version
                          ? `Assessment v${String(intelligence.assessment_version)} (Source grievance v${String(intelligence.source_grievance_version ?? detail.version)})`
                          : 'Transient / No persisted assessment',
                      },
                      {
                        label: 'Assessed Timestamp (Local / UTC)',
                        value: intelligence.assessed_at
                          ? assessedTs.localDisplay
                          : 'Not recorded',
                      },
                    ]}
                  />
                </div>
              </details>
            </div>

            {/* Short AI Summary + Officer Corrected Summary kept cleanly separate */}
            <div className="space-y-2 rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-border)] bg-[var(--cipher-bg)] p-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-[var(--cipher-text-primary)]">
                  <Sparkles
                    className="h-3.5 w-3.5 text-[var(--cipher-info)]"
                    aria-hidden="true"
                  />
                  AI-Generated Summary (Original Provider Output · v
                  {String(intelligence.record_version)})
                </span>
                {intelligence.suggested_category_id ? (
                  <span className="font-mono text-[11px] text-[var(--cipher-text-secondary)]">
                    Suggested: {intelligence.suggested_category_id}
                  </span>
                ) : null}
              </div>
              <p className="whitespace-pre-wrap text-sm text-[var(--cipher-text-primary)]">
                {intelligence.summary_is_masked
                  ? '[REDACTED — Sensitive clearance required]'
                  : (intelligence.summary_text ?? 'No AI summary text provided.')}
              </p>
              {intelligence.is_stale ? (
                <p
                  role="status"
                  className="rounded-[var(--cipher-radius-xs)] border border-[var(--cipher-warning)]/45 bg-[var(--cipher-warning-subtle)] px-2.5 py-1.5 text-xs text-[var(--cipher-warning)]"
                >
                  Stale Assessment Notice:{' '}
                  {intelligence.stale_reason ??
                    'Underlying grievance details changed since this AI assessment was produced.'}
                </p>
              ) : null}
              {intelligence.schema_validation_note ? (
                <p className="text-[11px] text-[var(--cipher-text-secondary)]">
                  {intelligence.schema_validation_note}
                </p>
              ) : null}

              {intelligence.officer_review.review_status === 'CORRECTED' &&
              intelligence.officer_review.corrected_summary_text ? (
                <div className="mt-2 rounded-[var(--cipher-radius-xs)] border border-[var(--cipher-info)]/40 bg-[var(--cipher-surface)] p-2.5">
                  <p className="text-[11px] font-semibold uppercase tracking-wider text-[var(--cipher-info)]">
                    Officer Corrected Summary (v
                    {String(intelligence.officer_review.record_version)})
                  </p>
                  <p className="mt-1 whitespace-pre-wrap text-sm text-[var(--cipher-text-primary)]">
                    {intelligence.officer_review.corrected_summary_text}
                  </p>
                  <p className="mt-1 text-[11px] text-[var(--cipher-text-secondary)]">
                    Reviewer: {intelligence.officer_review.reviewer_name ?? 'Officer'} ·{' '}
                    {reviewedTs.localDisplay} · Reason:{' '}
                    {intelligence.officer_review.correction_reason}
                  </p>
                </div>
              ) : null}
            </div>

            {/* Extracted Facts (Reported vs Verified separation) */}
            <div className="space-y-2">
              <h4 className="text-xs font-semibold uppercase tracking-wider text-[var(--cipher-text-secondary)]">
                Extracted Facts ({String(intelligence.extracted_facts.length)})
              </h4>
              {intelligence.extracted_facts.length === 0 ? (
                <p className="text-xs italic text-[var(--cipher-text-secondary)]">
                  No extracted facts returned by provider.
                </p>
              ) : (
                <ul className="space-y-2">
                  {intelligence.extracted_facts.map((fact) => {
                    const claimMeta = CLAIM_TYPE_LABELS[fact.claim_type];
                    return (
                      <li
                        key={fact.fact_id}
                        className="rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-border)] bg-[var(--cipher-surface)] p-2.5 text-xs"
                      >
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <span
                            className={cn(
                              'rounded-[var(--cipher-radius-xs)] border px-1.5 py-0.5 text-[10px] font-semibold',
                              claimMeta.tone,
                            )}
                          >
                            {claimMeta.label}
                          </span>
                          {fact.source_reference ? (
                            <span className="inline-flex items-center gap-1 text-[11px] text-[var(--cipher-text-secondary)]">
                              <Link2 className="h-3 w-3" aria-hidden="true" />
                              {fact.source_reference.source_kind}:{' '}
                              {fact.source_reference.excerpt_label}
                            </span>
                          ) : null}
                        </div>
                        <p className="mt-1.5 text-[var(--cipher-text-primary)]">
                          {fact.is_masked
                            ? '[REDACTED — Sensitive clearance required]'
                            : fact.statement}
                        </p>
                      </li>
                    );
                  })}
                </ul>
              )}
            </div>

            {/* Entities, Events & Missing Information */}
            <div className="grid gap-3 md:grid-cols-2">
              <div className="space-y-2 rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-border)] bg-[var(--cipher-surface)] p-3">
                <h4 className="text-xs font-semibold uppercase tracking-wider text-[var(--cipher-text-secondary)]">
                  Key Entities ({String(intelligence.extracted_entities.length)}) &amp;
                  Events ({String(intelligence.extracted_events.length)})
                </h4>
                {intelligence.extracted_entities.length === 0 &&
                intelligence.extracted_events.length === 0 ? (
                  <p className="text-xs italic text-[var(--cipher-text-secondary)]">
                    No entities or events extracted.
                  </p>
                ) : (
                  <ul className="space-y-1.5 text-xs">
                    {intelligence.extracted_entities.map((ent) => (
                      <li key={ent.entity_id} className="flex flex-wrap gap-1.5">
                        <span className="font-mono text-[11px] text-[var(--cipher-info)]">
                          [{ent.entity_type}]
                        </span>
                        <span className="text-[var(--cipher-text-primary)]">
                          {ent.is_masked ? '[REDACTED]' : ent.display_value}
                        </span>
                        <span className="text-[11px] text-[var(--cipher-text-secondary)]">
                          ({CLAIM_TYPE_LABELS[ent.claim_type].label})
                        </span>
                      </li>
                    ))}
                    {intelligence.extracted_events.map((evt) => (
                      <li
                        key={evt.event_id}
                        className="text-[var(--cipher-text-primary)]"
                      >
                        • {evt.event_label}
                        {evt.reported_time_note ? (
                          <span className="text-[var(--cipher-text-secondary)]">
                            {' '}
                            ({evt.reported_time_note})
                          </span>
                        ) : null}
                      </li>
                    ))}
                  </ul>
                )}
              </div>

              <div className="space-y-2 rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-border)] bg-[var(--cipher-surface)] p-3">
                <h4 className="inline-flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-[var(--cipher-text-secondary)]">
                  <AlertCircle className="h-3.5 w-3.5" aria-hidden="true" />
                  Missing Information ({String(intelligence.missing_information.length)})
                </h4>
                {intelligence.missing_information.length === 0 ? (
                  <p className="text-xs italic text-[var(--cipher-text-secondary)]">
                    No missing fields flagged by intelligence provider.
                  </p>
                ) : (
                  <ul className="space-y-1.5 text-xs">
                    {intelligence.missing_information.map((gap) => (
                      <li key={gap.gap_id} className="text-[var(--cipher-text-primary)]">
                        <span className="font-semibold text-[var(--cipher-warning)]">
                          [{gap.importance}]
                        </span>{' '}
                        {gap.missing_item}
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            </div>

            {/* Authorized Officer Review / Correction Panel */}
            <div className="rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-border)] bg-[var(--cipher-bg)] p-3">
              <h4 className="mb-2 text-xs font-semibold uppercase tracking-wider text-[var(--cipher-text-secondary)]">
                Officer Review &amp; AI Correction
              </h4>
              {!canMutate ? (
                <p className="inline-flex items-center gap-1.5 text-xs text-[var(--cipher-info)]">
                  <ShieldAlert className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                  Read-only role: AI review, acceptance, and correction actions are
                  disabled.
                </p>
              ) : !onSubmitReview ? (
                <p className="text-xs text-[var(--cipher-text-secondary)]">
                  Review persistence endpoint (POST /ai-intelligence/review) awaits B02
                  shared contract approval.
                </p>
              ) : (
                <form onSubmit={handleReviewSubmit} className="space-y-2.5">
                  <div className="flex flex-wrap gap-1.5">
                    <Button
                      type="button"
                      size="sm"
                      variant={decision === 'ACCEPTED' ? 'primary' : 'outline'}
                      aria-pressed={decision === 'ACCEPTED'}
                      onClick={() => {
                        setDecision('ACCEPTED');
                      }}
                    >
                      <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
                      Accept AI Summary
                    </Button>
                    <Button
                      type="button"
                      size="sm"
                      variant={decision === 'CORRECTED' ? 'primary' : 'outline'}
                      aria-pressed={decision === 'CORRECTED'}
                      onClick={() => {
                        setDecision('CORRECTED');
                      }}
                    >
                      <Edit3 className="h-3.5 w-3.5" aria-hidden="true" />
                      Correct AI Summary
                    </Button>
                    <Button
                      type="button"
                      size="sm"
                      variant={decision === 'REJECTED' ? 'primary' : 'outline'}
                      aria-pressed={decision === 'REJECTED'}
                      onClick={() => {
                        setDecision('REJECTED');
                      }}
                    >
                      <XCircle className="h-3.5 w-3.5" aria-hidden="true" />
                      Reject AI Summary
                    </Button>
                  </div>

                  {decision === 'CORRECTED' ? (
                    <div>
                      <label
                        htmlFor="ai-corrected-summary"
                        className="mb-1 block text-xs font-medium text-[var(--cipher-text-secondary)]"
                      >
                        Corrected Case Summary (Preserves Original AI &amp; Citizen Text)
                      </label>
                      <textarea
                        id="ai-corrected-summary"
                        rows={2}
                        value={correctedSummary}
                        onChange={(e) => {
                          setCorrectedSummary(e.target.value);
                        }}
                        className="w-full rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-border)] bg-[var(--cipher-surface)] px-3 py-1.5 text-xs text-[var(--cipher-text-primary)]"
                        placeholder="Enter verified officer correction..."
                      />
                    </div>
                  ) : null}

                  <div>
                    <label
                      htmlFor="ai-review-reason"
                      className="mb-1 block text-xs font-medium text-[var(--cipher-text-secondary)]"
                    >
                      Mandatory Review Reason
                    </label>
                    <Input
                      id="ai-review-reason"
                      value={reviewReason}
                      onChange={(e) => {
                        setReviewReason(e.target.value);
                      }}
                      placeholder="Document human verification or correction rationale..."
                    />
                  </div>

                  {validationError ? (
                    <p role="alert" className="text-xs text-[var(--cipher-critical)]">
                      {validationError}
                    </p>
                  ) : null}
                  {reviewError ? (
                    <p role="alert" className="text-xs text-[var(--cipher-critical)]">
                      {reviewError}
                    </p>
                  ) : null}
                  {reviewFeedback ? (
                    <p role="status" className="text-xs text-[var(--cipher-success)]">
                      {reviewFeedback}
                    </p>
                  ) : null}

                  <Button
                    type="submit"
                    variant="secondary"
                    size="sm"
                    disabled={isSubmittingReview}
                  >
                    {isSubmittingReview
                      ? 'Submitting Review...'
                      : 'Submit Review Decision'}
                  </Button>
                </form>
              )}

              {(intelligence.review_history?.length ?? 0) > 0 ? (
                <div className="mt-3 border-t border-[var(--cipher-border)]/70 pt-2.5">
                  <p className="mb-1.5 text-[11px] font-semibold uppercase tracking-wider text-[var(--cipher-text-secondary)]">
                    Recorded Review History (
                    {String(intelligence.review_history?.length ?? 0)})
                  </p>
                  <ul className="space-y-1 text-xs text-[var(--cipher-text-secondary)]">
                    {intelligence.review_history?.map((evt) => (
                      <li key={evt.review_event_id}>
                        <span className="font-semibold text-[var(--cipher-text-primary)]">
                          {evt.updated_review_status}
                        </span>{' '}
                        (Assessment v{String(evt.assessment_version)}) by{' '}
                        {resolveAdministratorName(evt.actor_name, {
                          actorId: evt.actor_id,
                        })}{' '}
                        · {evt.correction_reason}
                      </li>
                    ))}
                  </ul>
                </div>
              ) : null}
            </div>
          </div>
        )}
      </div>
    </InformationCard>
  );
}
