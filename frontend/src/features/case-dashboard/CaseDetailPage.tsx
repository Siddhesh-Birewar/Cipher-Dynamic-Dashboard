import { type SyntheticEvent, useEffect, useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ArrowLeft } from 'lucide-react';
import { Link, useLocation, useParams, useSearchParams } from 'react-router-dom';
import {
  actOnGrievanceSlaEscalation,
  ApiClientError,
  approveWorkflowCheckpoint,
  cipherQueryKeys,
  createCommunicationMessage,
  createWorkflowCoordinationRequest,
  createWorkflowNote,
  createWorkflowResolutionProposal,
  createWorkflowTask,
  decideGrievanceSlaExtension,
  decideWorkflowCoordinationRequest,
  decideWorkflowResolutionProposal,
  downloadCaseExport,
  downloadCaseReportPdf,
  fetchCaseAnalytics,
  fetchCaseDashboardDefinition,
  fetchConsolidatedTimeline,
  fetchEvidenceAccessHistory,
  fetchEvidenceOcr,
  fetchGrievanceAiIntelligence,
  fetchGrievanceAuditHistory,
  fetchGrievanceCommunications,
  fetchGrievanceDetail,
  fetchGrievanceDuplicates,
  fetchGrievanceEvidence,
  fetchGrievanceHistoricalCases,
  fetchGrievanceIntake,
  fetchGrievanceLocation,
  fetchGrievancePriorityAssessment,
  fetchGrievanceSla,
  fetchGrievanceWorkflow,
  fetchResolutionPrediction,
  fetchResolutionPredictionResearchPreview,
  invalidateCrossDashboardCaseQueries,
  overrideGrievancePriority,
  pauseGrievanceSla,
  requestGrievanceSlaExtension,
  rescanGrievanceEvidence,
  resumeGrievanceSla,
  retryCommunicationDelivery,
  reviewCitizenCommunicationResponse,
  reviewDuplicateRelationship,
  reviewLocationRecurrence,
  reviewWorkflowRecommendation,
  reviseWorkflowNote,
  runEvidenceOcr,
  sanitizeAdminReturnToPath,
  submitOfficerAiReview,
  submitWorkflowInfoRequest,
  transitionWorkflowStage,
  updateCitizenContactPreferences,
  updateGrievanceDynamicFields,
  updateGrievanceLocation,
  updateGrievanceStatus,
  updateWorkflowTask,
  uploadGrievanceEvidence,
  previewCaseReport,
  type CaseReportPreviewApiResponse,
  type CoordinationRequestCreateApi,
  type CoordinationRequestDecisionApi,
  type CreateCommunicationMessageRequestApi,
  type ExportGenerateRequestApi,
  type InfoRequestCreateApi,
  type InvestigationNoteCreateRequestApi,
  type InvestigationNoteReviseRequestApi,
  type InvestigationTaskCreateRequestApi,
  type InvestigationTaskUpdateRequestApi,
  type KnownGrievanceStatusApi,
  type RecommendationReviewRequestApi,
  type ReportGenerateRequestApi,
  type ResolutionProposalCreateApi,
  type ResolutionProposalDecisionApi,
  type RetryDeliveryRequestApi,
  type ReviewCitizenResponseRequestApi,
  type UpdateContactPreferencesRequestApi,
  type WorkflowCheckpointApprovalRequestApi,
  type WorkflowStageTransitionRequestApi,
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
import { CaseActionsPanel } from './components/CaseActionsPanel';
import { CasePersistentHeader } from './components/CasePersistentHeader';
import { CitizenProfileSidebar } from './components/CitizenProfileSidebar';
import {
  type OfficerReviewDecisionInput,
  type PriorityOverrideInput,
} from './components/caseIntelligenceContracts';
import { useUnsavedChangesGuard } from './hooks/useUnsavedChangesGuard';
import { CaseTabPanels } from './components/CaseTabPanels';
import { type CaseTabId, normalizeCaseTab } from './components/caseTabsMeta';
import type {
  EvidenceAccessEventItem,
  UploadProgressState,
} from './components/evidenceContracts';
import type {
  CaseLocationUpdatePayload,
  LocationIntelligenceFilterState,
  LocationRecurrenceReviewPayload,
} from './components/locationContracts';
import type {
  DuplicateReviewDecisionInput,
  HistoricalRetrievalFilters,
} from './components/historicalDuplicateContracts';

function extractBackToQueueTarget(state: unknown): string {
  if (typeof state === 'object' && state !== null && 'returnTo' in state) {
    return sanitizeAdminReturnToPath((state as { returnTo?: unknown }).returnTo);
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
  const unsavedGuard = useUnsavedChangesGuard();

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
    staleTime: 0,
    gcTime: 0,
  });

  const detail = detailQuery.data;
  const definition = definitionQuery.data;
  const canViewResearchPreview = Boolean(user?.permissions.can_view_research_preview);
  const [researchPreviewMode, setResearchPreviewMode] = useState<
    'auto' | 'intake' | 'checkpoint'
  >('auto');

  const researchPreviewQuery = useQuery({
    queryKey: cipherQueryKeys.resolutionPredictionResearchPreview(
      grievanceId,
      detail?.version ?? 0,
      user?.actor_id ?? 'anon',
      researchPreviewMode,
    ),
    queryFn: ({ signal }) =>
      fetchResolutionPredictionResearchPreview(
        grievanceId,
        researchPreviewMode === 'auto' ? null : researchPreviewMode,
        signal,
      ),
    enabled:
      Boolean(grievanceId) &&
      Boolean(detail) &&
      Boolean(detail?.is_demo) &&
      (activeTab === 'overview' || activeTab === 'prediction') &&
      canViewResearchPreview,
    retry: (failureCount, err) => {
      if (err instanceof ApiClientError && (err.status === 403 || err.status === 404)) {
        return false;
      }
      return failureCount < 1;
    },
    staleTime: 0,
    gcTime: 0,
  });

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

  const evidenceQuery = useQuery({
    queryKey: cipherQueryKeys.grievanceEvidence(grievanceId),
    queryFn: ({ signal }) => fetchGrievanceEvidence(grievanceId, signal),
    enabled: Boolean(grievanceId) && Boolean(detail) && activeTab === 'evidence',
    staleTime: 0,
    gcTime: 0,
  });

  const evidenceScopeKey = `${grievanceId}:${user?.actor_id ?? 'anon'}`;

  const [locationFiltersState, setLocationFiltersState] = useState<{
    scope: string;
    filters: LocationIntelligenceFilterState;
  }>({
    scope: evidenceScopeKey,
    filters: {
      radius_meters: 5000,
      time_window_days: 30,
      time_basis: 'INCIDENT_OCCURRED_AT',
      category_filter: null,
    },
  });
  const locationFilters: LocationIntelligenceFilterState =
    locationFiltersState.scope === evidenceScopeKey
      ? locationFiltersState.filters
      : {
          radius_meters: 5000,
          time_window_days: 30,
          time_basis: 'INCIDENT_OCCURRED_AT',
          category_filter: null,
        };

  function setLocationFilters(next: LocationIntelligenceFilterState) {
    setLocationFiltersState({ scope: evidenceScopeKey, filters: next });
  }

  const locationQuery = useQuery({
    queryKey: cipherQueryKeys.grievanceLocation(grievanceId, locationFilters),
    queryFn: ({ signal }) => fetchGrievanceLocation(grievanceId, locationFilters, signal),
    enabled: Boolean(grievanceId) && Boolean(detail) && activeTab === 'evidence',
    staleTime: 0,
    gcTime: 0,
  });

  const [locationUpdateFeedbackState, setLocationUpdateFeedbackState] = useState<{
    scope: string;
    value: string | null;
  }>({ scope: evidenceScopeKey, value: null });
  const [locationUpdateErrorState, setLocationUpdateErrorState] = useState<{
    scope: string;
    value: string | null;
  }>({ scope: evidenceScopeKey, value: null });
  const [locationReviewFeedbackState, setLocationReviewFeedbackState] = useState<{
    scope: string;
    value: string | null;
  }>({ scope: evidenceScopeKey, value: null });
  const [locationReviewErrorState, setLocationReviewErrorState] = useState<{
    scope: string;
    value: string | null;
  }>({ scope: evidenceScopeKey, value: null });

  const locationUpdateFeedback =
    locationUpdateFeedbackState.scope === evidenceScopeKey
      ? locationUpdateFeedbackState.value
      : null;
  const locationUpdateError =
    locationUpdateErrorState.scope === evidenceScopeKey
      ? locationUpdateErrorState.value
      : null;
  const locationRecurrenceFeedback =
    locationReviewFeedbackState.scope === evidenceScopeKey
      ? locationReviewFeedbackState.value
      : null;
  const locationRecurrenceError =
    locationReviewErrorState.scope === evidenceScopeKey
      ? locationReviewErrorState.value
      : null;
  const [selectedEvidenceState, setSelectedEvidenceState] = useState<{
    scope: string;
    id: string | null;
  }>({ scope: evidenceScopeKey, id: null });
  const [uploadProgressState, setUploadProgressState] = useState<{
    scope: string;
    value: UploadProgressState | null;
  }>({ scope: evidenceScopeKey, value: null });
  const [actionFeedbackState, setActionFeedbackState] = useState<{
    scope: string;
    value: string | null;
  }>({ scope: evidenceScopeKey, value: null });
  const [actionErrorState, setActionErrorState] = useState<{
    scope: string;
    value: string | null;
  }>({ scope: evidenceScopeKey, value: null });

  const selectedEvidenceId =
    selectedEvidenceState.scope === evidenceScopeKey ? selectedEvidenceState.id : null;
  const evidenceUploadProgress =
    uploadProgressState.scope === evidenceScopeKey ? uploadProgressState.value : null;
  const evidenceActionFeedback =
    actionFeedbackState.scope === evidenceScopeKey ? actionFeedbackState.value : null;
  const evidenceActionError =
    actionErrorState.scope === evidenceScopeKey ? actionErrorState.value : null;

  function setSelectedEvidenceId(id: string | null) {
    setSelectedEvidenceState({ scope: evidenceScopeKey, id });
  }
  function setEvidenceUploadProgress(value: UploadProgressState | null) {
    setUploadProgressState({ scope: evidenceScopeKey, value });
  }
  function setEvidenceActionFeedback(value: string | null) {
    setActionFeedbackState({ scope: evidenceScopeKey, value });
  }
  function setEvidenceActionError(value: string | null) {
    setActionErrorState({ scope: evidenceScopeKey, value });
  }

  const evidenceItems = evidenceQuery.data?.items ?? [];
  const effectiveSelectedEvidenceItem =
    evidenceItems.find((item) => item.evidence_id === selectedEvidenceId) ??
    evidenceItems[0] ??
    null;
  const effectiveSelectedEvidenceId = effectiveSelectedEvidenceItem?.evidence_id ?? null;

  const canQueryCleanOcr = Boolean(
    effectiveSelectedEvidenceItem &&
    effectiveSelectedEvidenceItem.quarantine_state === 'RELEASED' &&
    effectiveSelectedEvidenceItem.scan_status === 'CLEAN' &&
    effectiveSelectedEvidenceItem.availability_status === 'AVAILABLE',
  );

  const evidenceOcrQuery = useQuery({
    queryKey: cipherQueryKeys.evidenceOcr(
      grievanceId,
      effectiveSelectedEvidenceId ?? 'none',
    ),
    queryFn: ({ signal }) =>
      fetchEvidenceOcr(grievanceId, effectiveSelectedEvidenceId ?? '', signal),
    enabled:
      Boolean(grievanceId) &&
      Boolean(detail) &&
      activeTab === 'evidence' &&
      Boolean(effectiveSelectedEvidenceId) &&
      canQueryCleanOcr,
    staleTime: 0,
    gcTime: 0,
  });

  const evidenceHistoryQuery = useQuery({
    queryKey: cipherQueryKeys.evidenceAccessHistory(
      grievanceId,
      effectiveSelectedEvidenceId ?? 'none',
    ),
    queryFn: ({ signal }) =>
      fetchEvidenceAccessHistory(grievanceId, effectiveSelectedEvidenceId ?? '', signal),
    enabled:
      Boolean(grievanceId) &&
      Boolean(detail) &&
      activeTab === 'evidence' &&
      Boolean(effectiveSelectedEvidenceId) &&
      effectiveSelectedEvidenceItem?.availability_status !== 'RESTRICTED_REDACTION',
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
      priorityAssessmentQuery.error ??
      evidenceQuery.error ??
      locationQuery.error;
    if (err instanceof ApiClientError && err.status === 401) {
      void refreshSession();
    }
  }, [
    aiIntelligenceQuery.error,
    definitionQuery.error,
    detailQuery.error,
    evidenceQuery.error,
    intakeQuery.error,
    locationQuery.error,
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
      invalidateCrossDashboardCaseQueries(queryClient, grievanceId);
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
      unsavedGuard.setDirty(false);
      setFieldSaveFeedback(
        `Domain fields saved (Version ${String(updatedDetail.version)}).`,
      );
      queryClient.setQueryData(
        cipherQueryKeys.grievanceDetail(grievanceId),
        updatedDetail,
      );
      invalidateCrossDashboardCaseQueries(queryClient, grievanceId);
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
      invalidateCrossDashboardCaseQueries(queryClient, grievanceId);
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
      invalidateCrossDashboardCaseQueries(queryClient, grievanceId);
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

  const evidenceUploadMutation = useMutation({
    mutationFn: async (file: File) => {
      setEvidenceActionError(null);
      setEvidenceActionFeedback(null);
      setEvidenceUploadProgress({
        fileName: file.name,
        percent: 5,
        stage: 'VALIDATING',
        message: 'Checking file extension and byte limit…',
      });
      return uploadGrievanceEvidence(grievanceId, file, {
        onProgress: (pct) => {
          setEvidenceUploadProgress({
            fileName: file.name,
            percent: pct,
            stage: 'UPLOADING',
            message: 'Streaming into private quarantine storage…',
          });
        },
      });
    },
    onSuccess: (response) => {
      setSelectedEvidenceId(response.evidence.evidence_id);
      const isReleased =
        response.evidence.quarantine_state === 'RELEASED' &&
        response.evidence.scan_status === 'CLEAN';
      setEvidenceUploadProgress({
        fileName: response.evidence.original_display_filename,
        percent: 100,
        stage:
          response.evidence.quarantine_state === 'REJECTED'
            ? 'REJECTED'
            : isReleased
              ? 'COMPLETED'
              : 'QUARANTINED',
        message: response.deduplicated
          ? 'Duplicate SHA-256 retry matched existing attachment cleanly.'
          : isReleased
            ? 'Verified clean and stored in verified evidence vault.'
            : `Stored in quarantine (${response.evidence.scan_status}).`,
      });
      setEvidenceActionFeedback(
        response.deduplicated
          ? `Existing evidence matched cleanly (${response.evidence.evidence_id}).`
          : `Uploaded '${response.evidence.original_display_filename}' (${response.evidence.scan_status}, Audit ${response.audit_event_id}).`,
      );
      void queryClient.invalidateQueries({
        queryKey: cipherQueryKeys.grievanceEvidence(grievanceId),
      });
      invalidateCrossDashboardCaseQueries(queryClient, grievanceId);
    },
    onError: (err, file) => {
      setEvidenceActionFeedback(null);
      const message =
        err instanceof ApiClientError ? err.message : 'Unable to upload evidence file.';
      if (err instanceof ApiClientError && err.status === 401) {
        void refreshSession();
      }
      setEvidenceUploadProgress({
        fileName: file.name,
        percent: 0,
        stage: 'REJECTED',
        message,
      });
      setEvidenceActionError(message);
    },
  });

  const evidenceRescanMutation = useMutation({
    mutationFn: (evidenceId: string) => rescanGrievanceEvidence(grievanceId, evidenceId),
    onSuccess: (response) => {
      setEvidenceActionError(null);
      setEvidenceActionFeedback(
        `Malware rescan completed: ${response.evidence.scan_status} (${response.evidence.quarantine_state}, Audit ${response.audit_event_id}).`,
      );
      void queryClient.invalidateQueries({
        queryKey: cipherQueryKeys.grievanceEvidence(grievanceId),
      });
      void queryClient.invalidateQueries({
        queryKey: cipherQueryKeys.grievanceDetail(grievanceId),
      });
      void queryClient.invalidateQueries({
        queryKey: cipherQueryKeys.evidenceAccessHistory(
          grievanceId,
          response.evidence.evidence_id,
        ),
      });
      void queryClient.invalidateQueries({
        queryKey: cipherQueryKeys.grievanceTimeline(grievanceId),
      });
    },
    onError: (err) => {
      setEvidenceActionFeedback(null);
      if (err instanceof ApiClientError) {
        if (err.status === 401) {
          void refreshSession();
        }
        setEvidenceActionError(err.message);
      } else {
        setEvidenceActionError('Unable to run malware rescan.');
      }
    },
  });

  const evidenceOcrMutation = useMutation({
    mutationFn: (evidenceId: string) => runEvidenceOcr(grievanceId, evidenceId),
    onSuccess: (ocrResp) => {
      setEvidenceActionError(null);
      setEvidenceActionFeedback(
        `OCR ${ocrResp.ocr_status} (${ocrResp.extraction_mode}${ocrResp.model_name ? ` · ${ocrResp.model_name}` : ''}).`,
      );
      queryClient.setQueryData(
        cipherQueryKeys.evidenceOcr(grievanceId, ocrResp.evidence_id),
        ocrResp,
      );
      void queryClient.invalidateQueries({
        queryKey: cipherQueryKeys.evidenceAccessHistory(grievanceId, ocrResp.evidence_id),
      });
    },
    onError: (err) => {
      setEvidenceActionFeedback(null);
      if (err instanceof ApiClientError) {
        if (err.status === 401) {
          void refreshSession();
        }
        setEvidenceActionError(err.message);
      } else {
        setEvidenceActionError('Unable to execute local OCR.');
      }
    },
  });

  const locationUpdateMutation = useMutation({
    mutationFn: (payload: CaseLocationUpdatePayload) =>
      updateGrievanceLocation(grievanceId, payload),
    onSuccess: (response) => {
      setLocationUpdateErrorState({ scope: evidenceScopeKey, value: null });
      setLocationUpdateFeedbackState({
        scope: evidenceScopeKey,
        value: `Incident location updated to v${String(response.location.record_version)} (Audit ${response.audit_event_id}).`,
      });
      void queryClient.invalidateQueries({
        queryKey: cipherQueryKeys.grievanceLocationRoot(grievanceId),
      });
      invalidateCrossDashboardCaseQueries(queryClient, grievanceId);
    },
    onError: (err) => {
      setLocationUpdateFeedbackState({ scope: evidenceScopeKey, value: null });
      if (err instanceof ApiClientError) {
        if (err.status === 401) {
          void refreshSession();
        }
        setLocationUpdateErrorState({ scope: evidenceScopeKey, value: err.message });
      } else {
        setLocationUpdateErrorState({
          scope: evidenceScopeKey,
          value: 'Unable to update incident location.',
        });
      }
    },
  });

  const locationReviewMutation = useMutation({
    mutationFn: (payload: LocationRecurrenceReviewPayload) =>
      reviewLocationRecurrence(grievanceId, payload),
    onSuccess: (response) => {
      setLocationReviewErrorState({ scope: evidenceScopeKey, value: null });
      setLocationReviewFeedbackState({
        scope: evidenceScopeKey,
        value: `Recurrence review recorded: ${response.review.decision} (Audit ${response.audit_event_id}).`,
      });
      queryClient.setQueryData(
        cipherQueryKeys.grievanceLocation(grievanceId, locationFilters),
        response.location,
      );
      void queryClient.invalidateQueries({
        queryKey: cipherQueryKeys.grievanceLocationRoot(grievanceId),
      });
      void queryClient.invalidateQueries({
        queryKey: cipherQueryKeys.grievanceTimeline(grievanceId),
      });
    },
    onError: (err) => {
      setLocationReviewFeedbackState({ scope: evidenceScopeKey, value: null });
      if (err instanceof ApiClientError) {
        if (err.status === 401) {
          void refreshSession();
        }
        setLocationReviewErrorState({ scope: evidenceScopeKey, value: err.message });
      } else {
        setLocationReviewErrorState({
          scope: evidenceScopeKey,
          value: 'Unable to record recurrence review.',
        });
      }
    },
  });

  const [historicalFilters, setHistoricalFilters] = useState<HistoricalRetrievalFilters>({
    domain_id: null,
    category_id: null,
    source_kind: 'ALL',
    verified_resolution_only: false,
    time_window_days: null,
    jurisdiction_scope: 'ALL_AUTHORIZED',
    limit: 10,
  });
  const [duplicateReviewFeedback, setDuplicateReviewFeedback] = useState<string | null>(
    null,
  );
  const [duplicateReviewError, setDuplicateReviewError] = useState<string | null>(null);

  const normalizedHistoricalFilters = {
    domain_id: historicalFilters.domain_id,
    category_id: historicalFilters.category_id,
    source_kind:
      historicalFilters.source_kind === 'ALL' ? null : historicalFilters.source_kind,
    verified_resolution_only: historicalFilters.verified_resolution_only,
    time_window_days: historicalFilters.time_window_days,
    jurisdiction_scope: historicalFilters.jurisdiction_scope,
    limit: historicalFilters.limit,
  };

  const historicalCasesQuery = useQuery({
    queryKey: cipherQueryKeys.grievanceHistoricalCases(
      grievanceId,
      normalizedHistoricalFilters,
    ),
    queryFn: ({ signal }) =>
      fetchGrievanceHistoricalCases(grievanceId, normalizedHistoricalFilters, signal),
    enabled: Boolean(grievanceId) && Boolean(detail) && activeTab === 'intelligence',
    staleTime: 0,
    gcTime: 0,
  });

  const duplicateDetectionQuery = useQuery({
    queryKey: cipherQueryKeys.grievanceDuplicates(grievanceId),
    queryFn: ({ signal }) => fetchGrievanceDuplicates(grievanceId, signal),
    enabled: Boolean(grievanceId) && Boolean(detail) && activeTab === 'intelligence',
    staleTime: 0,
    gcTime: 0,
  });

  const duplicateReviewMutation = useMutation({
    mutationFn: (input: DuplicateReviewDecisionInput) =>
      reviewDuplicateRelationship(grievanceId, input),
    onSuccess: (updated) => {
      setDuplicateReviewError(null);
      setDuplicateReviewFeedback('Duplicate relationship review recorded.');
      queryClient.setQueryData(cipherQueryKeys.grievanceDuplicates(grievanceId), updated);
      void queryClient.invalidateQueries({
        queryKey: cipherQueryKeys.grievanceLocationRoot(grievanceId),
      });
    },
    onError: (error: unknown) => {
      setDuplicateReviewFeedback(null);
      setDuplicateReviewError(
        error instanceof ApiClientError
          ? error.message
          : 'Unable to record duplicate relationship review.',
      );
    },
  });

  const [caseSlaFeedback, setCaseSlaFeedback] = useState<string | null>(null);
  const [caseSlaActionError, setCaseSlaActionError] = useState<string | null>(null);

  const caseSlaQuery = useQuery({
    queryKey: cipherQueryKeys.grievanceSla(grievanceId),
    queryFn: ({ signal }) => fetchGrievanceSla(grievanceId, signal),
    enabled: Boolean(grievanceId) && Boolean(detail),
    staleTime: 0,
    gcTime: 0,
  });

  const slaMutation = useMutation({
    mutationFn: async (
      req:
        | { kind: 'pause'; reason: string; expectedVersion: number }
        | { kind: 'resume'; reason: string; expectedVersion: number }
        | { kind: 'request_ext'; hours: number; reason: string; expectedVersion: number }
        | {
            kind: 'decide_ext';
            eventId: string;
            decision: 'APPROVE' | 'REJECT';
            reason: string;
            expectedVersion: number;
          }
        | {
            kind: 'escalation';
            escalationId: string;
            action: 'ACKNOWLEDGE' | 'RESOLVE';
            reason: string;
            expectedVersion: number;
          },
    ) => {
      if (req.kind === 'pause') {
        return pauseGrievanceSla(grievanceId, {
          reason: req.reason,
          expected_record_version: req.expectedVersion,
        });
      }
      if (req.kind === 'resume') {
        return resumeGrievanceSla(grievanceId, {
          reason: req.reason,
          expected_record_version: req.expectedVersion,
        });
      }
      if (req.kind === 'request_ext') {
        return requestGrievanceSlaExtension(grievanceId, {
          extension_hours: req.hours,
          reason: req.reason,
          expected_record_version: req.expectedVersion,
        });
      }
      if (req.kind === 'decide_ext') {
        return decideGrievanceSlaExtension(grievanceId, req.eventId, {
          decision: req.decision,
          reason: req.reason,
          expected_record_version: req.expectedVersion,
        });
      }
      return actOnGrievanceSlaEscalation(grievanceId, req.escalationId, {
        action: req.action,
        reason: req.reason,
        expected_record_version: req.expectedVersion,
      });
    },
    onSuccess: (updated) => {
      setCaseSlaActionError(null);
      setCaseSlaFeedback('SLA action recorded and synchronized.');
      queryClient.setQueryData(cipherQueryKeys.grievanceSla(grievanceId), updated);
      invalidateCrossDashboardCaseQueries(queryClient, grievanceId);
    },
    onError: (err: unknown) => {
      setCaseSlaFeedback(null);
      setCaseSlaActionError(
        err instanceof ApiClientError ? err.message : 'Unable to execute SLA action.',
      );
    },
  });

  const [caseWorkflowFeedback, setCaseWorkflowFeedback] = useState<string | null>(null);
  const [caseWorkflowActionError, setCaseWorkflowActionError] = useState<string | null>(
    null,
  );

  const caseWorkflowQuery = useQuery({
    queryKey: cipherQueryKeys.grievanceWorkflow(grievanceId),
    queryFn: ({ signal }) => fetchGrievanceWorkflow(grievanceId, signal),
    enabled:
      Boolean(grievanceId) &&
      Boolean(detail) &&
      (activeTab === 'overview' ||
        activeTab === 'workflow' ||
        activeTab === 'prediction'),
    staleTime: 0,
    gcTime: 0,
  });

  const workflowMutation = useMutation({
    mutationFn: async (
      req:
        | { kind: 'transition'; payload: WorkflowStageTransitionRequestApi }
        | {
            kind: 'approve_checkpoint';
            stageId: string;
            payload: WorkflowCheckpointApprovalRequestApi;
          }
        | { kind: 'create_task'; payload: InvestigationTaskCreateRequestApi }
        | {
            kind: 'update_task';
            taskId: string;
            payload: InvestigationTaskUpdateRequestApi;
          }
        | { kind: 'create_note'; payload: InvestigationNoteCreateRequestApi }
        | {
            kind: 'revise_note';
            noteId: string;
            payload: InvestigationNoteReviseRequestApi;
          }
        | {
            kind: 'review_rec';
            payload: RecommendationReviewRequestApi;
          }
        | { kind: 'create_coord'; payload: CoordinationRequestCreateApi }
        | {
            kind: 'decide_coord';
            requestId: string;
            payload: CoordinationRequestDecisionApi;
          }
        | { kind: 'info_request'; payload: InfoRequestCreateApi }
        | { kind: 'create_res'; payload: ResolutionProposalCreateApi }
        | {
            kind: 'decide_res';
            proposalId: string;
            payload: ResolutionProposalDecisionApi;
          },
    ) => {
      switch (req.kind) {
        case 'transition':
          return transitionWorkflowStage(grievanceId, req.payload);
        case 'approve_checkpoint':
          return approveWorkflowCheckpoint(grievanceId, req.stageId, req.payload);
        case 'create_task':
          return createWorkflowTask(grievanceId, req.payload);
        case 'update_task':
          return updateWorkflowTask(grievanceId, req.taskId, req.payload);
        case 'create_note':
          return createWorkflowNote(grievanceId, req.payload);
        case 'revise_note':
          return reviseWorkflowNote(grievanceId, req.noteId, req.payload);
        case 'review_rec':
          return reviewWorkflowRecommendation(grievanceId, req.payload);
        case 'create_coord':
          return createWorkflowCoordinationRequest(grievanceId, req.payload);
        case 'decide_coord':
          return decideWorkflowCoordinationRequest(
            grievanceId,
            req.requestId,
            req.payload,
          );
        case 'info_request':
          return submitWorkflowInfoRequest(grievanceId, req.payload);
        case 'create_res':
          return createWorkflowResolutionProposal(grievanceId, req.payload);
        case 'decide_res':
          return decideWorkflowResolutionProposal(
            grievanceId,
            req.proposalId,
            req.payload,
          );
      }
    },
    onSuccess: (updated) => {
      setCaseWorkflowActionError(null);
      setCaseWorkflowFeedback(
        'Investigation workflow action persisted and synchronized.',
      );
      queryClient.setQueryData(cipherQueryKeys.grievanceWorkflow(grievanceId), updated);
      invalidateCrossDashboardCaseQueries(queryClient, grievanceId);
    },
    onError: (err: unknown) => {
      setCaseWorkflowFeedback(null);
      setCaseWorkflowActionError(
        err instanceof ApiClientError
          ? err.message
          : 'Unable to execute workflow action.',
      );
    },
  });

  const [timelineScope, setTimelineScope] = useState<'OFFICER_INTERNAL' | 'CITIZEN_SAFE'>(
    'OFFICER_INTERNAL',
  );
  const [timelineCategory, setTimelineCategory] = useState<string | null>(null);
  const [timelinePage, setTimelinePage] = useState(1);
  const [communicationFeedback, setCommunicationFeedback] = useState<string | null>(null);
  const [communicationActionError, setCommunicationActionError] = useState<string | null>(
    null,
  );
  const [reportPreview, setReportPreview] = useState<CaseReportPreviewApiResponse | null>(
    null,
  );
  const [reportFeedback, setReportFeedback] = useState<string | null>(null);
  const [reportError, setReportError] = useState<string | null>(null);
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);

  const analyticsQuery = useQuery({
    queryKey: cipherQueryKeys.grievanceAnalytics(grievanceId),
    queryFn: ({ signal }) => fetchCaseAnalytics(grievanceId, signal),
    enabled:
      Boolean(grievanceId) &&
      Boolean(detail) &&
      (activeTab === 'overview' || activeTab === 'reports' || activeTab === 'prediction'),
    staleTime: 0,
    gcTime: 0,
  });

  const previewReportMutation = useMutation({
    mutationFn: (payload: ReportGenerateRequestApi) =>
      previewCaseReport(grievanceId, payload),
    onSuccess: (preview) => {
      setReportError(null);
      setReportPreview(preview);
      setReportFeedback(
        `Generated redacted preview (${preview.report_type} · ${preview.redaction_profile}).`,
      );
      void queryClient.invalidateQueries({
        queryKey: cipherQueryKeys.grievanceAuditPrefix(grievanceId),
      });
    },
    onError: (err: unknown) => {
      setReportFeedback(null);
      setReportError(
        err instanceof ApiClientError ? err.message : 'Unable to preview report.',
      );
    },
  });

  const downloadFileMutation = useMutation({
    mutationFn: async (
      req:
        | { kind: 'pdf'; payload: ReportGenerateRequestApi }
        | { kind: 'export'; payload: ExportGenerateRequestApi },
    ) => {
      return req.kind === 'pdf'
        ? downloadCaseReportPdf(grievanceId, req.payload)
        : downloadCaseExport(grievanceId, req.payload);
    },
    onSuccess: ({ blob, filename }) => {
      setReportError(null);
      const url = URL.createObjectURL(blob);
      const anchor = document.createElement('a');
      anchor.href = url;
      anchor.download = filename;
      document.body.appendChild(anchor);
      anchor.click();
      anchor.remove();
      URL.revokeObjectURL(url);
      setReportFeedback(`Downloaded ${filename}.`);
      void queryClient.invalidateQueries({
        queryKey: cipherQueryKeys.grievanceAuditPrefix(grievanceId),
      });
    },
    onError: (err: unknown) => {
      setReportFeedback(null);
      setReportError(
        err instanceof ApiClientError
          ? err.message
          : 'Unable to download redacted report or export.',
      );
    },
  });

  const communicationsQuery = useQuery({
    queryKey: cipherQueryKeys.grievanceCommunications(grievanceId),
    queryFn: ({ signal }) => fetchGrievanceCommunications(grievanceId, signal),
    enabled: Boolean(grievanceId) && Boolean(detail) && activeTab === 'timeline',
    staleTime: 0,
    gcTime: 0,
  });

  const consolidatedTimelineQuery = useQuery({
    queryKey: cipherQueryKeys.grievanceConsolidatedTimeline(
      grievanceId,
      timelineScope,
      timelineCategory,
      timelinePage,
    ),
    queryFn: ({ signal }) =>
      fetchConsolidatedTimeline(
        grievanceId,
        {
          visibilityScope: timelineScope,
          category: timelineCategory,
          page: timelinePage,
        },
        signal,
      ),
    enabled:
      Boolean(grievanceId) &&
      Boolean(detail) &&
      (activeTab === 'overview' ||
        activeTab === 'timeline' ||
        activeTab === 'prediction'),
    staleTime: 0,
    gcTime: 0,
  });

  const auditHistoryQuery = useQuery({
    queryKey: cipherQueryKeys.grievanceAudit(grievanceId, 1),
    queryFn: ({ signal }) => fetchGrievanceAuditHistory(grievanceId, { page: 1 }, signal),
    enabled:
      Boolean(grievanceId) &&
      Boolean(detail) &&
      (activeTab === 'timeline' || activeTab === 'reports'),
    staleTime: 0,
    gcTime: 0,
  });

  const communicationMutation = useMutation({
    mutationFn: async (
      req:
        | { kind: 'prefs'; payload: UpdateContactPreferencesRequestApi }
        | { kind: 'create'; payload: CreateCommunicationMessageRequestApi }
        | { kind: 'retry'; messageId: string; payload: RetryDeliveryRequestApi }
        | { kind: 'review'; messageId: string; payload: ReviewCitizenResponseRequestApi },
    ) => {
      switch (req.kind) {
        case 'prefs':
          return updateCitizenContactPreferences(grievanceId, req.payload);
        case 'create':
          return createCommunicationMessage(grievanceId, req.payload);
        case 'retry':
          return retryCommunicationDelivery(grievanceId, req.messageId, req.payload);
        case 'review':
          return reviewCitizenCommunicationResponse(
            grievanceId,
            req.messageId,
            req.payload,
          );
      }
    },
    onSuccess: (updated) => {
      setCommunicationActionError(null);
      setCommunicationFeedback('Communication & audit trail updated.');
      queryClient.setQueryData(
        cipherQueryKeys.grievanceCommunications(grievanceId),
        updated,
      );
      invalidateCrossDashboardCaseQueries(queryClient, grievanceId);
    },
    onError: (err: unknown) => {
      setCommunicationFeedback(null);
      setCommunicationActionError(
        err instanceof ApiClientError
          ? err.message
          : 'Unable to persist communication action.',
      );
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
          <div className="mt-4">
            <Button size="sm" asChild>
              <Link to="/dashboard/admin">Return to grievance queue</Link>
            </Button>
          </div>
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
          <div className="mt-4">
            <Button size="sm" asChild>
              <Link to="/dashboard/admin">Return to grievance queue</Link>
            </Button>
          </div>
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
    if (nextTab === activeTab) return;
    unsavedGuard.guardAction(() => {
      const next = new URLSearchParams(searchParams);
      if (nextTab === 'overview') {
        next.delete('tab');
      } else {
        next.set('tab', nextTab);
      }
      setSearchParams(next, { replace: true, state: { returnTo: backTarget } });
    });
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

  const evidenceErrorMessage =
    evidenceQuery.error instanceof ApiClientError
      ? evidenceQuery.error.message
      : evidenceQuery.isError
        ? 'Unable to retrieve case evidence vault inventory.'
        : null;

  const locationErrorMessage =
    locationQuery.error instanceof ApiClientError
      ? locationQuery.error.message
      : locationQuery.isError
        ? 'Unable to retrieve location intelligence record.'
        : null;

  const historicalMemoryErrorMessage =
    historicalCasesQuery.error instanceof ApiClientError
      ? historicalCasesQuery.error.message
      : historicalCasesQuery.isError
        ? 'Unable to retrieve historical case memory.'
        : null;

  const duplicateDetectionErrorMessage =
    duplicateDetectionQuery.error instanceof ApiClientError
      ? duplicateDetectionQuery.error.message
      : duplicateDetectionQuery.isError
        ? 'Unable to retrieve duplicate detection candidates.'
        : null;

  const caseSlaErrorMessage =
    caseSlaQuery.error instanceof ApiClientError
      ? caseSlaQuery.error.message
      : caseSlaQuery.isError
        ? 'Unable to retrieve authoritative SLA status.'
        : null;

  const predictionErrorMessage =
    predictionQuery.error instanceof ApiClientError
      ? predictionQuery.error.message
      : predictionQuery.isError
        ? 'Unable to retrieve resolution prediction availability status.'
        : null;

  const researchPreviewHiddenOrDisabled =
    researchPreviewQuery.error instanceof ApiClientError &&
    (researchPreviewQuery.error.status === 403 ||
      researchPreviewQuery.error.status === 404);

  const researchPreviewErrorMessage = researchPreviewHiddenOrDisabled
    ? null
    : researchPreviewQuery.error instanceof ApiClientError
      ? researchPreviewQuery.error.message
      : researchPreviewQuery.isError
        ? 'Unable to retrieve synthetic research prediction preview.'
        : null;

  const evidenceOcrById: Record<string, unknown> =
    effectiveSelectedEvidenceId && evidenceOcrQuery.data
      ? { [effectiveSelectedEvidenceId]: evidenceOcrQuery.data }
      : {};

  const evidenceHistoryById: Record<string, EvidenceAccessEventItem[]> =
    effectiveSelectedEvidenceId && evidenceHistoryQuery.data
      ? {
          [effectiveSelectedEvidenceId]: evidenceHistoryQuery.data
            .items as EvidenceAccessEventItem[],
        }
      : {};

  return (
    <div
      className={
        sidebarCollapsed
          ? 'cipher-workspace cipher-workspace--collapsed'
          : 'cipher-workspace'
      }
    >
      <CitizenProfileSidebar
        detail={detail}
        intake={intakeQuery.data ?? null}
        intakeErrorMessage={intakeErrorMessage}
        onRetryIntake={() => {
          void intakeQuery.refetch();
        }}
        communications={communicationsQuery.data ?? null}
        activeTab={activeTab}
        collapsed={sidebarCollapsed}
        onToggleCollapse={() => {
          setSidebarCollapsed((prev) => !prev);
        }}
        onJumpTab={handleTabChange}
      />

      <div className="cipher-main-col">
        <div className="cipher-main-inner space-y-6">
          <CasePersistentHeader
            detail={detail}
            definition={resolvedDefinition}
            caseSla={caseSlaQuery.data ?? null}
            backTarget={backTarget}
            statusActionsContent={
              <CaseActionsPanel
                detail={detail}
                effectiveSelectedStatus={effectiveSelectedStatus}
                onSelectStatus={setSelectedStatus}
                reason={reason}
                onChangeReason={setReason}
                isSubmitting={statusMutation.isPending}
                mutationFeedback={mutationFeedback}
                mutationError={mutationError}
                onSubmit={handleStatusSubmit}
              />
            }
          />

          <CaseTabPanels
            activeTab={activeTab}
            onTabChange={handleTabChange}
            detail={detail}
            canViewSensitiveFields={Boolean(user?.permissions.can_view_sensitive_fields)}
            canEscalateCases={Boolean(user?.permissions.can_escalate_cases)}
            onFieldsDirtyChange={unsavedGuard.setDirty}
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
            onEscalateEmergency={(escalateReason) => {
              statusMutation.mutate({
                newStatus: 'ESCALATED',
                transitionReason: escalateReason,
                expectedVersion: detail.version,
              });
            }}
            isEscalatingEmergency={statusMutation.isPending}
            historicalMemory={historicalCasesQuery.data ?? null}
            historicalMemoryLoading={historicalCasesQuery.isPending}
            historicalMemoryErrorMessage={historicalMemoryErrorMessage}
            historicalFilters={historicalFilters}
            onChangeHistoricalFilters={setHistoricalFilters}
            onRetryHistoricalMemory={() => {
              void historicalCasesQuery.refetch();
            }}
            duplicateDetection={duplicateDetectionQuery.data ?? null}
            duplicateDetectionLoading={duplicateDetectionQuery.isPending}
            duplicateDetectionErrorMessage={duplicateDetectionErrorMessage}
            onRetryDuplicateDetection={() => {
              void duplicateDetectionQuery.refetch();
            }}
            canReviewDuplicates={Boolean(user?.permissions.can_review_duplicates)}
            onSubmitDuplicateReview={(input) => {
              duplicateReviewMutation.mutate(input);
            }}
            isSubmittingDuplicateReview={duplicateReviewMutation.isPending}
            duplicateReviewFeedback={duplicateReviewFeedback}
            duplicateReviewError={duplicateReviewError}
            evidenceInventory={evidenceQuery.data ?? null}
            evidenceLoading={evidenceQuery.isPending}
            evidenceErrorMessage={evidenceErrorMessage}
            evidenceOcrById={evidenceOcrById}
            evidenceHistoryById={evidenceHistoryById}
            evidenceUploadProgress={evidenceUploadProgress}
            selectedEvidenceId={effectiveSelectedEvidenceId}
            onSelectEvidenceId={setSelectedEvidenceId}
            onRetryEvidence={() => {
              void evidenceQuery.refetch();
            }}
            onRefreshEvidence={() => {
              void evidenceQuery.refetch();
            }}
            onUploadEvidence={(file) => {
              evidenceUploadMutation.mutate(file);
            }}
            onRescanEvidence={(evidenceId) => {
              evidenceRescanMutation.mutate(evidenceId);
            }}
            isRescanningEvidence={evidenceRescanMutation.isPending}
            onRunEvidenceOcr={(evidenceId) => {
              evidenceOcrMutation.mutate(evidenceId);
            }}
            isRunningEvidenceOcr={evidenceOcrMutation.isPending}
            evidenceActionFeedback={evidenceActionFeedback}
            evidenceActionError={evidenceActionError}
            locationIntelligence={locationQuery.data ?? null}
            locationLoading={locationQuery.isPending}
            locationErrorMessage={locationErrorMessage}
            locationFilters={locationFilters}
            onChangeLocationFilters={(nextFilters) => {
              setLocationFilters(nextFilters);
            }}
            onRetryLocation={() => {
              void locationQuery.refetch();
            }}
            onReviewLocationRecurrence={(reviewPayload) => {
              locationReviewMutation.mutate(reviewPayload);
            }}
            isReviewingLocationRecurrence={locationReviewMutation.isPending}
            locationRecurrenceFeedback={locationRecurrenceFeedback}
            locationRecurrenceError={locationRecurrenceError}
            onUpdateLocation={(locPayload) => {
              locationUpdateMutation.mutate(locPayload);
            }}
            isUpdatingLocation={locationUpdateMutation.isPending}
            locationUpdateFeedback={locationUpdateFeedback}
            locationUpdateError={locationUpdateError}
            definition={resolvedDefinition}
            definitionLoading={definitionQuery.isPending}
            definitionErrorMessage={definitionErrorMessage}
            onRetryDefinition={() => {
              void definitionQuery.refetch();
            }}
            prediction={predictionQuery.data ?? detail.prediction_contract}
            predictionLoading={predictionQuery.isPending}
            predictionErrorMessage={predictionErrorMessage}
            onRetryPrediction={() => {
              void predictionQuery.refetch();
            }}
            caseSla={caseSlaQuery.data ?? null}
            caseSlaLoading={caseSlaQuery.isPending}
            caseSlaErrorMessage={caseSlaErrorMessage}
            onRetryCaseSla={() => {
              void caseSlaQuery.refetch();
            }}
            onPauseCaseSla={(reason, expectedVersion) => {
              slaMutation.mutate({ kind: 'pause', reason, expectedVersion });
            }}
            onResumeCaseSla={(reason, expectedVersion) => {
              slaMutation.mutate({ kind: 'resume', reason, expectedVersion });
            }}
            onRequestCaseSlaExtension={(hours, reason, expectedVersion) => {
              slaMutation.mutate({ kind: 'request_ext', hours, reason, expectedVersion });
            }}
            onDecideCaseSlaExtension={(eventId, decision, reason, expectedVersion) => {
              slaMutation.mutate({
                kind: 'decide_ext',
                eventId,
                decision,
                reason,
                expectedVersion,
              });
            }}
            onActCaseSlaEscalation={(escalationId, action, reason, expectedVersion) => {
              slaMutation.mutate({
                kind: 'escalation',
                escalationId,
                action,
                reason,
                expectedVersion,
              });
            }}
            isMutatingCaseSla={slaMutation.isPending}
            caseSlaFeedback={caseSlaFeedback}
            caseSlaActionError={caseSlaActionError}
            caseWorkflow={caseWorkflowQuery.data ?? null}
            caseWorkflowLoading={caseWorkflowQuery.isPending}
            caseWorkflowErrorMessage={
              caseWorkflowQuery.error instanceof ApiClientError
                ? caseWorkflowQuery.error.message
                : caseWorkflowQuery.isError
                  ? 'Unable to load dynamic investigation workflow.'
                  : null
            }
            onRetryCaseWorkflow={() => {
              void caseWorkflowQuery.refetch();
            }}
            onTransitionWorkflowStage={(payload) => {
              workflowMutation.mutate({ kind: 'transition', payload });
            }}
            onApproveWorkflowCheckpoint={(stageId, payload) => {
              workflowMutation.mutate({ kind: 'approve_checkpoint', stageId, payload });
            }}
            onCreateWorkflowTask={(payload) => {
              workflowMutation.mutate({ kind: 'create_task', payload });
            }}
            onUpdateWorkflowTask={(taskId, payload) => {
              workflowMutation.mutate({ kind: 'update_task', taskId, payload });
            }}
            onCreateWorkflowNote={(payload) => {
              workflowMutation.mutate({ kind: 'create_note', payload });
            }}
            onReviseWorkflowNote={(noteId, payload) => {
              workflowMutation.mutate({ kind: 'revise_note', noteId, payload });
            }}
            onReviewWorkflowRecommendation={(payload) => {
              workflowMutation.mutate({
                kind: 'review_rec',
                payload,
              });
            }}
            onCreateWorkflowCoordination={(payload) => {
              workflowMutation.mutate({ kind: 'create_coord', payload });
            }}
            onDecideWorkflowCoordination={(requestId, payload) => {
              workflowMutation.mutate({ kind: 'decide_coord', requestId, payload });
            }}
            onSubmitWorkflowInfoRequest={(payload) => {
              workflowMutation.mutate({ kind: 'info_request', payload });
            }}
            onCreateWorkflowResolutionProposal={(payload) => {
              workflowMutation.mutate({ kind: 'create_res', payload });
            }}
            onDecideWorkflowResolutionProposal={(proposalId, payload) => {
              workflowMutation.mutate({ kind: 'decide_res', proposalId, payload });
            }}
            isMutatingCaseWorkflow={workflowMutation.isPending}
            caseWorkflowFeedback={caseWorkflowFeedback}
            caseWorkflowActionError={caseWorkflowActionError}
            caseCommunications={communicationsQuery.data ?? null}
            caseCommunicationsLoading={communicationsQuery.isPending}
            caseCommunicationsError={
              communicationsQuery.error instanceof ApiClientError
                ? communicationsQuery.error.message
                : communicationsQuery.isError
                  ? 'Unable to load citizen communication workspace.'
                  : null
            }
            onRetryCaseCommunications={() => {
              void communicationsQuery.refetch();
            }}
            onUpdateContactPreferences={(payload) => {
              communicationMutation.mutate({ kind: 'prefs', payload });
            }}
            onCreateCommunicationMessage={(payload) => {
              communicationMutation.mutate({ kind: 'create', payload });
            }}
            onRetryCommunicationDelivery={(messageId, payload) => {
              communicationMutation.mutate({ kind: 'retry', messageId, payload });
            }}
            onReviewCitizenResponse={(messageId, payload) => {
              communicationMutation.mutate({ kind: 'review', messageId, payload });
            }}
            isMutatingCommunications={communicationMutation.isPending}
            communicationFeedback={communicationFeedback}
            communicationActionError={communicationActionError}
            consolidatedTimeline={consolidatedTimelineQuery.data ?? null}
            consolidatedTimelineLoading={consolidatedTimelineQuery.isPending}
            timelineScope={timelineScope}
            timelineCategory={timelineCategory}
            timelinePage={timelinePage}
            onChangeTimelineScope={setTimelineScope}
            onChangeTimelineCategory={setTimelineCategory}
            onChangeTimelinePage={setTimelinePage}
            caseAuditHistory={auditHistoryQuery.data ?? null}
            caseAuditLoading={auditHistoryQuery.isPending}
            canViewResearchPreview={canViewResearchPreview}
            researchPreview={researchPreviewQuery.data ?? null}
            researchPreviewLoading={researchPreviewQuery.isPending}
            researchPreviewHiddenOrDisabled={researchPreviewHiddenOrDisabled}
            researchPreviewErrorMessage={researchPreviewErrorMessage}
            researchPreviewMode={researchPreviewMode}
            onChangeResearchPreviewMode={setResearchPreviewMode}
            onRetryResearchPreview={() => {
              void researchPreviewQuery.refetch();
            }}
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
            onQuickUpdateStatus={(newStatus, transitionReason) => {
              statusMutation.mutate({
                newStatus: newStatus as KnownGrievanceStatusApi,
                transitionReason,
                expectedVersion: detail.version,
              });
            }}
            caseAnalytics={analyticsQuery.data ?? null}
            caseAnalyticsLoading={analyticsQuery.isPending}
            caseAnalyticsError={
              analyticsQuery.error instanceof ApiClientError
                ? analyticsQuery.error.message
                : analyticsQuery.isError
                  ? 'Unable to load case analytics.'
                  : null
            }
            onRetryCaseAnalytics={() => {
              void analyticsQuery.refetch();
            }}
            reportPreview={reportPreview}
            isPreviewingReport={previewReportMutation.isPending}
            isDownloadingReport={downloadFileMutation.isPending}
            reportFeedback={reportFeedback}
            reportError={reportError}
            onPreviewReport={(payload) => {
              previewReportMutation.mutate(payload);
            }}
            onDownloadPdf={(payload) => {
              downloadFileMutation.mutate({ kind: 'pdf', payload });
            }}
            onDownloadExport={(payload) => {
              downloadFileMutation.mutate({ kind: 'export', payload });
            }}
          />
          {unsavedGuard.dialog}
        </div>
      </div>
    </div>
  );
}
