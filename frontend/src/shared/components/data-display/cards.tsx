import type { ComponentPropsWithoutRef, ReactNode } from 'react';
import type { SemanticTone } from '@/shared/types/grievance';
import { cn } from '@/shared/utils/cn';

/* === Card === */
export function Card({ className, ...props }: ComponentPropsWithoutRef<'section'>) {
  return (
    <section
      className={cn(
        'rounded-[var(--cipher-radius-md)] border border-[var(--cipher-border)] bg-[var(--cipher-surface)] shadow-[var(--cipher-shadow-sm)]',
        className,
      )}
      {...props}
    />
  );
}

export function CardHeader({ className, ...props }: ComponentPropsWithoutRef<'div'>) {
  return (
    <div
      className={cn(
        'flex flex-wrap items-start justify-between gap-2 border-b border-[var(--cipher-border)] px-4 py-3',
        className,
      )}
      {...props}
    />
  );
}

export function CardTitle({ className, ...props }: ComponentPropsWithoutRef<'h3'>) {
  return (
    <h3
      className={cn('text-sm font-semibold text-[var(--cipher-text-primary)]', className)}
      {...props}
    />
  );
}

export function CardDescription({ className, ...props }: ComponentPropsWithoutRef<'p'>) {
  return (
    <p
      className={cn('mt-0.5 text-xs text-[var(--cipher-text-secondary)]', className)}
      {...props}
    />
  );
}

export function CardContent({ className, ...props }: ComponentPropsWithoutRef<'div'>) {
  return <div className={cn('p-4', className)} {...props} />;
}

export function CardFooter({ className, ...props }: ComponentPropsWithoutRef<'div'>) {
  return (
    <div
      className={cn(
        'flex flex-wrap items-center justify-between gap-2 border-t border-[var(--cipher-border)] px-4 py-2.5 text-xs text-[var(--cipher-text-secondary)]',
        className,
      )}
      {...props}
    />
  );
}

/* === MetricCard === */
const METRIC_TONE_BORDER: Record<SemanticTone, string> = {
  neutral: 'border-l-[var(--cipher-border-strong)]',
  info: 'border-l-[var(--cipher-info)]',
  success: 'border-l-[var(--cipher-success)]',
  warning: 'border-l-[var(--cipher-warning)]',
  critical: 'border-l-[var(--cipher-critical)]',
  accent: 'border-l-[var(--cipher-accent)]',
};

export interface MetricCardProps {
  label: string;
  value: string | number;
  helperText?: string;
  icon?: ReactNode;
  tone?: SemanticTone;
  badge?: ReactNode;
  className?: string;
}

export function MetricCard({
  label,
  value,
  helperText,
  icon,
  tone = 'neutral',
  badge,
  className,
}: MetricCardProps) {
  return (
    <Card className={cn('border-l-[3px] p-4', METRIC_TONE_BORDER[tone], className)}>
      <div className="flex items-start justify-between gap-2">
        <span className="text-xs font-medium text-[var(--cipher-text-secondary)]">
          {label}
        </span>
        {icon ? (
          <span className="text-[var(--cipher-text-secondary)]" aria-hidden="true">
            {icon}
          </span>
        ) : null}
      </div>
      <div className="mt-2 flex items-baseline justify-between gap-2">
        <span className="tabular-nums text-2xl font-bold tracking-tight text-[var(--cipher-text-primary)]">
          {value}
        </span>
        {badge}
      </div>
      {helperText ? (
        <p className="mt-1.5 text-xs text-[var(--cipher-text-secondary)]">{helperText}</p>
      ) : null}
    </Card>
  );
}

/* === InformationCard === */
export interface InformationCardProps {
  title: string;
  description?: string;
  headerAction?: ReactNode;
  footer?: ReactNode;
  children: ReactNode;
  className?: string;
}

export function InformationCard({
  title,
  description,
  headerAction,
  footer,
  children,
  className,
}: InformationCardProps) {
  return (
    <Card className={className}>
      <CardHeader>
        <div>
          <CardTitle>{title}</CardTitle>
          {description ? <CardDescription>{description}</CardDescription> : null}
        </div>
        {headerAction}
      </CardHeader>
      <CardContent>{children}</CardContent>
      {footer ? <CardFooter>{footer}</CardFooter> : null}
    </Card>
  );
}

/* === KeyValueList === */
export interface KeyValueItem {
  label: string;
  value: ReactNode;
  mono?: boolean;
}

export interface KeyValueListProps {
  items: KeyValueItem[];
  columns?: 1 | 2;
  className?: string;
}

export function KeyValueList({ items, columns = 2, className }: KeyValueListProps) {
  return (
    <dl
      className={cn(
        'grid gap-x-6 gap-y-3',
        columns === 2 ? 'grid-cols-1 sm:grid-cols-2' : 'grid-cols-1',
        className,
      )}
    >
      {items.map((item) => (
        <div key={item.label} className="min-w-0">
          <dt className="text-[11px] font-semibold uppercase tracking-wider text-[var(--cipher-text-secondary)]">
            {item.label}
          </dt>
          <dd
            className={cn(
              'mt-0.5 break-words text-sm text-[var(--cipher-text-primary)]',
              item.mono && 'font-mono text-xs',
            )}
          >
            {item.value}
          </dd>
        </div>
      ))}
    </dl>
  );
}
