import type { ReactNode } from 'react';
import { ChevronRight } from 'lucide-react';
import { Link } from 'react-router-dom';
import { cn } from '@/shared/utils/cn';

export interface BreadcrumbItem {
  label: string;
  to?: string;
}

export function Breadcrumbs({
  items,
  className,
}: {
  items: BreadcrumbItem[];
  className?: string;
}) {
  return (
    <nav aria-label="Breadcrumb" className={cn('text-xs', className)}>
      <ol className="flex flex-wrap items-center gap-1 text-[var(--cipher-text-secondary)]">
        {items.map((item, idx) => {
          const isLast = idx === items.length - 1;
          return (
            <li
              key={`${item.label}-${String(idx)}`}
              className="inline-flex items-center gap-1"
            >
              {idx > 0 ? (
                <ChevronRight className="h-3.5 w-3.5 opacity-70" aria-hidden="true" />
              ) : null}
              {item.to && !isLast ? (
                <Link
                  to={item.to}
                  className="rounded-[var(--cipher-radius-xs)] px-1 py-0.5 transition-colors hover:text-[var(--cipher-text-primary)]"
                >
                  {item.label}
                </Link>
              ) : (
                <span
                  aria-current={isLast ? 'page' : undefined}
                  className={cn(
                    'px-1 py-0.5',
                    isLast && 'font-medium text-[var(--cipher-text-primary)]',
                  )}
                >
                  {item.label}
                </span>
              )}
            </li>
          );
        })}
      </ol>
    </nav>
  );
}

export function PageContainer({
  children,
  className,
}: {
  children: ReactNode;
  className?: string;
}) {
  return (
    <div className={cn('mx-auto w-full max-w-[1440px] space-y-5 p-4 sm:p-6', className)}>
      {children}
    </div>
  );
}

export function PageHeader({
  title,
  subtitle,
  breadcrumbs,
  badge,
  actions,
  className,
}: {
  title: string;
  subtitle?: string;
  breadcrumbs?: BreadcrumbItem[];
  badge?: ReactNode;
  actions?: ReactNode;
  className?: string;
}) {
  return (
    <header
      className={cn(
        'flex flex-col gap-3 border-b border-[var(--cipher-border)] pb-4 sm:flex-row sm:items-end sm:justify-between',
        className,
      )}
    >
      <div className="min-w-0 space-y-1">
        {breadcrumbs && breadcrumbs.length > 0 ? (
          <Breadcrumbs items={breadcrumbs} />
        ) : null}
        <div className="flex flex-wrap items-center gap-2.5">
          <h1 className="break-words text-xl font-semibold tracking-tight text-[var(--cipher-text-primary)]">
            {title}
          </h1>
          {badge}
        </div>
        {subtitle ? (
          <p className="break-words text-sm text-[var(--cipher-text-secondary)]">
            {subtitle}
          </p>
        ) : null}
      </div>
      {actions ? (
        <div className="flex shrink-0 flex-wrap items-center gap-2">{actions}</div>
      ) : null}
    </header>
  );
}

export function SectionHeader({
  title,
  description,
  actions,
  className,
}: {
  title: string;
  description?: string;
  actions?: ReactNode;
  className?: string;
}) {
  return (
    <div
      className={cn(
        'flex flex-wrap items-center justify-between gap-2 border-b border-[var(--cipher-border)] pb-2',
        className,
      )}
    >
      <div>
        <h2 className="text-base font-semibold tracking-tight text-[var(--cipher-text-primary)]">
          {title}
        </h2>
        {description ? (
          <p className="text-xs text-[var(--cipher-text-secondary)]">{description}</p>
        ) : null}
      </div>
      {actions ? <div className="flex items-center gap-2">{actions}</div> : null}
    </div>
  );
}

export function ContentGrid({
  columns = 2,
  children,
  className,
}: {
  columns?: 1 | 2 | 3 | 4;
  children: ReactNode;
  className?: string;
}) {
  const gridCols =
    columns === 4
      ? 'grid-cols-1 sm:grid-cols-2 xl:grid-cols-4'
      : columns === 3
        ? 'grid-cols-1 md:grid-cols-2 xl:grid-cols-3'
        : columns === 2
          ? 'grid-cols-1 lg:grid-cols-2'
          : 'grid-cols-1';

  return <div className={cn('grid gap-4', gridCols, className)}>{children}</div>;
}
