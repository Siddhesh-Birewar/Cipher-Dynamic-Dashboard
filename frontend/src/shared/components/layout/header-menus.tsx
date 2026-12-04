import type { ReactNode } from 'react';
import { Bell, LogOut, ShieldCheck, UserCircle2 } from 'lucide-react';
import { IconButton } from '@/shared/components/ui/button';
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from '@/shared/components/ui/overlays-and-disclosure';
import { cn } from '@/shared/utils/cn';

export interface NotificationItemShell {
  id: string;
  title: string;
  detail: string;
  timestamp: string;
  unread?: boolean;
}

export function NotificationPanelShell({
  items,
  label = 'Operational alerts',
}: {
  items: NotificationItemShell[];
  label?: string;
}) {
  const unreadCount = items.filter((item) => item.unread).length;

  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <div className="relative">
          <IconButton
            aria-label={
              unreadCount > 0
                ? `${label} (${String(unreadCount)} unread)`
                : `${label} (no unread)`
            }
            variant="secondary"
            icon={<Bell className="h-4 w-4" aria-hidden="true" />}
          />
          {unreadCount > 0 ? (
            <span
              aria-hidden="true"
              className="pointer-events-none absolute -top-1 -right-1 flex h-4 min-w-4 items-center justify-center rounded-full bg-[var(--cipher-accent)] px-1 text-[10px] font-bold text-[var(--cipher-text-inverse)]"
            >
              {unreadCount}
            </span>
          ) : null}
        </div>
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end" className="w-80 p-0">
        <DropdownMenuLabel className="border-b border-[var(--cipher-border)] px-3 py-2">
          Notifications (Shell Preview)
        </DropdownMenuLabel>
        <div className="max-h-72 divide-y divide-[var(--cipher-border)] overflow-y-auto">
          {items.length === 0 ? (
            <p className="px-3 py-4 text-xs text-[var(--cipher-text-secondary)]">
              No active notifications.
            </p>
          ) : (
            items.map((item) => (
              <div
                key={item.id}
                className={cn(
                  'px-3 py-2.5 text-xs',
                  item.unread && 'bg-[var(--cipher-accent-subtle)]/40',
                )}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="font-semibold text-[var(--cipher-text-primary)]">
                    {item.title}
                  </span>
                  <span className="tabular-nums text-[11px] text-[var(--cipher-text-secondary)]">
                    {item.timestamp}
                  </span>
                </div>
                <p className="mt-0.5 text-[var(--cipher-text-secondary)]">
                  {item.detail}
                </p>
              </div>
            ))
          )}
        </div>
      </DropdownMenuContent>
    </DropdownMenu>
  );
}

export function ProfileMenuShell({
  officerName,
  roleLabel,
  departmentLabel,
  extraActions,
}: {
  officerName: string;
  roleLabel: string;
  departmentLabel: string;
  extraActions?: ReactNode;
}) {
  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <button
          type="button"
          aria-label={`Account menu for ${officerName}`}
          className="inline-flex cursor-pointer items-center gap-2 rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-border-strong)] bg-[var(--cipher-surface-elevated)] px-2.5 py-1.5 text-left transition-colors hover:bg-[var(--cipher-surface-hover)] focus-visible:outline-2 focus-visible:outline-[var(--cipher-focus-ring)]"
        >
          <UserCircle2
            className="h-4 w-4 text-[var(--cipher-accent)]"
            aria-hidden="true"
          />
          <span className="hidden text-xs sm:inline">
            <span className="block font-medium text-[var(--cipher-text-primary)]">
              {officerName}
            </span>
            <span className="block text-[10px] text-[var(--cipher-text-secondary)]">
              {roleLabel}
            </span>
          </span>
        </button>
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end" className="w-60">
        <DropdownMenuLabel>Session Profile (Demo Shell)</DropdownMenuLabel>
        <div className="px-2.5 py-1.5 text-xs text-[var(--cipher-text-secondary)]">
          <div className="font-medium text-[var(--cipher-text-primary)]">
            {officerName}
          </div>
          <div>{roleLabel}</div>
          <div>{departmentLabel}</div>
        </div>
        <DropdownMenuSeparator />
        <DropdownMenuItem disabled>
          <ShieldCheck className="h-3.5 w-3.5" aria-hidden="true" />
          Clearance Policy (D04)
        </DropdownMenuItem>
        {extraActions}
        <DropdownMenuSeparator />
        <DropdownMenuItem disabled>
          <LogOut className="h-3.5 w-3.5" aria-hidden="true" />
          Sign Out (Auth Deferred)
        </DropdownMenuItem>
      </DropdownMenuContent>
    </DropdownMenu>
  );
}
