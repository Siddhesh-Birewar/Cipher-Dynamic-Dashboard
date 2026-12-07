import { useEffect, useRef, useState } from 'react';
import { Flame, RotateCcw, X } from 'lucide-react';
import {
  FilterControl,
  SearchInput,
  TableHeader,
} from '@/shared/components/data-display';
import { Button, Label, Switch } from '@/shared/components/ui';
import { cn } from '@/shared/utils/cn';
import {
  PRIORITY_FILTER_OPTIONS,
  STATUS_FILTER_OPTIONS,
  type ActiveFilterChip,
  type AdminSelectOption,
} from '../utils/adminQueueHelpers';

export interface AdminQueueToolbarProps {
  search: string;
  domain: string;
  status: string;
  priority: string;
  emergencyOnly: boolean;
  domainOptions: AdminSelectOption[];
  activeChips: ActiveFilterChip[];
  isRefreshing: boolean;
  onSearchChange: (value: string) => void;
  onDomainChange: (value: string) => void;
  onStatusChange: (value: string) => void;
  onPriorityChange: (value: string) => void;
  onEmergencyOnlyChange: (checked: boolean) => void;
  onRemoveChip: (key: ActiveFilterChip['key']) => void;
  onResetFilters: () => void;
}

const SEARCH_DEBOUNCE_MS = 250;

export function AdminQueueToolbar({
  search,
  domain,
  status,
  priority,
  emergencyOnly,
  domainOptions,
  activeChips,
  isRefreshing,
  onSearchChange,
  onDomainChange,
  onStatusChange,
  onPriorityChange,
  onEmergencyOnlyChange,
  onRemoveChip,
  onResetFilters,
}: AdminQueueToolbarProps) {
  const [prevSearchProp, setPrevSearchProp] = useState(search);
  const [searchDraft, setSearchDraft] = useState(search);
  const debounceRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  if (search !== prevSearchProp) {
    setPrevSearchProp(search);
    setSearchDraft(search);
  }

  useEffect(() => {
    return () => {
      if (debounceRef.current !== null) {
        clearTimeout(debounceRef.current);
      }
    };
  }, []);

  function handleSearchInputChange(nextVal: string) {
    setSearchDraft(nextVal);
    if (debounceRef.current !== null) {
      clearTimeout(debounceRef.current);
      debounceRef.current = null;
    }
    if (nextVal === '') {
      onSearchChange('');
      return;
    }
    debounceRef.current = setTimeout(() => {
      onSearchChange(nextVal);
      debounceRef.current = null;
    }, SEARCH_DEBOUNCE_MS);
  }

  return (
    <div className="space-y-3">
      <TableHeader
        title="Grievance Queue"
        subtitle={
          isRefreshing
            ? 'Refreshing authorized queue...'
            : 'URL-synchronized filters preserve context when navigating into Individual Case Intelligence.'
        }
        className="border-b-0 px-0 pt-0 pb-0"
      />

      <div className="flex flex-wrap items-center gap-2.5">
        <SearchInput
          value={searchDraft}
          onChange={handleSearchInputChange}
          placeholder="Search case ID or title..."
          className="w-full sm:w-64"
        />
        <FilterControl
          label="Domain"
          value={domain}
          onChange={onDomainChange}
          options={domainOptions}
        />
        <FilterControl
          label="Status"
          value={status}
          onChange={onStatusChange}
          options={STATUS_FILTER_OPTIONS}
        />
        <FilterControl
          label="Priority"
          value={priority}
          onChange={onPriorityChange}
          options={PRIORITY_FILTER_OPTIONS}
        />

        <div
          className={cn(
            'flex h-9 items-center gap-2 rounded-[var(--cipher-radius-sm)] border px-3 transition-colors',
            emergencyOnly
              ? 'border-[var(--cipher-critical)]/50 bg-[var(--cipher-critical-subtle)]'
              : 'border-[var(--cipher-border-strong)] bg-[var(--cipher-bg)]',
          )}
        >
          <Flame
            className={cn(
              'h-3.5 w-3.5 shrink-0',
              emergencyOnly
                ? 'text-[var(--cipher-critical)]'
                : 'text-[var(--cipher-text-secondary)]',
            )}
            aria-hidden="true"
          />
          <Label
            htmlFor="admin-emergency-only-switch"
            className={cn(
              'cursor-pointer whitespace-nowrap',
              emergencyOnly
                ? 'text-[var(--cipher-critical)]'
                : 'text-[var(--cipher-text-primary)]',
            )}
          >
            Emergency Only
          </Label>
          <Switch
            id="admin-emergency-only-switch"
            checked={emergencyOnly}
            onCheckedChange={onEmergencyOnlyChange}
            aria-label="Filter emergency cases only"
          />
        </div>
      </div>

      {activeChips.length > 0 ? (
        <div
          aria-label="Active queue filters"
          className="flex flex-wrap items-center gap-2 rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-border)] bg-[var(--cipher-surface-elevated)]/65 px-3 py-2"
        >
          <span className="text-[11px] font-semibold uppercase tracking-wider text-[var(--cipher-text-secondary)]">
            Active Filters
          </span>
          {activeChips.map((chip) => (
            <button
              key={chip.key}
              type="button"
              onClick={() => {
                onRemoveChip(chip.key);
              }}
              aria-label={`Remove ${chip.label} filter`}
              className="inline-flex cursor-pointer items-center gap-1.5 rounded-[var(--cipher-radius-xs)] border border-[var(--cipher-border-strong)] bg-[var(--cipher-surface)] px-2 py-0.5 text-xs text-[var(--cipher-text-primary)] transition-colors hover:border-[var(--cipher-accent)] hover:bg-[var(--cipher-surface-elevated)] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--cipher-focus-ring)]"
            >
              <span className="text-[var(--cipher-text-secondary)]">{chip.label}:</span>
              <span className="font-medium">{chip.valueLabel}</span>
              <X
                className="h-3 w-3 text-[var(--cipher-text-secondary)]"
                aria-hidden="true"
              />
            </button>
          ))}
          <Button
            variant="ghost"
            size="sm"
            onClick={onResetFilters}
            className="ml-auto h-7 px-2.5 text-xs"
          >
            <RotateCcw className="h-3 w-3" aria-hidden="true" />
            Reset Filters
          </Button>
        </div>
      ) : null}
    </div>
  );
}
