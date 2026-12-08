import type { ReactNode } from 'react';
import {
  AlertTriangle,
  Archive,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  CircleDot,
  Clock,
  Eye,
  Flame,
  Globe,
  HelpCircle,
  Info,
  Layers,
  Lock,
  Minus,
  RotateCcw,
  Shield,
  ShieldAlert,
  Slash,
  UserCheck,
} from 'lucide-react';
import type {
  DomainId,
  PredictionAvailability,
  PriorityLevel,
  SemanticTone,
  SeverityLevel,
  SlaState,
} from '@/shared/types/grievance';
import { cn } from '@/shared/utils/cn';
import {
  getDomainPresentation,
  getPredictionAvailabilityPresentation,
  getPriorityPresentation,
  getSeverityPresentation,
  getSlaPresentation,
  getStatusPresentation,
  type IndicatorIconKey,
  type PresentationMeta,
} from '@/shared/utils/grievance-presentation';

const TONE_CLASSES: Record<SemanticTone, string> = {
  neutral:
    'border-[var(--cipher-border-strong)] bg-[var(--cipher-surface-elevated)] text-[var(--cipher-text-secondary)]',
  info: 'border-[var(--cipher-info)]/40 bg-[var(--cipher-info-subtle)] text-[var(--cipher-info)]',
  success:
    'border-[var(--cipher-success)]/40 bg-[var(--cipher-success-subtle)] text-[var(--cipher-success)]',
  warning:
    'border-[var(--cipher-warning)]/40 bg-[var(--cipher-warning-subtle)] text-[var(--cipher-warning)]',
  critical:
    'border-[var(--cipher-critical)]/45 bg-[var(--cipher-critical-subtle)] text-[var(--cipher-critical)]',
  accent:
    'border-[var(--cipher-accent)]/45 bg-[var(--cipher-accent-subtle)] text-[var(--cipher-accent)]',
};

const ICON_MAP: Record<IndicatorIconKey, typeof Info> = {
  'circle-dot': CircleDot,
  clock: Clock,
  eye: Eye,
  'help-circle': HelpCircle,
  'user-check': UserCheck,
  'alert-triangle': AlertTriangle,
  'check-circle': CheckCircle2,
  'rotate-ccw': RotateCcw,
  archive: Archive,
  'shield-alert': ShieldAlert,
  'chevron-up': ChevronUp,
  minus: Minus,
  'chevron-down': ChevronDown,
  flame: Flame,
  globe: Globe,
  shield: Shield,
  lock: Lock,
  layers: Layers,
  slash: Slash,
  info: Info,
};

function IndicatorIcon({
  icon,
  className,
}: {
  icon: IndicatorIconKey;
  className?: string;
}) {
  const IconComp = ICON_MAP[icon];
  return (
    <IconComp className={cn('h-3.5 w-3.5 shrink-0', className)} aria-hidden="true" />
  );
}

interface SemanticBadgeProps {
  meta: PresentationMeta;
  compact?: boolean;
  suffix?: ReactNode;
  className?: string;
}

function SemanticBadge({ meta, compact = false, suffix, className }: SemanticBadgeProps) {
  return (
    <span
      role="status"
      aria-label={meta.ariaLabel}
      data-fallback={meta.isFallback ? 'true' : 'false'}
      className={cn(
        'inline-flex items-center gap-1.5 rounded-[var(--cipher-radius-xs)] border px-2 py-0.5 text-xs font-medium whitespace-nowrap',
        TONE_CLASSES[meta.tone],
        className,
      )}
    >
      <IndicatorIcon icon={meta.icon} />
      <span>{compact ? meta.shortLabel : meta.label}</span>
      {suffix}
    </span>
  );
}

export function PriorityBadge({
  priority,
  compact = true,
  className,
}: {
  priority: PriorityLevel | null | undefined;
  compact?: boolean;
  className?: string;
}) {
  return (
    <SemanticBadge
      meta={getPriorityPresentation(priority)}
      compact={compact}
      className={className}
    />
  );
}

export function SeverityBadge({
  severity,
  compact = true,
  className,
}: {
  severity: SeverityLevel | null | undefined;
  compact?: boolean;
  className?: string;
}) {
  return (
    <SemanticBadge
      meta={getSeverityPresentation(severity)}
      compact={compact}
      className={className}
    />
  );
}

export function StatusBadge({
  status,
  compact = false,
  className,
}: {
  status: string | null | undefined;
  compact?: boolean;
  className?: string;
}) {
  return (
    <SemanticBadge
      meta={getStatusPresentation(status)}
      compact={compact}
      className={className}
    />
  );
}

export function DomainBadge({
  domain,
  subdomain,
  compact = true,
  className,
}: {
  domain: DomainId | null | undefined;
  subdomain?: string;
  compact?: boolean;
  className?: string;
}) {
  const meta = getDomainPresentation(domain);
  return (
    <SemanticBadge
      meta={meta}
      compact={compact}
      suffix={
        subdomain ? (
          <span className="text-[var(--cipher-text-secondary)]">· {subdomain}</span>
        ) : undefined
      }
      className={className}
    />
  );
}

export function EmergencyIndicator({
  active = true,
  label = 'Emergency',
  showStandard = true,
  className,
}: {
  active?: boolean;
  label?: string;
  showStandard?: boolean;
  className?: string;
}) {
  if (!active) {
    if (!showStandard) {
      return null;
    }
    return (
      <span
        aria-label="Emergency status: Standard"
        className={cn(
          'inline-flex items-center gap-1 rounded-[var(--cipher-radius-xs)] border border-[var(--cipher-border)] bg-[var(--cipher-surface-elevated)] px-2 py-0.5 text-xs font-medium text-[var(--cipher-text-secondary)]',
          className,
        )}
      >
        <Minus className="h-3 w-3" aria-hidden="true" />
        <span>Standard</span>
      </span>
    );
  }
  return (
    <span
      role="status"
      aria-label={`Emergency alert: ${label}`}
      className={cn(
        'inline-flex items-center gap-1.5 rounded-[var(--cipher-radius-xs)] border border-[var(--cipher-critical)]/60 bg-[var(--cipher-critical-subtle)] px-2 py-0.5 text-xs font-semibold text-[var(--cipher-critical)]',
        className,
      )}
    >
      <AlertTriangle className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
      <span>{label}</span>
    </span>
  );
}

export function SLAIndicator({
  state,
  remainingLabel,
  className,
}: {
  state: SlaState | null | undefined;
  remainingLabel?: string;
  className?: string;
}) {
  const meta = getSlaPresentation(state);
  const trimmed = remainingLabel?.trim() ?? '';
  const duplicatesState =
    trimmed.length > 0 && trimmed.toLowerCase().startsWith(meta.shortLabel.toLowerCase());
  const normalizedSuffix = duplicatesState
    ? trimmed
        .slice(meta.shortLabel.length)
        .replace(/^[\s·:-]+/, '')
        .trim()
    : trimmed;

  return (
    <SemanticBadge
      meta={meta}
      compact
      suffix={
        normalizedSuffix ? (
          <span className="tabular-nums opacity-90">· {normalizedSuffix}</span>
        ) : undefined
      }
      className={className}
    />
  );
}

export function PredictionAvailabilityIndicator({
  availability,
  isDemo = false,
  className,
}: {
  availability: PredictionAvailability | null | undefined;
  isDemo?: boolean;
  className?: string;
}) {
  return (
    <SemanticBadge
      meta={getPredictionAvailabilityPresentation(availability)}
      compact={false}
      suffix={
        isDemo ? (
          <span className="rounded-[2px] border border-current/40 px-1 text-[10px] uppercase">
            Demo
          </span>
        ) : undefined
      }
      className={className}
    />
  );
}

export function ConfidenceIndicator({
  score,
  label = 'AI Confidence (Advisory)',
  className,
}: {
  score: number | null | undefined;
  label?: string;
  className?: string;
}) {
  if (score === null || score === undefined || Number.isNaN(score)) {
    return (
      <span
        className={cn(
          'inline-flex items-center gap-1.5 rounded-[var(--cipher-radius-xs)] border border-[var(--cipher-border)] bg-[var(--cipher-surface-elevated)] px-2 py-0.5 text-xs text-[var(--cipher-text-secondary)]',
          className,
        )}
      >
        <Slash className="h-3 w-3" aria-hidden="true" />
        <span>{label}: Unavailable</span>
      </span>
    );
  }
  const pct = Math.max(0, Math.min(100, Math.round(score <= 1 ? score * 100 : score)));
  const tone: SemanticTone = pct >= 80 ? 'info' : pct >= 55 ? 'warning' : 'neutral';
  return (
    <span
      role="status"
      aria-label={`${label}: ${String(pct)}%`}
      className={cn(
        'inline-flex items-center gap-1.5 rounded-[var(--cipher-radius-xs)] border px-2 py-0.5 text-xs font-medium tabular-nums',
        TONE_CLASSES[tone],
        className,
      )}
    >
      <Info className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
      <span>
        {label}: {pct}%
      </span>
    </span>
  );
}
