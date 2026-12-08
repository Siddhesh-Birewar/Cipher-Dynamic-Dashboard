import {
  FileSearch,
  FolderKanban,
  LayoutGrid,
  LogIn,
  Palette,
  Shield,
} from 'lucide-react';
import type {
  NavGroup,
  NavItem,
  NotificationItemShell,
} from '@/shared/components/layout';

export function isDesignShowcaseEnabled(): boolean {
  return import.meta.env.DEV;
}

export function buildSharedNavGroups(
  includeShowcase: boolean,
  isAuthenticated = false,
): NavGroup[] {
  const groups: NavGroup[] = [];

  if (isAuthenticated) {
    groups.push({
      id: 'workspace',
      title: 'Operational Workspace',
      items: [
        {
          id: 'admin-queue',
          label: 'All Grievances',
          to: '/dashboard/admin',
          icon: <LayoutGrid className="h-4 w-4" />,
        },
      ],
    });
  } else if (includeShowcase) {
    groups.push({
      id: 'auth',
      title: 'Authentication',
      items: [
        {
          id: 'dev-login',
          label: 'Dev Persona Sign-In',
          to: '/login',
          icon: <LogIn className="h-4 w-4" />,
        },
      ],
    });
  } else {
    groups.push({
      id: 'previews',
      title: 'Operational Previews',
      items: [
        {
          id: 'admin-preview-fallback',
          label: 'Queue Preview',
          to: '/preview/admin',
          icon: <Shield className="h-4 w-4" />,
        },
      ],
    });
  }

  return groups;
}

export function buildDevToolsNavItems(includeShowcase: boolean): NavItem[] {
  const items: NavItem[] = [
    {
      id: 'admin-preview',
      label: 'Administrator Queue Preview',
      to: '/preview/admin',
      icon: <FolderKanban className="h-3.5 w-3.5" />,
    },
    {
      id: 'case-preview',
      label: 'Case Intelligence Preview',
      to: '/preview/case/CIP-DEMO-2026-0042',
      icon: <FileSearch className="h-3.5 w-3.5" />,
    },
  ];

  if (includeShowcase) {
    items.push({
      id: 'design-system',
      label: 'Design System Showcase',
      to: '/dev/design-system',
      icon: <Palette className="h-3.5 w-3.5" />,
    });
  }

  return items;
}

export const DEMO_NOTIFICATIONS: NotificationItemShell[] = [];
