import { UnavailableState } from '@/shared/components/feedback';
import { ContentGrid, SectionHeader } from '@/shared/components/layout';

export interface OperationalReadinessPanelProps {
  canExportMasked: boolean;
}

export function OperationalReadinessPanel({
  canExportMasked,
}: OperationalReadinessPanelProps) {
  return (
    <section
      aria-label="Operational Readiness and Upcoming Capabilities"
      className="space-y-3"
    >
      <SectionHeader
        title="Operational Readiness & Upcoming Capabilities"
        description="Features explicitly deferred until dedicated backend endpoints or validated ML artifacts are available."
      />

      <ContentGrid columns={3}>
        <UnavailableState
          title="SLA Breach & Turnaround Trend"
          badgeText="Pending API"
          reason="Time-series SLA aggregation endpoint is not yet available on the backend."
        />
        <UnavailableState
          title="Resolution Time Forecast Summary"
          badgeText="Model Pending"
          reason="Department-level resolution prediction summaries await validated T00–T14 model integration."
        />
        <UnavailableState
          title="Masked Queue Export (CSV)"
          badgeText="Pending Endpoint"
          reason={
            canExportMasked
              ? 'Your active role includes masked export permission (can_export_masked), pending the server-side CSV export endpoint.'
              : 'Server-side masked CSV export endpoint is pending, and your active role does not grant export permission.'
          }
        />
      </ContentGrid>
    </section>
  );
}
