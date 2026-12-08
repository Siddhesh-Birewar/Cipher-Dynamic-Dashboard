import { AlertTriangle, Clock } from 'lucide-react';
import { cn } from '@/shared/utils/cn';
import {
  getSlaPresentation,
  getStatusPresentation,
} from '@/shared/utils/grievance-presentation';
import { formatSlaHours } from '../utils/adminQueueHelpers';
import { AdminPriorityBadge } from './AdminPriorityBadge';

function toneTextClass(tone: string): string {
  switch (tone) {
    case 'critical':
      return 'text-[var(--cipher-critical)]';
    case 'warning':
      return 'text-[var(--cipher-warning)]';
    case 'success':
      return 'text-[var(--cipher-success)]';
    case 'info':
      return 'text-[var(--cipher-info)]';
    default:
      return 'text-[var(--cipher-text-secondary)]';
  }
}

function toneDotClass(tone: string): string {
  switch (tone) {
    case 'critical':
      return 'bg-[var(--cipher-critical)]';
    case 'warning':
      return 'bg-[var(--cipher-warning)]';
    case 'success':
      return 'bg-[var(--cipher-success)]';
    case 'info':
      return 'bg-[var(--cipher-info)]';
    default:
      return 'bg-[var(--cipher-text-muted)]';
  }
}

export function EmergencyRowMarker() {
  return (
    <span className="inline-flex items-center gap-1 text-[11px] font-semibold text-[var(--cipher-critical)]">
      <AlertTriangle className="h-3 w-3 shrink-0" aria-hidden="true" />
      <span>Emergency</span>
    </span>
  );
}

export interface QueueRowStatusSlaProps {
  priority: string | null | undefined;
  status: string;
  slaState: string;
  slaRemainingHours: number;
}

export function QueueRowStatusSla({
  priority,
  status,
  slaState,
  slaRemainingHours,
}: QueueRowStatusSlaProps) {
  const statusMeta = getStatusPresentation(status);
  const slaMeta = getSlaPresentation(slaState);
  const remaining = formatSlaHours(slaRemainingHours, slaState);

  return (
    <div className="space-y-1 text-xs">
      <div className="flex flex-wrap items-center gap-x-2.5 gap-y-1">
        <AdminPriorityBadge priority={priority} />
        <span className="text-[var(--cipher-text-muted)]" aria-hidden="true">
          ·
        </span>
        <span className="inline-flex items-center gap-1.5 font-medium text-[var(--cipher-text-primary)]">
          <span
            className={cn('h-1.5 w-1.5 rounded-full', toneDotClass(statusMeta.tone))}
            aria-hidden="true"
          />
          <span>{statusMeta.shortLabel}</span>
        </span>
      </div>
      <div
        className={cn(
          'inline-flex items-center gap-1 text-[11px] font-medium',
          toneTextClass(slaMeta.tone),
        )}
      >
        <Clock className="h-3 w-3 shrink-0" aria-hidden="true" />
        <span>
          {slaMeta.label}
          {remaining ? ` · ${remaining}` : ''}
        </span>
      </div>
    </div>
  );
}
