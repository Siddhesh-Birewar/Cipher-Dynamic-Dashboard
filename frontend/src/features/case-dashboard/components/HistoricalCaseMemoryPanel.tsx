import { useState } from 'react';
import {
  BookOpen,
  ExternalLink,
  Filter,
  GitCompare,
  History,
  ShieldAlert,
} from 'lucide-react';
import { Link } from 'react-router-dom';
import type { GrievanceDetail } from '@/shared/api';
import { InformationCard, KeyValueList } from '@/shared/components/data-display';
import { EditorialDrawer } from '@/shared/components/editorial';
import {
  EmptyState,
  ErrorState,
  LoadingSkeleton,
  UnavailableState,
} from '@/shared/components/feedback';
import { Button } from '@/shared/components/ui';
import { cn } from '@/shared/utils/cn';
import { humanizeSimilarityTier } from '@/shared/utils/ds03-presentation';
import { formatCaseTimestamp } from './formatCaseDate';
import {
  buildUnavailableHistoricalMemory,
  DEFAULT_HISTORICAL_FILTERS,
  filterHistoricalMemoryItems,
  type HistoricalCaseMatchItem,
  type HistoricalRetrievalFilters,
  type ResolutionAvailabilityStatus,
  validateHistoricalMemoryPayload,
} from './historicalDuplicateContracts';

export interface HistoricalCaseMemoryPanelProps {
  detail: GrievanceDetail;
  rawHistoricalMemory?: unknown;
  isLoading?: boolean;
  errorMessage?: string | null;
  filters?: HistoricalRetrievalFilters;
  onChangeFilters?: (next: HistoricalRetrievalFilters) => void;
  onRetry?: () => void;
  className?: string;
}

const SOURCE_BADGES: Record<
  HistoricalCaseMatchItem['source_kind'],
  { label: string; className: string }
> = {
  OPERATIONAL_CASE: {
    label: 'Operational System Case',
    className:
      'border-[var(--cipher-info)]/45 bg-[var(--cipher-info-subtle)] text-[var(--cipher-info)]',
  },
  DATASET_CORPUS: {
    label: 'Corpus Record (View B Text Only)',
    className:
      'border-[var(--cipher-warning)]/45 bg-[var(--cipher-warning-subtle)] text-[var(--cipher-warning)]',
  },
};

const RESOLUTION_BADGES: Record<
  ResolutionAvailabilityStatus,
  { label: string; className: string }
> = {
  VERIFIED_OPERATIONAL_RESOLUTION: {
    label: 'Verified Operational Resolution',
    className:
      'border-[var(--cipher-success)]/45 bg-[var(--cipher-success-subtle)] text-[var(--cipher-success)]',
  },
  UNAVAILABLE_CORPUS_TEXT_ONLY: {
    label: 'No Verified Resolution (Corpus Text Only)',
    className:
      'border-[var(--cipher-border-strong)] bg-[var(--cipher-surface-elevated)] text-[var(--cipher-text-secondary)]',
  },
  NOT_RECORDED: {
    label: 'Resolution Not Recorded',
    className:
      'border-[var(--cipher-border-strong)] bg-[var(--cipher-surface-elevated)] text-[var(--cipher-text-secondary)]',
  },
  NOT_APPLICABLE_SOP: {
    label: 'SOP Policy Reference',
    className:
      'border-[var(--cipher-accent)]/45 bg-[var(--cipher-accent-subtle)] text-[var(--cipher-accent)]',
  },
};

export function HistoricalCaseMemoryPanel({
  detail,
  rawHistoricalMemory,
  isLoading = false,
  errorMessage = null,
  filters: externalFilters,
  onChangeFilters,
  onRetry,
  className,
}: HistoricalCaseMemoryPanelProps) {
  const [localFilters, setLocalFilters] = useState<HistoricalRetrievalFilters>(
    DEFAULT_HISTORICAL_FILTERS,
  );
  const [selectedMatchId, setSelectedMatchId] = useState<string | null>(null);
  const [showAllMatches, setShowAllMatches] = useState(false);

  const activeFilters = externalFilters ?? localFilters;
  const updateFilters = (next: HistoricalRetrievalFilters) => {
    if (onChangeFilters) {
      onChangeFilters(next);
    } else {
      setLocalFilters(next);
    }
  };

  const resolvedRaw =
    rawHistoricalMemory ?? buildUnavailableHistoricalMemory(detail, activeFilters);
  const validation = validateHistoricalMemoryPayload(resolvedRaw, detail.grievance_id);
  const data = validation.payload;

  const filtered = filterHistoricalMemoryItems(
    data.matches,
    data.sop_references,
    activeFilters,
    detail.jurisdiction_id,
  );

  const selectedComparisonMatch = selectedMatchId
    ? (filtered.matches.find((m) => m.match_id === selectedMatchId) ?? null)
    : null;

  return (
    <InformationCard
      title="Historical Case Precedents &amp; Procedures"
      description="Provenance-labeled precedent retrieval separating operational resolved cases, corpus texts, and SOP PDFs."
      className={className}
      headerAction={
        <span className="inline-flex items-center gap-1 rounded-[var(--cipher-radius-xs)] border border-[var(--cipher-border-strong)] bg-[var(--cipher-surface-elevated)] px-2 py-0.5 text-[11px] font-medium text-[var(--cipher-text-secondary)]">
          <History className="h-3 w-3" aria-hidden="true" />
          {data.availability_status} · {data.data_provenance}
        </span>
      }
    >
      {isLoading ? (
        <LoadingSkeleton
          lines={4}
          label="Retrieving authorized historical cases and SOP precedents"
        />
      ) : errorMessage ? (
        <ErrorState
          title="Historical Retrieval Request Failed"
          description={errorMessage}
          onRetry={onRetry}
        />
      ) : data.availability_status === 'PROVIDER_ERROR' ? (
        <ErrorState
          title="Historical Provider Blocked Safely"
          description={
            data.unavailable_reason ??
            'Provider output failed security or provenance validation.'
          }
          onRetry={onRetry}
        />
      ) : data.availability_status === 'RESTRICTED_REDACTION' ? (
        <UnavailableState
          title="Restricted Case Historical Isolation"
          badgeText="RESTRICTED_REDACTION"
          reason={
            data.unavailable_reason ??
            'Historical retrieval output is redacted for sensitive safeguarding clearance.'
          }
        />
      ) : data.availability_status === 'UNAVAILABLE' ? (
        <div className="space-y-3">
          <UnavailableState
            title="Historical Case Memory Retrieval Unavailable"
            badgeText="UNAVAILABLE"
            reason={
              data.unavailable_reason ??
              'No live historical case retrieval service is currently configured.'
            }
          />
          <p className="rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-border)] bg-[var(--cipher-surface-elevated)]/60 p-2.5 text-xs text-[var(--cipher-text-secondary)]">
            {data.corpus_resolution_limitation_note}
          </p>
        </div>
      ) : (
        <div className="space-y-4">
          {/* Provider Provenance & Corpus Limitations Disclosure (F05) */}
          <details className="rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-editorial-line)] bg-[var(--cipher-bg)] px-3 py-2 text-xs text-[var(--cipher-text-secondary)]">
            <summary className="cursor-pointer select-none font-medium text-[var(--cipher-text-primary)]">
              Source &amp; corpus limitations
            </summary>
            <div className="mt-2 space-y-1">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="font-semibold text-[var(--cipher-text-primary)]">
                  Provider: {data.provider_id ?? 'UNREGISTERED'} (
                  {data.model_version ?? 'N/A'})
                </span>
                <span className="font-mono text-[11px]">
                  Retrieved: {formatCaseTimestamp(data.retrieved_at).utcIso} · OPA Scope:{' '}
                  {data.opa_workspace_enforced ? 'Enforced' : 'Server-Filtered'}
                </span>
              </div>
              <p>{data.corpus_resolution_limitation_note}</p>
            </div>
          </details>

          {/* Historical Retrieval Filters (M09-06 / F06) */}
          <details className="rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-editorial-line)] bg-[var(--cipher-surface)] px-3 py-2">
            <summary className="cursor-pointer select-none text-xs font-medium text-[var(--cipher-text-secondary)] hover:text-[var(--cipher-text-primary)]">
              Filter matches &amp; resolution availability
            </summary>
            <div
              aria-label="Historical retrieval filters"
              className="mt-2.5 grid gap-2 sm:grid-cols-2 lg:grid-cols-4"
            >
              <label className="flex flex-col gap-1 text-xs text-[var(--cipher-text-secondary)]">
                <span className="inline-flex items-center gap-1 font-medium text-[var(--cipher-text-primary)]">
                  <Filter className="h-3 w-3" aria-hidden="true" />
                  Source Kind
                </span>
                <select
                  aria-label="Historical source kind filter"
                  value={activeFilters.source_kind}
                  onChange={(e) => {
                    updateFilters({
                      ...activeFilters,
                      source_kind: e.target
                        .value as HistoricalRetrievalFilters['source_kind'],
                    });
                  }}
                  className="h-8 rounded-[var(--cipher-radius-xs)] border border-[var(--cipher-border-strong)] bg-[var(--cipher-bg)] px-2 text-xs text-[var(--cipher-text-primary)]"
                >
                  <option value="ALL">All Authorized Sources</option>
                  <option value="OPERATIONAL_CASE">Operational System Cases</option>
                  <option value="DATASET_CORPUS">View B Corpus Records</option>
                  <option value="SOP_DOCUMENT">SOP &amp; Policy Documents</option>
                </select>
              </label>

              <label className="flex flex-col gap-1 text-xs text-[var(--cipher-text-secondary)]">
                <span className="font-medium text-[var(--cipher-text-primary)]">
                  Domain Scope
                </span>
                <select
                  aria-label="Historical domain filter"
                  value={activeFilters.domain_id ?? ''}
                  onChange={(e) => {
                    updateFilters({
                      ...activeFilters,
                      domain_id: e.target.value || null,
                    });
                  }}
                  className="h-8 rounded-[var(--cipher-radius-xs)] border border-[var(--cipher-border-strong)] bg-[var(--cipher-bg)] px-2 text-xs text-[var(--cipher-text-primary)]"
                >
                  <option value="">All Authorized Domains</option>
                  <option value={detail.domain_id}>
                    Same Domain ({detail.domain_label})
                  </option>
                  <option value="CYBERCRIME">CYBERCRIME</option>
                  <option value="WOMEN_SAFETY">WOMEN_SAFETY</option>
                  <option value="PROPERTY_CRIME">PROPERTY_CRIME</option>
                  <option value="SENIOR_CITIZENS">SENIOR_CITIZENS</option>
                  <option value="CHILD_PROTECTION">CHILD_PROTECTION</option>
                </select>
              </label>

              <label className="flex flex-col gap-1 text-xs text-[var(--cipher-text-secondary)]">
                <span className="font-medium text-[var(--cipher-text-primary)]">
                  Jurisdiction
                </span>
                <select
                  aria-label="Historical jurisdiction filter"
                  value={activeFilters.jurisdiction_scope}
                  onChange={(e) => {
                    updateFilters({
                      ...activeFilters,
                      jurisdiction_scope: e.target
                        .value as HistoricalRetrievalFilters['jurisdiction_scope'],
                    });
                  }}
                  className="h-8 rounded-[var(--cipher-radius-xs)] border border-[var(--cipher-border-strong)] bg-[var(--cipher-bg)] px-2 text-xs text-[var(--cipher-text-primary)]"
                >
                  <option value="ALL_AUTHORIZED">All Authorized Jurisdictions</option>
                  <option value="SAME_JURISDICTION">
                    Same Jurisdiction ({detail.jurisdiction_id})
                  </option>
                </select>
              </label>

              <label className="flex items-center gap-2 self-end rounded-[var(--cipher-radius-xs)] border border-[var(--cipher-border)] px-2.5 py-1.5 text-xs text-[var(--cipher-text-primary)]">
                <input
                  type="checkbox"
                  checked={activeFilters.verified_resolution_only}
                  onChange={(e) => {
                    updateFilters({
                      ...activeFilters,
                      verified_resolution_only: e.target.checked,
                    });
                  }}
                  className="h-3.5 w-3.5 accent-[var(--cipher-accent)]"
                />
                <span>Verified Resolutions Only</span>
              </label>
            </div>
          </details>

          {/* Retrieved Case / Corpus Matches (F06 top-3 default + F07/F08 drawers) */}
          {filtered.matches.length === 0 && filtered.sops.length === 0 ? (
            <EmptyState
              title="No Historical Matches Match Current Filters"
              description="Adjust source kind, domain, jurisdiction, or verified-resolution filters to inspect authorized precedents."
            />
          ) : null}

          {filtered.matches.length > 0 ? (
            <div className="space-y-2.5">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h3 className="text-xs font-semibold tracking-wide text-[var(--cipher-text-secondary)] uppercase">
                  Retrieved Historical Records ({filtered.matches.length})
                </h3>
                {filtered.matches.length > 3 ? (
                  <Button
                    type="button"
                    size="sm"
                    variant="ghost"
                    onClick={() => {
                      setShowAllMatches((prev) => !prev);
                    }}
                  >
                    {showAllMatches
                      ? 'Show top 3'
                      : `Show all (${String(filtered.matches.length)})`}
                  </Button>
                ) : null}
              </div>
              {(showAllMatches ? filtered.matches : filtered.matches.slice(0, 3)).map(
                (match) => {
                  const srcStyle = SOURCE_BADGES[match.source_kind];
                  const resStyle = RESOLUTION_BADGES[match.resolution_status];
                  const isSelected = selectedComparisonMatch?.match_id === match.match_id;
                  return (
                    <article
                      key={match.match_id}
                      className={cn(
                        'rounded-[var(--cipher-radius-md)] border p-3 transition-colors',
                        isSelected
                          ? 'border-[var(--cipher-accent)] bg-[var(--cipher-accent-subtle)]/20'
                          : 'border-[var(--cipher-border)] bg-[var(--cipher-surface)]',
                      )}
                    >
                      <div className="flex flex-wrap items-start justify-between gap-2">
                        <div className="flex flex-wrap items-center gap-1.5">
                          {match.source_kind === 'OPERATIONAL_CASE' &&
                          match.can_open_reference &&
                          match.referenced_grievance_id ? (
                            <Link
                              to={`/dashboard/cases/${match.referenced_grievance_id}`}
                              className="font-mono text-xs font-semibold text-[var(--cipher-brass-link)] hover:underline"
                            >
                              {match.referenced_case_reference ?? match.source_record_id}
                            </Link>
                          ) : (
                            <span className="font-mono text-xs font-semibold text-[var(--cipher-text-primary)]">
                              {match.referenced_case_reference ?? match.source_record_id}
                            </span>
                          )}
                          <span
                            className={cn(
                              'rounded-[var(--cipher-radius-xs)] border px-1.5 py-0.5 text-[10px] font-semibold',
                              srcStyle.className,
                            )}
                          >
                            {srcStyle.label}
                          </span>
                          <span
                            className={cn(
                              'rounded-[var(--cipher-radius-xs)] border px-1.5 py-0.5 text-[10px] font-semibold',
                              resStyle.className,
                            )}
                          >
                            {resStyle.label}
                          </span>
                        </div>

                        <div className="flex items-center gap-2 text-xs">
                          <span className="font-medium text-[var(--cipher-text-secondary)]">
                            {humanizeSimilarityTier(match.similarity.score)}
                          </span>
                        </div>
                      </div>

                      <p className="mt-2 text-xs text-[var(--cipher-text-primary)]">
                        {match.relevant_excerpt}
                      </p>

                      <details className="mt-2">
                        <summary className="cursor-pointer select-none text-[11px] font-medium text-[var(--cipher-text-muted)] hover:text-[var(--cipher-text-primary)]">
                          Score &amp; provenance details
                        </summary>
                        <div className="mt-1.5 space-y-1 text-[11px] text-[var(--cipher-text-secondary)]">
                          {match.similarity.score !== null ? (
                            <p className="font-mono text-[var(--cipher-text-primary)]">
                              {match.similarity.score_semantics}:{' '}
                              {match.similarity.score.toFixed(3)}
                            </p>
                          ) : null}
                          <p>
                            Source: {match.source_dataset_or_system} · Provenance:{' '}
                            {match.data_provenance} · Domain: {match.domain_id}
                            {match.category_id ? ` / ${match.category_id}` : ''}
                            {match.similarity.model_version
                              ? ` · Model: ${match.similarity.model_version}`
                              : ''}
                          </p>
                          {match.similarity.score !== null ? (
                            <p className="text-[var(--cipher-text-muted)]">
                              {match.similarity.interpretation_note}
                            </p>
                          ) : null}
                        </div>
                      </details>

                      {match.outcome_available && match.resolution_summary ? (
                        <div className="mt-2 rounded-[var(--cipher-radius-xs)] border border-[var(--cipher-success)]/35 bg-[var(--cipher-success-subtle)]/40 p-2 text-xs text-[var(--cipher-text-primary)]">
                          <span className="font-semibold">
                            Verified Resolution Summary:{' '}
                          </span>
                          {match.resolution_summary}
                          {match.resolution_provenance ? (
                            <span className="ml-1 text-[11px] text-[var(--cipher-text-secondary)]">
                              ({match.resolution_provenance})
                            </span>
                          ) : null}
                        </div>
                      ) : null}

                      <div className="mt-2.5 flex flex-wrap items-center gap-2">
                        <Button
                          type="button"
                          size="sm"
                          variant={isSelected ? 'primary' : 'outline'}
                          onClick={() => {
                            setSelectedMatchId(match.match_id);
                          }}
                        >
                          <GitCompare className="mr-1 h-3.5 w-3.5" aria-hidden="true" />
                          Compare Side-by-Side
                        </Button>

                        {match.source_kind === 'OPERATIONAL_CASE' &&
                        match.can_open_reference &&
                        match.referenced_grievance_id ? (
                          <Link
                            to={`/dashboard/cases/${match.referenced_grievance_id}`}
                            className="inline-flex h-8 items-center gap-1 rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-border-strong)] px-2.5 text-xs font-medium text-[var(--cipher-accent)] hover:bg-[var(--cipher-surface-elevated)]"
                          >
                            <ExternalLink className="h-3 w-3" aria-hidden="true" />
                            Open Authorized Case
                          </Link>
                        ) : (
                          <span className="text-[11px] text-[var(--cipher-text-muted)]">
                            Citation only (no navigable system case link)
                          </span>
                        )}
                      </div>
                    </article>
                  );
                },
              )}
            </div>
          ) : null}

          {/* Side-by-Side Structured Comparison Drawer (F08) */}
          <EditorialDrawer
            open={Boolean(selectedComparisonMatch)}
            onOpenChange={(open) => {
              if (!open) {
                setSelectedMatchId(null);
              }
            }}
            title={
              selectedComparisonMatch
                ? `Compare: Active Case vs ${selectedComparisonMatch.referenced_case_reference ?? selectedComparisonMatch.source_record_id}`
                : 'Side-by-Side Comparison'
            }
            description="Verified case metadata separated from unverified or corpus text"
          >
            {selectedComparisonMatch ? (
              <div
                aria-label="Side-by-side historical case comparison"
                className="space-y-3"
              >
                <div className="space-y-2">
                  {selectedComparisonMatch.comparison_rows.length > 0 ? (
                    selectedComparisonMatch.comparison_rows.map((row) => (
                      <div
                        key={row.field_label}
                        className="grid gap-2 rounded-[var(--cipher-radius-xs)] border border-[var(--cipher-border)] bg-[var(--cipher-surface)] p-2.5 text-xs sm:grid-cols-2"
                      >
                        <div>
                          <p className="text-[10px] font-semibold uppercase text-[var(--cipher-text-secondary)]">
                            {row.field_label} — Active Case ({row.active_claim_status})
                          </p>
                          <p className="mt-0.5 text-[var(--cipher-text-primary)]">
                            {row.active_case_value}
                          </p>
                        </div>
                        <div>
                          <p className="text-[10px] font-semibold uppercase text-[var(--cipher-text-secondary)]">
                            Candidate ({row.candidate_provenance})
                          </p>
                          <p className="mt-0.5 text-[var(--cipher-text-primary)]">
                            {row.candidate_value}
                          </p>
                          {row.comparison_note ? (
                            <p className="mt-0.5 text-[11px] text-[var(--cipher-text-muted)]">
                              {row.comparison_note}
                            </p>
                          ) : null}
                        </div>
                      </div>
                    ))
                  ) : (
                    <KeyValueList
                      items={[
                        {
                          label: `Active Case (${detail.case_reference})`,
                          value: `${detail.domain_id} · ${detail.category_label} · ${detail.status}`,
                        },
                        {
                          label: `Candidate (${selectedComparisonMatch.source_record_id})`,
                          value: `${selectedComparisonMatch.domain_id} · ${selectedComparisonMatch.relevant_excerpt}`,
                        },
                        {
                          label: 'Resolution Status',
                          value:
                            RESOLUTION_BADGES[selectedComparisonMatch.resolution_status]
                              .label,
                        },
                      ]}
                    />
                  )}
                </div>
              </div>
            ) : null}
          </EditorialDrawer>

          {/* SOP & Policy References (M09-04) */}
          {filtered.sops.length > 0 ? (
            <div className="space-y-2">
              <h3 className="flex items-center gap-1.5 text-xs font-semibold tracking-wide text-[var(--cipher-text-secondary)] uppercase">
                <BookOpen className="h-3.5 w-3.5" aria-hidden="true" />
                SOP &amp; Policy Grounding References ({filtered.sops.length})
              </h3>
              <div className="grid gap-2 sm:grid-cols-2">
                {filtered.sops.map((sop) => (
                  <div
                    key={sop.doc_id}
                    className="rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-border)] bg-[var(--cipher-surface)] p-2.5 text-xs"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-mono font-semibold text-[var(--cipher-text-primary)]">
                        {sop.doc_id} · {sop.filename}
                      </span>
                      <span className="rounded-[var(--cipher-radius-xs)] border border-[var(--cipher-accent)]/40 bg-[var(--cipher-accent-subtle)] px-1.5 py-0.5 text-[10px] font-semibold text-[var(--cipher-accent)]">
                        SOP PDF
                      </span>
                    </div>
                    <p className="mt-1 text-[11px] text-[var(--cipher-text-secondary)]">
                      Domain: {sop.domain}
                      {sop.section_or_clause ? ` · ${sop.section_or_clause}` : ''}
                    </p>
                    {sop.excerpt ? (
                      <p className="mt-1 text-xs text-[var(--cipher-text-primary)]">
                        {sop.excerpt}
                      </p>
                    ) : null}
                  </div>
                ))}
              </div>
            </div>
          ) : null}

          <p className="flex items-center gap-1.5 text-[11px] text-[var(--cipher-text-muted)]">
            <ShieldAlert className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
            Historical retrieval never auto-classifies or merges active cases;
            unauthorized and restricted records are excluded server-side before retrieval
            counts.
          </p>
        </div>
      )}
    </InformationCard>
  );
}
