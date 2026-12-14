import { type SyntheticEvent, useState } from 'react';
import {
  CheckCircle2,
  ExternalLink,
  GitMerge,
  Link2,
  ShieldCheck,
  XCircle,
} from 'lucide-react';
import { Link } from 'react-router-dom';
import type { GrievanceDetail } from '@/shared/api';
import {
  resolveAdministratorName,
  useAdminNameOverrides,
} from '@/shared/auth/administratorAliases';
import { InformationCard } from '@/shared/components/data-display';
import { EditorialDrawer } from '@/shared/components/editorial';
import {
  EmptyState,
  ErrorState,
  LoadingSkeleton,
  UnavailableState,
} from '@/shared/components/feedback';
import { Button } from '@/shared/components/ui';
import { cn } from '@/shared/utils/cn';
import { formatCaseTimestamp } from './formatCaseDate';
import {
  buildUnavailableDuplicateDetection,
  type DuplicateCandidateItem,
  type DuplicateRelationshipType,
  type DuplicateReviewDecisionInput,
  validateDuplicateDetectionPayload,
} from './historicalDuplicateContracts';

export interface DuplicateDetectionPanelProps {
  detail: GrievanceDetail;
  canMutate: boolean;
  canReviewDuplicates?: boolean;
  rawDuplicateDetection?: unknown;
  isLoading?: boolean;
  errorMessage?: string | null;
  onRetry?: () => void;
  onSubmitDuplicateReview?: (input: DuplicateReviewDecisionInput) => void;
  isSubmittingReview?: boolean;
  reviewFeedback?: string | null;
  reviewError?: string | null;
  className?: string;
}

const RELATIONSHIP_BADGE_MAP: Record<
  DuplicateRelationshipType,
  { label: string; className: string }
> = {
  POTENTIAL_DUPLICATE: {
    label: 'Potential Duplicate',
    className:
      'border-[var(--cipher-warning)]/45 bg-[var(--cipher-warning-subtle)] text-[var(--cipher-warning)]',
  },
  CONFIRMED_DUPLICATE: {
    label: 'Confirmed Duplicate',
    className:
      'border-[var(--cipher-success)]/45 bg-[var(--cipher-success-subtle)] text-[var(--cipher-success)]',
  },
  RELATED_INCIDENT: {
    label: 'Related Incident',
    className:
      'border-[var(--cipher-info)]/45 bg-[var(--cipher-info-subtle)] text-[var(--cipher-info)]',
  },
  DISMISSED: {
    label: 'Dismissed Candidate',
    className:
      'border-[var(--cipher-border-strong)] bg-[var(--cipher-surface-elevated)] text-[var(--cipher-text-secondary)]',
  },
  INSUFFICIENT_INFORMATION: {
    label: 'Insufficient Information',
    className:
      'border-[var(--cipher-border-strong)] bg-[var(--cipher-surface-elevated)] text-[var(--cipher-text-secondary)]',
  },
};

export function DuplicateDetectionPanel({
  detail,
  canMutate,
  canReviewDuplicates = true,
  rawDuplicateDetection,
  isLoading = false,
  errorMessage = null,
  onRetry,
  onSubmitDuplicateReview,
  isSubmittingReview = false,
  reviewFeedback = null,
  reviewError = null,
  className,
}: DuplicateDetectionPanelProps) {
  useAdminNameOverrides();
  const resolvedRaw = rawDuplicateDetection ?? buildUnavailableDuplicateDetection(detail);
  const validation = validateDuplicateDetectionPayload(resolvedRaw, detail.grievance_id);
  const data = validation.payload;

  const [selectedCandidateId, setSelectedCandidateId] = useState<string | null>(null);
  const [decisionType, setDecisionType] =
    useState<DuplicateRelationshipType>('CONFIRMED_DUPLICATE');
  const [reviewReason, setReviewReason] = useState('');

  const selectedCandidate: DuplicateCandidateItem | null = selectedCandidateId
    ? (data.candidates.find((c) => c.target_grievance_id === selectedCandidateId) ?? null)
    : null;

  const handleReviewSubmit = (event: SyntheticEvent) => {
    event.preventDefault();
    if (
      !selectedCandidate ||
      !onSubmitDuplicateReview ||
      reviewReason.trim().length < 10
    ) {
      return;
    }
    onSubmitDuplicateReview({
      source_grievance_id: detail.grievance_id,
      target_grievance_id: selectedCandidate.target_grievance_id,
      target_relationship_type: decisionType,
      reason: reviewReason.trim(),
      expected_source_version: data.source_grievance_version,
      expected_target_version: selectedCandidate.target_version,
      expected_link_version: selectedCandidate.link_id
        ? selectedCandidate.link_version
        : null,
    });
    setReviewReason('');
    setSelectedCandidateId(null);
  };

  return (
    <InformationCard
      title="Duplicate &amp; Related Incident Detection"
      description="Text, reference, temporal, and proximity similarity signals requiring human verification."
      className={className}
      headerAction={
        <span className="inline-flex items-center gap-1 rounded-[var(--cipher-radius-xs)] border border-[var(--cipher-border-strong)] bg-[var(--cipher-surface-elevated)] px-2 py-0.5 text-[11px] font-medium text-[var(--cipher-text-secondary)]">
          <GitMerge className="h-3 w-3" aria-hidden="true" />
          {data.availability_status} · {data.data_provenance}
        </span>
      }
    >
      {isLoading ? (
        <LoadingSkeleton
          lines={4}
          label="Loading authorized duplicate and related incident signals"
        />
      ) : errorMessage ? (
        <ErrorState
          title="Duplicate Detection Request Failed"
          description={errorMessage}
          onRetry={onRetry}
        />
      ) : data.availability_status === 'PROVIDER_ERROR' ? (
        <ErrorState
          title="Duplicate Provider Blocked Safely"
          description={
            data.unavailable_reason ??
            'Duplicate detection output failed schema or authorization checks.'
          }
          onRetry={onRetry}
        />
      ) : data.availability_status === 'RESTRICTED_REDACTION' ? (
        <UnavailableState
          title="Restricted Case Relationship Isolation"
          badgeText="RESTRICTED_REDACTION"
          reason={
            data.unavailable_reason ??
            'Duplicate relationship inspection requires explicit safeguarding clearance.'
          }
        />
      ) : data.availability_status === 'INSUFFICIENT_INFORMATION' ? (
        <UnavailableState
          title="Insufficient Information for Matching"
          badgeText="INSUFFICIENT_INFORMATION"
          reason={
            data.unavailable_reason ??
            'Key narrative, occurrence timestamp, or location signals are missing for safe candidate detection.'
          }
        />
      ) : data.availability_status === 'UNAVAILABLE' ? (
        <div className="space-y-3">
          <UnavailableState
            title="Duplicate & Related Detection Unavailable"
            badgeText="UNAVAILABLE"
            reason={
              data.unavailable_reason ??
              'No live duplicate detection provider or persistent link repository is active.'
            }
          />
          <p className="rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-border)] bg-[var(--cipher-surface-elevated)]/60 p-2.5 text-xs text-[var(--cipher-text-secondary)]">
            {data.b04_recurrence_deduplication_note}
          </p>
        </div>
      ) : (
        <div className="space-y-4">
          {/* Original Record Preservation & B04 Deduplication Status */}
          <div className="rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-border)] bg-[var(--cipher-surface-elevated)]/60 p-3 text-xs text-[var(--cipher-text-secondary)]">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="inline-flex items-center gap-1.5 font-semibold text-[var(--cipher-text-primary)]">
                <ShieldCheck
                  className="h-3.5 w-3.5 text-[var(--cipher-success)]"
                  aria-hidden="true"
                />
                Original Records Preserved · Zero Auto-Merge or Auto-Close
              </span>
              {data.confirmed_duplicate_cluster_id ? (
                <span className="rounded-[var(--cipher-radius-xs)] border border-[var(--cipher-success)]/45 bg-[var(--cipher-success-subtle)] px-2 py-0.5 font-mono text-[11px] font-semibold text-[var(--cipher-success)]">
                  {data.confirmed_duplicate_cluster_id} (
                  {data.confirmed_duplicate_cluster_size} cases)
                </span>
              ) : (
                <span className="font-mono text-[11px]">
                  No Confirmed Duplicate Cluster
                </span>
              )}
            </div>
            <p className="mt-1">{data.b04_recurrence_deduplication_note}</p>
          </div>

          {data.candidates.length === 0 ? (
            <EmptyState
              title="No Authorized Duplicate or Related Candidates"
              description="No accessible cases exhibit matching signals inside your workspace and jurisdiction permissions."
            />
          ) : (
            <div className="space-y-2.5">
              {data.candidates.map((cand) => {
                const relBadge = RELATIONSHIP_BADGE_MAP[cand.relationship_type];
                const isSelected =
                  selectedCandidate?.target_grievance_id === cand.target_grievance_id;
                return (
                  <article
                    key={cand.target_grievance_id}
                    className={cn(
                      'rounded-[var(--cipher-radius-md)] border p-3 transition-colors',
                      isSelected
                        ? 'border-[var(--cipher-accent)] bg-[var(--cipher-accent-subtle)]/20'
                        : 'border-[var(--cipher-border)] bg-[var(--cipher-surface)]',
                    )}
                  >
                    <div className="flex flex-wrap items-start justify-between gap-2">
                      <div>
                        <div className="flex flex-wrap items-center gap-1.5">
                          <span className="font-mono text-xs font-semibold text-[var(--cipher-text-primary)]">
                            {cand.target_case_reference}
                          </span>
                          <span
                            className={cn(
                              'rounded-[var(--cipher-radius-xs)] border px-1.5 py-0.5 text-[10px] font-semibold',
                              relBadge.className,
                            )}
                          >
                            {relBadge.label}
                          </span>
                          <span className="rounded-[var(--cipher-radius-xs)] border border-[var(--cipher-border)] px-1.5 py-0.5 font-mono text-[10px] text-[var(--cipher-text-secondary)]">
                            Link v{cand.link_version} · {cand.candidate_provenance}
                          </span>
                        </div>
                        <p className="mt-1 text-xs font-medium text-[var(--cipher-text-primary)]">
                          {cand.target_title}
                        </p>
                      </div>

                      <div className="flex items-center gap-2 text-[11px] text-[var(--cipher-text-secondary)]">
                        <span>
                          {cand.target_status} · {cand.target_priority} ·{' '}
                          {cand.target_jurisdiction_id}
                        </span>
                      </div>
                    </div>

                    <p className="mt-1.5 text-xs text-[var(--cipher-text-secondary)]">
                      {cand.excerpt_redacted}
                    </p>

                    {/* Decoupled Observable Signal Breakdown (M10-03) */}
                    <div className="mt-2.5 grid gap-1.5 rounded-[var(--cipher-radius-xs)] border border-[var(--cipher-border)] bg-[var(--cipher-surface-elevated)]/45 p-2 text-[11px] sm:grid-cols-2 lg:grid-cols-3">
                      <div>
                        <span className="font-semibold text-[var(--cipher-text-primary)]">
                          Exact Normalized Text:{' '}
                        </span>
                        <span>
                          {cand.signals.exact_normalized_text_match
                            ? 'Match'
                            : 'No Exact Match'}
                        </span>
                      </div>
                      <div>
                        <span className="font-semibold text-[var(--cipher-text-primary)]">
                          Domain / Category:{' '}
                        </span>
                        <span>{cand.signals.domain_category_compatibility}</span>
                      </div>
                      <div>
                        <span className="font-semibold text-[var(--cipher-text-primary)]">
                          Shared Refs:{' '}
                        </span>
                        <span>
                          {cand.signals.shared_authorized_references.length > 0
                            ? cand.signals.shared_authorized_references.join(', ')
                            : 'None / Redacted'}
                        </span>
                      </div>
                      <div>
                        <span className="font-semibold text-[var(--cipher-text-primary)]">
                          Semantic Signal:{' '}
                        </span>
                        <span>
                          {cand.signals.semantic_similarity
                            ? `${cand.signals.semantic_similarity.score_semantics} ${cand.signals.semantic_similarity.score.toFixed(3)}`
                            : 'Unavailable'}
                        </span>
                      </div>
                      <div>
                        <span className="font-semibold text-[var(--cipher-text-primary)]">
                          Temporal Delta:{' '}
                        </span>
                        <span>
                          {cand.signals.temporal_proximity
                            ? `${String(cand.signals.temporal_proximity.delta_hours)}h (${cand.signals.temporal_proximity.time_basis})`
                            : 'Timestamp Unavailable'}
                        </span>
                      </div>
                      <div>
                        <span className="font-semibold text-[var(--cipher-text-primary)]">
                          Geographic Distance:{' '}
                        </span>
                        <span>
                          {cand.signals.geographic_proximity
                            ? `${String(cand.signals.geographic_proximity.distance_meters)}m (${cand.signals.geographic_proximity.precision_b})`
                            : 'No Physical Coordinates'}
                        </span>
                      </div>
                    </div>

                    <p className="mt-1 text-[10px] text-[var(--cipher-text-muted)]">
                      {cand.signals.no_composite_probability_note}
                    </p>

                    <div className="mt-2 flex flex-wrap items-center gap-2">
                      {canMutate && canReviewDuplicates && onSubmitDuplicateReview ? (
                        <Button
                          type="button"
                          size="sm"
                          variant={isSelected ? 'primary' : 'secondary'}
                          onClick={() => {
                            setSelectedCandidateId(cand.target_grievance_id);
                            setDecisionType(
                              cand.relationship_type === 'CONFIRMED_DUPLICATE'
                                ? 'DISMISSED'
                                : 'CONFIRMED_DUPLICATE',
                            );
                          }}
                        >
                          <Link2 className="mr-1 h-3.5 w-3.5" aria-hidden="true" />
                          {cand.relationship_type === 'CONFIRMED_DUPLICATE'
                            ? 'Review / Reverse Link'
                            : 'Review Candidate'}
                        </Button>
                      ) : null}

                      {cand.can_open_target ? (
                        <Link
                          to={`/dashboard/cases/${cand.target_grievance_id}`}
                          className="inline-flex h-8 items-center gap-1 rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-border-strong)] px-2.5 text-xs font-medium text-[var(--cipher-accent)] hover:bg-[var(--cipher-surface-elevated)]"
                        >
                          <ExternalLink className="h-3 w-3" aria-hidden="true" />
                          Open Target Case
                        </Link>
                      ) : null}
                    </div>
                  </article>
                );
              })}
            </div>
          )}

          {/* Human Review Drawer (M10-04 / F09) — Authorized Officers Only */}
          {canMutate && canReviewDuplicates && onSubmitDuplicateReview ? (
            <EditorialDrawer
              open={Boolean(selectedCandidate)}
              onOpenChange={(open) => {
                if (!open) {
                  setSelectedCandidateId(null);
                }
              }}
              title={
                selectedCandidate
                  ? `Review Relationship (${selectedCandidate.target_case_reference})`
                  : 'Review Relationship'
              }
              description="Preserves both original records independently; requires documented audit rationale."
            >
              {selectedCandidate ? (
                <form
                  onSubmit={handleReviewSubmit}
                  aria-label="Human duplicate relationship review"
                  className="space-y-3"
                >
                  <div className="grid gap-3">
                    <label className="flex flex-col gap-1 text-xs">
                      <span className="font-medium text-[var(--cipher-text-primary)]">
                        Target Relationship State
                      </span>
                      <select
                        aria-label="Duplicate review decision"
                        value={decisionType}
                        onChange={(e) => {
                          setDecisionType(e.target.value as DuplicateRelationshipType);
                        }}
                        className="h-9 rounded-[var(--cipher-radius-xs)] border border-[var(--cipher-border-strong)] bg-[var(--cipher-bg)] px-2 text-xs text-[var(--cipher-text-primary)]"
                      >
                        <option value="CONFIRMED_DUPLICATE">
                          Confirm Duplicate (Same Incident)
                        </option>
                        <option value="RELATED_INCIDENT">
                          Link as Related Incident (Distinct)
                        </option>
                        <option value="DISMISSED">Dismiss Candidate Link</option>
                        <option value="INSUFFICIENT_INFORMATION">
                          Mark Insufficient Information
                        </option>
                      </select>
                    </label>

                    <label className="flex flex-col gap-1 text-xs">
                      <span className="font-medium text-[var(--cipher-text-primary)]">
                        Mandatory Audit Rationale (min 10 characters)
                      </span>
                      <input
                        type="text"
                        value={reviewReason}
                        onChange={(e) => {
                          setReviewReason(e.target.value);
                        }}
                        placeholder="Document factual verification or reversal rationale..."
                        className="h-9 rounded-[var(--cipher-radius-xs)] border border-[var(--cipher-border-strong)] bg-[var(--cipher-bg)] px-2.5 text-xs text-[var(--cipher-text-primary)]"
                      />
                    </label>
                  </div>

                  {reviewFeedback ? (
                    <p className="flex items-center gap-1.5 text-xs text-[var(--cipher-success)]">
                      <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
                      {reviewFeedback}
                    </p>
                  ) : null}
                  {reviewError ? (
                    <p className="flex items-center gap-1.5 text-xs text-[var(--cipher-critical)]">
                      <XCircle className="h-3.5 w-3.5" aria-hidden="true" />
                      {reviewError}
                    </p>
                  ) : null}

                  <div className="flex justify-end">
                    <Button
                      type="submit"
                      size="sm"
                      disabled={isSubmittingReview || reviewReason.trim().length < 10}
                    >
                      {isSubmittingReview
                        ? 'Recording Review...'
                        : 'Submit Relationship Decision'}
                    </Button>
                  </div>
                </form>
              ) : null}
            </EditorialDrawer>
          ) : null}

          {/* Append-only Review & Reversal History */}
          {data.review_history.length > 0 ? (
            <div className="space-y-1.5">
              <h3 className="text-xs font-semibold tracking-wide text-[var(--cipher-text-secondary)] uppercase">
                Relationship Review &amp; Reversal History ({data.review_history.length})
              </h3>
              <ol className="space-y-1.5">
                {data.review_history.map((item) => (
                  <li
                    key={item.review_id}
                    className="rounded-[var(--cipher-radius-xs)] border border-[var(--cipher-border)] bg-[var(--cipher-surface)] px-2.5 py-2 text-xs"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="font-semibold text-[var(--cipher-text-primary)]">
                        {item.previous_relationship_type ?? 'NEW'} -&gt;{' '}
                        {item.new_relationship_type}
                      </span>
                      <span className="font-mono text-[11px] text-[var(--cipher-text-secondary)]">
                        Link v{item.link_version_after} ·{' '}
                        {formatCaseTimestamp(item.reviewed_at).utcIso}
                      </span>
                    </div>
                    <p className="mt-0.5 text-[var(--cipher-text-secondary)]">
                      {resolveAdministratorName(item.actor_name, {
                        actorId: item.actor_id,
                      })}{' '}
                      ({item.actor_role}) — {item.reason}
                    </p>
                  </li>
                ))}
              </ol>
            </div>
          ) : null}
        </div>
      )}
    </InformationCard>
  );
}
