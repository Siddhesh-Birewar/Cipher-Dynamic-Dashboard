import { FileSearch, FolderKanban, Palette } from 'lucide-react';
import type { NavGroup, NotificationItemShell } from '@/shared/components/layout';

export function isDesignShowcaseEnabled(): boolean {
  return import.meta.env.DEV || import.meta.env.VITE_ENABLE_DESIGN_SHOWCASE === 'true';
}

export function buildSharedNavGroups(includeShowcase: boolean): NavGroup[] {
  const previewItems = [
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
  ];

  const groups: NavGroup[] = [
    {
      id: 'dashboards',
      title: 'Dashboard Previews',
      items: previewItems,
    },
  ];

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
    detail: 'D02 shared shell and component tokens loaded.',
    timestamp: '1h ago',
    unread: false,
  },
];
