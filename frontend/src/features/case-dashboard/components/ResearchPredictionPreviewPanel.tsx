import { useState } from 'react';
import {
  Activity,
  AlertTriangle,
  BarChart3,
  Clock,
  FlaskConical,
  RefreshCw,
  ShieldAlert,
} from 'lucide-react';
import type { ResearchPreviewContract } from '@/shared/api';
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
  ChartContainer,
  KeyValueList,
} from '@/shared/components/data-display';
import { EmptyState, ErrorState, LoadingSkeleton } from '@/shared/components/feedback';
import { ContentGrid } from '@/shared/components/layout';
import { Button } from '@/shared/components/ui';
import { chartTokens } from '@/shared/design-system/tokens/tokens';
import { cn } from '@/shared/utils/cn';

const ALL_HORIZONS: readonly number[] = [24, 72, 168, 720, 2160];

export interface ResearchPredictionPreviewPanelProps {
  canViewResearchPreview: boolean;
  preview: ResearchPreviewContract | null;
  isLoading: boolean;
  isHiddenOrDisabled: boolean;
  errorMessage: string | null;
  requestedMode: 'auto' | 'intake' | 'checkpoint';
  onChangeMode: (nextMode: 'auto' | 'intake' | 'checkpoint') => void;
  onRetry: () => void;
}

function formatPct(value: number | null | undefined): string {
  if (typeof value !== 'number' || !Number.isFinite(value)) {
    return 'Unsupported';
  }
  return `${(value * 100).toFixed(1)}%`;
}

function formatHours(value: number | null | undefined): string {
  if (typeof value !== 'number' || !Number.isFinite(value)) {
    return 'Unavailable';
  }
  if (value >= 48) {
    return `${value.toFixed(1)}h (~${(value / 24).toFixed(1)}d)`;
  }
  return `${value.toFixed(1)}h`;
}

function horizonLabel(h: number): string {
  if (h === 24) return '24h (1d)';
  if (h === 72) return '72h (3d)';
  if (h === 168) return '168h (7d)';
  if (h === 720) return '720h (30d)';
  return '2160h (90d)';
}

function availabilityBadgeClass(status: string): string {
  if (status === 'AVAILABLE') {
    return 'border-[var(--cipher-success)]/40 bg-[var(--cipher-success-subtle)] text-[var(--cipher-success)]';
  }
  if (status === 'LIMITED') {
    return 'border-[var(--cipher-warning)]/40 bg-[var(--cipher-warning-subtle)] text-[var(--cipher-warning)]';
  }
  return 'border-[var(--cipher-border-strong)] bg-[var(--cipher-surface-elevated)] text-[var(--cipher-text-secondary)]';
}

export function ResearchPredictionPreviewPanel({
  canViewResearchPreview,
  preview,
  isLoading,
  isHiddenOrDisabled,
  errorMessage,
  requestedMode,
  onChangeMode,
  onRetry,
}: ResearchPredictionPreviewPanelProps) {
  const [selectedHorizonState, setSelectedHorizonState] = useState<number>(168);

  if (!canViewResearchPreview || isHiddenOrDisabled) {
    return null;
  }

  if (isLoading && !preview) {
    return (
      <Card className="border-[var(--cipher-warning)]/45 bg-[var(--cipher-surface)]">
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-sm">
            <FlaskConical
              className="h-4 w-4 text-[var(--cipher-warning)]"
              aria-hidden="true"
            />
            Synthetic Research Prediction Preview (Loading)
          </CardTitle>
        </CardHeader>
        <CardContent>
          <LoadingSkeleton
            lines={4}
            label="Loading non-operational synthetic research preview"
          />
        </CardContent>
      </Card>
    );
  }

  if (errorMessage && !preview) {
    return (
      <ErrorState
        title="Unable to load synthetic research prediction preview"
        description={errorMessage}
        onRetry={onRetry}
      />
    );
  }

  if (!preview) {
    return null;
  }

  const supportedHorizons = preview.supported_horizons_hours ?? [];
  const activeHorizon = supportedHorizons.includes(selectedHorizonState)
    ? selectedHorizonState
    : (supportedHorizons[supportedHorizons.length - 1] ?? 168);
  const hk = String(activeHorizon);

  const isFallbackOnly = preview.model_ownership.use_empirical_fallback_only;
  const isUnavailable = preview.availability_status === 'UNAVAILABLE';

  const causeSurvMap = preview.cause_specific_survival_probs ?? {};
  const overallSurvMap = preview.overall_event_free_survival ?? {};
  const subCifMap = preview.substantive_resolution_cif ?? {};
  const dupCifMap = preview.duplicate_closure_cif ?? {};
  const witCifMap = preview.withdrawal_cif ?? {};
  const trfCifMap = preview.transfer_cif ?? {};

  const sSurvivalAtH = causeSurvMap[hk];
  const sAllAtH = overallSurvMap[hk];
  const substantiveAtH = isFallbackOnly
    ? preview.synthetic_aalen_johansen_cif?.[hk]
    : subCifMap[hk];
  const duplicateAtH = dupCifMap[hk];
  const withdrawalAtH = witCifMap[hk];
  const transferAtH = trfCifMap[hk];

  const cifComponents = [
    {
      key: 'substantive',
      label: isFallbackOnly
        ? 'Synthetic Aalen-Johansen (Sub.)'
        : 'Substantive Resolution',
      value: typeof substantiveAtH === 'number' ? substantiveAtH : null,
      color: chartTokens.series[0],
    },
    {
      key: 'duplicate',
      label: 'Duplicate Closure',
      value: typeof duplicateAtH === 'number' ? duplicateAtH : null,
      color: chartTokens.series[2],
    },
    {
      key: 'withdrawal',
      label: 'Citizen Withdrawal',
      value: typeof withdrawalAtH === 'number' ? withdrawalAtH : null,
      color: chartTokens.series[3],
    },
    {
      key: 'transfer',
      label: 'Jurisdiction Transfer',
      value: typeof transferAtH === 'number' ? transferAtH : null,
      color: chartTokens.series[4],
    },
    {
      key: 'open',
      label: 'Still Open (Event-Free S_all)',
      value: typeof sAllAtH === 'number' ? sAllAtH : null,
      color: 'var(--cipher-text-muted)',
    },
  ];

  const hasCompetingSum =
    !isFallbackOnly &&
    cifComponents.every((c) => typeof c.value === 'number' && Number.isFinite(c.value));
  const rawTotalSum = hasCompetingSum
    ? cifComponents.reduce((acc, c) => acc + (c.value ?? 0), 0)
    : null;

  const csPoints = supportedHorizons
    .map((h) => ({
      h,
      s: causeSurvMap[String(h)],
      sAll: overallSurvMap[String(h)],
    }))
    .filter(
      (pt): pt is { h: number; s: number; sAll: number | null | undefined } =>
        typeof pt.s === 'number' && Number.isFinite(pt.s),
    );

  const svgWidth = 360;
  const svgHeight = 148;
  const padLeft = 36;
  const padRight = 14;
  const padTop = 14;
  const padBottom = 26;
  const plotW = svgWidth - padLeft - padRight;
  const plotH = svgHeight - padTop - padBottom;
  const maxChartH = Math.max(168, ...csPoints.map((p) => p.h));
  const xForH = (h: number) => padLeft + (h / maxChartH) * plotW;
  const yForProb = (p: number) => padTop + (1 - Math.max(0, Math.min(1, p))) * plotH;

  const csPathD =
    csPoints.length > 0
      ? [
          `M ${xForH(0).toFixed(1)} ${yForProb(1).toFixed(1)}`,
          ...csPoints.map(
            (pt) => `L ${xForH(pt.h).toFixed(1)} ${yForProb(pt.s).toFixed(1)}`,
          ),
        ].join(' ')
      : '';

  const intervalsMap = preview.uncertainty_intervals ?? {};
  const iqrInterval = intervalsMap['p25-p75'];
  const p80Interval = intervalsMap['p10-p90'];
  const csQuantiles = preview.cause_specific_quantiles;
  const obsQuantiles = preview.observable_cif_quantiles;
  const cautionCodes = preview.caution_codes ?? [];
  const reasonCodes = preview.reason_codes ?? [];
  const intervalSuppressionReasons =
    preview.model_ownership.interval_suppression_reasons ?? [];

  return (
    <section
      aria-label="Authorized Synthetic Research Prediction Preview"
      className="space-y-4 rounded-[4px] border border-[var(--cipher-warning)]/45 bg-[var(--cipher-surface)] p-4 shadow-sm"
    >
      {/* Prominent Non-Operational Research Banner */}
      <div className="flex flex-col gap-3 border-b border-[var(--cipher-border)] pb-3 sm:flex-row sm:items-start sm:justify-between">
        <div className="space-y-1.5">
          <div className="flex flex-wrap items-center gap-2">
            <span className="inline-flex items-center gap-1 rounded-[2px] border border-[var(--cipher-warning)]/45 bg-[var(--cipher-warning-subtle)] px-2 py-0.5 text-[11px] font-semibold uppercase tracking-wide text-[var(--cipher-warning)]">
              <FlaskConical className="h-3 w-3" aria-hidden="true" />
              Synthetic Research Preview
            </span>
            <span
              className={cn(
                'inline-flex items-center rounded-[2px] border px-2 py-0.5 text-[11px] font-semibold uppercase tracking-wide',
                availabilityBadgeClass(preview.availability_status),
              )}
            >
              {preview.availability_status}
            </span>
            <span className="inline-flex items-center rounded-[2px] border border-[var(--cipher-border)] bg-[var(--cipher-surface-elevated)] px-2 py-0.5 font-mono text-[11px] text-[var(--cipher-text-secondary)]">
              Mode: {preview.prediction_mode}
            </span>
          </div>
          <p className="text-xs font-medium text-[var(--cipher-warning)]">
            {preview.experimental_disclaimer}
          </p>
          <p className="text-[11px] text-[var(--cipher-text-secondary)]">
            {preview.estimand_notice}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-1.5">
          {(['auto', 'intake', 'checkpoint'] as const).map((m) => (
            <Button
              key={m}
              type="button"
              size="sm"
              variant={requestedMode === m ? 'primary' : 'outline'}
              onClick={() => {
                onChangeMode(m);
              }}
              aria-pressed={requestedMode === m}
              className="h-7 px-2.5 text-[11px] capitalize"
            >
              {m === 'auto' ? 'Auto' : m}
            </Button>
          ))}
          <Button
            type="button"
            size="sm"
            variant="ghost"
            onClick={onRetry}
            aria-label="Refresh synthetic research preview"
            className="h-7 px-2 text-[11px]"
          >
            <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
          </Button>
        </div>
      </div>

      {/* Mode/Policy Unavailable Banner */}
      {isUnavailable ? (
        <EmptyState
          title="Research preview abstained for this case observation"
          description={`Structured abstention reason(s): ${(preview.reason_codes ?? []).join(', ') || 'GATE_UNAVAILABLE'}. Statutory SLA breach prediction remains UNIMPLEMENTED.`}
        />
      ) : (
        <>
          {/* Horizon Selector */}
          <div className="space-y-1.5">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="text-xs font-semibold text-[var(--cipher-text-primary)]">
                Supported Follow-Up Horizon Selector
              </span>
              <span className="font-mono text-[11px] text-[var(--cipher-text-secondary)]">
                Max validated ceiling:{' '}
                {typeof preview.max_supported_horizon_hours === 'number'
                  ? `${preview.max_supported_horizon_hours.toFixed(1)}h`
                  : 'None'}
              </span>
            </div>
            <div
              className="flex flex-wrap gap-1.5"
              role="group"
              aria-label="Forecast horizon"
            >
              {ALL_HORIZONS.map((h) => {
                const isSupported = supportedHorizons.includes(h);
                const isSelected = activeHorizon === h;
                return (
                  <button
                    key={h}
                    type="button"
                    disabled={!isSupported}
                    aria-pressed={isSelected}
                    onClick={() => {
                      setSelectedHorizonState(h);
                    }}
                    className={cn(
                      'rounded-[3px] border px-2.5 py-1 text-xs font-medium transition-colors',
                      isSupported
                        ? isSelected
                          ? 'border-[var(--cipher-accent)] bg-[var(--cipher-accent)] text-[var(--cipher-text-inverse)]'
                          : 'border-[var(--cipher-border-strong)] bg-[var(--cipher-surface-elevated)] text-[var(--cipher-text-primary)] hover:bg-[var(--cipher-surface-hover)]'
                        : 'cursor-not-allowed border-dashed border-[var(--cipher-border)] bg-[var(--cipher-bg)] text-[var(--cipher-text-muted)]',
                    )}
                  >
                    {horizonLabel(h)}
                    {!isSupported ? ' · Unsupported' : ''}
                  </button>
                );
              })}
            </div>
          </div>

          {/* Primary Charts: (B) Counterfactual Survival vs (C/D) Observable Competing-Risk CIF */}
          <ContentGrid columns={2}>
            <ChartContainer
              title="Counterfactual Cause-Specific Survival S(t|X)"
              description="Probability case remains unresolved by horizon t if competing exits did not occur (distinct from observable closure)."
              accessibleDescription={`Counterfactual survival S(t|X) at ${String(activeHorizon)} hours is ${formatPct(sSurvivalAtH)}.`}
              legend={[
                {
                  label: 'Counterfactual S(t|X)',
                  colorToken: chartTokens.series[1],
                  value: formatPct(sSurvivalAtH),
                },
                {
                  label: 'Event-Free S_all(t|X)',
                  colorToken: 'var(--cipher-text-muted)',
                  value: formatPct(sAllAtH),
                },
              ]}
              isEmpty={csPoints.length === 0}
              emptyMessage="No calibrated cause-specific survival curve points available."
            >
              <div className="space-y-2">
                <svg
                  viewBox={`0 0 ${String(svgWidth)} ${String(svgHeight)}`}
                  className="h-auto w-full"
                  role="img"
                  aria-label="Counterfactual cause-specific survival curve chart"
                >
                  <title>Counterfactual Cause-Specific Survival S(t|X)</title>
                  <desc>
                    Survival trajectory from 0 hours up to maximum validated horizon
                    showing selected horizon {activeHorizon}h.
                  </desc>
                  {[0, 0.5, 1].map((tick) => {
                    const y = yForProb(tick);
                    return (
                      <g key={tick}>
                        <line
                          x1={padLeft}
                          y1={y}
                          x2={svgWidth - padRight}
                          y2={y}
                          stroke="var(--cipher-chart-grid)"
                          strokeWidth="1"
                        />
                        <text
                          x={padLeft - 5}
                          y={y + 3}
                          textAnchor="end"
                          fontSize="9"
                          fill="var(--cipher-chart-axis)"
                        >
                          {Math.round(tick * 100)}%
                        </text>
                      </g>
                    );
                  })}
                  <line
                    x1={xForH(activeHorizon)}
                    y1={padTop}
                    x2={xForH(activeHorizon)}
                    y2={svgHeight - padBottom}
                    stroke="var(--cipher-warning)"
                    strokeDasharray="3 2"
                    strokeWidth="1"
                  />
                  {csPathD ? (
                    <path
                      d={csPathD}
                      fill="none"
                      stroke={chartTokens.series[1]}
                      strokeWidth="2.2"
                    />
                  ) : null}
                  {csPoints.map((pt) => (
                    <g key={pt.h}>
                      <circle
                        cx={xForH(pt.h)}
                        cy={yForProb(pt.s)}
                        r={pt.h === activeHorizon ? 4.5 : 3}
                        fill={
                          pt.h === activeHorizon
                            ? 'var(--cipher-warning)'
                            : chartTokens.series[1]
                        }
                      />
                      <text
                        x={xForH(pt.h)}
                        y={svgHeight - 8}
                        textAnchor="middle"
                        fontSize="9"
                        fill="var(--cipher-chart-axis)"
                      >
                        {pt.h}h
                      </text>
                    </g>
                  ))}
                </svg>
                <div className="flex flex-wrap items-center justify-between gap-2 rounded-[3px] border border-[var(--cipher-border)] bg-[var(--cipher-surface-elevated)] px-2.5 py-1.5 text-xs">
                  <span>
                    At <strong>{activeHorizon}h</strong> counterfactual survival S(t|X):
                  </span>
                  <span className="font-mono font-semibold text-[var(--cipher-text-primary)]">
                    {formatPct(sSurvivalAtH)}
                  </span>
                </div>
              </div>
            </ChartContainer>

            <ChartContainer
              title={
                isFallbackOnly
                  ? 'Synthetic Aalen-Johansen Fallback Incidence'
                  : 'Observable Competing-Risk Breakdown (CIF + S_all)'
              }
              description={
                isFallbackOnly
                  ? 'Empirical synthetic training-stratum Aalen-Johansen substantive CIF due to missing prior support.'
                  : 'Mutually exclusive observable outcome probabilities plus remaining event-free S_all(t|X).'
              }
              accessibleDescription={`Observable outcome decomposition at ${String(activeHorizon)} hours.`}
              legend={cifComponents
                .filter((c) => typeof c.value === 'number')
                .map((c) => ({
                  label: c.label,
                  colorToken: c.color,
                  value: formatPct(c.value),
                }))}
              isEmpty={cifComponents.every((c) => c.value === null)}
              emptyMessage="Observable competing-risk CIF values unavailable for this horizon."
            >
              <div className="space-y-2.5">
                {hasCompetingSum ? (
                  <svg
                    viewBox="0 0 360 34"
                    className="h-auto w-full"
                    role="img"
                    aria-label="Stacked competing risks conservation bar"
                  >
                    <title>Observable Outcome Probability Decomposition</title>
                    <desc>
                      Mutually exclusive outcome probabilities at {activeHorizon} hours
                      summing to 100 percent.
                    </desc>
                    {(() => {
                      let accX = 0;
                      return cifComponents.map((comp) => {
                        const width = (comp.value ?? 0) * 360;
                        const x = accX;
                        accX += width;
                        return (
                          <rect
                            key={comp.key}
                            x={x}
                            y={4}
                            width={Math.max(width, 0)}
                            height={24}
                            fill={comp.color}
                          />
                        );
                      });
                    })()}
                  </svg>
                ) : null}
                <div className="space-y-1.5">
                  {cifComponents
                    .filter((c) => c.value !== null)
                    .map((c) => (
                      <div
                        key={c.key}
                        className="flex items-center justify-between gap-2 text-xs"
                      >
                        <span className="flex items-center gap-1.5 text-[var(--cipher-text-secondary)]">
                          <span
                            className="inline-block h-2.5 w-2.5 shrink-0 rounded-[2px]"
                            style={{ backgroundColor: c.color }}
                            aria-hidden="true"
                          />
                          {c.label}
                        </span>
                        <span className="font-mono font-semibold tabular-nums text-[var(--cipher-text-primary)]">
                          {formatPct(c.value)}
                        </span>
                      </div>
                    ))}
                  {typeof rawTotalSum === 'number' ? (
                    <div className="flex items-center justify-between border-t border-[var(--cipher-border)] pt-1.5 text-[11px] font-medium text-[var(--cipher-text-secondary)]">
                      <span>Probability Conservation Sum (F_k + S_all)</span>
                      <span className="font-mono text-[var(--cipher-success)]">
                        {(rawTotalSum * 100).toFixed(2)}%
                      </span>
                    </div>
                  ) : null}
                </div>
              </div>
            </ChartContainer>
          </ContentGrid>

          {/* Separated Quantiles & Uncertainty Intervals (Section F/G) */}
          <ContentGrid columns={2}>
            <Card className="border-[var(--cipher-border)] bg-[var(--cipher-surface)]">
              <CardHeader className="pb-2">
                <CardTitle className="flex items-center gap-1.5 text-sm">
                  <Clock
                    className="h-4 w-4 text-[var(--cipher-info)]"
                    aria-hidden="true"
                  />
                  Cause-Specific Survival Quantiles &amp; CQR Intervals
                </CardTitle>
                <CardDescription className="text-xs">
                  Counterfactual duration distribution bounded inside validated domain
                  &amp; landmark horizons (NOT observable closure duration).
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-2.5 text-xs">
                {csQuantiles && csQuantiles.available ? (
                  <>
                    <div className="grid grid-cols-5 gap-1.5 text-center">
                      {(
                        [
                          ['p10', csQuantiles.p10_hours],
                          ['p25', csQuantiles.p25_hours],
                          ['p50', csQuantiles.p50_hours],
                          ['p75', csQuantiles.p75_hours],
                          ['p90', csQuantiles.p90_hours],
                        ] as const
                      ).map(([lbl, val]) => (
                        <div
                          key={lbl}
                          className="rounded-[3px] border border-[var(--cipher-border)] bg-[var(--cipher-bg)] p-1.5"
                        >
                          <div className="text-[10px] font-semibold uppercase text-[var(--cipher-text-secondary)]">
                            {lbl}
                          </div>
                          <div className="mt-0.5 font-mono text-[11px] font-semibold text-[var(--cipher-text-primary)]">
                            {typeof val === 'number' ? `${val.toFixed(1)}h` : '—'}
                          </div>
                        </div>
                      ))}
                    </div>
                    <div className="space-y-1 rounded-[3px] border border-[var(--cipher-border)] p-2">
                      {iqrInterval ? (
                        <div className="flex items-center justify-between gap-2">
                          <span>IQR (p25–p75 · 50% nominal):</span>
                          <span className="font-mono font-medium">
                            {iqrInterval.available
                              ? `${formatHours(iqrInterval.lower_hours)} – ${formatHours(iqrInterval.upper_hours)}`
                              : (iqrInterval.unavailable_reason ?? 'Suppressed')}
                          </span>
                        </div>
                      ) : null}
                      {p80Interval ? (
                        <div className="flex items-center justify-between gap-2">
                          <span>Central 80% (p10–p90 · 80% nominal):</span>
                          <span className="font-mono font-medium">
                            {p80Interval.available
                              ? `${formatHours(p80Interval.lower_hours)} – ${formatHours(p80Interval.upper_hours)}`
                              : (p80Interval.unavailable_reason ?? 'Suppressed')}
                          </span>
                        </div>
                      ) : null}
                    </div>
                  </>
                ) : (
                  <div className="flex items-start gap-2 rounded-[3px] border border-[var(--cipher-warning)]/40 bg-[var(--cipher-warning-subtle)] p-2.5 text-xs text-[var(--cipher-text-primary)]">
                    <AlertTriangle
                      className="mt-0.5 h-4 w-4 shrink-0 text-[var(--cipher-warning)]"
                      aria-hidden="true"
                    />
                    <div>
                      <div className="font-semibold text-[var(--cipher-warning)]">
                        Intervals suppressed by policy
                      </div>
                      <div className="mt-0.5 font-mono text-[11px] text-[var(--cipher-text-secondary)] break-all">
                        {csQuantiles?.unavailable_reason ??
                          'QUANTILES_SUPPRESSED_OR_OUT_OF_HORIZON'}
                      </div>
                    </div>
                  </div>
                )}

                <div className="rounded-[3px] border border-[var(--cipher-border)] bg-[var(--cipher-surface-elevated)] p-2 text-[11px] text-[var(--cipher-text-secondary)]">
                  <strong className="text-[var(--cipher-text-primary)]">
                    Coverage caveat:
                  </strong>{' '}
                  {iqrInterval?.coverage_caveat ??
                    'Experimentally assessed using censor-aware methods on synthetic data; formal finite-sample coverage guarantees not established.'}
                </div>

                {obsQuantiles ? (
                  <div className="rounded-[3px] border border-dashed border-[var(--cipher-border-strong)] p-2 text-[11px] text-[var(--cipher-text-secondary)]">
                    <strong className="text-[var(--cipher-text-primary)]">
                      Observable CIF quantiles:
                    </strong>{' '}
                    {obsQuantiles.experimental_notice}
                  </div>
                ) : null}
              </CardContent>
            </Card>

            {/* Governance, Provenance & Applicability Audit (Folded into progressive disclosure) */}
            <details className="rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-border)] bg-[var(--cipher-bg)] p-3 text-xs">
              <summary className="cursor-pointer select-none font-semibold text-[var(--cipher-text-primary)]">
                Research Provenance, Ownership &amp; Technical Diagnostics
              </summary>
              <div className="mt-3 space-y-3">
                <KeyValueList
                  items={[
                    {
                      label: 'Operational Use Authorized',
                      value: 'False (Statutory SLA: UNIMPLEMENTED)',
                      mono: true,
                    },
                    {
                      label: 'Survival Curve Owner',
                      value: preview.model_ownership.survival_curve_owner ?? 'None',
                      mono: true,
                    },
                    {
                      label: 'Competing CIF Owner',
                      value: preview.model_ownership.competing_cif_owner ?? 'None',
                      mono: true,
                    },
                    {
                      label: 'Interval Owner',
                      value: preview.model_ownership.interval_owner ?? 'Suppressed',
                      mono: true,
                    },
                    {
                      label: 'Synthetic Provenance Tag',
                      value: preview.provenance.demo_provenance_tag,
                      mono: true,
                    },
                    {
                      label: 'Fallback / Training Origin',
                      value: preview.provenance.fallback_origin,
                      mono: true,
                    },
                    {
                      label: 'Model / Calibrator Version',
                      value: `${preview.model_version ?? 'N/A'} (${preview.applicability_policy_version ?? 'N/A'})`,
                      mono: true,
                    },
                  ]}
                />

                {cautionCodes.length > 0 || reasonCodes.length > 0 ? (
                  <div className="space-y-1.5 border-t border-[var(--cipher-border)] pt-2">
                    <div className="flex items-center gap-1.5 text-[11px] font-semibold text-[var(--cipher-text-primary)]">
                      <ShieldAlert
                        className="h-3.5 w-3.5 text-[var(--cipher-warning)]"
                        aria-hidden="true"
                      />
                      Applicability &amp; Caution Codes
                    </div>
                    <div className="flex flex-wrap gap-1">
                      {[...new Set([...cautionCodes, ...reasonCodes])].map((code) => (
                        <span
                          key={code}
                          className="rounded-[2px] border border-[var(--cipher-warning)]/40 bg-[var(--cipher-warning-subtle)] px-1.5 py-0.5 font-mono text-[10px] text-[var(--cipher-warning)] break-all"
                        >
                          {code}
                        </span>
                      ))}
                    </div>
                  </div>
                ) : null}

                {intervalSuppressionReasons.length > 0 ? (
                  <div className="space-y-1">
                    <div className="flex items-center gap-1.5 text-[11px] font-semibold text-[var(--cipher-text-primary)]">
                      <Activity
                        className="h-3.5 w-3.5 text-[var(--cipher-text-secondary)]"
                        aria-hidden="true"
                      />
                      Interval Suppression Reasons
                    </div>
                    <div className="flex flex-wrap gap-1">
                      {[...new Set(intervalSuppressionReasons)].map((reason) => (
                        <span
                          key={reason}
                          className="rounded-[2px] border border-[var(--cipher-border-strong)] bg-[var(--cipher-surface-elevated)] px-1.5 py-0.5 font-mono text-[10px] text-[var(--cipher-text-secondary)] break-all"
                        >
                          {reason}
                        </span>
                      ))}
                    </div>
                  </div>
                ) : null}

                <div className="flex items-center gap-1.5 text-[11px] text-[var(--cipher-text-secondary)]">
                  <BarChart3 className="h-3.5 w-3.5" aria-hidden="true" />
                  <span>
                    Observation UTC:{' '}
                    <code className="font-mono">{preview.observation_at}</code>
                  </span>
                </div>
              </div>
            </details>
          </ContentGrid>
        </>
      )}
    </section>
  );
}
