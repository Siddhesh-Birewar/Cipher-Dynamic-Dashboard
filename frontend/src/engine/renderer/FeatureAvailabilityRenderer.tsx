import { InformationCard } from '@/shared/components/data-display';

export interface FeatureAvailabilityRendererProps {
  features: Record<string, boolean>;
  sensitivityRestrictions?: string[];
  isFallback?: boolean;
  fallbackReason?: string | null;
}

export function FeatureAvailabilityRenderer({
  features,
  sensitivityRestrictions = [],
  isFallback = false,
  fallbackReason = null,
}: FeatureAvailabilityRendererProps) {
  return (
    <InformationCard
      title="Configuration Capabilities & Safeguards"
      description="Resolved server-side from frozen taxonomy, feature flags, and caller permissions."
    >
      {isFallback && fallbackReason ? (
        <div
          role="note"
          className="mb-3 rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-warning)]/45 bg-[var(--cipher-warning-subtle)] p-2.5 text-xs text-[var(--cipher-text-primary)]"
        >
          <strong>Fallback Configuration Active:</strong> {fallbackReason}
        </div>
      ) : null}

      <div className="flex flex-wrap gap-2">
        {Object.entries(features).map(([featureKey, enabled]) => (
          <span
            key={featureKey}
            className={
              enabled
                ? 'rounded-[var(--cipher-radius-xs)] border border-[var(--cipher-success)]/40 bg-[var(--cipher-success-subtle)] px-2 py-0.5 text-xs text-[var(--cipher-success)]'
                : 'rounded-[var(--cipher-radius-xs)] border border-[var(--cipher-border)] bg-[var(--cipher-surface-elevated)] px-2 py-0.5 text-xs text-[var(--cipher-text-secondary)]'
            }
          >
            {featureKey}: {enabled ? 'Enabled' : 'Disabled / Unavailable'}
          </span>
        ))}
      </div>

      {sensitivityRestrictions.length > 0 ? (
        <div className="mt-3 flex flex-wrap gap-1.5">
          {sensitivityRestrictions.map((tag) => (
            <span
              key={tag}
              className="rounded-[var(--cipher-radius-xs)] border border-[var(--cipher-critical)]/40 bg-[var(--cipher-critical-subtle)] px-1.5 py-0.5 font-mono text-[10px] font-semibold text-[var(--cipher-critical)]"
            >
              {tag}
            </span>
          ))}
        </div>
      ) : null}
    </InformationCard>
  );
}
