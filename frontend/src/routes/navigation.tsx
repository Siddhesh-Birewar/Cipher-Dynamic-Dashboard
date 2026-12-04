import { FileSearch, FolderKanban, LogIn, Palette, Shield } from 'lucide-react';
import type { NavGroup, NotificationItemShell } from '@/shared/components/layout';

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
          label: 'Department Queue',
          to: '/dashboard/admin',
          icon: <Shield className="h-4 w-4" />,
          badge: 'Live',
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
          badge: 'Dev',
        },
      ],
    });
  }

  groups.push({
    id: 'dashboards',
    title: 'Dashboard Previews',
    items: [
      {
        id: 'admin-preview',
        label: 'Administrator Queue',
        to: '/preview/admin',
        icon: <FolderKanban className="h-4 w-4" />,
        badge: 'Preview',
      },
      {
        id: 'case-preview',
        label: 'Case Intelligence',
        to: '/preview/case/CIP-DEMO-2026-0042',
        icon: <FileSearch className="h-4 w-4" />,
        badge: 'Preview',
      },
    ],
  });

  if (includeShowcase) {
    groups.push({
      id: 'development',
      title: 'Design Foundation',
      items: [
        {
          id: 'design-system',
          label: 'Design System',
          to: '/dev/design-system',
          icon: <Palette className="h-4 w-4" />,
          badge: 'Dev',
        },
      ],
    });
  }

  return groups;
}

export const DEMO_NOTIFICATIONS: NotificationItemShell[] = [
  {
    id: 'n1',
    title: 'SLA Warning (Demo)',
    detail: 'Case CIP-DEMO-2026-0042 is within 4h of triage SLA.',
    timestamp: '10m ago',
    unread: true,
  },
  {
    id: 'n2',
    title: 'Design System Active',
    detail: 'CIPHER Foundation v0.1.0 shared shell and dynamic engine loaded.',
    timestamp: '1h ago',
    unread: false,
  },
];
