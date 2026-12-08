import type { ComponentType } from 'react';
import { Lock } from 'lucide-react';
import type { GrievanceDetail } from '@/shared/api';
import { InformationCard, KeyValueList } from '@/shared/components/data-display';
import { UnavailableState } from '@/shared/components/feedback';
import {
  AssignmentIndicator,
  CaseReference,
  DomainBadge,
  EmergencyIndicator,
  PredictionAvailabilityIndicator,
  PriorityBadge,
  SeverityBadge,
  SLAIndicator,
  StatusBadge,
  TimelineItem,
} from '@/shared/components/grievance';
import { WorkflowRenderer } from '../workflows';
import type {
  AuthorizedWidgetDescriptor,
  AuthorizedWorkflowRepresentation,
  ResolutionPredictionContract,
} from '../types';

export interface WidgetRenderContext {
  widget: AuthorizedWidgetDescriptor;
  grievance: GrievanceDetail;
  workflow?: AuthorizedWorkflowRepresentation;
  prediction?: ResolutionPredictionContract | null;
}

export type RegisteredWidgetComponent = ComponentType<WidgetRenderContext>;

function formatSlaLabel(grievance: GrievanceDetail): string {
  if (grievance.sla_state === 'BREACHED' || grievance.sla_remaining_hours < 0) {
    return `Breached (${String(Math.abs(grievance.sla_remaining_hours))}h overdue)`;
  }
  return `${String(grievance.sla_remaining_hours)}h remaining`;
}

function formatUnknownValue(val: unknown): string {
  if (val === null || val === undefined) return 'Not provided';
  if (typeof val === 'string' || typeof val === 'number' || typeof val === 'boolean') {
    return String(val);
  }
  return JSON.stringify(val);
}

export function CaseHeaderWidget({ widget, grievance }: WidgetRenderContext) {
  return (
    <InformationCard
      title={widget.title}
      description={`Schema config: ${grievance.config_id ?? 'Fallback'}`}
      headerAction={
        <AssignmentIndicator
          department={grievance.department_id}
          officerName={grievance.assigned_officer_name}
        />
      }
    >
      <div className="flex flex-wrap items-center gap-2 border-b border-[var(--cipher-border)] pb-3">
        <CaseReference
          trackingCode={grievance.case_reference}
          internalId={grievance.workspace_id}
        />
        <DomainBadge domain={grievance.domain_id} subdomain={grievance.category_label} />
        <PriorityBadge priority={grievance.priority} />
        <SeverityBadge severity={grievance.severity} />
        {grievance.is_emergency ? <EmergencyIndicator active label="Emergency" /> : null}
        <StatusBadge status={grievance.status} compact />
      </div>
      <KeyValueList
        className="mt-3"
        items={[
          {
            label: 'Jurisdiction',
            value: `${grievance.jurisdiction_label} (${grievance.jurisdiction_id})`,
          },
          { label: 'Intake Channel', value: grievance.intake_channel },
          { label: 'Submitted At (UTC)', value: grievance.submitted_at, mono: true },
          { label: 'Last Updated (UTC)', value: grievance.updated_at, mono: true },
          { label: 'Masked Citizen Contact', value: grievance.citizen_contact_masked },
          { label: 'Incident Location', value: grievance.incident_location_label },
        ]}
      />
    </InformationCard>
  );
}

export function PriorityStatusStripWidget({ widget, grievance }: WidgetRenderContext) {
  return (
    <InformationCard
      title={widget.title}
      description={`Classification Status: ${grievance.classification_status}`}
    >
      <div className="flex flex-wrap items-center gap-2">
        <PriorityBadge priority={grievance.priority} />
        <SeverityBadge severity={grievance.severity} />
        <StatusBadge status={grievance.status} />
        <SLAIndicator
          state={grievance.sla_state}
          remainingLabel={formatSlaLabel(grievance)}
        />
      </div>
    </InformationCard>
  );
}

export function AssignmentWidget({ widget, grievance }: WidgetRenderContext) {
  return (
    <InformationCard title={widget.title}>
      <AssignmentIndicator
        department={grievance.department_id}
        officerName={grievance.assigned_officer_name}
      />
    </InformationCard>
  );
}

export function OriginalSummaryWidget({ widget, grievance }: WidgetRenderContext) {
  return (
    <InformationCard
      title={widget.title}
      description={
        grievance.classification_confidence_note ?? 'Sanitized intake narrative.'
      }
    >
      <p className="text-sm text-[var(--cipher-text-primary)]">{grievance.summary}</p>
      {grievance.optional_fields_notes ? (
        <p className="mt-2 text-xs text-[var(--cipher-text-secondary)]">
          Note: {grievance.optional_fields_notes}
        </p>
      ) : null}
    </InformationCard>
  );
}

export function FinancialKpiWidget({ widget, grievance }: WidgetRenderContext) {
  const fields = (grievance.dynamic_fields ?? {}) as Record<string, unknown>;
  const reported =
    typeof fields.reported_loss_inr === 'number'
      ? `INR ${fields.reported_loss_inr.toLocaleString('en-IN')}`
      : 'Not provided';
  const recovered =
    typeof fields.verified_recovered_inr === 'number'
      ? `INR ${fields.verified_recovered_inr.toLocaleString('en-IN')}`
      : 'Not provided (Officer Verified Only)';

  return (
    <InformationCard
      title={widget.title}
      description="Reported citizen figures remain separated from officer-verified hold amounts."
    >
      <KeyValueList
        items={[
          { label: 'Citizen-Reported Loss', value: reported, mono: true },
          { label: 'Officer-Verified Recovery', value: recovered, mono: true },
        ]}
      />
    </InformationCard>
  );
}

export function SlaAvailabilityWidget({ widget, grievance }: WidgetRenderContext) {
  return (
    <InformationCard
      title={widget.title}
      description="Deterministic policy SLA deadline (strictly separated from ML survival & breach estimates)."
    >
      <SLAIndicator
        state={grievance.sla_state}
        remainingLabel={formatSlaLabel(grievance)}
      />
      <KeyValueList
        className="mt-3"
        items={[
          { label: 'Policy SLA State', value: grievance.sla_state, mono: true },
          {
            label: 'Deterministic Deadline Window',
            value: formatSlaLabel(grievance),
            mono: true,
          },
          {
            label: 'ML Milestone Breach Prediction',
            value: 'UNIMPLEMENTED (sla_breach_probability = null)',
            mono: true,
          },
        ]}
      />
    </InformationCard>
  );
}

export function WorkflowProgressWidget({ widget, workflow }: WidgetRenderContext) {
  if (!workflow) {
    return (
      <UnavailableState
        title={widget.title}
        badgeText="No Workflow"
        reason={widget.empty_state_message}
      />
    );
  }
  return (
    <InformationCard title={widget.title} description={workflow.display_name}>
      <WorkflowRenderer workflow={workflow} />
    </InformationCard>
  );
}

export function TimelineFeedWidget({ widget, grievance }: WidgetRenderContext) {
  const events = grievance.recent_timeline ?? [];
  return (
    <InformationCard
      title={widget.title}
      description="Durable case timeline & mutation history"
    >
      {events.length === 0 ? (
        <p className="text-xs text-[var(--cipher-text-secondary)]">
          {widget.empty_state_message}
        </p>
      ) : (
        <ol className="space-y-1">
          {events.map((evt, index) => (
            <TimelineItem
              key={evt.event_id}
              title={evt.title}
              timestamp={evt.created_at}
              actor={`${evt.actor_name} (${evt.actor_role})`}
              detail={evt.description}
              isLast={index === events.length - 1}
            />
          ))}
        </ol>
      )}
    </InformationCard>
  );
}

export function EvidencePlaceholderWidget({ widget, grievance }: WidgetRenderContext) {
  return (
    <InformationCard title={widget.title}>
      <UnavailableState
        title={`${String(grievance.evidence_count)} Evidence Attachment Reference(s)`}
        badgeText="D08 Placeholder"
        reason={widget.empty_state_message}
      />
    </InformationCard>
  );
}

export function PredictionAvailabilityWidget({
  widget,
  grievance,
  prediction,
}: WidgetRenderContext) {
  const contract = prediction ?? grievance.prediction_contract;
  const reason = contract?.unavailable_reason ?? grievance.prediction_status.reason;
  const badge = contract?.availability_status ?? grievance.prediction_status.status;

  return (
    <InformationCard
      title={widget.title}
      description="Real-world prospective empirical validation and T14 sealed evaluation remain pending."
      headerAction={<PredictionAvailabilityIndicator availability="UNAVAILABLE" />}
    >
      <UnavailableState
        title="Empirical Resolution Prediction Unavailable"
        badgeText={badge}
        reason={reason}
      />
      <KeyValueList
        className="mt-3"
        items={[
          {
            label: 'Engine / Calibrator Version',
            value: contract?.model_version ?? 'Not Loaded',
            mono: true,
          },
          {
            label: 'Domain Eligibility',
            value: contract?.supported_domain
              ? 'Supported Domain (Operational Disabled)'
              : 'Excluded / Ineligible',
          },
          {
            label: 'Estimated Remaining Duration',
            value: 'UNAVAILABLE (Real-World Validation Pending)',
          },
          {
            label: 'Prediction Range & Breach Risk',
            value: 'Null (Statutory SLA Prediction UNIMPLEMENTED)',
          },
          {
            label: 'Evaluated At',
            value: contract?.prediction_timestamp ?? 'Not Evaluated',
            mono: true,
          },
        ]}
      />
      {contract?.uncertainty_info ? (
        <p className="mt-3 rounded-[var(--cipher-radius-xs)] border border-[var(--cipher-gold)]/30 bg-[var(--cipher-navy)]/40 px-3 py-2 text-xs text-[var(--cipher-text-secondary)]">
          {contract.uncertainty_info}
        </p>
      ) : null}
    </InformationCard>
  );
}

export function RestrictedNoticeWidget({ widget }: WidgetRenderContext) {
  return (
    <div
      role="note"
      aria-label={widget.title || 'Restricted case privacy notice'}
      className="rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-notice-border)] bg-[var(--cipher-notice-bg)] px-4 py-2.5 text-sm text-[var(--cipher-notice-text)]"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Lock className="h-4 w-4 shrink-0" aria-hidden="true" />
          <span className="font-medium">
            {widget.title ? `${widget.title} — ` : 'Restricted case — '}
            Protected category under active clearance controls.
          </span>
        </div>
        <span className="text-xs font-semibold">Restricted Clearance</span>
      </div>
      <details className="mt-1.5 text-xs text-[var(--cipher-text-secondary)]">
        <summary className="cursor-pointer font-medium text-[var(--cipher-notice-text)] hover:underline">
          Policy &amp; safeguarding details
        </summary>
        <p className="mt-1.5 leading-relaxed">
          Public exports, automated inference without human verification, and unauthorized
          media previews remain blocked by backend policy. Authorized access events are
          recorded in the tamper-evident audit log.
        </p>
      </details>
    </div>
  );
}

export function HistoricalUnavailableWidget({ widget }: WidgetRenderContext) {
  return (
    <InformationCard title={widget.title}>
      <UnavailableState
        title="Historical Case Memory Disabled"
        badgeText="D08 / Feature Flag Off"
        reason={widget.empty_state_message}
      />
    </InformationCard>
  );
}

export function KeyValuePlaceholderWidget({ widget, grievance }: WidgetRenderContext) {
  return (
    <InformationCard title={widget.title}>
      <KeyValueList
        items={Object.entries(grievance.dynamic_fields ?? {}).map(([key, val]) => ({
          label: key,
          value: formatUnknownValue(val),
        }))}
      />
    </InformationCard>
  );
}
