import { useState } from 'react';
import {
  ArrowLeft,
  CalendarClock,
  Info,
  ShieldAlert,
  SlidersHorizontal,
} from 'lucide-react';
import { Link } from 'react-router-dom';
import { WidgetRenderer, type CaseDashboardDefinition } from '@/engine';
import type { CaseSlaStatusApiResponse, GrievanceDetail } from '@/shared/api';
import { EditorialDrawer, EditorialLine } from '@/shared/components/editorial';
import {
  AssignmentIndicator,
  DomainBadge,
  EmergencyIndicator,
  PriorityBadge,
  SeverityBadge,
  SLAIndicator,
  StatusBadge,
} from '@/shared/components/grievance';
import { Button } from '@/shared/components/ui';
import {
  formatDepartmentLabel,
  formatRelativeElapsed,
} from '@/shared/utils/grievance-presentation';
import { CaseAssignmentControl } from './CaseAssignmentControl';
import { formatCaseTimestamp } from './formatCaseDate';

function resolveLiveSla(
  detail: GrievanceDetail,
  caseSla?: CaseSlaStatusApiResponse | null,
): { state: string; label: string; deadlineIso?: string | null } {
  const slaState: string = caseSla?.sla_state ?? detail.sla_state;
  const overdueHours = caseSla?.overdue_hours;
  const remainingHours =
    typeof caseSla?.remaining_hours === 'number'
      ? caseSla.remaining_hours
      : detail.sla_remaining_hours;

  if (slaState === 'COMPLETED') {
    return {
      state: slaState,
      label: 'Completed',
      deadlineIso: caseSla?.effective_deadline_at,
    };
  }
  if (slaState === 'PAUSED') {
    return {
      state: slaState,
      label: 'Paused',
      deadlineIso: caseSla?.effective_deadline_at,
    };
  }
  if (slaState === 'NOT_APPLICABLE' || slaState === 'UNAVAILABLE') {
    return {
      state: slaState,
      label: slaState === 'UNAVAILABLE' ? 'Unavailable' : 'N/A',
      deadlineIso: caseSla?.effective_deadline_at,
    };
  }
  if (
    slaState === 'BREACHED' ||
    (typeof overdueHours === 'number' && overdueHours > 0) ||
    remainingHours < 0
  ) {
    const hrs =
      typeof overdueHours === 'number' && overdueHours > 0
        ? overdueHours
        : Math.abs(remainingHours);
    return {
      state: 'BREACHED',
      label: `${String(Number(hrs.toFixed(1)))}h overdue`,
      deadlineIso: caseSla?.effective_deadline_at,
    };
  }
  return {
    state: slaState,
    label: `${String(Number(remainingHours.toFixed(1)))}h remaining`,
    deadlineIso: caseSla?.effective_deadline_at,
  };
}

export interface CasePersistentHeaderProps {
  detail: GrievanceDetail;
  definition?: CaseDashboardDefinition;
  caseSla?: CaseSlaStatusApiResponse | null;
  backTarget: string;
}

export function CasePersistentHeader({
  detail,
  definition,
  caseSla,
  backTarget,
}: CasePersistentHeaderProps) {
  const [actionsOpen, setActionsOpen] = useState(false);
  const [techDrawerOpen, setTechDrawerOpen] = useState(false);

  const restrictedWidget = definition?.widgets.find(
    (w) => w.widget_type === 'RESTRICTED_NOTICE',
  );
  const registeredTs = formatCaseTimestamp(detail.submitted_at);
  const updatedTs = formatCaseTimestamp(detail.updated_at);
  const elapsedAge = formatRelativeElapsed(detail.submitted_at);
  const liveSla = resolveLiveSla(detail, caseSla);
  const deadlineTs = liveSla.deadlineIso
    ? formatCaseTimestamp(liveSla.deadlineIso)
    : null;
  const hasAssignedOfficer = Boolean(
    detail.assigned_officer_name && detail.assigned_officer_name.trim().length > 0,
  );

  return (
    <div className="space-y-4">
      <header className="space-y-3 border-b border-[var(--cipher-editorial-line)] pb-5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex flex-wrap items-center gap-2">
            <Link
              to={backTarget}
              aria-label="Back to Queue"
              className="inline-flex min-h-9 items-center gap-1 text-xs font-medium text-[var(--cipher-brass-link)] hover:underline focus-visible:outline-2 focus-visible:outline-[var(--cipher-focus-ring)]"
            >
              <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Authorized Queue</span>
            </Link>
            <span className="text-xs text-[var(--cipher-text-muted)]">/</span>
            <span className="font-mono text-xs font-semibold text-[var(--cipher-text-primary)]">
              {detail.case_reference}
            </span>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <Button
              variant="secondary"
              size="sm"
              className="min-h-10 sm:min-h-8"
              onClick={() => {
                setActionsOpen(true);
              }}
            >
              <SlidersHorizontal className="h-3.5 w-3.5" aria-hidden="true" />
              Assign / Act
            </Button>
            <Button
              variant="ghost"
              size="sm"
              className="min-h-10 sm:min-h-8"
              onClick={() => {
                setTechDrawerOpen(true);
              }}
            >
              <Info className="h-3.5 w-3.5" aria-hidden="true" />
              Technical Metadata
            </Button>
          </div>
        </div>

        <div className="space-y-2">
          <h1 className="font-[var(--cipher-font-heading)] text-xl font-bold tracking-tight text-[var(--cipher-text-primary)] sm:text-2xl">
            {detail.case_reference} — {detail.title}
          </h1>
          {detail.summary ? (
            <p className="max-w-3xl text-sm leading-relaxed text-[var(--cipher-text-secondary)]">
              {detail.summary}
            </p>
          ) : null}
        </div>

        <section
          aria-label="Persistent case status and assignment strip"
          className="space-y-3 pt-1"
        >
          <h2 className="sr-only">Case Header Status and Assignment Summary</h2>
          <div className="flex flex-wrap items-center justify-between gap-2.5">
            <div className="flex flex-wrap items-center gap-1.5">
              <EmergencyIndicator
                active={detail.is_emergency}
                label={detail.is_emergency ? 'Emergency' : 'Standard'}
              />
              <StatusBadge status={detail.status} compact />
              <DomainBadge domain={detail.domain_id} subdomain={detail.category_label} />
              <PriorityBadge priority={detail.priority} />
              <SeverityBadge severity={detail.severity} />
              <SLAIndicator state={liveSla.state} remainingLabel={liveSla.label} />
              {definition?.is_fallback ? (
                <span className="rounded-[var(--cipher-radius-xs)] border border-[var(--cipher-notice-border)] bg-[var(--cipher-notice-bg)] px-2 py-0.5 text-[11px] font-medium text-[var(--cipher-notice-text)]">
                  Generic Fallback
                </span>
              ) : null}
              {!detail.can_current_user_mutate ? (
                <span className="inline-flex items-center gap-1 rounded-[var(--cipher-radius-xs)] border border-[var(--cipher-info)]/40 bg-[var(--cipher-info-subtle)] px-2 py-0.5 text-[11px] font-semibold text-[var(--cipher-info)]">
                  <ShieldAlert className="h-3 w-3" aria-hidden="true" />
                  Read-Only Access
                </span>
              ) : null}
            </div>

            <div className="flex flex-wrap items-center gap-2">
              <AssignmentIndicator
                department={detail.department_id || 'Unassigned Department'}
                officerName={detail.assigned_officer_name}
                unassignedLabel="Unassigned (No officer allocated)"
              />
              {!hasAssignedOfficer ? (
                <span className="rounded-[var(--cipher-radius-xs)] border border-[var(--cipher-notice-border)] bg-[var(--cipher-notice-bg)] px-1.5 py-0.5 text-[11px] font-medium text-[var(--cipher-notice-text)]">
                  Awaiting Allocation
                </span>
              ) : null}
            </div>
          </div>

          <div className="flex flex-wrap items-center justify-between gap-x-5 gap-y-1.5 rounded-[var(--cipher-radius-sm)] bg-[var(--cipher-bg)] px-3 py-2 text-xs text-[var(--cipher-text-secondary)]">
            <div className="flex flex-wrap items-center gap-x-4 gap-y-1">
              <span className="inline-flex items-center gap-1.5">
                <CalendarClock
                  className="h-3.5 w-3.5 text-[var(--cipher-brass-link)]"
                  aria-hidden="true"
                />
                <span>
                  <strong className="font-medium text-[var(--cipher-text-primary)]">
                    Registered:
                  </strong>{' '}
                  <time dateTime={detail.submitted_at}>{registeredTs.localDisplay}</time>
                </span>
                <span className="font-mono text-[11px] opacity-80">
                  (UTC: {registeredTs.utcIso})
                </span>
                <span className="text-[11px] text-[var(--cipher-text-muted)]">
                  · {elapsedAge}
                </span>
              </span>
              <span>
                <strong className="font-medium text-[var(--cipher-text-primary)]">
                  Updated:
                </strong>{' '}
                <time dateTime={detail.updated_at}>{updatedTs.localDisplay}</time>
              </span>
            </div>

            {deadlineTs ? (
              <span className="text-[11px]">
                <strong className="font-medium text-[var(--cipher-text-primary)]">
                  SLA Target:
                </strong>{' '}
                <time dateTime={deadlineTs.utcIso}>{deadlineTs.localDisplay}</time>
              </span>
            ) : null}
          </div>
        </section>
      </header>

      {restrictedWidget ? (
        <WidgetRenderer
          widget={restrictedWidget}
          grievance={detail}
          workflow={definition?.workflow}
        />
      ) : null}

      <EditorialDrawer
        open={actionsOpen}
        onOpenChange={setActionsOpen}
        title="Officer Assignment & Case Actions"
        description={`${detail.case_reference} · Version ${String(detail.version)}`}
      >
        <div className="space-y-5">
          <div className="space-y-2 border-b border-[var(--cipher-editorial-line)] pb-4">
            <p className="text-xs font-semibold uppercase tracking-[0.07em] text-[var(--cipher-text-muted)]">
              Current Allocation
            </p>
            <EditorialLine
              label="Assigned Officer"
              value={detail.assigned_officer_name ?? 'Unassigned'}
            />
            <EditorialLine
              label="Handling Department"
              value={formatDepartmentLabel(detail.department_id)}
            />
            <EditorialLine label="Live SLA Status" value={liveSla.label} />
          </div>
          <CaseAssignmentControl
            detail={detail}
            onAssigned={() => {
              setActionsOpen(false);
            }}
          />
        </div>
      </EditorialDrawer>

      <EditorialDrawer
        open={techDrawerOpen}
        onOpenChange={setTechDrawerOpen}
        title="Technical & Configuration Metadata"
        description="Schema provenance, versioning, and workspace identifiers"
      >
        <div className="space-y-2">
          <EditorialLine
            label="Public Tracking Reference"
            value={detail.case_reference}
          />
          <EditorialLine label="Internal Record ID" value={detail.grievance_id} />
          <EditorialLine label="Workspace ID" value={detail.workspace_id} />
          <EditorialLine
            label="Domain / Category"
            value={`${detail.domain_id} · ${detail.category_id}`}
          />
          <EditorialLine label="Record Version" value={`v${String(detail.version)}`} />
          <EditorialLine
            label="Resolved Dashboard Config"
            value={definition?.display_name ?? 'Unavailable'}
          />
          {definition ? (
            <>
              <EditorialLine
                label="Config ID & Schema"
                value={`${definition.config_id} (v${definition.schema_version})`}
              />
              <EditorialLine
                label="Resolution Strategy"
                value={definition.provenance.resolution_strategy}
              />
              <EditorialLine
                label="Source Registry File"
                value={definition.provenance.source_filename}
              />
            </>
          ) : null}
        </div>
      </EditorialDrawer>
    </div>
  );
}
