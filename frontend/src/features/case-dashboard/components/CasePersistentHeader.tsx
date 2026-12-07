import { ArrowLeft, CalendarClock, ShieldAlert } from 'lucide-react';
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
import { formatCaseTimestamp } from './formatCaseDate';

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
  const registeredTs = formatCaseTimestamp(detail.submitted_at);
  const updatedTs = formatCaseTimestamp(detail.updated_at);
  const hasAssignedOfficer = Boolean(
    detail.assigned_officer_name && detail.assigned_officer_name.trim().length > 0,
  );

  return (
    <div className="space-y-3">
      <PageHeader
        title={`${detail.case_reference} — ${detail.title}`}
        subtitle={detail.summary}
        breadcrumbs={[
          { label: 'Authorized Queue', to: backTarget },
          { label: detail.case_reference },
        ]}
        badge={
          <div className="flex flex-wrap items-center gap-1.5">
            <EmergencyIndicator
              active={detail.is_emergency}
              label={detail.is_emergency ? 'Emergency' : 'Standard'}
            />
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
        className="space-y-2.5 rounded-[var(--cipher-radius-md)] border border-[var(--cipher-border)] bg-[var(--cipher-surface)] px-4 py-3"
      >
        <h2 className="sr-only">Case Header Status and Assignment Summary</h2>
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-2">
            <CaseReference
              trackingCode={detail.case_reference}
              internalId={
                detail.grievance_id !== detail.case_reference
                  ? `${detail.grievance_id} · ${detail.workspace_id}`
                  : detail.workspace_id
              }
            />
            <DomainBadge domain={detail.domain_id} subdomain={detail.category_label} />
            <PriorityBadge priority={detail.priority} />
            <SeverityBadge severity={detail.severity} />
            <SLAIndicator
              state={detail.sla_state}
              remainingLabel={formatSlaText(detail)}
            />
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <AssignmentIndicator
              department={detail.department_id || 'Unassigned Department'}
              officerName={detail.assigned_officer_name}
              unassignedLabel="Unassigned (No officer allocated)"
            />
            {!hasAssignedOfficer ? (
              <span className="rounded-[var(--cipher-radius-xs)] border border-[var(--cipher-warning)]/40 bg-[var(--cipher-warning-subtle)] px-1.5 py-0.5 text-[11px] font-medium text-[var(--cipher-warning)]">
                Awaiting Allocation
              </span>
            ) : null}
          </div>
        </div>

        <div className="flex flex-wrap items-center justify-between gap-2 border-t border-[var(--cipher-border)]/70 pt-2 text-xs text-[var(--cipher-text-secondary)]">
          <div className="flex flex-wrap items-center gap-x-4 gap-y-1">
            <span className="inline-flex items-center gap-1.5">
              <CalendarClock
                className="h-3.5 w-3.5 text-[var(--cipher-info)]"
                aria-hidden="true"
              />
              <span>
                <strong className="font-medium text-[var(--cipher-text-primary)]">
                  Registered:
                </strong>{' '}
                <time dateTime={detail.submitted_at}>{registeredTs.localDisplay}</time>
              </span>
              <span className="font-mono text-[11px] opacity-85">
                (UTC: {registeredTs.utcIso})
              </span>
            </span>
            <span>
              <strong className="font-medium text-[var(--cipher-text-primary)]">
                Updated:
              </strong>{' '}
              <time dateTime={detail.updated_at}>{updatedTs.localDisplay}</time>
            </span>
          </div>
          <span className="text-[11px]">
            {definition?.display_name
              ? `${definition.display_name} · Schema v${definition.schema_version} · Version ${String(detail.version)}`
              : `Individual Case Intelligence · Version ${String(detail.version)}`}
          </span>
        </div>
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
