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
    label: 'Workflow & Actions',
    shortLabel: 'Workflow',
    modules: 'M13 · M14 · M15 · M16',
  },
  {
    id: 'prediction',
    label: 'Prediction & SLA',
    shortLabel: 'Prediction',
    modules: 'M11 · M12',
  },
  {
    id: 'timeline',
    label: 'Comms & Timeline',
    shortLabel: 'Timeline',
    modules: 'M17 · M18 · M19',
  },
  {
    id: 'reports',
    label: 'Analytics & Reports',
    shortLabel: 'Reports',
    modules: 'M20 · M21',
  },
] as const;

export function normalizeCaseTab(rawTab: string | null): CaseTabId {
  if (!rawTab) return 'overview';
  const match = CASE_TABS.find((t) => t.id === rawTab);
  return match ? match.id : 'overview';
}
