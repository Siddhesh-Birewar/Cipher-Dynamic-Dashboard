import { ArrowLeft, ShieldAlert } from 'lucide-react';
import { Link } from 'react-router-dom';
import { WidgetRenderer, type CaseDashboardDefinition } from '@/engine';
import type { GrievanceDetail } from '@/shared/api';
import {
  AssignmentIndicator,
  CaseReference,
  DomainBadge,
  EmergencyIndicator,
  PriorityBadge,
  SeverityBadge,
  SLAIndicator,
  StatusBadge,
} from '@/shared/components/grievance';
import { PageHeader } from '@/shared/components/layout';
import { Button } from '@/shared/components/ui';

function formatSlaText(detail: GrievanceDetail): string {
  if (detail.sla_state === 'BREACHED' || detail.sla_remaining_hours < 0) {
    return `Breached (${String(Math.abs(detail.sla_remaining_hours))}h overdue)`;
  }
  return `${String(detail.sla_remaining_hours)}h remaining`;
}

export interface CasePersistentHeaderProps {
  detail: GrievanceDetail;
  definition?: CaseDashboardDefinition;
  backTarget: string;
}

export function CasePersistentHeader({
  detail,
  definition,
  backTarget,
}: CasePersistentHeaderProps) {
  const restrictedWidget = definition?.widgets.find(
    (w) => w.widget_type === 'RESTRICTED_NOTICE',
  );

  return (
    <div className="space-y-3">
      <PageHeader
        title={`${detail.case_reference} — ${detail.title}`}
        subtitle={
          definition?.display_name
            ? `${definition.display_name} (Schema v${definition.schema_version} · Version ${String(detail.version)}).`
            : `Individual Case Intelligence view (Version ${String(detail.version)}).`
        }
        breadcrumbs={[
          { label: 'Authorized Queue', to: backTarget },
          { label: detail.case_reference },
        ]}
        badge={
          <div className="flex flex-wrap items-center gap-1.5">
            {detail.is_emergency ? <EmergencyIndicator active label="Emergency" /> : null}
            <StatusBadge status={detail.status} compact />
            {definition?.is_fallback ? (
              <span className="rounded-[var(--cipher-radius-xs)] border border-[var(--cipher-warning)]/45 bg-[var(--cipher-warning-subtle)] px-2 py-0.5 text-[11px] font-semibold text-[var(--cipher-warning)]">
                Generic Fallback
              </span>
            ) : null}
            {!detail.can_current_user_mutate ? (
              <span className="inline-flex items-center gap-1 rounded-[var(--cipher-radius-xs)] border border-[var(--cipher-info)]/45 bg-[var(--cipher-info-subtle)] px-2 py-0.5 text-[11px] font-semibold text-[var(--cipher-info)]">
                <ShieldAlert className="h-3 w-3" aria-hidden="true" />
                Read-Only Access
              </span>
            ) : null}
          </div>
        }
        actions={
          <Button variant="secondary" size="sm" className="whitespace-nowrap" asChild>
            <Link to={backTarget}>
              <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
              Back to Queue
            </Link>
          </Button>
        }
      />

      <section
        aria-label="Persistent case status and assignment strip"
        className="flex flex-wrap items-center justify-between gap-3 rounded-[var(--cipher-radius-md)] border border-[var(--cipher-border)] bg-[var(--cipher-surface)] px-4 py-3"
      >
        <div className="flex flex-wrap items-center gap-2">
          <CaseReference
            trackingCode={detail.case_reference}
            internalId={detail.workspace_id}
          />
          <DomainBadge domain={detail.domain_id} subdomain={detail.category_label} />
          <PriorityBadge priority={detail.priority} />
          <SeverityBadge severity={detail.severity} />
          <SLAIndicator state={detail.sla_state} remainingLabel={formatSlaText(detail)} />
        </div>
        <AssignmentIndicator
          department={detail.department_id}
          officerName={detail.assigned_officer_name}
        />
      </section>

      {restrictedWidget ? (
        <WidgetRenderer
          widget={restrictedWidget}
          grievance={detail}
          workflow={definition?.workflow}
        />
      ) : null}
    </div>
  );
}
