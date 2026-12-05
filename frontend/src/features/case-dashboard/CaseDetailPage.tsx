import { type SyntheticEvent, useEffect, useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ArrowLeft } from 'lucide-react';
import { Link, useLocation, useParams, useSearchParams } from 'react-router-dom';
import {
  ApiClientError,
  cipherQueryKeys,
  fetchCaseDashboardDefinition,
  fetchGrievanceAiIntelligence,
  fetchGrievanceDetail,
  fetchGrievanceIntake,
  fetchGrievancePriorityAssessment,
  fetchResolutionPrediction,
  overrideGrievancePriority,
  submitOfficerAiReview,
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
import { PageContainer, PageHeader } from '@/shared/components/layout';
import { Button } from '@/shared/components/ui';
import { CasePersistentHeader } from './components/CasePersistentHeader';
import {
  type OfficerReviewDecisionInput,
  type PriorityOverrideInput,
} from './components/caseIntelligenceContracts';
import { CaseTabPanels } from './components/CaseTabPanels';
import { type CaseTabId, normalizeCaseTab } from './components/caseTabsMeta';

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
  const [searchParams, setSearchParams] = useSearchParams();
  const queryClient = useQueryClient();
  const { user, refreshSession } = useAuthSession();

  const backTarget = extractBackToQueueTarget(location.state);
  const activeTab = normalizeCaseTab(searchParams.get('tab'));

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

  const intakeQuery = useQuery({
    queryKey: cipherQueryKeys.grievanceIntake(grievanceId),
    queryFn: ({ signal }) => fetchGrievanceIntake(grievanceId, signal),
    enabled: Boolean(grievanceId) && Boolean(detail) && activeTab === 'overview',
    staleTime: 0,
    gcTime: 0,
  });

  const aiIntelligenceQuery = useQuery({
    queryKey: cipherQueryKeys.grievanceAiIntelligence(grievanceId),
    queryFn: ({ signal }) => fetchGrievanceAiIntelligence(grievanceId, signal),
    enabled: Boolean(grievanceId) && Boolean(detail) && activeTab === 'intelligence',
    staleTime: 0,
    gcTime: 0,
  });

  const priorityAssessmentQuery = useQuery({
    queryKey: cipherQueryKeys.grievancePriorityAssessment(grievanceId),
    queryFn: ({ signal }) => fetchGrievancePriorityAssessment(grievanceId, signal),
    enabled:
      Boolean(grievanceId) &&
      Boolean(detail) &&
      (activeTab === 'intelligence' || activeTab === 'workflow'),
    staleTime: 0,
    gcTime: 0,
  });

  const allowedNext = detail?.allowed_next_statuses ?? [];

  const [selectedStatus, setSelectedStatus] = useState<string>('');
  const [reason, setReason] = useState<string>('');
  const [mutationFeedback, setMutationFeedback] = useState<string | null>(null);
  const [mutationError, setMutationError] = useState<string | null>(null);
  const [fieldSaveFeedback, setFieldSaveFeedback] = useState<string | null>(null);
  const [fieldSaveError, setFieldSaveError] = useState<string | null>(null);
  const [aiReviewFeedback, setAiReviewFeedback] = useState<string | null>(null);
  const [aiReviewError, setAiReviewError] = useState<string | null>(null);
  const [priorityOverrideFeedback, setPriorityOverrideFeedback] = useState<string | null>(
    null,
  );
  const [priorityOverrideError, setPriorityOverrideError] = useState<string | null>(null);

  const effectiveSelectedStatus = allowedNext.includes(
    selectedStatus as KnownGrievanceStatusApi,
  )
    ? selectedStatus
    : (allowedNext[0] ?? '');

  useEffect(() => {
    const err =
      detailQuery.error ??
      definitionQuery.error ??
      intakeQuery.error ??
      aiIntelligenceQuery.error ??
      priorityAssessmentQuery.error;
    if (err instanceof ApiClientError && err.status === 401) {
      void refreshSession();
    }
  }, [
    aiIntelligenceQuery.error,
    definitionQuery.error,
    detailQuery.error,
    intakeQuery.error,
    priorityAssessmentQuery.error,
    refreshSession,
  ]);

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

  const aiReviewMutation = useMutation({
    mutationFn: (input: OfficerReviewDecisionInput) =>
      submitOfficerAiReview(grievanceId, {
        decision: input.decision,
        corrected_summary_text: input.corrected_summary_text ?? null,
        reason: input.reason,
        expected_version: input.expected_version,
        assessment_id: input.assessment_id ?? null,
        expected_assessment_version: input.expected_assessment_version ?? null,
      }),
    onSuccess: (response) => {
      setAiReviewError(null);
      setAiReviewFeedback(
        `AI summary decision (${response.review_event.updated_review_status}) persisted (Audit ${response.audit_event_id}).`,
      );
      queryClient.setQueryData(
        cipherQueryKeys.grievanceAiIntelligence(grievanceId),
        response.intelligence,
      );
      void queryClient.invalidateQueries({
        queryKey: cipherQueryKeys.grievanceAiIntelligence(grievanceId),
      });
      void queryClient.invalidateQueries({
        queryKey: cipherQueryKeys.grievanceTimeline(grievanceId),
      });
      void queryClient.invalidateQueries({
        queryKey: cipherQueryKeys.grievanceDetail(grievanceId),
      });
    },
    onError: (err) => {
      setAiReviewFeedback(null);
      if (err instanceof ApiClientError) {
        if (err.status === 401) {
          void refreshSession();
        }
        setAiReviewError(err.message);
      } else {
        setAiReviewError('Unable to persist officer AI review decision.');
      }
    },
  });

  const priorityOverrideMutation = useMutation({
    mutationFn: (input: PriorityOverrideInput) =>
      overrideGrievancePriority(grievanceId, {
        new_priority: input.new_priority,
        reason: input.reason,
        expected_version: input.expected_version,
      }),
    onSuccess: (response) => {
      setPriorityOverrideError(null);
      setPriorityOverrideFeedback(
        `Priority updated ${response.override_record.previous_priority} -> ${response.override_record.updated_priority} (Audit ${response.audit_event_id}).`,
      );
      queryClient.setQueryData(
        cipherQueryKeys.grievanceDetail(grievanceId),
        response.grievance,
      );
      queryClient.setQueryData(
        cipherQueryKeys.grievancePriorityAssessment(grievanceId),
        response.assessment,
      );
      void queryClient.invalidateQueries({
        queryKey: cipherQueryKeys.grievanceDetail(grievanceId),
      });
      void queryClient.invalidateQueries({
        queryKey: cipherQueryKeys.grievancePriorityAssessment(grievanceId),
      });
      void queryClient.invalidateQueries({ queryKey: cipherQueryKeys.grievanceLists });
      void queryClient.invalidateQueries({ queryKey: cipherQueryKeys.overview });
      void queryClient.invalidateQueries({
        queryKey: cipherQueryKeys.grievanceTimeline(grievanceId),
      });
      void queryClient.invalidateQueries({
        queryKey: cipherQueryKeys.caseDashboardDefinition(grievanceId),
      });
      void queryClient.invalidateQueries({
        queryKey: cipherQueryKeys.grievanceAiIntelligence(grievanceId),
      });
    },
    onError: (err) => {
      setPriorityOverrideFeedback(null);
      if (err instanceof ApiClientError) {
        if (err.status === 401) {
          void refreshSession();
        }
        setPriorityOverrideError(err.message);
      } else {
        setPriorityOverrideError('Unable to persist manual priority override.');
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

  function handleTabChange(nextTab: CaseTabId) {
    const next = new URLSearchParams(searchParams);
    if (nextTab === 'overview') {
      next.delete('tab');
    } else {
      next.set('tab', nextTab);
    }
    setSearchParams(next, { replace: true, state: { returnTo: backTarget } });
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

  const resolvedDefinition =
    definition && Array.isArray(definition.sections) ? definition : undefined;
  const actorContext: Record<string, unknown> = user
    ? {
        persona_id: user.persona_id,
        sensitive_clearance: user.sensitive_clearance,
        permissions: user.permissions,
      }
    : {};
  const definitionErrorMessage =
    definitionQuery.error instanceof ApiClientError
      ? definitionQuery.error.message
      : definitionQuery.isError
        ? 'Unable to resolve dynamic schema configuration for this case.'
        : null;

  const intakeErrorMessage =
    intakeQuery.error instanceof ApiClientError
      ? intakeQuery.error.message
      : intakeQuery.isError
        ? 'Unable to retrieve authorized citizen intake record.'
        : null;

  const aiIntelligenceErrorMessage =
    aiIntelligenceQuery.error instanceof ApiClientError
      ? aiIntelligenceQuery.error.message
      : aiIntelligenceQuery.isError
        ? 'Unable to retrieve AI case intelligence record.'
        : null;

  const priorityAssessmentErrorMessage =
    priorityAssessmentQuery.error instanceof ApiClientError
      ? priorityAssessmentQuery.error.message
      : priorityAssessmentQuery.isError
        ? 'Unable to retrieve priority & severity assessment.'
        : null;

  return (
    <PageContainer>
      <CasePersistentHeader
        detail={detail}
        definition={resolvedDefinition}
        backTarget={backTarget}
      />

      <CaseTabPanels
        activeTab={activeTab}
        onTabChange={handleTabChange}
        detail={detail}
        canViewSensitiveFields={Boolean(user?.permissions.can_view_sensitive_fields)}
        canEscalateCases={Boolean(user?.permissions.can_escalate_cases)}
        intake={intakeQuery.data ?? null}
        intakeLoading={intakeQuery.isPending}
        intakeErrorMessage={intakeErrorMessage}
        onRetryIntake={() => {
          void intakeQuery.refetch();
        }}
        aiIntelligence={aiIntelligenceQuery.data ?? null}
        aiIntelligenceLoading={aiIntelligenceQuery.isPending}
        aiIntelligenceErrorMessage={aiIntelligenceErrorMessage}
        onRetryAiIntelligence={() => {
          void aiIntelligenceQuery.refetch();
        }}
        onSubmitAiReview={(input) => {
          aiReviewMutation.mutate(input);
        }}
        isSubmittingAiReview={aiReviewMutation.isPending}
        aiReviewFeedback={aiReviewFeedback}
        aiReviewError={aiReviewError}
        priorityAssessment={priorityAssessmentQuery.data ?? null}
        priorityAssessmentLoading={priorityAssessmentQuery.isPending}
        priorityAssessmentErrorMessage={priorityAssessmentErrorMessage}
        onRetryPriorityAssessment={() => {
          void priorityAssessmentQuery.refetch();
        }}
        onSubmitPriorityOverride={(input) => {
          priorityOverrideMutation.mutate(input);
        }}
        isSubmittingPriorityOverride={priorityOverrideMutation.isPending}
        priorityOverrideFeedback={priorityOverrideFeedback}
        priorityOverrideError={priorityOverrideError}
        definition={resolvedDefinition}
        definitionLoading={definitionQuery.isPending}
        definitionErrorMessage={definitionErrorMessage}
        onRetryDefinition={() => {
          void definitionQuery.refetch();
        }}
        prediction={predictionQuery.data ?? detail.prediction_contract}
        actorContext={actorContext}
        isSavingFields={dynamicFieldsMutation.isPending}
        saveFieldError={fieldSaveError}
        saveFieldSuccess={fieldSaveFeedback}
        onSaveFields={(values) => {
          dynamicFieldsMutation.mutate({
            values,
            expectedVersion: detail.version,
          });
        }}
        effectiveSelectedStatus={effectiveSelectedStatus}
        onSelectStatus={setSelectedStatus}
        reason={reason}
        onChangeReason={setReason}
        isUpdatingStatus={statusMutation.isPending}
        mutationFeedback={mutationFeedback}
        mutationError={mutationError}
        onSubmitStatus={handleStatusSubmit}
      />
    </PageContainer>
  );
}
