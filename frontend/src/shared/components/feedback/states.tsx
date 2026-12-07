import type { ReactNode } from 'react';
import { AlertOctagon, Inbox, RefreshCw, Slash } from 'lucide-react';
import { Button } from '@/shared/components/ui/button';
import { cn } from '@/shared/utils/cn';

export interface EmptyStateProps {
  title: string;
  description: string;
  icon?: ReactNode;
  action?: ReactNode;
  className?: string;
}

export function EmptyState({
  title,
  description,
  icon,
  action,
  className,
}: EmptyStateProps) {
  return (
    <div
      role="status"
      className={cn(
        'flex flex-col items-center justify-center rounded-[var(--cipher-radius-md)] border border-dashed border-[var(--cipher-border-strong)] bg-[var(--cipher-surface)]/50 px-6 py-8 text-center',
        className,
      )}
    >
      <div className="mb-3 flex h-10 w-10 items-center justify-center rounded-[var(--cipher-radius-md)] border border-[var(--cipher-border)] bg-[var(--cipher-surface-elevated)] text-[var(--cipher-text-secondary)]">
        {icon ?? <Inbox className="h-5 w-5" aria-hidden="true" />}
      </div>
      <h3 className="text-sm font-semibold text-[var(--cipher-text-primary)]">{title}</h3>
      <p className="mt-1 max-w-md text-xs text-[var(--cipher-text-secondary)]">
        {description}
      </p>
      {action ? <div className="mt-4">{action}</div> : null}
    </div>
  );
}

export interface LoadingSkeletonProps {
  lines?: number;
  className?: string;
  label?: string;
}

export function LoadingSkeleton({
  lines = 3,
  className,
  label = 'Loading content',
}: LoadingSkeletonProps) {
  return (
    <div
      role="status"
      aria-label={label}
      aria-busy="true"
      className={cn(
        'space-y-2.5 rounded-[var(--cipher-radius-md)] border border-[var(--cipher-border)] bg-[var(--cipher-surface)] p-4',
        className,
      )}
    >
      <span className="sr-only">{label}</span>
      <div className="h-4 w-1/3 rounded-[var(--cipher-radius-xs)] bg-[var(--cipher-surface-elevated)] motion-safe:animate-pulse" />
      {Array.from({ length: lines }).map((_, idx) => (
        <div
          key={idx}
          className={cn(
            'h-3 rounded-[var(--cipher-radius-xs)] bg-[var(--cipher-surface-elevated)] motion-safe:animate-pulse',
            idx === lines - 1 ? 'w-3/4' : 'w-full',
          )}
        />
      ))}
    </div>
  );
}

export interface ErrorStateProps {
  title?: string;
  description: string;
  onRetry?: () => void;
  retryLabel?: string;
  className?: string;
}

export function ErrorState({
  title = 'Unable to load module',
  description,
  onRetry,
  retryLabel = 'Retry',
  className,
}: ErrorStateProps) {
  return (
    <div
      role="alert"
      className={cn(
        'flex flex-col items-start justify-between gap-3 rounded-[var(--cipher-radius-md)] border border-[var(--cipher-critical)]/40 bg-[var(--cipher-critical-subtle)] p-4 sm:flex-row sm:items-center',
        className,
      )}
    >
      <div className="flex items-start gap-3">
        <AlertOctagon
          className="mt-0.5 h-5 w-5 shrink-0 text-[var(--cipher-critical)]"
          aria-hidden="true"
        />
        <div>
          <h3 className="text-sm font-semibold text-[var(--cipher-text-primary)]">
            {title}
          </h3>
          <p className="mt-0.5 text-xs text-[var(--cipher-text-secondary)]">
            {description}
          </p>
        </div>
      </div>
      {onRetry ? (
        <Button variant="secondary" size="sm" onClick={onRetry}>
          <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
          {retryLabel}
        </Button>
      ) : null}
    </div>
  );
}

export interface UnavailableStateProps {
  title: string;
  reason: string;
  badgeText?: string;
  className?: string;
}

export function UnavailableState({
  title,
  reason,
  badgeText = 'Unavailable',
  className,
}: UnavailableStateProps) {
  return (
    <div
      role="status"
      aria-label={`${title}: ${badgeText}`}
      className={cn(
        'rounded-[var(--cipher-radius-md)] border border-[var(--cipher-border)] bg-[var(--cipher-surface)] p-4',
        className,
      )}
    >
      <div className="flex items-center justify-between gap-2">
        <div className="flex items-center gap-2 text-sm font-semibold text-[var(--cipher-text-primary)]">
          <Slash
            className="h-4 w-4 text-[var(--cipher-text-secondary)]"
            aria-hidden="true"
          />
          <span>{title}</span>
        </div>
        <span className="inline-flex items-center rounded-[var(--cipher-radius-xs)] border border-[var(--cipher-border-strong)] bg-[var(--cipher-surface-elevated)] px-2 py-0.5 text-[11px] font-medium text-[var(--cipher-text-secondary)]">
          {badgeText}
        </span>
      </div>
      <p className="mt-2 break-words text-xs text-[var(--cipher-text-secondary)] [overflow-wrap:anywhere]">
        {reason}
      </p>
    </div>
  );
}
