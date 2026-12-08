import { useState } from 'react';
import {
  ChartContainer,
  InformationCard,
  KeyValueList,
  MetricCard,
} from '@/shared/components/data-display';
import { ErrorState, LoadingSkeleton } from '@/shared/components/feedback';
import { ContentGrid } from '@/shared/components/layout';
import { Button } from '@/shared/components/ui';
import { chartTokens } from '@/shared/design-system/tokens/tokens';
import { formatStageLabel } from '@/shared/utils/grievance-presentation';
import type {
  CaseAnalyticsApiResponse,
  CaseReportPreviewApiResponse,
  ExportGenerateRequestApi,
  RedactionProfileApiLiteral,
  ReportGenerateRequestApi,
  ReportTypeApiLiteral,
} from '@/shared/api';

export interface CaseAnalyticsReportsPanelProps {
  analytics: CaseAnalyticsApiResponse | null;
  analyticsLoading: boolean;
  analyticsError: string | null;
  onRetryAnalytics: () => void;
  reportPreview: CaseReportPreviewApiResponse | null;
  isPreviewLoading?: boolean;
  isDownloadingReport?: boolean;
  reportFeedback?: string | null;
  reportError?: string | null;
  onPreviewReport?: (payload: ReportGenerateRequestApi) => void;
  onDownloadPdf?: (payload: ReportGenerateRequestApi) => void;
  onDownloadExport?: (payload: ExportGenerateRequestApi) => void;
}

const REPORT_TYPE_OPTIONS: { value: ReportTypeApiLiteral; label: string }[] = [
  { value: 'CASE_SUMMARY', label: 'Case Summary Report' },
  { value: 'DETAILED_INVESTIGATION', label: 'Detailed Investigation Dossier' },
  { value: 'INVESTIGATION_HISTORY', label: 'Investigation & Audit History' },
  { value: 'EVIDENCE_INVENTORY', label: 'Verified Clean Evidence Inventory' },
  { value: 'RESOLUTION_SUMMARY', label: 'Resolution & Closure Summary' },
];

const REDACTION_PROFILE_OPTIONS: { value: RedactionProfileApiLiteral; label: string }[] =
  [
    {
      value: 'INTERNAL_INVESTIGATION',
      label: 'Internal Investigation (Staff Scope)',
    },
    {
      value: 'SUPERVISOR_AUTHORIZED',
      label: 'Supervisor Authorized (Clearance Required)',
    },
    {
      value: 'CITIZEN_SAFE',
      label: 'Citizen Safe (Internal Notes & Actor IDs Stripped)',
    },
    {
      value: 'REDACTED_EXTERNAL',
      label: 'Redacted External (Full PII & Coordinate Redaction)',
    },
  ];

function RiskTonePill({
  severity,
  triggered,
}: {
  severity: 'LOW' | 'MODERATE' | 'HIGH' | 'CRITICAL';
  triggered: boolean;
}) {
  const toneClass = !triggered
    ? 'border-[var(--cipher-border)] bg-[var(--cipher-surface-alt)] text-[var(--cipher-text-muted)]'
    : severity === 'CRITICAL' || severity === 'HIGH'
      ? 'border-[var(--cipher-status-danger-border)] bg-[var(--cipher-status-danger-bg)] text-[var(--cipher-status-danger-text)]'
      : 'border-[var(--cipher-status-warning-border)] bg-[var(--cipher-status-warning-bg)] text-[var(--cipher-status-warning-text)]';

  return (
    <span
      className={`inline-flex items-center rounded-[var(--cipher-radius-sm)] border px-2 py-0.5 text-[11px] font-medium ${toneClass}`}
    >
      {triggered ? `TRIGGERED · ${severity}` : 'CLEAR · LOW'}
    </span>
  );
}

export function CaseAnalyticsReportsPanel({
  analytics,
  analyticsLoading,
  analyticsError,
  onRetryAnalytics,
  reportPreview,
  isPreviewLoading = false,
  isDownloadingReport = false,
  reportFeedback = null,
  reportError = null,
  onPreviewReport,
  onDownloadPdf,
  onDownloadExport,
}: CaseAnalyticsReportsPanelProps) {
  const [selectedReportType, setSelectedReportType] =
    useState<ReportTypeApiLiteral>('CASE_SUMMARY');
  const [selectedProfile, setSelectedProfile] = useState<RedactionProfileApiLiteral>(
    'INTERNAL_INVESTIGATION',
  );

  if (analyticsLoading && !analytics) {
    return <LoadingSkeleton lines={6} label="Loading case analytics and reporting" />;
  }

  if (analyticsError && !analytics) {
    return (
      <ErrorState
        title="Case analytics unavailable"
        description={analyticsError}
        onRetry={onRetryAnalytics}
      />
    );
  }

  if (!analytics) {
    return (
      <ErrorState
        title="Case analytics unavailable"
        description="Analytics payload could not be loaded for this case."
        onRetry={onRetryAnalytics}
      />
    );
  }

  const stageDurations = analytics.investigation_time.stage_durations ?? [];
  const anomalyNotes = analytics.investigation_time.clock_anomaly_notes ?? [];
  const riskIndicators = analytics.risk_indicators ?? [];
  const byCategory = analytics.completeness.by_category ?? [];
  const missingRequired = analytics.completeness.missing_required_labels ?? [];
  const relatedItems = analytics.related_grievances.items ?? [];

  const maxStageHours = Math.max(1, ...stageDurations.map((s) => s.duration_hours));

  const reportRequest: ReportGenerateRequestApi = {
    report_type: selectedReportType,
    redaction_profile: selectedProfile,
    include_related_summary: true,
    max_timeline_events: 100,
  };

  return (
    <div className="space-y-4">
      {/* Operational ML boundary & provenance banner */}
      <div className="rounded-[var(--cipher-radius-md)] border border-[var(--cipher-status-info-border)] bg-[var(--cipher-status-info-bg)] p-3 text-xs text-[var(--cipher-status-info-text)]">
        <div className="font-semibold">
          Deterministic Operational Analytics · ML Predictions:{' '}
          {analytics.ml_prediction_status}
        </div>
        <p className="mt-1">{analytics.ml_prediction_notice}</p>
        <p className="mt-0.5 text-[11px]">{analytics.sla_workflow_provenance_notice}</p>
      </div>

      {analytics.investigation_time.clock_anomaly_detected ? (
        <div
          role="alert"
          className="rounded-[var(--cipher-radius-md)] border border-[var(--cipher-status-warning-border)] bg-[var(--cipher-status-warning-bg)] p-3 text-xs text-[var(--cipher-status-warning-text)]"
        >
          <span className="font-semibold">Clock Skew / Ordering Anomaly Detected: </span>
          {anomalyNotes.join(' ')}
        </div>
      ) : null}

      {/* Top KPI strip distinguishing Completeness from Workflow Progress */}
      <ContentGrid columns={4}>
        <MetricCard
          label="Applicable Data Completeness"
          value={
            analytics.completeness.overall_completeness_pct !== null &&
            analytics.completeness.overall_completeness_pct !== undefined
              ? `${analytics.completeness.overall_completeness_pct.toFixed(1)}%`
              : 'UNAVAILABLE'
          }
          helperText={`${String(analytics.completeness.populated_fields_count)} / ${String(analytics.completeness.applicable_fields_count)} applicable fields`}
          tone="info"
        />
        <MetricCard
          label="Workflow Stage Progress"
          value={`${analytics.workflow_progress.overall_progress_pct.toFixed(1)}%`}
          helperText={`${formatStageLabel(analytics.workflow_progress.current_stage_id)} · ${String(analytics.workflow_progress.completed_tasks)}/${String(analytics.workflow_progress.total_tasks)} tasks`}
          tone="success"
        />
        <MetricCard
          label="Active Investigation Time"
          value={
            analytics.investigation_time.active_investigation_hours !== null &&
            analytics.investigation_time.active_investigation_hours !== undefined
              ? `${analytics.investigation_time.active_investigation_hours.toFixed(1)}h`
              : 'UNAVAILABLE'
          }
          helperText={`Calendar ${String(analytics.investigation_time.total_calendar_elapsed_hours ?? 0)}h · Paused ${String(analytics.investigation_time.sla_paused_hours)}h`}
          tone="neutral"
        />
        <MetricCard
          label="Deterministic Risk Signals"
          value={`${String(analytics.active_risk_count)} / ${String(riskIndicators.length)}`}
          helperText={`Highest triggered severity: ${analytics.highest_risk_severity}`}
          tone={
            analytics.highest_risk_severity === 'CRITICAL' ||
            analytics.highest_risk_severity === 'HIGH'
              ? 'critical'
              : analytics.active_risk_count > 0
                ? 'warning'
                : 'success'
          }
        />
      </ContentGrid>

      {/* Completeness & Timing Visuals */}
      <ContentGrid columns={2}>
        <InformationCard
          title="Case Completeness Breakdown"
          description="Excludes fields that do not apply, are restricted, or are unavailable."
        >
          <p className="mb-3 text-xs text-[var(--cipher-text-secondary)]">
            {analytics.completeness.completeness_vs_progress_note}
          </p>
          <div className="mb-3 flex flex-wrap gap-2 text-[11px] text-[var(--cipher-text-muted)]">
            <span>
              Excluded Not Applicable:{' '}
              {String(analytics.completeness.excluded_not_applicable_count)}
            </span>
            <span>·</span>
            <span>
              Excluded Restricted:{' '}
              {String(analytics.completeness.excluded_restricted_count)}
            </span>
            <span>·</span>
            <span>
              Excluded Unavailable:{' '}
              {String(analytics.completeness.excluded_unavailable_count)}
            </span>
          </div>
          <KeyValueList
            items={byCategory.map((bucket) => ({
              label: bucket.label,
              value:
                bucket.completeness_pct !== null && bucket.completeness_pct !== undefined
                  ? `${bucket.completeness_pct.toFixed(1)}% (${String(bucket.populated_count)}/${String(bucket.applicable_count)}, ${String(bucket.excluded_count)} excluded)`
                  : `Excluded / Unavailable (${String(bucket.excluded_count)})`,
            }))}
          />
          {missingRequired.length > 0 ? (
            <p className="mt-3 text-xs text-[var(--cipher-status-warning-text)]">
              Missing required fields: {missingRequired.join(', ')}
            </p>
          ) : null}
        </InformationCard>

        <ChartContainer
          title="Stage & Status Duration Breakdown (Hours)"
          description="Timezone-aware intervals with overlaps merged and negative skews clamped >= 0.0h."
          accessibleDescription="Horizontal bar chart of merged investigation stage durations in hours."
          isEmpty={stageDurations.length === 0}
          emptyMessage="No stage transition intervals recorded yet."
          legend={[
            { label: 'Active Stage', colorToken: chartTokens.series[0] },
            { label: 'Historical Stage', colorToken: chartTokens.series[1] },
          ]}
        >
          <div className="space-y-2.5">
            {stageDurations.map((st) => {
              const widthPct =
                st.duration_hours <= 0
                  ? 0
                  : Math.max(4, Math.round((st.duration_hours / maxStageHours) * 100));
              const fillColor = st.is_current
                ? chartTokens.series[0]
                : chartTokens.series[1];
              return (
                <div key={st.stage_key} className="space-y-1">
                  <div className="flex items-center justify-between text-xs text-[var(--cipher-text-primary)]">
                    <span className="font-medium">
                      {st.label}
                      {st.is_current ? ' (Current)' : ''}
                    </span>
                    <span className="tabular-nums font-semibold">
                      {st.duration_hours <= 0
                        ? '< 1m (0.00h)'
                        : `${st.duration_hours.toFixed(2)}h`}
                    </span>
                  </div>
                  <div className="h-2.5 w-full overflow-hidden rounded-[var(--cipher-radius-sm)] bg-[var(--cipher-surface-alt)]">
                    {widthPct > 0 ? (
                      <div
                        className="h-full rounded-[var(--cipher-radius-sm)]"
                        style={{
                          width: `${String(widthPct)}%`,
                          backgroundColor: fillColor,
                        }}
                      />
                    ) : null}
                  </div>
                </div>
              );
            })}
          </div>
          <p className="mt-3 text-[11px] text-[var(--cipher-text-muted)]">
            {analytics.investigation_time.timing_basis_note}
          </p>
        </ChartContainer>
      </ContentGrid>

      {/* Deterministic Risk Indicators & Related Cases */}
      <ContentGrid columns={2}>
        <InformationCard
          title="Deterministic Risk Indicators"
          description="Rule-based attention indicators evaluated separately from statistical ML forecasts."
        >
          <div className="space-y-2">
            {riskIndicators.map((ind) => (
              <div
                key={ind.indicator_code}
                className="flex items-start justify-between gap-2 rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-border)] bg-[var(--cipher-surface)] p-2.5 text-xs"
              >
                <div className="space-y-0.5">
                  <div className="font-semibold text-[var(--cipher-text-primary)]">
                    {ind.title}
                  </div>
                  <div className="text-[var(--cipher-text-secondary)]">
                    {ind.rationale}
                  </div>
                  <div className="text-[11px] text-[var(--cipher-text-muted)]">
                    Observed: {ind.observed_value} · Rule: {ind.threshold_rule}
                  </div>
                </div>
                <RiskTonePill severity={ind.severity} triggered={ind.triggered} />
              </div>
            ))}
          </div>
        </InformationCard>

        <InformationCard
          title="Related Cases &amp; Recurring Patterns"
          description="Excludes restricted cases outside caller clearance and excludes synthetic ML corpora."
        >
          <KeyValueList
            items={[
              {
                label: 'Duplicate Candidates (Authorized)',
                value: String(analytics.related_grievances.duplicate_candidates_count),
              },
              {
                label: 'Confirmed Duplicates',
                value: String(analytics.related_grievances.confirmed_duplicates_count),
              },
              {
                label: 'Spatial Cluster Matches',
                value: `${String(analytics.related_grievances.location_recurrence_count)} (${analytics.related_grievances.location_recurrence_status})`,
              },
              {
                label: 'Historical Matches',
                value: String(analytics.related_grievances.historical_matches_count),
              },
            ]}
          />
          <p className="mt-2 text-[11px] text-[var(--cipher-text-muted)]">
            {analytics.related_grievances.corpus_isolation_notice}
          </p>
          {relatedItems.length > 0 ? (
            <div className="mt-3 space-y-1.5">
              {relatedItems.slice(0, 6).map((rel) => (
                <div
                  key={`${rel.relationship_kind}-${rel.grievance_id}`}
                  className="flex items-center justify-between rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-border)] px-2.5 py-1.5 text-xs"
                >
                  <div>
                    <span className="font-medium text-[var(--cipher-text-primary)]">
                      {rel.case_reference}
                    </span>{' '}
                    <span className="text-[var(--cipher-text-muted)]">
                      ({rel.category_label})
                    </span>
                  </div>
                  <span className="text-[11px] text-[var(--cipher-text-secondary)]">
                    {rel.similarity_or_distance_note}
                  </span>
                </div>
              ))}
            </div>
          ) : (
            <p className="mt-3 text-xs text-[var(--cipher-text-muted)]">
              No authorized duplicate candidates or spatial cluster matches recorded.
            </p>
          )}
        </InformationCard>
      </ContentGrid>

      {/* Server-Redacted Report Generator & Secure Data Export */}
      <InformationCard
        title="Reports &amp; Redacted Exports"
        description="Redaction profiles and RBAC/ABAC checks are strictly enforced on the server before PDF or export generation."
      >
        <div className="grid gap-3 md:grid-cols-2">
          <label className="flex flex-col gap-1 text-xs font-medium text-[var(--cipher-text-primary)]">
            <span>Report Type</span>
            <select
              aria-label="Report Type"
              value={selectedReportType}
              onChange={(e) => {
                setSelectedReportType(e.target.value as ReportTypeApiLiteral);
              }}
              className="rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-border)] bg-[var(--cipher-surface)] px-2.5 py-2 text-xs text-[var(--cipher-text-primary)]"
            >
              {REPORT_TYPE_OPTIONS.map((opt) => (
                <option key={opt.value} value={opt.value}>
                  {opt.label}
                </option>
              ))}
            </select>
          </label>

          <label className="flex flex-col gap-1 text-xs font-medium text-[var(--cipher-text-primary)]">
            <span>Redaction Profile</span>
            <select
              aria-label="Redaction Profile"
              value={selectedProfile}
              onChange={(e) => {
                setSelectedProfile(e.target.value as RedactionProfileApiLiteral);
              }}
              className="rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-border)] bg-[var(--cipher-surface)] px-2.5 py-2 text-xs text-[var(--cipher-text-primary)]"
            >
              {REDACTION_PROFILE_OPTIONS.map((opt) => (
                <option key={opt.value} value={opt.value}>
                  {opt.label}
                </option>
              ))}
            </select>
          </label>
        </div>

        <div className="mt-3 flex flex-wrap gap-2">
          <Button
            type="button"
            variant="primary"
            size="sm"
            disabled={isPreviewLoading}
            onClick={() => {
              onPreviewReport?.(reportRequest);
            }}
          >
            {isPreviewLoading ? 'Generating Preview…' : 'Preview Redacted Report'}
          </Button>
          <Button
            type="button"
            variant="secondary"
            size="sm"
            disabled={isDownloadingReport}
            onClick={() => {
              onDownloadPdf?.(reportRequest);
            }}
          >
            Download A4 PDF
          </Button>
          <Button
            type="button"
            variant="secondary"
            size="sm"
            disabled={isDownloadingReport}
            onClick={() => {
              onDownloadExport?.({
                report_type: selectedReportType,
                export_format: 'JSON',
                redaction_profile: selectedProfile,
                max_records: 250,
              });
            }}
          >
            Export JSON
          </Button>
          <Button
            type="button"
            variant="secondary"
            size="sm"
            disabled={isDownloadingReport}
            onClick={() => {
              onDownloadExport?.({
                report_type: selectedReportType,
                export_format: 'CSV',
                redaction_profile: selectedProfile,
                max_records: 250,
              });
            }}
          >
            Export CSV
          </Button>
        </div>

        {reportFeedback ? (
          <div className="mt-3 rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-status-success-border)] bg-[var(--cipher-status-success-bg)] p-2.5 text-xs text-[var(--cipher-status-success-text)]">
            {reportFeedback}
          </div>
        ) : null}

        {reportError ? (
          <div
            role="alert"
            className="mt-3 rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-status-danger-border)] bg-[var(--cipher-status-danger-bg)] p-2.5 text-xs text-[var(--cipher-status-danger-text)]"
          >
            {reportError}
          </div>
        ) : null}

        {reportPreview ? (
          <div className="mt-4 space-y-3 rounded-[var(--cipher-radius-md)] border border-[var(--cipher-border)] bg-[var(--cipher-bg)] p-3">
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[var(--cipher-border)] pb-2">
              <div>
                <div className="text-sm font-semibold text-[var(--cipher-text-primary)]">
                  {reportPreview.report_title}
                </div>
                <div className="text-[11px] text-[var(--cipher-text-muted)]">
                  Report ID: {reportPreview.report_id} · Profile:{' '}
                  {reportPreview.redaction_profile} · Schema{' '}
                  {reportPreview.export_schema_version}
                </div>
              </div>
              <span className="rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-status-warning-border)] bg-[var(--cipher-status-warning-bg)] px-2 py-0.5 text-[11px] font-medium text-[var(--cipher-status-warning-text)]">
                {reportPreview.provenance.data_provenance_label}
              </span>
            </div>

            <p className="text-xs font-medium text-[var(--cipher-status-warning-text)]">
              {reportPreview.provenance.official_endorsement_disclaimer}
            </p>

            {reportPreview.excluded_fields_summary &&
            reportPreview.excluded_fields_summary.length > 0 ? (
              <div className="text-xs text-[var(--cipher-text-secondary)]">
                <span className="font-semibold">Server-excluded fields: </span>
                {reportPreview.excluded_fields_summary.join('; ')}
              </div>
            ) : null}

            {reportPreview.sections?.map((sec) => (
              <div
                key={sec.section_id}
                className="space-y-2 rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-border)] bg-[var(--cipher-surface)] p-2.5"
              >
                <div className="text-xs font-semibold text-[var(--cipher-text-primary)]">
                  {sec.title}
                </div>
                {sec.key_values && sec.key_values.length > 0 ? (
                  <KeyValueList
                    items={sec.key_values.map((kv) => ({
                      label: kv.label ?? '',
                      value: kv.value ?? '',
                    }))}
                  />
                ) : null}
                {sec.paragraphs?.map((para, pIdx) => (
                  <p
                    key={`${sec.section_id}-p-${String(pIdx)}`}
                    className="text-xs text-[var(--cipher-text-secondary)]"
                  >
                    {para}
                  </p>
                ))}
                {sec.tables?.map((tbl) => (
                  <div key={tbl.table_id} className="overflow-x-auto">
                    <div className="mb-1 text-[11px] font-semibold text-[var(--cipher-text-secondary)]">
                      {tbl.title} ({String(tbl.rows?.length ?? 0)} rows)
                    </div>
                    {tbl.rows && tbl.rows.length > 0 ? (
                      <table className="w-full border-collapse text-left text-[11px]">
                        <thead>
                          <tr className="border-b border-[var(--cipher-border)] text-[var(--cipher-text-muted)]">
                            {tbl.columns.map((col) => (
                              <th key={col} className="px-2 py-1 font-medium">
                                {col}
                              </th>
                            ))}
                          </tr>
                        </thead>
                        <tbody>
                          {tbl.rows.slice(0, 10).map((row, rIdx) => (
                            <tr
                              key={`${tbl.table_id}-r-${String(rIdx)}`}
                              className="border-b border-[var(--cipher-border)] last:border-0"
                            >
                              {row.map((cell, cIdx) => (
                                <td
                                  key={`${tbl.table_id}-r-${String(rIdx)}-c-${String(cIdx)}`}
                                  className="px-2 py-1 text-[var(--cipher-text-primary)]"
                                >
                                  {cell}
                                </td>
                              ))}
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    ) : null}
                  </div>
                ))}
              </div>
            ))}
          </div>
        ) : null}
      </InformationCard>
    </div>
  );
}
