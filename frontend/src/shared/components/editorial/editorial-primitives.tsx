import type { ComponentPropsWithoutRef, ReactNode } from 'react';
import { AlertTriangle, RefreshCw, X } from 'lucide-react';
import { Dialog as RadixDialog } from 'radix-ui';
import { ApiClientError } from '@/shared/api/errors';
import { Button } from '@/shared/components/ui/button';
import { cn } from '@/shared/utils/cn';

export function EditorialSection({
  eyebrow,
  title,
  description,
  actions,
  children,
  className,
}: {
  eyebrow?: string;
  title?: string;
  description?: string;
  actions?: ReactNode;
  children: ReactNode;
  className?: string;
}) {
  return (
    <section className={cn('cipher-editorial-section', className)}>
      {eyebrow || title || description || actions ? (
        <div className="mb-3 flex flex-wrap items-start justify-between gap-2">
          <div className="min-w-0 space-y-0.5">
            {eyebrow ? (
              <p className="text-[11px] font-semibold uppercase tracking-[0.08em] text-[var(--cipher-text-muted)]">
                {eyebrow}
              </p>
            ) : null}
            {title ? (
              <h2 className="text-base font-semibold tracking-tight text-[var(--cipher-text-primary)]">
                {title}
              </h2>
            ) : null}
            {description ? (
              <p className="text-xs text-[var(--cipher-text-secondary)]">{description}</p>
            ) : null}
          </div>
          {actions ? (
            <div className="flex shrink-0 flex-wrap items-center gap-2">{actions}</div>
          ) : null}
        </div>
      ) : null}
      {children}
    </section>
  );
}

export function EditorialLine({
  label,
  value,
  meta,
  className,
}: {
  label: ReactNode;
  value: ReactNode;
  meta?: ReactNode;
  className?: string;
}) {
  return (
    <div className={cn('cipher-editorial-line', className)}>
      <div className="min-w-0 text-xs font-medium text-[var(--cipher-text-secondary)]">
        {label}
      </div>
      <div className="flex min-w-0 flex-wrap items-center justify-end gap-2 text-right text-sm text-[var(--cipher-text-primary)]">
        <span>{value}</span>
        {meta ? (
          <span className="text-xs text-[var(--cipher-text-muted)]">{meta}</span>
        ) : null}
      </div>
    </div>
  );
}

export interface EditorialFactItem {
  label: string;
  value: ReactNode;
  hint?: string;
  tone?: 'default' | 'critical' | 'warning' | 'success' | 'brass';
}

const FACT_TONE_CLASS: Record<NonNullable<EditorialFactItem['tone']>, string> = {
  default: 'text-[var(--cipher-text-primary)]',
  critical: 'text-[var(--cipher-critical-text)]',
  warning: 'text-[var(--cipher-notice-text)]',
  success: 'text-[var(--cipher-success)]',
  brass: 'text-[var(--cipher-brass-link)]',
};

export function EditorialFacts({
  items,
  columns = 4,
  className,
}: {
  items: EditorialFactItem[];
  columns?: 2 | 3 | 4;
  className?: string;
}) {
  const colClass =
    columns === 2
      ? 'grid-cols-1 sm:grid-cols-2'
      : columns === 3
        ? 'grid-cols-1 sm:grid-cols-3'
        : 'grid-cols-2 lg:grid-cols-4';
  return (
    <dl className={cn('grid gap-x-6 gap-y-4', colClass, className)}>
      {items.map((item) => (
        <div key={item.label} className="min-w-0 space-y-1">
          <dt className="text-[11px] font-semibold uppercase tracking-[0.07em] text-[var(--cipher-text-muted)]">
            {item.label}
          </dt>
          <dd
            className={cn(
              'tabular-nums text-[26px] leading-tight font-semibold tracking-tight',
              FACT_TONE_CLASS[item.tone ?? 'default'],
            )}
          >
            {item.value}
          </dd>
          {item.hint ? (
            <dd className="text-xs text-[var(--cipher-text-secondary)]">{item.hint}</dd>
          ) : null}
        </div>
      ))}
    </dl>
  );
}

export type EditorialNoticeTone = 'brass' | 'info' | 'warning' | 'critical' | 'success';

const NOTICE_TONE_CLASS: Record<EditorialNoticeTone, string> = {
  brass:
    'bg-[var(--cipher-notice-bg)] border-[var(--cipher-notice-border)] text-[var(--cipher-notice-text)]',
  info: 'bg-[var(--cipher-info-subtle)] border-[var(--cipher-info)]/30 text-[var(--cipher-info)]',
  warning:
    'bg-[var(--cipher-notice-bg)] border-[var(--cipher-notice-border)] text-[var(--cipher-notice-text)]',
  critical:
    'bg-[var(--cipher-critical-bg)] border-[var(--cipher-critical)]/30 text-[var(--cipher-critical-text)]',
  success:
    'bg-[var(--cipher-success-bg)] border-[var(--cipher-success-border)] text-[var(--cipher-success)]',
};

export function EditorialNotice({
  tone = 'brass',
  title,
  children,
  actions,
  className,
}: {
  tone?: EditorialNoticeTone;
  title?: string;
  children: ReactNode;
  actions?: ReactNode;
  className?: string;
}) {
  return (
    <div
      role={tone === 'critical' ? 'alert' : 'status'}
      className={cn(
        'flex flex-col gap-2 rounded-[var(--cipher-radius-sm)] border px-3.5 py-2.5 text-xs sm:flex-row sm:items-center sm:justify-between',
        NOTICE_TONE_CLASS[tone],
        className,
      )}
    >
      <div className="min-w-0 space-y-0.5">
        {title ? <p className="font-semibold">{title}</p> : null}
        <div>{children}</div>
      </div>
      {actions ? (
        <div className="flex shrink-0 flex-wrap items-center gap-2">{actions}</div>
      ) : null}
    </div>
  );
}

export interface EditorialDrawerProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  title: string;
  description?: string;
  children: ReactNode;
  footer?: ReactNode;
  className?: string;
}

export function EditorialDrawer({
  open,
  onOpenChange,
  title,
  description,
  children,
  footer,
  className,
}: EditorialDrawerProps) {
  return (
    <RadixDialog.Root open={open} onOpenChange={onOpenChange}>
      <RadixDialog.Portal>
        <RadixDialog.Overlay className="fixed inset-0 z-[var(--cipher-z-modal)] bg-[var(--cipher-drawer-backdrop)]" />
        <RadixDialog.Content
          className={cn(
            'fixed inset-y-0 right-0 z-[var(--cipher-z-modal)] flex w-full max-w-[460px] flex-col border-l border-[var(--cipher-editorial-line)] bg-[var(--cipher-surface)] shadow-[var(--cipher-shadow-lg)] focus:outline-none',
            className,
          )}
        >
          <div className="flex items-start justify-between gap-3 border-b border-[var(--cipher-editorial-line)] px-6 py-4">
            <div className="min-w-0 space-y-0.5">
              <RadixDialog.Title className="text-base font-semibold text-[var(--cipher-text-primary)]">
                {title}
              </RadixDialog.Title>
              {description ? (
                <RadixDialog.Description className="text-xs text-[var(--cipher-text-secondary)]">
                  {description}
                </RadixDialog.Description>
              ) : null}
            </div>
            <RadixDialog.Close
              aria-label={`Close ${title}`}
              className="inline-flex h-11 w-11 shrink-0 items-center justify-center rounded-[var(--cipher-radius-sm)] text-[var(--cipher-text-secondary)] hover:bg-[var(--cipher-surface-elevated)] hover:text-[var(--cipher-text-primary)] focus-visible:outline-2 focus-visible:outline-[var(--cipher-focus-ring)]"
            >
              <X className="h-4 w-4" aria-hidden="true" />
            </RadixDialog.Close>
          </div>
          <div className="flex-1 overflow-y-auto px-6 py-5">{children}</div>
          {footer ? (
            <div className="border-t border-[var(--cipher-editorial-line)] bg-[var(--cipher-bg)] px-6 py-3.5">
              {footer}
            </div>
          ) : null}
        </RadixDialog.Content>
      </RadixDialog.Portal>
    </RadixDialog.Root>
  );
}

export function MutationErrorBanner({
  error,
  onRetry,
  onReloadLatest,
  onDismiss,
  className,
}: {
  error: unknown;
  onRetry?: () => void;
  onReloadLatest?: () => void;
  onDismiss?: () => void;
  className?: string;
} & Omit<ComponentPropsWithoutRef<'div'>, 'children'>) {
  if (!error) {
    return null;
  }

  const apiErr = error instanceof ApiClientError ? error : null;
  const isConflict = apiErr?.status === 409;
  const isForbidden = apiErr?.status === 403;
  const message =
    apiErr?.message ||
    (error instanceof Error ? error.message : 'Unable to save the requested update.');

  return (
    <EditorialNotice
      tone={isConflict ? 'warning' : 'critical'}
      title={
        isConflict
          ? 'Record updated elsewhere (version conflict)'
          : isForbidden
            ? 'Action not permitted for current role'
            : 'Update could not be completed'
      }
      className={className}
      actions={
        <>
          {isConflict && onReloadLatest ? (
            <Button size="sm" variant="secondary" onClick={onReloadLatest}>
              <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
              Reload latest
            </Button>
          ) : null}
          {!isConflict && onRetry ? (
            <Button size="sm" variant="secondary" onClick={onRetry}>
              <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
              Retry
            </Button>
          ) : null}
          {onDismiss ? (
            <Button size="sm" variant="ghost" onClick={onDismiss}>
              Dismiss
            </Button>
          ) : null}
        </>
      }
    >
      <div className="flex items-start gap-2">
        <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
        <span>
          {message}
          {apiErr?.requestId ? ` (Request ${apiErr.requestId})` : ''}
        </span>
      </div>
    </EditorialNotice>
  );
}
