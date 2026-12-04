import { type SyntheticEvent, useEffect, useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ArrowLeft, CheckCircle2, ShieldAlert } from 'lucide-react';
import { Link, useLocation, useParams } from 'react-router-dom';
import { DashboardRenderer } from '@/engine';
import {
  ApiClientError,
  cipherQueryKeys,
  fetchCaseDashboardDefinition,
  fetchGrievanceDetail,
  fetchResolutionPrediction,
  updateGrievanceDynamicFields,
  updateGrievanceStatus,
  type KnownGrievanceStatusApi,
} from '@/shared/api';
import { useAuthSession } from '@/shared/auth';
import { InformationCard } from '@/shared/components/data-display';
import {
  ErrorState,
  LoadingSkeleton,
  UnavailableState,
} from '@/shared/components/feedback';
import { EmergencyIndicator, StatusBadge } from '@/shared/components/grievance';
import { PageContainer, PageHeader } from '@/shared/components/layout';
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
  const { user, refreshSession } = useAuthSession();

  const backTarget = extractBackToQueueTarget(location.state);

  const detailQuery = useQuery({
    queryKey: cipherQueryKeys.grievanceDetail(grievanceId),
    queryFn: ({ signal }) => fetchGrievanceDetail(grievanceId, signal),
    enabled: Boolean(grievanceId),
  });

  const definitionQuery = useQuery({
    queryKey: cipherQueryKeys.caseDashboardDefinition(grievanceId),
    queryFn: ({ signal }) => fetchCaseDashboardDefinition(grievanceId, signal),
    enabled: Boolean(grievanceId),
  });

  const predictionQuery = useQuery({
    queryKey: cipherQueryKeys.resolutionPrediction(grievanceId),
    queryFn: ({ signal }) => fetchResolutionPrediction(grievanceId, signal),
    enabled: Boolean(grievanceId),
  });

  const detail = detailQuery.data;
  const definition = definitionQuery.data;
  const allowedNext = detail?.allowed_next_statuses ?? [];

  const [selectedStatus, setSelectedStatus] = useState<string>('');
  const [reason, setReason] = useState<string>('');
  const [mutationFeedback, setMutationFeedback] = useState<string | null>(null);
  const [mutationError, setMutationError] = useState<string | null>(null);
  const [fieldSaveFeedback, setFieldSaveFeedback] = useState<string | null>(null);
  const [fieldSaveError, setFieldSaveError] = useState<string | null>(null);

  const effectiveSelectedStatus = allowedNext.includes(
    selectedStatus as KnownGrievanceStatusApi,
  )
    ? selectedStatus
    : (allowedNext[0] ?? '');

  useEffect(() => {
    const err = detailQuery.error ?? definitionQuery.error;
    if (err instanceof ApiClientError && err.status === 401) {
      void refreshSession();
    }
  }, [definitionQuery.error, detailQuery.error, refreshSession]);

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
        queryKey: cipherQueryKeys.caseDashboardDefinition(grievanceId),
      });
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

  const dynamicFieldsMutation = useMutation({
    mutationFn: (input: { values: Record<string, unknown>; expectedVersion: number }) =>
      updateGrievanceDynamicFields(grievanceId, {
        values: input.values,
        expected_version: input.expectedVersion,
      }),
    onSuccess: (updatedDetail) => {
      setFieldSaveError(null);
      setFieldSaveFeedback(
        `Domain fields saved (Version ${String(updatedDetail.version)}).`,
      );
      queryClient.setQueryData(
        cipherQueryKeys.grievanceDetail(grievanceId),
        updatedDetail,
      );
      void queryClient.invalidateQueries({
        queryKey: cipherQueryKeys.caseDashboardDefinition(grievanceId),
      });
      void queryClient.invalidateQueries({
        queryKey: cipherQueryKeys.grievanceTimeline(grievanceId),
      });
    },
    onError: (err) => {
      setFieldSaveFeedback(null);
      if (err instanceof ApiClientError) {
        if (err.status === 401) {
          void refreshSession();
        }
        setFieldSaveError(err.message);
      } else {
        setFieldSaveError('Unable to save dynamic domain fields.');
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

  const hasResolvedDefinition = Boolean(definition?.sections && definition.widgets);
  const actorContext: Record<string, unknown> = user
    ? {
        persona_id: user.persona_id,
        sensitive_clearance: user.sensitive_clearance,
        permissions: user.permissions,
      }
    : {};

  return (
    <PageContainer>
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

      {hasResolvedDefinition && definition ? (
        <DashboardRenderer
          definition={definition}
          grievance={detail}
          prediction={predictionQuery.data ?? detail.prediction_contract}
          actorContext={actorContext}
          isSavingFields={dynamicFieldsMutation.isPending}
          saveError={fieldSaveError}
          saveSuccess={fieldSaveFeedback}
          onSaveFields={(values) => {
            dynamicFieldsMutation.mutate({
              values,
              expectedVersion: detail.version,
            });
          }}
        />
      ) : null}

      <InformationCard
        title="Authorized Workflow Status Transition"
        description="Protected by server RBAC+ABAC policy, optimistic version checks, and X-CSRF-Token verification"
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
                <SelectTrigger id="next-status-select" aria-label="Next Workflow Status">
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
    </PageContainer>
  );
}
