import { useState, type ReactNode } from 'react';
import { Info, Lock, ShieldAlert, SlidersHorizontal } from 'lucide-react';
import { FeatureAvailabilityRenderer } from '@/engine/renderer/FeatureAvailabilityRenderer';
import { WidgetRenderer, type CaseDashboardDefinition } from '@/engine';
import type { CaseSlaStatusApiResponse, GrievanceDetail } from '@/shared/api';
import {
  resolveAdministratorName,
  useAdminNameOverrides,
} from '@/shared/auth/administratorAliases';
import { EditorialDrawer, EditorialLine } from '@/shared/components/editorial';
import { EmergencyIndicator } from '@/shared/components/grievance';
import { Button } from '@/shared/components/ui';
import {
  formatDepartmentLabel,
  formatRelativeElapsed,
  getDomainPresentation,
  getPriorityPresentation,
  getSeverityPresentation,
  getStatusPresentation,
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
      label: 'SLA Completed',
      deadlineIso: caseSla?.effective_deadline_at,
    };
  }
  if (slaState === 'PAUSED') {
    return {
      state: slaState,
      label: 'SLA Paused',
      deadlineIso: caseSla?.effective_deadline_at,
    };
  }
  if (slaState === 'NOT_APPLICABLE' || slaState === 'UNAVAILABLE') {
    return {
      state: slaState,
      label: slaState === 'UNAVAILABLE' ? 'SLA Unavailable' : 'SLA N/A',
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
      label: `SLA Breached · ${String(Number(hrs.toFixed(1)))}h overdue`,
      deadlineIso: caseSla?.effective_deadline_at,
    };
  }
  if (slaState === 'AT_RISK') {
    return {
      state: 'AT_RISK',
      label: `SLA At risk · ${String(Number(remainingHours.toFixed(1)))}h remaining`,
      deadlineIso: caseSla?.effective_deadline_at,
    };
  }
  return {
    state: slaState,
    label: `SLA On track · ${String(Number(remainingHours.toFixed(1)))}h remaining`,
    deadlineIso: caseSla?.effective_deadline_at,
  };
}

function cleanCaseHeadingTitle(title: string, caseReference: string): string {
  const escaped = caseReference.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
  return title.replace(new RegExp(`^${escaped}\\s*[—:-]+\\s*`, 'i'), '').trim() || title;
}

export interface CasePersistentHeaderProps {
  detail: GrievanceDetail;
  definition?: CaseDashboardDefinition;
  caseSla?: CaseSlaStatusApiResponse | null;
  backTarget?: string;
  statusActionsContent?: ReactNode;
}

export function CasePersistentHeader({
  detail,
  definition,
  caseSla,
  statusActionsContent,
}: CasePersistentHeaderProps) {
  const [actionsOpen, setActionsOpen] = useState(false);
  const [techDrawerOpen, setTechDrawerOpen] = useState(false);
  useAdminNameOverrides();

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

  const domainMeta = getDomainPresentation(detail.domain_id);
  const priorityMeta = getPriorityPresentation(detail.priority);
  const severityMeta = getSeverityPresentation(detail.severity);
  const statusMeta = getStatusPresentation(detail.status);
  const cleanTitle = cleanCaseHeadingTitle(detail.title, detail.case_reference);
  const officerLabel = detail.assigned_officer_name?.trim()
    ? resolveAdministratorName(detail.assigned_officer_name, {
        actorId: detail.assigned_officer_id,
      })
    : 'Unassigned';

  return (
    <div className="space-y-4">
      <header className="space-y-3 border-b border-[var(--cipher-editorial-line)] pb-5">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between sm:gap-4">
          <div className="min-w-0 flex-1 space-y-1.5">
            <p className="text-xs font-medium tracking-[0.06em] uppercase text-[var(--cipher-text-muted)]">
              <span>{detail.case_reference}</span>
              {' · '}
              <span>{domainMeta.label}</span>
              {detail.category_label ? ` · ${detail.category_label}` : ''}
            </p>
            <h1 className="font-[var(--cipher-font-heading)] text-[26px] font-semibold leading-[1.2] tracking-[-0.02em] text-[var(--cipher-text-primary)] sm:text-[30px]">
              {cleanTitle}
            </h1>
          </div>

          <div className="flex shrink-0 flex-wrap items-center gap-1.5">
            <Button
              variant="primary"
              size="sm"
              className="min-h-10 sm:min-h-9"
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
              aria-label="Technical details"
              title="Technical details"
              className="min-h-10 px-2 text-xs text-[var(--cipher-text-muted)] hover:text-[var(--cipher-text-primary)] sm:min-h-9"
              onClick={() => {
                setTechDrawerOpen(true);
              }}
            >
              <Info className="h-3.5 w-3.5" aria-hidden="true" />
              <span className="sr-only">Technical details</span>
            </Button>
          </div>
        </div>

        {/* Calm typographic status summary line matching Template 01 .meta */}
        <section
          aria-label="Case status and immediate alerts"
          className="flex flex-wrap items-center gap-x-4 gap-y-1.5 pt-1 text-sm text-[var(--cipher-text-secondary)]"
        >
          <h2 className="sr-only">Case Status Summary</h2>
          {detail.is_emergency ? <EmergencyIndicator active label="Emergency" /> : null}
          <span
            className={
              priorityMeta.tone === 'critical'
                ? 'font-semibold text-[var(--cipher-critical)]'
                : priorityMeta.tone === 'warning'
                  ? 'font-medium text-[var(--cipher-warning)]'
                  : 'font-medium text-[var(--cipher-text-primary)]'
            }
          >
            ● {priorityMeta.label}
          </span>
          <span className="font-medium text-[var(--cipher-text-primary)]">
            {statusMeta.label}
          </span>
          <span>{officerLabel}</span>
          {liveSla.state === 'BREACHED' ? (
            <span className="font-semibold text-[var(--cipher-critical)]">
              {liveSla.label}
            </span>
          ) : liveSla.state === 'AT_RISK' ? (
            <span className="font-medium text-[var(--cipher-warning)]">
              {liveSla.label}
            </span>
          ) : null}
          {!detail.can_current_user_mutate ? (
            <span className="inline-flex items-center gap-1 text-xs font-medium text-[var(--cipher-info)]">
              <ShieldAlert className="h-3.5 w-3.5" aria-hidden="true" />
              Read-only access
            </span>
          ) : null}
        </section>
      </header>

      {restrictedWidget ? (
        <WidgetRenderer
          widget={restrictedWidget}
          grievance={detail}
          workflow={definition?.workflow}
        />
      ) : detail.is_restricted ? (
        <div
          role="note"
          aria-label="Restricted case privacy notice"
          className="rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-notice-border)] bg-[var(--cipher-notice-bg)] px-4 py-2.5 text-sm text-[var(--cipher-notice-text)]"
        >
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <Lock className="h-4 w-4 shrink-0" aria-hidden="true" />
              <span className="font-medium">
                Restricted case — Protected category under active clearance controls.
              </span>
            </div>
            <span className="text-xs font-semibold">Restricted Clearance</span>
          </div>
          <details className="mt-1.5 text-xs text-[var(--cipher-text-secondary)]">
            <summary className="cursor-pointer font-medium text-[var(--cipher-notice-text)] hover:underline">
              Policy &amp; safeguarding details
            </summary>
            <p className="mt-1.5 leading-relaxed">
              Public exports, automated inference without human verification, and
              unauthorized media previews remain blocked by backend policy. Authorized
              access events are recorded in the tamper-evident audit log.
            </p>
          </details>
        </div>
      ) : null}

      <EditorialDrawer
        open={actionsOpen}
        onOpenChange={setActionsOpen}
        title="Officer Assignment & Case Actions"
        description={`${detail.case_reference} · ${statusMeta.label}`}
      >
        <div className="space-y-5">
          <div className="space-y-2 border-b border-[var(--cipher-editorial-line)] pb-4">
            <p className="text-xs font-medium text-[var(--cipher-text-muted)]">
              Current assignment &amp; timeline
            </p>
            <EditorialLine label="Assigned Officer" value={officerLabel} />
            <EditorialLine
              label="Handling Department"
              value={formatDepartmentLabel(detail.department_id)}
            />
            <EditorialLine label="Live SLA Status" value={liveSla.label} />
            <EditorialLine
              label="Registered"
              value={`${registeredTs.localDisplay} (${elapsedAge})`}
            />
          </div>
          <CaseAssignmentControl
            detail={detail}
            onAssigned={() => {
              setActionsOpen(false);
            }}
          />
          {statusActionsContent ? (
            <div className="border-t border-[var(--cipher-editorial-line)] pt-5">
              {statusActionsContent}
            </div>
          ) : null}
        </div>
      </EditorialDrawer>

      <EditorialDrawer
        open={techDrawerOpen}
        onOpenChange={setTechDrawerOpen}
        title="Technical & Configuration Details"
        description="Schema provenance, raw timestamps, and runtime capabilities for authorized verification"
      >
        <div className="space-y-4">
          <div className="space-y-2">
            <EditorialLine
              label="Public Tracking Reference"
              value={detail.case_reference}
            />
            <EditorialLine label="Internal Record ID" value={detail.grievance_id} />
            <EditorialLine label="Workspace ID" value={detail.workspace_id} />
            <EditorialLine
              label="Department Code"
              value={detail.department_id || 'Unassigned'}
            />
            <EditorialLine
              label="Severity"
              value={`${severityMeta.label} (${detail.severity})`}
            />
            <EditorialLine
              label="Domain / Category IDs"
              value={`${detail.domain_id} · ${detail.category_id}`}
            />
            <EditorialLine
              label="Registered (Local / UTC)"
              value={`${registeredTs.localDisplay} · UTC: ${registeredTs.utcIso}`}
            />
            <EditorialLine
              label="Updated (Local / UTC)"
              value={`${updatedTs.localDisplay} · UTC: ${updatedTs.utcIso}`}
            />
            {deadlineTs ? (
              <EditorialLine
                label="SLA Target (Local / UTC)"
                value={`${deadlineTs.localDisplay} · UTC: ${deadlineTs.utcIso}`}
              />
            ) : null}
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

          {definition ? (
            <div className="border-t border-[var(--cipher-editorial-line)] pt-4">
              <FeatureAvailabilityRenderer
                features={definition.feature_availability}
                sensitivityRestrictions={definition.sensitivity_restrictions}
                isFallback={definition.is_fallback}
                fallbackReason={definition.fallback_reason}
              />
            </div>
          ) : null}
        </div>
      </EditorialDrawer>
    </div>
  );
}
