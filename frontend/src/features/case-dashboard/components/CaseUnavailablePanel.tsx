import { InformationCard } from '@/shared/components/data-display';
import { UnavailableState } from '@/shared/components/feedback';

export interface CaseUnavailablePanelProps {
  title: string;
  moduleCode: string;
  milestone: string;
  reason: string;
  description?: string;
}

export function CaseUnavailablePanel({
  title,
  moduleCode,
  milestone,
  reason,
  description,
}: CaseUnavailablePanelProps) {
  return (
    <InformationCard title={title} description={description}>
      <UnavailableState
        title={`${title} Unavailable`}
        badgeText={`${milestone} Placeholder · ${moduleCode}`}
        reason={reason}
      />
    </InformationCard>
  );
}
