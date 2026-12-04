import { type SyntheticEvent, useEffect, useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ArrowLeft, CheckCircle2, ShieldAlert } from 'lucide-react';
import { Link, useLocation, useParams } from 'react-router-dom';
import {
  ApiClientError,
  cipherQueryKeys,
  fetchGrievanceDetail,
  updateGrievanceStatus,
  type KnownGrievanceStatusApi,
} from '@/shared/api';
import { useAuthSession } from '@/shared/auth';
import { InformationCard, KeyValueList } from '@/shared/components/data-display';
import {
  ErrorState,
  LoadingSkeleton,
  UnavailableState,
} from '@/shared/components/feedback';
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
import { ContentGrid, PageContainer, PageHeader } from '@/shared/components/layout';
import {
  Button,
  Label,
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
  Textarea,
} from '@/shared/components/ui';

function extractBackToQueueTarget(state: unknown): string {
  if (typeof state === 'object' && state !== null && 'returnTo' in state) {
    const candidate = (state as { returnTo?: unknown }).returnTo;
    if (typeof candidate === 'string' && candidate.startsWith('/dashboard/admin')) {
      return candidate;
    }
  }
  return '/dashboard/admin';
}

export function CaseDetailPage() {
  const { grievanceId = '' } = useParams();
  const location = useLocation();
  const queryClient = useQueryClient();
  const { refreshSession } = useAuthSession();

  const backTarget = extractBackToQueueTarget(location.state);

  const detailQuery = useQuery({
    queryKey: cipherQueryKeys.grievanceDetail(grievanceId),
    queryFn: ({ signal }) => fetchGrievanceDetail(grievanceId, signal),
    enabled: Boolean(grievanceId),
  });

  const detail = detailQuery.data;
  const allowedNext = detail?.allowed_next_statuses ?? [];
  const timelineEvents = detail?.recent_timeline ?? [];

  const [selectedStatus, setSelectedStatus] = useState<string>('');
  const [reason, setReason] = useState<string>('');
  const [mutationFeedback, setMutationFeedback] = useState<string | null>(null);
  const [mutationError, setMutationError] = useState<string | null>(null);

  const effectiveSelectedStatus = allowedNext.includes(
    selectedStatus as KnownGrievanceStatusApi,
  )
    ? selectedStatus
    : (allowedNext[0] ?? '');

  useEffect(() => {
    if (detailQuery.error instanceof ApiClientError && detailQuery.error.status === 401) {
      void refreshSession();
    }
  }, [detailQuery.error, refreshSession]);

  const statusMutation = useMutation({
    mutationFn: (input: {
      newStatus: KnownGrievanceStatusApi;
      transitionReason: string;
      expectedVersion: number;
    }) =>
      updateGrievanceStatus(grievanceId, {
        new_status: input.newStatus,
        reason: input.transitionReason,
        expected_version: input.expectedVersion,
      }),
    onSuccess: (response) => {
      setMutationError(null);
      setMutationFeedback(
        `Status updated to ${response.grievance.status} (Audit ${response.audit_event_id}).`,
      );
      setReason('');
      queryClient.setQueryData(
        cipherQueryKeys.grievanceDetail(grievanceId),
        response.grievance,
      );
      void queryClient.invalidateQueries({ queryKey: cipherQueryKeys.grievanceLists });
      void queryClient.invalidateQueries({ queryKey: cipherQueryKeys.overview });
      void queryClient.invalidateQueries({
        queryKey: cipherQueryKeys.grievanceTimeline(grievanceId),
      });
    },
    onError: (err) => {
      setMutationFeedback(null);
      if (err instanceof ApiClientError) {
        if (err.status === 401) {
          void refreshSession();
        }
        setMutationError(err.message);
      } else {
        setMutationError('Unable to update grievance status.');
      }
    },
  });

  if (detailQuery.isPending) {
    return (
      <PageContainer>
        <InformationCard title="Loading Case Intelligence Record">
          <LoadingSkeleton lines={6} label="Fetching authorized grievance detail" />
        </InformationCard>
      </PageContainer>
    );
  }

  if (detailQuery.error instanceof ApiClientError) {
    const err = detailQuery.error;
    if (err.status === 404) {
      return (
        <PageContainer>
          <PageHeader
            title={`Case Unavailable — ${grievanceId}`}
            breadcrumbs={[
              { label: 'Authorized Queue', to: backTarget },
              { label: grievanceId },
            ]}
            actions={
              <Button variant="secondary" size="sm" asChild>
                <Link to={backTarget}>
                  <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
                  Back to Queue
                </Link>
              </Button>
            }
          />
          <UnavailableState
            title="Case Not Found or Restricted"
            badgeText="404 Not Found"
            reason="This case ID does not exist in your authorized workspace or is protected inside a restricted cell."
          />
        </PageContainer>
      );
    }

    if (err.status === 403) {
      return (
        <PageContainer>
          <PageHeader
            title="Access Denied"
            breadcrumbs={[
              { label: 'Authorized Queue', to: backTarget },
              { label: grievanceId },
            ]}
            actions={
              <Button variant="secondary" size="sm" asChild>
                <Link to={backTarget}>
                  <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
                  Back to Queue
                </Link>
              </Button>
            }
          />
          <ErrorState title="Unauthorized Case Access (403)" description={err.message} />
        </PageContainer>
      );
    }

    return (
      <PageContainer>
        <ErrorState
          title="Unable to Load Case Detail"
          description={err.message}
          onRetry={() => {
            void detailQuery.refetch();
          }}
        />
      </PageContainer>
    );
  }

  if (!detail) {
    return null;
  }

  const slaLabel =
    detail.sla_state === 'BREACHED' || detail.sla_remaining_hours < 0
      ? `Breached (${String(Math.abs(detail.sla_remaining_hours))}h overdue)`
      : `${String(detail.sla_remaining_hours)}h remaining`;

  function handleStatusSubmit(event: SyntheticEvent) {
    event.preventDefault();
    if (!detail || !effectiveSelectedStatus) {
      return;
    }
    const trimmed = reason.trim();
    if (trimmed.length < 5) {
      setMutationError('Please provide an officer reason of at least 5 characters.');
      return;
    }
    setMutationError(null);
    statusMutation.mutate({
      newStatus: effectiveSelectedStatus as KnownGrievanceStatusApi,
      transitionReason: trimmed,
      expectedVersion: detail.version,
    });
  }

  return (
    <PageContainer>
      <PageHeader
        title={`${detail.case_reference} — ${detail.title}`}
        subtitle={`Individual Case Intelligence view (M01 Shared Header & Workflow Shell). Version ${String(detail.version)}.`}
        breadcrumbs={[
          { label: 'Authorized Queue', to: backTarget },
          { label: detail.case_reference },
        ]}
        badge={
          <div className="flex flex-wrap items-center gap-1.5">
            {detail.is_emergency ? <EmergencyIndicator active label="Emergency" /> : null}
            <StatusBadge status={detail.status} compact />
          </div>
        }
        actions={
          <Button variant="secondary" size="sm" asChild>
            <Link to={backTarget}>
              <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
              Back to Queue
            </Link>
          </Button>
        }
      />

      <InformationCard
        title="Case Header & Jurisdiction Routing"
        description="Server-verified grievance attributes and assignment metadata"
        headerAction={
          <AssignmentIndicator
            department={detail.department_id}
            officerName={detail.assigned_officer_name}
          />
        }
      >
        <div className="flex flex-wrap items-center gap-2 border-b border-[var(--cipher-border)] pb-3">
          <CaseReference
            trackingCode={detail.case_reference}
            internalId={detail.workspace_id}
          />
          <DomainBadge domain={detail.domain_id} subdomain={detail.category_label} />
          <PriorityBadge priority={detail.priority} />
          <SeverityBadge severity={detail.severity} />
          <SLAIndicator state={detail.sla_state} remainingLabel={slaLabel} />
        </div>
        <KeyValueList
          className="mt-3"
          items={[
            {
              label: 'Jurisdiction',
              value: `${detail.jurisdiction_label} (${detail.jurisdiction_id})`,
            },
            { label: 'Submitted At (UTC)', value: detail.submitted_at, mono: true },
            { label: 'Last Updated (UTC)', value: detail.updated_at, mono: true },
            { label: 'Intake Channel', value: detail.intake_channel },
            { label: 'Masked Citizen Contact', value: detail.citizen_contact_masked },
            {
              label: 'Incident Location (Approx.)',
              value: detail.incident_location_label,
            },
          ]}
        />
      </InformationCard>

      <ContentGrid columns={2}>
        <InformationCard
          title="Case Summary & Intake Notes"
          description="Sanitized description and frozen taxonomy context"
        >
          <div className="space-y-3 text-sm text-[var(--cipher-text-primary)]">
            <p>{detail.summary}</p>
            <KeyValueList
              items={[
                { label: 'Category ID', value: detail.category_id, mono: true },
                {
                  label: 'Evidence Attachments',
                  value: `${String(detail.evidence_count)} recorded`,
                },
                {
                  label: 'Classification Note',
                  value:
                    detail.classification_confidence_note ??
                    'Confirmed by intake taxonomy.',
                },
                {
                  label: 'Optional Intake Fields',
                  value: detail.optional_fields_notes ?? 'None recorded.',
                },
              ]}
            />
          </div>
        </InformationCard>

        <InformationCard
          title="Authorized Workflow Status Transition"
          description="Protected by server RBAC+ABAC policy and X-CSRF-Token verification"
        >
          {!detail.can_current_user_mutate ? (
            <div className="space-y-2 rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-border)] bg-[var(--cipher-bg)] p-3 text-xs text-[var(--cipher-text-secondary)]">
              <div className="flex items-center gap-2 font-semibold text-[var(--cipher-text-primary)]">
                <ShieldAlert
                  className="h-4 w-4 text-[var(--cipher-info)]"
                  aria-hidden="true"
                />
                Read-Only Inspection Mode
              </div>
              <p>
                Your active role permits viewing this grievance record but cannot modify
                grievance status or trigger workflow mutations.
              </p>
            </div>
          ) : allowedNext.length === 0 ? (
            <UnavailableState
              title="No Further Status Transitions Available"
              badgeText={detail.status}
              reason="No valid next workflow states are configured from the current status."
            />
          ) : (
            <form onSubmit={handleStatusSubmit} className="space-y-3">
              {mutationFeedback ? (
                <div
                  role="status"
                  className="flex items-center gap-2 rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-success)]/45 bg-[var(--cipher-success-subtle)] p-2.5 text-xs font-medium text-[var(--cipher-success)]"
                >
                  <CheckCircle2 className="h-4 w-4 shrink-0" aria-hidden="true" />
                  <span>{mutationFeedback}</span>
                </div>
              ) : null}

              {mutationError ? (
                <div
                  role="alert"
                  className="rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-critical)]/45 bg-[var(--cipher-critical-subtle)] p-2.5 text-xs font-medium text-[var(--cipher-critical)]"
                >
                  {mutationError}
                </div>
              ) : null}

              <div className="space-y-1.5">
                <Label htmlFor="next-status-select">Next Workflow Status</Label>
                <Select
                  value={effectiveSelectedStatus}
                  onValueChange={(value) => {
                    setSelectedStatus(value);
                  }}
                >
                  <SelectTrigger
                    id="next-status-select"
                    aria-label="Next Workflow Status"
                  >
                    <SelectValue placeholder="Select next status" />
                  </SelectTrigger>
                  <SelectContent>
                    {allowedNext.map((statusOption) => (
                      <SelectItem key={statusOption} value={statusOption}>
                        {statusOption}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>

              <div className="space-y-1.5">
                <Label htmlFor="transition-reason">
                  Officer Justification (min 5 chars)
                </Label>
                <Textarea
                  id="transition-reason"
                  value={reason}
                  onChange={(e) => {
                    setReason(e.target.value);
                  }}
                  placeholder="Enter verified officer rationale for audit log..."
                />
              </div>

              <Button
                type="submit"
                size="sm"
                disabled={statusMutation.isPending || !effectiveSelectedStatus}
              >
                {statusMutation.isPending ? 'Updating Status...' : 'Update Case Status'}
              </Button>
            </form>
          )}
        </InformationCard>

        <InformationCard
          title="Case & Audit Timeline"
          description="Chronological workflow updates stored in backend history"
        >
          <ol className="space-y-1">
            {timelineEvents.map((evt, index) => (
              <TimelineItem
                key={evt.event_id}
                title={evt.title}
                timestamp={evt.created_at}
                actor={`${evt.actor_name} (${evt.actor_role})`}
                detail={evt.description}
                isLast={index === timelineEvents.length - 1}
              />
            ))}
          </ol>
        </InformationCard>

        <InformationCard
          title="Resolution Time Prediction (M11)"
          headerAction={<PredictionAvailabilityIndicator availability="UNAVAILABLE" />}
        >
          <UnavailableState
            title="Resolution Prediction Unavailable"
            badgeText={detail.prediction_status.status}
            reason={detail.prediction_status.reason}
          />
        </InformationCard>
      </ContentGrid>
    </PageContainer>
  );
}
