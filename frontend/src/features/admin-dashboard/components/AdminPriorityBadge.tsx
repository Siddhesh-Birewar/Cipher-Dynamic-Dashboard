import { AlertTriangle, ChevronDown, ChevronUp, Flame, HelpCircle } from 'lucide-react';
import { cn } from '@/shared/utils/cn';

interface PriorityDisplayMeta {
  label: string;
  shortLabel: string;
  toneClass: string;
  icon: 'flame' | 'alert-triangle' | 'chevron-up' | 'chevron-down' | 'help-circle';
  isFallback: boolean;
}

const ADMIN_PRIORITY_META: Record<string, PriorityDisplayMeta> = {
  P1: {
    label: 'P1 · Critical',
    shortLabel: 'P1 · Critical',
    toneClass:
      'border-[var(--cipher-critical)]/45 bg-[var(--cipher-critical-subtle)] text-[var(--cipher-critical)]',
    icon: 'flame',
    isFallback: false,
  },
  CRITICAL: {
    label: 'P1 · Critical',
    shortLabel: 'P1 · Critical',
    toneClass:
      'border-[var(--cipher-critical)]/45 bg-[var(--cipher-critical-subtle)] text-[var(--cipher-critical)]',
    icon: 'flame',
    isFallback: false,
  },
  P2: {
    label: 'P2 · High',
    shortLabel: 'P2 · High',
    toneClass:
      'border-[var(--cipher-warning)]/40 bg-[var(--cipher-warning-subtle)] text-[var(--cipher-warning)]',
    icon: 'alert-triangle',
    isFallback: false,
  },
  HIGH: {
    label: 'P2 · High',
    shortLabel: 'P2 · High',
    toneClass:
      'border-[var(--cipher-warning)]/40 bg-[var(--cipher-warning-subtle)] text-[var(--cipher-warning)]',
    icon: 'alert-triangle',
    isFallback: false,
  },
  P3: {
    label: 'P3 · Medium',
    shortLabel: 'P3 · Medium',
    toneClass:
      'border-[var(--cipher-info)]/40 bg-[var(--cipher-info-subtle)] text-[var(--cipher-info)]',
    icon: 'chevron-up',
    isFallback: false,
  },
  MEDIUM: {
    label: 'P3 · Medium',
    shortLabel: 'P3 · Medium',
    toneClass:
      'border-[var(--cipher-info)]/40 bg-[var(--cipher-info-subtle)] text-[var(--cipher-info)]',
    icon: 'chevron-up',
    isFallback: false,
  },
  P4: {
    label: 'P4 · Low',
    shortLabel: 'P4 · Low',
    toneClass:
      'border-[var(--cipher-border-strong)] bg-[var(--cipher-surface-elevated)] text-[var(--cipher-text-secondary)]',
    icon: 'chevron-down',
    isFallback: false,
  },
  LOW: {
    label: 'P4 · Low',
    shortLabel: 'P4 · Low',
    toneClass:
      'border-[var(--cipher-border-strong)] bg-[var(--cipher-surface-elevated)] text-[var(--cipher-text-secondary)]',
    icon: 'chevron-down',
    isFallback: false,
  },
};

function renderPriorityIcon(icon: PriorityDisplayMeta['icon']) {
  switch (icon) {
    case 'flame':
      return <Flame className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />;
    case 'alert-triangle':
      return <AlertTriangle className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />;
    case 'chevron-up':
      return <ChevronUp className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />;
    case 'chevron-down':
      return <ChevronDown className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />;
    case 'help-circle':
      return <HelpCircle className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />;
  }
}

export interface AdminPriorityBadgeProps {
  priority: string | null | undefined;
  className?: string;
}

export function AdminPriorityBadge({ priority, className }: AdminPriorityBadgeProps) {
  const normalized = (priority ?? '').trim().toUpperCase();
  const meta: PriorityDisplayMeta = ADMIN_PRIORITY_META[normalized] ?? {
    label: normalized || 'Unspecified',
    shortLabel: normalized || 'Unspecified',
    toneClass:
      'border-[var(--cipher-border-strong)] bg-[var(--cipher-surface-elevated)] text-[var(--cipher-text-secondary)]',
    icon: 'help-circle',
    isFallback: true,
  };

  return (
    <span
      role="status"
      aria-label={`Priority: ${meta.label}`}
      data-fallback={meta.isFallback ? 'true' : 'false'}
      className={cn(
        'inline-flex items-center gap-1.5 rounded-[var(--cipher-radius-xs)] border px-2 py-0.5 text-xs font-medium whitespace-nowrap',
        meta.toneClass,
        className,
      )}
    >
      {renderPriorityIcon(meta.icon)}
      <span>{meta.shortLabel}</span>
    </span>
  );
}
