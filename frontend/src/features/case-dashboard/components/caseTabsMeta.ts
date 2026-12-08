export type CaseTabId =
  | 'overview'
  | 'evidence'
  | 'intelligence'
  | 'workflow'
  | 'prediction'
  | 'timeline'
  | 'reports';

export interface CaseTabDefinition {
  id: CaseTabId;
  label: string;
  shortLabel: string;
  modules: string;
}

export const CASE_TABS: readonly CaseTabDefinition[] = [
  {
    id: 'overview',
    label: 'Overview & Intake',
    shortLabel: 'Overview',
    modules: 'M01 · M02 · M03 · M05 · M06',
  },
  {
    id: 'evidence',
    label: 'Evidence & Location',
    shortLabel: 'Evidence',
    modules: 'M07 · M08',
  },
  {
    id: 'intelligence',
    label: 'AI & Intelligence',
    shortLabel: 'Intelligence',
    modules: 'M04 · M09 · M10',
  },
  {
    id: 'workflow',
    label: 'Investigation & Workflow',
    shortLabel: 'Investigation',
    modules: 'M13 · M14 · M15 · M16',
  },
  {
    id: 'prediction',
    label: 'Timeline, SLA & Prediction',
    shortLabel: 'Timeline & SLA',
    modules: 'M11 · M12 · M18',
  },
  {
    id: 'timeline',
    label: 'Communication & Citizen Outreach',
    shortLabel: 'Communication',
    modules: 'M17 · M02',
  },
  {
    id: 'reports',
    label: 'Reports & Audit',
    shortLabel: 'Reports',
    modules: 'M19 · M20 · M21',
  },
] as const;

const TAB_ALIASES: Record<string, CaseTabId> = {
  overview: 'overview',
  evidence: 'evidence',
  intelligence: 'intelligence',
  workflow: 'workflow',
  investigation: 'workflow',
  prediction: 'prediction',
  sla: 'prediction',
  'timeline-sla': 'prediction',
  timeline: 'timeline',
  communication: 'timeline',
  comms: 'timeline',
  reports: 'reports',
  audit: 'reports',
};

export function normalizeCaseTab(rawTab: string | null): CaseTabId {
  if (!rawTab) return 'overview';
  const normalized = rawTab.trim().toLowerCase();
  return TAB_ALIASES[normalized] ?? 'overview';
}
