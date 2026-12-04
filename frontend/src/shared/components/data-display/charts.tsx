import type { ReactNode } from 'react';
import { BarChart3 } from 'lucide-react';
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from '@/shared/components/data-display/cards';
import { EmptyState, LoadingSkeleton } from '@/shared/components/feedback/states';
import { chartTokens } from '@/shared/design-system/tokens/tokens';
import { cn } from '@/shared/utils/cn';

export interface ChartLegendItem {
  label: string;
  colorToken?: string;
  value?: string | number;
}

export interface ChartContainerProps {
  title: string;
  description?: string;
  accessibleDescription: string;
  headerAction?: ReactNode;
  legend?: ChartLegendItem[];
  isLoading?: boolean;
  isEmpty?: boolean;
  emptyMessage?: string;
  children?: ReactNode;
  className?: string;
}

export function ChartLegend({ items }: { items: ChartLegendItem[] }) {
  return (
    <ul className="flex flex-wrap items-center gap-x-4 gap-y-1.5 text-xs text-[var(--cipher-text-secondary)]">
      {items.map((item, idx) => {
        const swatch =
          item.colorToken ?? chartTokens.series[idx % chartTokens.series.length];
        return (
          <li key={item.label} className="inline-flex items-center gap-1.5">
            <span
              className="inline-block h-2.5 w-2.5 rounded-[2px]"
              style={{ backgroundColor: swatch }}
              aria-hidden="true"
            />
            <span>{item.label}</span>
            {item.value !== undefined ? (
              <span className="tabular-nums font-medium text-[var(--cipher-text-primary)]">
                ({item.value})
              </span>
            ) : null}
          </li>
        );
      })}
    </ul>
  );
}

export function ChartLoadingState() {
  return <LoadingSkeleton lines={4} label="Loading chart data" />;
}

export function ChartEmptyState({
  message = 'No verified series data available for the selected filters.',
}: {
  message?: string;
}) {
  return (
    <EmptyState
      title="No chart data"
      description={message}
      icon={<BarChart3 className="h-5 w-5" aria-hidden="true" />}
    />
  );
}

export function ChartContainer({
  title,
  description,
  accessibleDescription,
  headerAction,
  legend,
  isLoading = false,
  isEmpty = false,
  emptyMessage,
  children,
  className,
}: ChartContainerProps) {
  return (
    <Card className={className}>
      <CardHeader>
        <div>
          <CardTitle>{title}</CardTitle>
          {description ? <CardDescription>{description}</CardDescription> : null}
        </div>
        {headerAction}
      </CardHeader>
      <CardContent className="space-y-3">
        <p className="sr-only">{accessibleDescription}</p>
        {isLoading ? (
          <ChartLoadingState />
        ) : isEmpty ? (
          <ChartEmptyState message={emptyMessage} />
        ) : (
          <div
            role="img"
            aria-label={accessibleDescription}
            className={cn(
              'rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-border)] bg-[var(--cipher-bg)] p-3 text-xs text-[var(--cipher-chart-axis)]',
            )}
          >
            {children}
          </div>
        )}
        {legend && legend.length > 0 ? <ChartLegend items={legend} /> : null}
      </CardContent>
    </Card>
  );
}
