import type { ReactNode } from 'react';
import { ChevronLeft, ChevronRight, Search, SlidersHorizontal, X } from 'lucide-react';
import { Button, IconButton } from '@/shared/components/ui/button';
import { Input } from '@/shared/components/ui/input';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/shared/components/ui/selection-controls';
import { cn } from '@/shared/utils/cn';

/* === DataTable Primitive & TableHeader === */
export interface DataTableColumn<T> {
  key: string;
  header: string;
  align?: 'left' | 'right';
  className?: string;
  render: (row: T) => ReactNode;
}

export interface TableHeaderProps {
  title: string;
  subtitle?: string;
  actions?: ReactNode;
  className?: string;
}

export function TableHeader({ title, subtitle, actions, className }: TableHeaderProps) {
  return (
    <div
      className={cn(
        'flex flex-wrap items-center justify-between gap-3 border-b border-[var(--cipher-border)] px-4 py-3',
        className,
      )}
    >
      <div>
        <h3 className="text-sm font-semibold text-[var(--cipher-text-primary)]">
          {title}
        </h3>
        {subtitle ? (
          <p className="text-xs text-[var(--cipher-text-secondary)]">{subtitle}</p>
        ) : null}
      </div>
      {actions ? (
        <div className="flex flex-wrap items-center gap-2">{actions}</div>
      ) : null}
    </div>
  );
}

export interface DataTableProps<T> {
  caption: string;
  columns: DataTableColumn<T>[];
  rows: T[];
  getRowKey: (row: T) => string;
  emptyState?: ReactNode;
  className?: string;
}

export function DataTable<T>({
  caption,
  columns,
  rows,
  getRowKey,
  emptyState,
  className,
}: DataTableProps<T>) {
  if (rows.length === 0 && emptyState) {
    return <>{emptyState}</>;
  }

  return (
    <div
      className={cn(
        'w-full overflow-x-auto rounded-[var(--cipher-radius-md)] border border-[var(--cipher-border)] bg-[var(--cipher-surface)]',
        className,
      )}
    >
      <table className="w-full border-collapse text-left text-sm">
        <caption className="sr-only">{caption}</caption>
        <thead>
          <tr className="border-b border-[var(--cipher-border)] bg-[var(--cipher-surface-elevated)]">
            {columns.map((col) => (
              <th
                key={col.key}
                scope="col"
                className={cn(
                  'px-3.5 py-2.5 text-[11px] font-semibold uppercase tracking-wider text-[var(--cipher-text-secondary)] whitespace-nowrap',
                  col.align === 'right' && 'text-right',
                  col.className,
                )}
              >
                {col.header}
              </th>
            ))}
          </tr>
        </thead>
        <tbody className="divide-y divide-[var(--cipher-border)]">
          {rows.map((row) => (
            <tr
              key={getRowKey(row)}
              className="transition-colors hover:bg-[var(--cipher-surface-elevated)]/65"
            >
              {columns.map((col) => (
                <td
                  key={col.key}
                  className={cn(
                    'px-3.5 py-2.5 align-middle text-[var(--cipher-text-primary)]',
                    col.align === 'right' && 'text-right',
                    col.className,
                  )}
                >
                  {col.render(row)}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

/* === PaginationControl === */
export interface PaginationControlProps {
  page: number;
  pageSize: number;
  totalItems: number;
  onPageChange: (nextPage: number) => void;
  className?: string;
}

export function PaginationControl({
  page,
  pageSize,
  totalItems,
  onPageChange,
  className,
}: PaginationControlProps) {
  const totalPages = Math.max(1, Math.ceil(totalItems / pageSize));
  const start = totalItems === 0 ? 0 : (page - 1) * pageSize + 1;
  const end = Math.min(totalItems, page * pageSize);

  return (
    <nav
      aria-label="Table pagination"
      className={cn(
        'flex flex-wrap items-center justify-between gap-2 text-xs text-[var(--cipher-text-secondary)]',
        className,
      )}
    >
      <span className="tabular-nums">
        Showing {start}–{end} of {totalItems}
      </span>
      <div className="flex items-center gap-1.5">
        <Button
          variant="secondary"
          size="sm"
          disabled={page <= 1}
          onClick={() => {
            onPageChange(page - 1);
          }}
          aria-label="Previous page"
        >
          <ChevronLeft className="h-3.5 w-3.5" aria-hidden="true" />
          Prev
        </Button>
        <span className="tabular-nums px-2 text-[var(--cipher-text-primary)]">
          Page {page} / {totalPages}
        </span>
        <Button
          variant="secondary"
          size="sm"
          disabled={page >= totalPages}
          onClick={() => {
            onPageChange(page + 1);
          }}
          aria-label="Next page"
        >
          Next
          <ChevronRight className="h-3.5 w-3.5" aria-hidden="true" />
        </Button>
      </div>
    </nav>
  );
}

/* === SearchInput === */
export interface SearchInputProps {
  value: string;
  onChange: (value: string) => void;
  placeholder?: string;
  ariaLabel?: string;
  className?: string;
}

export function SearchInput({
  value,
  onChange,
  placeholder = 'Search by tracking ID, domain, or keyword...',
  ariaLabel = 'Search grievances',
  className,
}: SearchInputProps) {
  return (
    <div className={cn('relative flex items-center', className)}>
      <Search
        className="pointer-events-none absolute left-2.5 h-4 w-4 text-[var(--cipher-text-secondary)]"
        aria-hidden="true"
      />
      <Input
        type="search"
        value={value}
        onChange={(e) => {
          onChange(e.target.value);
        }}
        placeholder={placeholder}
        aria-label={ariaLabel}
        className="pr-8 pl-8"
      />
      {value ? (
        <IconButton
          aria-label="Clear search"
          icon={<X className="h-3.5 w-3.5" aria-hidden="true" />}
          className="absolute right-1 h-7 w-7"
          onClick={() => {
            onChange('');
          }}
        />
      ) : null}
    </div>
  );
}

/* === FilterControl === */
export interface FilterOption {
  value: string;
  label: string;
}

export interface FilterControlProps {
  label: string;
  value: string;
  options: FilterOption[];
  onChange: (value: string) => void;
  className?: string;
}

export function FilterControl({
  label,
  value,
  options,
  onChange,
  className,
}: FilterControlProps) {
  return (
    <div className={cn('flex items-center gap-2', className)}>
      <span className="inline-flex items-center gap-1 text-xs font-medium text-[var(--cipher-text-secondary)] whitespace-nowrap">
        <SlidersHorizontal className="h-3.5 w-3.5" aria-hidden="true" />
        {label}
      </span>
      <Select value={value} onValueChange={onChange}>
        <SelectTrigger aria-label={label} className="h-9 min-w-[150px]">
          <SelectValue />
        </SelectTrigger>
        <SelectContent>
          {options.map((opt) => (
            <SelectItem key={opt.value} value={opt.value}>
              {opt.label}
            </SelectItem>
          ))}
        </SelectContent>
      </Select>
    </div>
  );
}
