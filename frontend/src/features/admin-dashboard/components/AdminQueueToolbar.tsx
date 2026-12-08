import { useEffect, useRef, useState } from 'react';
import {
  ArrowDownWideNarrow,
  ArrowUpNarrowWide,
  Flame,
  Pin,
  RotateCcw,
  SlidersHorizontal,
  UserMinus,
  X,
} from 'lucide-react';
import {
  FilterControl,
  SearchInput,
  TableHeader,
} from '@/shared/components/data-display';
import { Button, Label, Switch } from '@/shared/components/ui';
import { cn } from '@/shared/utils/cn';
import type { AdminQueueSortBy, AdminQueueSortDir } from '../api/adminApi';
import {
  DEFAULT_SORT_BY,
  DEFAULT_SORT_DIR,
  PRIORITY_FILTER_OPTIONS,
  SLA_FILTER_OPTIONS,
  SORT_BY_OPTIONS,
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
  unassignedOnly: boolean;
  slaState: string;
  sortBy: AdminQueueSortBy;
  sortDir: AdminQueueSortDir;
  pinEmergencyFirst: boolean;
  domainOptions: AdminSelectOption[];
  activeChips: ActiveFilterChip[];
  isRefreshing: boolean;
  onSearchChange: (value: string) => void;
  onDomainChange: (value: string) => void;
  onStatusChange: (value: string) => void;
  onPriorityChange: (value: string) => void;
  onEmergencyOnlyChange: (checked: boolean) => void;
  onUnassignedOnlyChange: (checked: boolean) => void;
  onSlaStateChange: (value: string) => void;
  onSortByChange: (value: AdminQueueSortBy) => void;
  onSortDirToggle: () => void;
  onPinEmergencyFirstChange: (checked: boolean) => void;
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
  unassignedOnly,
  slaState,
  sortBy,
  sortDir,
  pinEmergencyFirst,
  domainOptions,
  activeChips,
  isRefreshing,
  onSearchChange,
  onDomainChange,
  onStatusChange,
  onPriorityChange,
  onEmergencyOnlyChange,
  onUnassignedOnlyChange,
  onSlaStateChange,
  onSortByChange,
  onSortDirToggle,
  onPinEmergencyFirstChange,
  onRemoveChip,
  onResetFilters,
}: AdminQueueToolbarProps) {
  const [prevSearchProp, setPrevSearchProp] = useState(search);
  const [searchDraft, setSearchDraft] = useState(search);
  const [filtersOpen, setFiltersOpen] = useState(false);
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

  const hasNonDefaultSort =
    sortBy !== DEFAULT_SORT_BY || sortDir !== DEFAULT_SORT_DIR || !pinEmergencyFirst;
  const advancedFilterCount =
    (domain !== 'ALL' ? 1 : 0) +
    (status !== 'ALL' ? 1 : 0) +
    (priority !== 'ALL' ? 1 : 0) +
    (slaState !== 'ALL' ? 1 : 0) +
    (emergencyOnly ? 1 : 0) +
    (unassignedOnly ? 1 : 0);

  return (
    <div className="space-y-3">
      <TableHeader
        title="Grievance Queue"
        subtitle={isRefreshing ? 'Refreshing authorized queue...' : undefined}
        className="border-b-0 px-0 pt-0 pb-0"
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <FilterControl
              label="Sort"
              value={sortBy}
              onChange={(val) => {
                onSortByChange(val as AdminQueueSortBy);
              }}
              options={SORT_BY_OPTIONS}
            />
            <Button
              type="button"
              variant="secondary"
              size="sm"
              aria-label={`Sort direction: ${sortDir === 'asc' ? 'Ascending' : 'Descending'}. Click to toggle.`}
              onClick={onSortDirToggle}
              className="h-9"
            >
              {sortDir === 'asc' ? (
                <>
                  <ArrowUpNarrowWide className="h-3.5 w-3.5" aria-hidden="true" />
                  <span>Asc</span>
                </>
              ) : (
                <>
                  <ArrowDownWideNarrow className="h-3.5 w-3.5" aria-hidden="true" />
                  <span>Desc</span>
                </>
              )}
            </Button>
            <div
              className={cn(
                'flex h-9 items-center gap-2 rounded-[var(--cipher-radius-sm)] border px-3 transition-colors',
                pinEmergencyFirst
                  ? 'border-[var(--cipher-accent)]/50 bg-[var(--cipher-accent-subtle)]'
                  : 'border-[var(--cipher-border-strong)] bg-[var(--cipher-bg)]',
              )}
            >
              <Pin
                className={cn(
                  'h-3.5 w-3.5 shrink-0',
                  pinEmergencyFirst
                    ? 'text-[var(--cipher-accent)]'
                    : 'text-[var(--cipher-text-secondary)]',
                )}
                aria-hidden="true"
              />
              <Label
                htmlFor="admin-pin-emergencies-switch"
                className="cursor-pointer whitespace-nowrap text-[var(--cipher-text-primary)]"
              >
                Pin Emergencies
              </Label>
              <Switch
                id="admin-pin-emergencies-switch"
                checked={pinEmergencyFirst}
                onCheckedChange={onPinEmergencyFirstChange}
                aria-label="Pin emergencies at top of queue"
              />
            </div>
          </div>
        }
      />

      <div className="flex flex-wrap items-center justify-between gap-2.5">
        <SearchInput
          value={searchDraft}
          onChange={handleSearchInputChange}
          placeholder="Search case ID or title..."
          className="w-full sm:w-72"
        />
        <div className="flex items-center gap-2">
          <Button
            type="button"
            variant={filtersOpen || advancedFilterCount > 0 ? 'secondary' : 'outline'}
            size="sm"
            aria-expanded={filtersOpen}
            aria-controls="admin-queue-filters-panel"
            onClick={() => {
              setFiltersOpen((prev) => !prev);
            }}
            className="h-9"
          >
            <SlidersHorizontal className="h-3.5 w-3.5" aria-hidden="true" />
            <span>
              Filters{advancedFilterCount > 0 ? ` (${String(advancedFilterCount)})` : ''}
            </span>
          </Button>
        </div>
      </div>

      {filtersOpen ? (
        <div
          id="admin-queue-filters-panel"
          className="flex flex-wrap items-center gap-2.5 rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-editorial-line)] bg-[var(--cipher-bg)] p-3"
        >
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
          <FilterControl
            label="SLA"
            value={slaState}
            onChange={onSlaStateChange}
            options={SLA_FILTER_OPTIONS}
          />

          <div
            className={cn(
              'flex h-9 items-center gap-2 rounded-[var(--cipher-radius-sm)] border px-3 transition-colors',
              emergencyOnly
                ? 'border-[var(--cipher-critical)]/50 bg-[var(--cipher-critical-subtle)]'
                : 'border-[var(--cipher-border-strong)] bg-[var(--cipher-surface)]',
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

          <div
            className={cn(
              'flex h-9 items-center gap-2 rounded-[var(--cipher-radius-sm)] border px-3 transition-colors',
              unassignedOnly
                ? 'border-[var(--cipher-warning)]/50 bg-[var(--cipher-warning-subtle)]'
                : 'border-[var(--cipher-border-strong)] bg-[var(--cipher-surface)]',
            )}
          >
            <UserMinus
              className={cn(
                'h-3.5 w-3.5 shrink-0',
                unassignedOnly
                  ? 'text-[var(--cipher-warning)]'
                  : 'text-[var(--cipher-text-secondary)]',
              )}
              aria-hidden="true"
            />
            <Label
              htmlFor="admin-unassigned-only-switch"
              className={cn(
                'cursor-pointer whitespace-nowrap',
                unassignedOnly
                  ? 'text-[var(--cipher-warning)]'
                  : 'text-[var(--cipher-text-primary)]',
              )}
            >
              Unassigned Only
            </Label>
            <Switch
              id="admin-unassigned-only-switch"
              checked={unassignedOnly}
              onCheckedChange={onUnassignedOnlyChange}
              aria-label="Filter unassigned cases only"
            />
          </div>
        </div>
      ) : null}

      {activeChips.length > 0 || hasNonDefaultSort ? (
        <div
          aria-label="Active queue filters"
          className="flex flex-wrap items-center gap-2 rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-border)] bg-[var(--cipher-surface-elevated)]/65 px-3 py-2"
        >
          <span className="text-[11px] font-semibold uppercase tracking-wider text-[var(--cipher-text-secondary)]">
            {activeChips.length > 0 ? 'Active Filters' : 'Custom Sort'}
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
