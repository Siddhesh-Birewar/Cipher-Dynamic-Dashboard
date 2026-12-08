import type { ReactNode } from 'react';
import { NavLink, Link } from 'react-router-dom';
import {
  Tooltip,
  TooltipContent,
  TooltipProvider,
  TooltipTrigger,
} from '@/shared/components/ui/overlays-and-disclosure';
import { cn } from '@/shared/utils/cn';
import { ErrorBoundary } from './ErrorBoundary';
import {
  NotificationPanelShell,
  ProfileMenuShell,
  type NotificationItemShell,
} from './header-menus';

export interface NavItem {
  id: string;
  label: string;
  to: string;
  icon: ReactNode;
  badge?: string;
}

export interface NavGroup {
  id: string;
  title: string;
  items: NavItem[];
}

export interface SidebarProps {
  groups: NavGroup[];
  collapsed?: boolean;
  onToggleCollapse?: () => void;
  mobileOpen?: boolean;
  onCloseMobile?: () => void;
  footerNote?: string;
  homeTo?: string;
  railFooterSlot?: ReactNode;
}

export function Sidebar({
  groups,
  homeTo = '/dashboard/admin',
  railFooterSlot,
}: SidebarProps) {
  const flatItems = groups.flatMap((group) => group.items);

  return (
    <TooltipProvider delayDuration={200}>
      <aside aria-label="Primary navigation rail" className="cipher-rail shrink-0">
        <div className="flex flex-col items-center gap-3">
          <Tooltip>
            <TooltipTrigger asChild>
              <Link
                to={homeTo}
                aria-label="CIPHER Home"
                className="inline-flex h-11 w-11 items-center justify-center rounded-[var(--cipher-radius-sm)] bg-[var(--cipher-rail-active-bg)] font-[var(--cipher-font-heading)] text-base font-bold tracking-tight text-[var(--cipher-rail-active-icon)] transition-opacity hover:opacity-90 focus-visible:outline-2 focus-visible:outline-[var(--cipher-rail-active-icon)]"
              >
                C
              </Link>
            </TooltipTrigger>
            <TooltipContent side="right">CIPHER Grievance Command</TooltipContent>
          </Tooltip>

          <nav
            aria-label="Workspace navigation"
            className="mt-1 flex flex-col items-center gap-1.5"
          >
            {flatItems.map((item) => (
              <Tooltip key={item.id}>
                <TooltipTrigger asChild>
                  <NavLink
                    to={item.to}
                    aria-label={item.label}
                    className={({ isActive }) =>
                      cn(
                        'inline-flex h-11 w-11 items-center justify-center rounded-[var(--cipher-radius-sm)] transition-colors focus-visible:outline-2 focus-visible:outline-[var(--cipher-rail-active-icon)]',
                        isActive
                          ? 'bg-[var(--cipher-rail-active-bg)] text-[var(--cipher-rail-active-icon)]'
                          : 'text-[var(--cipher-rail-text)] hover:bg-[var(--cipher-rail-active-bg)] hover:text-[var(--cipher-text-inverse)]',
                      )
                    }
                  >
                    <span className="shrink-0" aria-hidden="true">
                      {item.icon}
                    </span>
                    <span className="sr-only">{item.label}</span>
                  </NavLink>
                </TooltipTrigger>
                <TooltipContent side="right">{item.label}</TooltipContent>
              </Tooltip>
            ))}
          </nav>
        </div>

        <div className="flex flex-col items-center gap-2">{railFooterSlot}</div>
      </aside>
    </TooltipProvider>
  );
}

export interface TopNavigationProps {
  workspaceLabel: string;
  environmentTag?: string;
  onOpenMobileNav?: () => void;
  notifications?: NotificationItemShell[];
  officerName?: string;
  roleLabel?: string;
  departmentLabel?: string;
  rightSlot?: ReactNode;
  topLeftSlot?: ReactNode;
  profileExtraActions?: ReactNode;
}

export function TopNavigation({
  workspaceLabel,
  environmentTag,
  notifications = [],
  officerName = 'Duty Officer',
  roleLabel = 'Triage Officer',
  departmentLabel = 'General Intake',
  rightSlot,
  topLeftSlot,
  profileExtraActions,
}: TopNavigationProps) {
  return (
    <header className="cipher-topbar">
      <div className="flex min-w-0 items-center gap-2.5">
        {topLeftSlot ?? (
          <>
            <span className="truncate text-sm font-medium text-[var(--cipher-text-primary)]">
              {workspaceLabel}
            </span>
            {environmentTag ? (
              <span className="hidden rounded-[var(--cipher-radius-xs)] border border-[var(--cipher-notice-border)] bg-[var(--cipher-notice-bg)] px-2 py-0.5 text-[11px] font-medium text-[var(--cipher-notice-text)] md:inline-flex">
                {environmentTag}
              </span>
            ) : null}
          </>
        )}
      </div>

      <div className="flex shrink-0 items-center gap-2">
        {rightSlot}
        {notifications.length > 0 ? (
          <NotificationPanelShell items={notifications} />
        ) : null}
        <ProfileMenuShell
          officerName={officerName}
          roleLabel={roleLabel}
          departmentLabel={departmentLabel}
          extraActions={profileExtraActions}
        />
      </div>
    </header>
  );
}

export interface AppShellProps {
  navGroups: NavGroup[];
  workspaceLabel: string;
  environmentTag?: string;
  notifications?: NotificationItemShell[];
  officerName?: string;
  roleLabel?: string;
  departmentLabel?: string;
  headerRightSlot?: ReactNode;
  topLeftSlot?: ReactNode;
  railFooterSlot?: ReactNode;
  profileExtraActions?: ReactNode;
  homeTo?: string;
  hideChrome?: boolean;
  footerNote?: string;
  children: ReactNode;
}

export function AppShell({
  navGroups,
  workspaceLabel,
  environmentTag,
  notifications,
  officerName,
  roleLabel,
  departmentLabel,
  headerRightSlot,
  topLeftSlot,
  railFooterSlot,
  profileExtraActions,
  homeTo,
  hideChrome = false,
  children,
}: AppShellProps) {
  if (hideChrome) {
    return (
      <div className="min-h-screen bg-[var(--cipher-bg)] text-[var(--cipher-text-primary)]">
        <a
          href="#main-content"
          className="sr-only focus:not-sr-only focus:fixed focus:top-2 focus:left-2 focus:z-[var(--cipher-z-toast)] focus:rounded-[var(--cipher-radius-sm)] focus:bg-[var(--cipher-accent)] focus:px-3 focus:py-1.5 focus:text-xs focus:font-semibold focus:text-[var(--cipher-text-inverse)]"
        >
          Skip to main content
        </a>
        <main id="main-content" tabIndex={-1} className="min-w-0 focus:outline-none">
          <ErrorBoundary>{children}</ErrorBoundary>
        </main>
      </div>
    );
  }

  return (
    <div className="cipher-shell text-[var(--cipher-text-primary)]">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:top-2 focus:left-2 focus:z-[var(--cipher-z-toast)] focus:rounded-[var(--cipher-radius-sm)] focus:bg-[var(--cipher-accent)] focus:px-3 focus:py-1.5 focus:text-xs focus:font-semibold focus:text-[var(--cipher-text-inverse)]"
      >
        Skip to main content
      </a>

      <Sidebar groups={navGroups} homeTo={homeTo} railFooterSlot={railFooterSlot} />

      <div className="flex min-w-0 flex-1 flex-col">
        <TopNavigation
          workspaceLabel={workspaceLabel}
          environmentTag={environmentTag}
          notifications={notifications}
          officerName={officerName}
          roleLabel={roleLabel}
          departmentLabel={departmentLabel}
          rightSlot={headerRightSlot}
          topLeftSlot={topLeftSlot}
          profileExtraActions={profileExtraActions}
        />

        <main
          id="main-content"
          tabIndex={-1}
          className="min-w-0 flex-1 focus:outline-none"
        >
          <ErrorBoundary>{children}</ErrorBoundary>
        </main>
      </div>
    </div>
  );
}
