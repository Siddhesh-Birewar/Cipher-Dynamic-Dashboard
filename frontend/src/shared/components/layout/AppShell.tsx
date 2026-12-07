import { useState, type ReactNode } from 'react';
import { Menu, PanelLeftClose, PanelLeftOpen, Shield, X } from 'lucide-react';
import { NavLink } from 'react-router-dom';
import { IconButton } from '@/shared/components/ui/button';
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
  collapsed: boolean;
  onToggleCollapse: () => void;
  mobileOpen: boolean;
  onCloseMobile: () => void;
  footerNote?: string;
}

export function Sidebar({
  groups,
  collapsed,
  onToggleCollapse,
  mobileOpen,
  onCloseMobile,
  footerNote = 'D02 UI Design System',
}: SidebarProps) {
  const navContent = (isMobileDrawer: boolean) => {
    const isCompact = !isMobileDrawer && collapsed;
    return (
      <div className="flex h-full flex-col bg-[var(--cipher-surface)]">
        <div className="flex h-[var(--cipher-header-height)] items-center justify-between border-b border-[var(--cipher-border)] px-3">
          <div className="flex min-w-0 items-center gap-2">
            <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-brass)]/50 bg-[var(--cipher-accent-subtle)] text-[var(--cipher-accent)]">
              <Shield className="h-4 w-4" aria-hidden="true" />
            </div>
            {!isCompact ? (
              <div className="min-w-0">
                <span className="block truncate font-[var(--cipher-font-heading)] text-sm font-bold tracking-wide text-[var(--cipher-text-primary)]">
                  CIPHER
                </span>
                <span className="block truncate text-[10px] uppercase tracking-wider text-[var(--cipher-text-secondary)]">
                  Grievance Command
                </span>
              </div>
            ) : null}
          </div>
          {isMobileDrawer ? (
            <IconButton
              aria-label="Close navigation menu"
              icon={<X className="h-4 w-4" aria-hidden="true" />}
              onClick={onCloseMobile}
            />
          ) : (
            <IconButton
              aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
              icon={
                collapsed ? (
                  <PanelLeftOpen className="h-4 w-4" aria-hidden="true" />
                ) : (
                  <PanelLeftClose className="h-4 w-4" aria-hidden="true" />
                )
              }
              onClick={onToggleCollapse}
              className="hidden lg:inline-flex"
            />
          )}
        </div>

        <nav
          aria-label="Primary workspace navigation"
          className="flex-1 overflow-y-auto p-2.5"
        >
          <div className="space-y-4">
            {groups.map((group) => (
              <div key={group.id} className="space-y-1">
                {!isCompact ? (
                  <p className="px-2.5 text-[10px] font-semibold uppercase tracking-wider text-[var(--cipher-text-secondary)]">
                    {group.title}
                  </p>
                ) : null}
                <ul className="space-y-0.5">
                  {group.items.map((item) => (
                    <li key={item.id}>
                      <NavLink
                        to={item.to}
                        onClick={isMobileDrawer ? onCloseMobile : undefined}
                        title={isCompact ? item.label : undefined}
                        className={({ isActive }) =>
                          cn(
                            'flex items-center gap-2.5 rounded-[var(--cipher-radius-sm)] px-2.5 py-2 text-sm transition-colors focus-visible:outline-2 focus-visible:outline-[var(--cipher-focus-ring)]',
                            isCompact && 'justify-center px-0',
                            isActive
                              ? 'border border-[var(--cipher-brass)]/45 bg-[var(--cipher-accent-subtle)] font-semibold text-[var(--cipher-accent)]'
                              : 'text-[var(--cipher-text-secondary)] hover:bg-[var(--cipher-surface-elevated)] hover:text-[var(--cipher-text-primary)]',
                          )
                        }
                      >
                        <span className="shrink-0" aria-hidden="true">
                          {item.icon}
                        </span>
                        {!isCompact ? (
                          <>
                            <span className="min-w-0 flex-1 truncate">{item.label}</span>
                            {item.badge ? (
                              <span className="shrink-0 rounded-[var(--cipher-radius-xs)] border border-[var(--cipher-border-strong)] bg-[var(--cipher-bg)] px-1.5 py-0.5 text-[10px] font-medium text-[var(--cipher-text-secondary)]">
                                {item.badge}
                              </span>
                            ) : null}
                          </>
                        ) : null}
                      </NavLink>
                    </li>
                  ))}
                </ul>
              </div>
            ))}
          </div>
        </nav>

        {!isCompact ? (
          <div className="border-t border-[var(--cipher-border)] px-3 py-2.5 text-[11px] text-[var(--cipher-text-secondary)]">
            {footerNote}
          </div>
        ) : null}
      </div>
    );
  };

  return (
    <>
      <aside
        aria-label="Desktop sidebar"
        className={cn(
          'hidden shrink-0 border-r border-[var(--cipher-border)] transition-[width] duration-[var(--cipher-duration-fast)] lg:block',
          collapsed
            ? 'w-[var(--cipher-sidebar-collapsed-width)]'
            : 'w-[var(--cipher-sidebar-width)]',
        )}
      >
        {navContent(false)}
      </aside>

      {mobileOpen ? (
        <div
          role="dialog"
          aria-modal="true"
          aria-label="Mobile navigation"
          onKeyDown={(evt) => {
            if (evt.key === 'Escape') {
              onCloseMobile();
            }
          }}
          className="fixed inset-0 z-[var(--cipher-z-modal)] flex lg:hidden"
        >
          <div
            className="fixed inset-0 bg-[var(--cipher-backdrop)]"
            onClick={onCloseMobile}
            aria-hidden="true"
          />
          <aside className="relative z-10 h-full w-64 border-r border-[var(--cipher-border-strong)] shadow-[var(--cipher-shadow-lg)]">
            {navContent(true)}
          </aside>
        </div>
      ) : null}
    </>
  );
}

export interface TopNavigationProps {
  workspaceLabel: string;
  environmentTag?: string;
  onOpenMobileNav: () => void;
  notifications?: NotificationItemShell[];
  officerName?: string;
  roleLabel?: string;
  departmentLabel?: string;
  rightSlot?: ReactNode;
}

export function TopNavigation({
  workspaceLabel,
  environmentTag = 'Demo Preview',
  onOpenMobileNav,
  notifications = [],
  officerName = 'A. Deshmukh',
  roleLabel = 'Triage Supervisor',
  departmentLabel = 'Multi-Domain Command Unit',
  rightSlot,
}: TopNavigationProps) {
  return (
    <header className="sticky top-0 z-[var(--cipher-z-header)] flex h-[var(--cipher-header-height)] items-center justify-between gap-3 border-b border-[var(--cipher-border)] bg-[var(--cipher-surface)]/95 px-4 backdrop-blur-xs">
      <div className="flex min-w-0 items-center gap-2.5">
        <IconButton
          aria-label="Open navigation menu"
          variant="secondary"
          icon={<Menu className="h-4 w-4" aria-hidden="true" />}
          onClick={onOpenMobileNav}
          className="lg:hidden"
        />
        <span
          title={workspaceLabel}
          className="truncate text-sm font-semibold text-[var(--cipher-text-primary)]"
        >
          {workspaceLabel}
        </span>
        <span className="hidden shrink-0 rounded-[var(--cipher-radius-xs)] border border-[var(--cipher-warning)]/45 bg-[var(--cipher-warning-subtle)] px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wider text-[var(--cipher-warning)] sm:inline-flex">
          {environmentTag}
        </span>
      </div>

      <div className="flex shrink-0 items-center gap-1.5 sm:gap-2.5">
        {rightSlot}
        <NotificationPanelShell items={notifications} />
        <ProfileMenuShell
          officerName={officerName}
          roleLabel={roleLabel}
          departmentLabel={departmentLabel}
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
  footerNote,
  children,
}: AppShellProps) {
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);

  return (
    <div className="flex min-h-screen bg-[var(--cipher-bg)] text-[var(--cipher-text-primary)]">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:top-2 focus:left-2 focus:z-[var(--cipher-z-toast)] focus:rounded-[var(--cipher-radius-sm)] focus:bg-[var(--cipher-accent)] focus:px-3 focus:py-1.5 focus:text-xs focus:font-semibold focus:text-[var(--cipher-text-inverse)]"
      >
        Skip to main content
      </a>

      <Sidebar
        groups={navGroups}
        collapsed={collapsed}
        onToggleCollapse={() => {
          setCollapsed((prev) => !prev);
        }}
        mobileOpen={mobileOpen}
        onCloseMobile={() => {
          setMobileOpen(false);
        }}
        footerNote={footerNote}
      />

      <div className="flex min-w-0 flex-1 flex-col">
        <TopNavigation
          workspaceLabel={workspaceLabel}
          environmentTag={environmentTag}
          onOpenMobileNav={() => {
            setMobileOpen(true);
          }}
          notifications={notifications}
          officerName={officerName}
          roleLabel={roleLabel}
          departmentLabel={departmentLabel}
          rightSlot={headerRightSlot}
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
