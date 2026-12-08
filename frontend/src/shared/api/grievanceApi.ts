import type { components } from './types.generated';
import type { GrievanceQueryFilters, LocationQueryFilters } from './queryKeys';
import { apiDownloadBlob, apiRequest, uploadMultipartWithProgress } from './client';

export type GrievanceListItem = components['schemas']['GrievanceListItem'];
export type GrievanceDetail = components['schemas']['GrievanceDetail'];
export type CaseIntakeResponse = components['schemas']['CaseIntakeResponse'];
export type IntakeFieldVisibility = components['schemas']['IntakeFieldVisibility'];
export type PaginatedGrievanceResponse =
  components['schemas']['PaginatedGrievanceResponse'];
export type CaseTimelineEvent = components['schemas']['CaseTimelineEvent'];
export type CaseTimelineResponse = components['schemas']['CaseTimelineResponse'];
export type GrievanceStatusUpdate = components['schemas']['GrievanceStatusUpdate'];
export type GrievanceStatusUpdateResponse =
  components['schemas']['GrievanceStatusUpdateResponse'];
export type DepartmentOverviewResponse =
  components['schemas']['DepartmentOverviewResponse'];
export type KnownGrievanceStatusApi = GrievanceStatusUpdate['new_status'];
export type CaseDashboardDefinitionResponse =
  components['schemas']['CaseDashboardDefinitionResponse'];
export type WorkspaceDashboardDefinitionResponse =
  components['schemas']['WorkspaceDashboardDefinitionResponse'];
export type DynamicFieldValuesUpdateRequest =
  components['schemas']['DynamicFieldValuesUpdateRequest'];
export type ResolutionPredictionContract =
  components['schemas']['ResolutionPredictionContract'];
export type ResearchPreviewContract = components['schemas']['ResearchPreviewContract'];
export type ResearchQuantileInterval = components['schemas']['ResearchQuantileInterval'];
export type ResearchDurationDistribution =
  components['schemas']['ResearchDurationDistribution'];
export type GrievanceLifecycleResponse =
  components['schemas']['GrievanceLifecycleResponse'];
export type CaseAiIntelligenceApiResponse =
  components['schemas']['CaseAiIntelligenceResponse'];
export type OfficerReviewRequestApi = components['schemas']['OfficerReviewRequest'];
export type OfficerAiReviewApiResponse = components['schemas']['OfficerAiReviewResponse'];
export type CasePriorityAssessmentApiResponse =
  components['schemas']['CasePriorityAssessmentResponse'];
export type PriorityOverrideRequestApi = components['schemas']['PriorityOverrideRequest'];
export type PriorityOverrideApiResponse =
  components['schemas']['PriorityOverrideResponse'];
export type EvidenceInventoryApiResponse =
  components['schemas']['EvidenceInventoryResponse'];
export type EvidenceUploadApiResponse = components['schemas']['EvidenceUploadResponse'];
export type EvidenceRescanApiResponse = components['schemas']['EvidenceRescanResponse'];
export type EvidenceOcrApiResponse = components['schemas']['EvidenceOcrResponse'];
export type EvidenceAccessHistoryApiResponse =
  components['schemas']['EvidenceAccessHistoryResponse'];
export type CaseLocationIntelligenceApiResponse =
  components['schemas']['CaseLocationIntelligenceResponse'];
export type NearbyIncidentApiItem = components['schemas']['NearbyIncidentItemModel'];
export type CaseLocationUpdateRequestApi =
  components['schemas']['CaseLocationUpdateRequest'];
export type CaseLocationUpdateApiResponse =
  components['schemas']['CaseLocationUpdateResponse'];
export type LocationRecurrenceReviewRequestApi =
  components['schemas']['LocationRecurrenceReviewRequest'];
export type LocationRecurrenceReviewApiResponse =
  components['schemas']['LocationRecurrenceReviewResponse'];

export function fetchDashboardOverview(
  signal?: AbortSignal,
): Promise<DepartmentOverviewResponse> {
  return apiRequest<DepartmentOverviewResponse>('/api/v1/dashboard/overview', {
    signal,
  });
}

export function fetchWorkspaceDefinition(
  workspaceId?: string,
  signal?: AbortSignal,
): Promise<WorkspaceDashboardDefinitionResponse> {
  const query = workspaceId ? `?workspace_id=${encodeURIComponent(workspaceId)}` : '';
  return apiRequest<WorkspaceDashboardDefinitionResponse>(
    `/api/v1/dashboard/workspace-definition${query}`,
    { signal },
  );
}

export function fetchGrievances(
  filters: GrievanceQueryFilters = {},
  signal?: AbortSignal,
): Promise<PaginatedGrievanceResponse> {
  const params = new URLSearchParams();
  if (filters.search?.trim()) {
    params.set('search', filters.search.trim());
  }
  if (filters.domain && filters.domain !== 'ALL') {
    params.set('domain', filters.domain);
  }
  if (filters.status && filters.status !== 'ALL') {
    params.set('status', filters.status);
  }
  if (filters.priority && filters.priority !== 'ALL') {
    params.set('priority', filters.priority);
  }
  if (filters.emergency_only) {
    params.set('emergency_only', 'true');
  }
  if (filters.page && filters.page > 1) {
    params.set('page', String(filters.page));
  }
  if (filters.page_size) {
    params.set('page_size', String(filters.page_size));
  }

  const query = params.toString();
  const suffix = query ? `?${query}` : '';
  return apiRequest<PaginatedGrievanceResponse>(`/api/v1/grievances${suffix}`, {
    signal,
  });
}

export function fetchGrievanceDetail(
  grievanceId: string,
  signal?: AbortSignal,
): Promise<GrievanceDetail> {
  return apiRequest<GrievanceDetail>(
    `/api/v1/grievances/${encodeURIComponent(grievanceId)}`,
    { signal },
  );
}

export function fetchGrievanceIntake(
  grievanceId: string,
  signal?: AbortSignal,
): Promise<CaseIntakeResponse> {
  return apiRequest<CaseIntakeResponse>(
    `/api/v1/grievances/${encodeURIComponent(grievanceId)}/intake`,
    { signal },
  );
}

export function fetchCaseDashboardDefinition(
  grievanceId: string,
  signal?: AbortSignal,
): Promise<CaseDashboardDefinitionResponse> {
  return apiRequest<CaseDashboardDefinitionResponse>(
    `/api/v1/grievances/${encodeURIComponent(grievanceId)}/dashboard-definition`,
    { signal },
  );
}

export function updateGrievanceDynamicFields(
  grievanceId: string,
  payload: DynamicFieldValuesUpdateRequest,
): Promise<GrievanceDetail> {
  return apiRequest<GrievanceDetail>(
    `/api/v1/grievances/${encodeURIComponent(grievanceId)}/dynamic-fields`,
    {
      method: 'PATCH',
      body: payload,
    },
  );
}

export function fetchGrievanceTimeline(
  grievanceId: string,
  signal?: AbortSignal,
): Promise<CaseTimelineResponse> {
  return apiRequest<CaseTimelineResponse>(
    `/api/v1/grievances/${encodeURIComponent(grievanceId)}/timeline`,
    { signal },
  );
}

export function fetchResolutionPrediction(
  grievanceId: string,
  signal?: AbortSignal,
): Promise<ResolutionPredictionContract> {
  return apiRequest<ResolutionPredictionContract>(
    `/api/v1/grievances/${encodeURIComponent(grievanceId)}/resolution-prediction`,
    { signal },
  );
}

export function fetchResolutionPredictionResearchPreview(
  grievanceId: string,
  requestedMode?: 'intake' | 'checkpoint' | null,
  signal?: AbortSignal,
): Promise<ResearchPreviewContract> {
  const qs = requestedMode ? `?requested_mode=${encodeURIComponent(requestedMode)}` : '';
  return apiRequest<ResearchPreviewContract>(
    `/api/v1/grievances/${encodeURIComponent(grievanceId)}/resolution-prediction/research-preview${qs}`,
    { signal },
  );
}

export function fetchGrievanceLifecycle(
  grievanceId: string,
  signal?: AbortSignal,
): Promise<GrievanceLifecycleResponse> {
  return apiRequest<GrievanceLifecycleResponse>(
    `/api/v1/grievances/${encodeURIComponent(grievanceId)}/lifecycle`,
    { signal },
  );
}

export function updateGrievanceStatus(
  grievanceId: string,
  payload: GrievanceStatusUpdate,
): Promise<GrievanceStatusUpdateResponse> {
  return apiRequest<GrievanceStatusUpdateResponse>(
    `/api/v1/grievances/${encodeURIComponent(grievanceId)}/status`,
    {
      method: 'PATCH',
      body: payload,
    },
  );
}

export function fetchGrievanceAiIntelligence(
  grievanceId: string,
  signal?: AbortSignal,
): Promise<CaseAiIntelligenceApiResponse> {
  return apiRequest<CaseAiIntelligenceApiResponse>(
    `/api/v1/grievances/${encodeURIComponent(grievanceId)}/ai-intelligence`,
    { signal },
  );
}

export function submitOfficerAiReview(
  grievanceId: string,
  payload: OfficerReviewRequestApi,
): Promise<OfficerAiReviewApiResponse> {
  return apiRequest<OfficerAiReviewApiResponse>(
    `/api/v1/grievances/${encodeURIComponent(grievanceId)}/ai-intelligence/review`,
    {
      method: 'POST',
      body: payload,
    },
  );
}

export function fetchGrievancePriorityAssessment(
  grievanceId: string,
  signal?: AbortSignal,
): Promise<CasePriorityAssessmentApiResponse> {
  return apiRequest<CasePriorityAssessmentApiResponse>(
    `/api/v1/grievances/${encodeURIComponent(grievanceId)}/priority-assessment`,
    { signal },
  );
}

export function overrideGrievancePriority(
  grievanceId: string,
  payload: PriorityOverrideRequestApi,
): Promise<PriorityOverrideApiResponse> {
  return apiRequest<PriorityOverrideApiResponse>(
    `/api/v1/grievances/${encodeURIComponent(grievanceId)}/priority`,
    {
      method: 'PATCH',
      body: payload,
    },
  );
}

export function fetchGrievanceEvidence(
  grievanceId: string,
  signal?: AbortSignal,
): Promise<EvidenceInventoryApiResponse> {
  return apiRequest<EvidenceInventoryApiResponse>(
    `/api/v1/grievances/${encodeURIComponent(grievanceId)}/evidence`,
    { signal },
  );
}

export function uploadGrievanceEvidence(
  grievanceId: string,
  file: File,
  options: {
    sensitivityLevel?: 'STANDARD' | 'SENSITIVE_PII' | 'RESTRICTED_SAFEGUARDING';
    onProgress?: (percent: number) => void;
    signal?: AbortSignal;
  } = {},
): Promise<EvidenceUploadApiResponse> {
  const formData = new FormData();
  formData.append('file', file, file.name);
  if (options.sensitivityLevel) {
    formData.append('sensitivity_level', options.sensitivityLevel);
  }
  return uploadMultipartWithProgress<EvidenceUploadApiResponse>(
    `/api/v1/grievances/${encodeURIComponent(grievanceId)}/evidence`,
    formData,
    {
      onProgress: options.onProgress,
      signal: options.signal,
    },
  );
}

export function rescanGrievanceEvidence(
  grievanceId: string,
  evidenceId: string,
): Promise<EvidenceRescanApiResponse> {
  return apiRequest<EvidenceRescanApiResponse>(
    `/api/v1/grievances/${encodeURIComponent(grievanceId)}/evidence/${encodeURIComponent(evidenceId)}/rescan`,
    { method: 'POST' },
  );
}

export function fetchEvidenceOcr(
  grievanceId: string,
  evidenceId: string,
  signal?: AbortSignal,
): Promise<EvidenceOcrApiResponse> {
  return apiRequest<EvidenceOcrApiResponse>(
    `/api/v1/grievances/${encodeURIComponent(grievanceId)}/evidence/${encodeURIComponent(evidenceId)}/ocr`,
    { signal },
  );
}

export function runEvidenceOcr(
  grievanceId: string,
  evidenceId: string,
): Promise<EvidenceOcrApiResponse> {
  return apiRequest<EvidenceOcrApiResponse>(
    `/api/v1/grievances/${encodeURIComponent(grievanceId)}/evidence/${encodeURIComponent(evidenceId)}/ocr`,
    { method: 'POST' },
  );
}

export function fetchEvidenceAccessHistory(
  grievanceId: string,
  evidenceId: string,
  signal?: AbortSignal,
): Promise<EvidenceAccessHistoryApiResponse> {
  return apiRequest<EvidenceAccessHistoryApiResponse>(
    `/api/v1/grievances/${encodeURIComponent(grievanceId)}/evidence/${encodeURIComponent(evidenceId)}/access-history`,
    { signal },
  );
}

export function fetchGrievanceLocation(
  grievanceId: string,
  filters: LocationQueryFilters = {},
  signal?: AbortSignal,
): Promise<CaseLocationIntelligenceApiResponse> {
  const params = new URLSearchParams();
  if (typeof filters.radius_meters === 'number') {
    params.set('radius_meters', String(filters.radius_meters));
  }
  if (typeof filters.time_window_days === 'number') {
    params.set('time_window_days', String(filters.time_window_days));
  }
  if (filters.time_basis) {
    params.set('time_basis', filters.time_basis);
  }
  if (filters.category_filter && filters.category_filter !== 'ALL') {
    params.set('category_filter', filters.category_filter);
  }
  const query = params.toString();
  const suffix = query ? `?${query}` : '';
  return apiRequest<CaseLocationIntelligenceApiResponse>(
    `/api/v1/grievances/${encodeURIComponent(grievanceId)}/location${suffix}`,
    { signal },
  );
}

export function updateGrievanceLocation(
  grievanceId: string,
  payload: CaseLocationUpdateRequestApi,
): Promise<CaseLocationUpdateApiResponse> {
  return apiRequest<CaseLocationUpdateApiResponse>(
    `/api/v1/grievances/${encodeURIComponent(grievanceId)}/location`,
    {
      method: 'PATCH',
      body: payload,
    },
  );
}

export type CaseHistoricalMemoryApiResponse =
  components['schemas']['CaseHistoricalMemoryResponse'];
export type CaseDuplicateDetectionApiResponse =
  components['schemas']['CaseDuplicateDetectionResponse'];
export type DuplicateReviewRequestApi = components['schemas']['DuplicateReviewRequest'];

export function fetchGrievanceHistoricalCases(
  grievanceId: string,
  filters: {
    domain_id?: string | null;
    category_id?: string | null;
    source_kind?: 'OPERATIONAL_CASE' | 'DATASET_CORPUS' | 'SOP_DOCUMENT' | null;
    verified_resolution_only?: boolean;
    time_window_days?: number | null;
    jurisdiction_scope?: 'SAME_JURISDICTION' | 'ALL_AUTHORIZED';
    limit?: number;
  } = {},
  signal?: AbortSignal,
): Promise<CaseHistoricalMemoryApiResponse> {
  const params = new URLSearchParams();
  if (filters.domain_id) params.set('domain_id', filters.domain_id);
  if (filters.category_id) params.set('category_id', filters.category_id);
  if (filters.source_kind) params.set('source_kind', filters.source_kind);
  if (filters.verified_resolution_only) {
    params.set('verified_resolution_only', 'true');
  }
  if (typeof filters.time_window_days === 'number') {
    params.set('time_window_days', String(filters.time_window_days));
  }
  if (filters.jurisdiction_scope) {
    params.set('jurisdiction_scope', filters.jurisdiction_scope);
  }
  if (typeof filters.limit === 'number') {
    params.set('limit', String(filters.limit));
  }
  const query = params.toString();
  const suffix = query ? `?${query}` : '';
  return apiRequest<CaseHistoricalMemoryApiResponse>(
    `/api/v1/grievances/${encodeURIComponent(grievanceId)}/historical-cases${suffix}`,
    { signal },
  );
}

export function fetchGrievanceDuplicates(
  grievanceId: string,
  signal?: AbortSignal,
): Promise<CaseDuplicateDetectionApiResponse> {
  return apiRequest<CaseDuplicateDetectionApiResponse>(
    `/api/v1/grievances/${encodeURIComponent(grievanceId)}/duplicates`,
    { signal },
  );
}

export function reviewDuplicateRelationship(
  grievanceId: string,
  payload: DuplicateReviewRequestApi,
): Promise<CaseDuplicateDetectionApiResponse> {
  return apiRequest<CaseDuplicateDetectionApiResponse>(
    `/api/v1/grievances/${encodeURIComponent(grievanceId)}/duplicates/review`,
    {
      method: 'POST',
      body: payload,
    },
  );
}

export type CaseSlaStatusApiResponse = components['schemas']['CaseSlaStatusResponse'];
export type SlaPauseRequestApi = components['schemas']['SlaPauseRequest'];
export type SlaResumeRequestApi = components['schemas']['SlaResumeRequest'];
export type SlaExtensionRequestApi = components['schemas']['SlaExtensionRequestPayload'];
export type SlaExtensionDecisionApi =
  components['schemas']['SlaExtensionDecisionPayload'];
export type SlaEscalationActionApi = components['schemas']['SlaEscalationActionPayload'];

export function fetchGrievanceSla(
  grievanceId: string,
  signal?: AbortSignal,
): Promise<CaseSlaStatusApiResponse> {
  return apiRequest<CaseSlaStatusApiResponse>(
    `/api/v1/grievances/${encodeURIComponent(grievanceId)}/sla`,
    { signal },
  );
}

export function pauseGrievanceSla(
  grievanceId: string,
  payload: SlaPauseRequestApi,
): Promise<CaseSlaStatusApiResponse> {
  return apiRequest<CaseSlaStatusApiResponse>(
    `/api/v1/grievances/${encodeURIComponent(grievanceId)}/sla/pause`,
    { method: 'POST', body: payload },
  );
}

export function resumeGrievanceSla(
  grievanceId: string,
  payload: SlaResumeRequestApi,
): Promise<CaseSlaStatusApiResponse> {
  return apiRequest<CaseSlaStatusApiResponse>(
    `/api/v1/grievances/${encodeURIComponent(grievanceId)}/sla/resume`,
    { method: 'POST', body: payload },
  );
}

export function requestGrievanceSlaExtension(
  grievanceId: string,
  payload: SlaExtensionRequestApi,
): Promise<CaseSlaStatusApiResponse> {
  return apiRequest<CaseSlaStatusApiResponse>(
    `/api/v1/grievances/${encodeURIComponent(grievanceId)}/sla/extensions`,
    { method: 'POST', body: payload },
  );
}

export function decideGrievanceSlaExtension(
  grievanceId: string,
  eventId: string,
  payload: SlaExtensionDecisionApi,
): Promise<CaseSlaStatusApiResponse> {
  return apiRequest<CaseSlaStatusApiResponse>(
    `/api/v1/grievances/${encodeURIComponent(grievanceId)}/sla/extensions/${encodeURIComponent(eventId)}/decision`,
    { method: 'POST', body: payload },
  );
}

export function actOnGrievanceSlaEscalation(
  grievanceId: string,
  escalationId: string,
  payload: SlaEscalationActionApi,
): Promise<CaseSlaStatusApiResponse> {
  return apiRequest<CaseSlaStatusApiResponse>(
    `/api/v1/grievances/${encodeURIComponent(grievanceId)}/sla/escalations/${encodeURIComponent(escalationId)}/action`,
    { method: 'POST', body: payload },
  );
}

export function reviewLocationRecurrence(
  grievanceId: string,
  payload: LocationRecurrenceReviewRequestApi,
): Promise<LocationRecurrenceReviewApiResponse> {
  return apiRequest<LocationRecurrenceReviewApiResponse>(
    `/api/v1/grievances/${encodeURIComponent(grievanceId)}/location/recurrence-review`,
    {
      method: 'POST',
      body: payload,
    },
  );
}

// B07 Dynamic Investigation Workflow & Officer Actions
export type CaseWorkflowWorkspaceApiResponse =
  components['schemas']['CaseWorkflowResponse'];
export type WorkflowStageTransitionRequestApi =
  components['schemas']['StageTransitionRequest'];
export type WorkflowCheckpointApprovalRequestApi =
  components['schemas']['CheckpointApprovalRequest'];
export type InvestigationTaskCreateRequestApi =
  components['schemas']['CreateTaskRequest'];
export type InvestigationTaskUpdateRequestApi =
  components['schemas']['UpdateTaskRequest'];
export type InvestigationNoteCreateRequestApi =
  components['schemas']['CreateNoteRequest'];
export type InvestigationNoteReviseRequestApi =
  components['schemas']['ReviseNoteRequest'];
export type RecommendationReviewRequestApi =
  components['schemas']['ReviewRecommendationRequest'];
export type CoordinationRequestCreateApi =
  components['schemas']['CreateCoordinationRequest'];
export type CoordinationRequestDecisionApi =
  components['schemas']['DecideCoordinationRequest'];
export type InfoRequestCreateApi = components['schemas']['InfoRequestPayload'];
export type ResolutionProposalCreateApi =
  components['schemas']['CreateResolutionProposalRequest'];
export type ResolutionProposalDecisionApi =
  components['schemas']['ReviewResolutionProposalRequest'];

export function fetchGrievanceWorkflow(
  grievanceId: string,
  signal?: AbortSignal,
): Promise<CaseWorkflowWorkspaceApiResponse> {
  return apiRequest<CaseWorkflowWorkspaceApiResponse>(
    `/api/v1/grievances/${encodeURIComponent(grievanceId)}/workflow`,
    { signal },
  );
}

export function transitionWorkflowStage(
  grievanceId: string,
  payload: WorkflowStageTransitionRequestApi,
): Promise<CaseWorkflowWorkspaceApiResponse> {
  return apiRequest<CaseWorkflowWorkspaceApiResponse>(
    `/api/v1/grievances/${encodeURIComponent(grievanceId)}/workflow/transition`,
    { method: 'POST', body: payload },
  );
}

export function approveWorkflowCheckpoint(
  grievanceId: string,
  stageId: string,
  payload: WorkflowCheckpointApprovalRequestApi,
): Promise<CaseWorkflowWorkspaceApiResponse> {
  return apiRequest<CaseWorkflowWorkspaceApiResponse>(
    `/api/v1/grievances/${encodeURIComponent(grievanceId)}/workflow/checkpoints/${encodeURIComponent(stageId)}/approve`,
    { method: 'POST', body: payload },
  );
}

export function createWorkflowTask(
  grievanceId: string,
  payload: InvestigationTaskCreateRequestApi,
): Promise<CaseWorkflowWorkspaceApiResponse> {
  return apiRequest<CaseWorkflowWorkspaceApiResponse>(
    `/api/v1/grievances/${encodeURIComponent(grievanceId)}/workflow/tasks`,
    { method: 'POST', body: payload },
  );
}

export function updateWorkflowTask(
  grievanceId: string,
  taskId: string,
  payload: InvestigationTaskUpdateRequestApi,
): Promise<CaseWorkflowWorkspaceApiResponse> {
  return apiRequest<CaseWorkflowWorkspaceApiResponse>(
    `/api/v1/grievances/${encodeURIComponent(grievanceId)}/workflow/tasks/${encodeURIComponent(taskId)}`,
    { method: 'PATCH', body: payload },
  );
}

export function createWorkflowNote(
  grievanceId: string,
  payload: InvestigationNoteCreateRequestApi,
): Promise<CaseWorkflowWorkspaceApiResponse> {
  return apiRequest<CaseWorkflowWorkspaceApiResponse>(
    `/api/v1/grievances/${encodeURIComponent(grievanceId)}/workflow/notes`,
    { method: 'POST', body: payload },
  );
}

export function reviseWorkflowNote(
  grievanceId: string,
  noteId: string,
  payload: InvestigationNoteReviseRequestApi,
): Promise<CaseWorkflowWorkspaceApiResponse> {
  return apiRequest<CaseWorkflowWorkspaceApiResponse>(
    `/api/v1/grievances/${encodeURIComponent(grievanceId)}/workflow/notes/${encodeURIComponent(noteId)}`,
    { method: 'PATCH', body: payload },
  );
}

export function reviewWorkflowRecommendation(
  grievanceId: string,
  payload: RecommendationReviewRequestApi,
): Promise<CaseWorkflowWorkspaceApiResponse> {
  return apiRequest<CaseWorkflowWorkspaceApiResponse>(
    `/api/v1/grievances/${encodeURIComponent(grievanceId)}/workflow/recommendations/review`,
    { method: 'POST', body: payload },
  );
}

export function createWorkflowCoordinationRequest(
  grievanceId: string,
  payload: CoordinationRequestCreateApi,
): Promise<CaseWorkflowWorkspaceApiResponse> {
  return apiRequest<CaseWorkflowWorkspaceApiResponse>(
    `/api/v1/grievances/${encodeURIComponent(grievanceId)}/workflow/coordination`,
    { method: 'POST', body: payload },
  );
}

export function decideWorkflowCoordinationRequest(
  grievanceId: string,
  requestId: string,
  payload: CoordinationRequestDecisionApi,
): Promise<CaseWorkflowWorkspaceApiResponse> {
  return apiRequest<CaseWorkflowWorkspaceApiResponse>(
    `/api/v1/grievances/${encodeURIComponent(grievanceId)}/workflow/coordination/${encodeURIComponent(requestId)}/decision`,
    { method: 'POST', body: payload },
  );
}

export function submitWorkflowInfoRequest(
  grievanceId: string,
  payload: InfoRequestCreateApi,
): Promise<CaseWorkflowWorkspaceApiResponse> {
  return apiRequest<CaseWorkflowWorkspaceApiResponse>(
    `/api/v1/grievances/${encodeURIComponent(grievanceId)}/workflow/info-requests`,
    { method: 'POST', body: payload },
  );
}

export function createWorkflowResolutionProposal(
  grievanceId: string,
  payload: ResolutionProposalCreateApi,
): Promise<CaseWorkflowWorkspaceApiResponse> {
  return apiRequest<CaseWorkflowWorkspaceApiResponse>(
    `/api/v1/grievances/${encodeURIComponent(grievanceId)}/workflow/resolutions`,
    { method: 'POST', body: payload },
  );
}

export function decideWorkflowResolutionProposal(
  grievanceId: string,
  proposalId: string,
  payload: ResolutionProposalDecisionApi,
): Promise<CaseWorkflowWorkspaceApiResponse> {
  return apiRequest<CaseWorkflowWorkspaceApiResponse>(
    `/api/v1/grievances/${encodeURIComponent(grievanceId)}/workflow/resolutions/${encodeURIComponent(proposalId)}/decision`,
    { method: 'POST', body: payload },
  );
}

// B08 Citizen Communication, Consolidated Timeline & Audit
export type CaseCommunicationWorkspaceApiResponse =
  components['schemas']['CaseCommunicationWorkspaceResponse'];
export type UpdateContactPreferencesRequestApi =
  components['schemas']['UpdateContactPreferencesRequest'];
export type CreateCommunicationMessageRequestApi =
  components['schemas']['CreateCommunicationMessageRequest'];
export type RetryDeliveryRequestApi = components['schemas']['RetryDeliveryRequest'];
export type ReviewCitizenResponseRequestApi =
  components['schemas']['ReviewCitizenResponseRequest'];
export type ConsolidatedTimelineApiResponse =
  components['schemas']['ConsolidatedTimelineResponse'];
export type CaseAuditHistoryApiResponse =
  components['schemas']['CaseAuditHistoryResponse'];

export function fetchGrievanceCommunications(
  grievanceId: string,
  signal?: AbortSignal,
): Promise<CaseCommunicationWorkspaceApiResponse> {
  return apiRequest<CaseCommunicationWorkspaceApiResponse>(
    `/api/v1/grievances/${encodeURIComponent(grievanceId)}/communications`,
    { signal },
  );
}

export function updateCitizenContactPreferences(
  grievanceId: string,
  payload: UpdateContactPreferencesRequestApi,
): Promise<CaseCommunicationWorkspaceApiResponse> {
  return apiRequest<CaseCommunicationWorkspaceApiResponse>(
    `/api/v1/grievances/${encodeURIComponent(grievanceId)}/communications/contact-preferences`,
    { method: 'PATCH', body: payload },
  );
}

export function createCommunicationMessage(
  grievanceId: string,
  payload: CreateCommunicationMessageRequestApi,
): Promise<CaseCommunicationWorkspaceApiResponse> {
  return apiRequest<CaseCommunicationWorkspaceApiResponse>(
    `/api/v1/grievances/${encodeURIComponent(grievanceId)}/communications/messages`,
    { method: 'POST', body: payload },
  );
}

export function retryCommunicationDelivery(
  grievanceId: string,
  messageId: string,
  payload: RetryDeliveryRequestApi,
): Promise<CaseCommunicationWorkspaceApiResponse> {
  return apiRequest<CaseCommunicationWorkspaceApiResponse>(
    `/api/v1/grievances/${encodeURIComponent(grievanceId)}/communications/messages/${encodeURIComponent(messageId)}/retry`,
    { method: 'POST', body: payload },
  );
}

export function reviewCitizenCommunicationResponse(
  grievanceId: string,
  messageId: string,
  payload: ReviewCitizenResponseRequestApi,
): Promise<CaseCommunicationWorkspaceApiResponse> {
  return apiRequest<CaseCommunicationWorkspaceApiResponse>(
    `/api/v1/grievances/${encodeURIComponent(grievanceId)}/communications/messages/${encodeURIComponent(messageId)}/review`,
    { method: 'POST', body: payload },
  );
}

export function fetchConsolidatedTimeline(
  grievanceId: string,
  options: {
    visibilityScope?: 'OFFICER_INTERNAL' | 'CITIZEN_SAFE';
    category?: string | null;
    page?: number;
    pageSize?: number;
  } = {},
  signal?: AbortSignal,
): Promise<ConsolidatedTimelineApiResponse> {
  const params = new URLSearchParams();
  params.set('visibility_scope', options.visibilityScope ?? 'OFFICER_INTERNAL');
  if (options.category) params.set('category', options.category);
  params.set('page', String(options.page ?? 1));
  params.set('page_size', String(options.pageSize ?? 25));
  return apiRequest<ConsolidatedTimelineApiResponse>(
    `/api/v1/grievances/${encodeURIComponent(grievanceId)}/timeline/consolidated?${params.toString()}`,
    { signal },
  );
}

export function fetchGrievanceAuditHistory(
  grievanceId: string,
  options: { page?: number; pageSize?: number } = {},
  signal?: AbortSignal,
): Promise<CaseAuditHistoryApiResponse> {
  const params = new URLSearchParams();
  params.set('page', String(options.page ?? 1));
  params.set('page_size', String(options.pageSize ?? 25));
  return apiRequest<CaseAuditHistoryApiResponse>(
    `/api/v1/grievances/${encodeURIComponent(grievanceId)}/audit?${params.toString()}`,
    { signal },
  );
}

export type CaseAnalyticsApiResponse = components['schemas']['CaseAnalyticsResponse'];
export type CaseReportPreviewApiResponse =
  components['schemas']['CaseReportPreviewResponse'];
export type ReportGenerateRequestApi = components['schemas']['ReportGenerateRequest'];
export type ExportGenerateRequestApi = components['schemas']['ExportGenerateRequest'];
export type ReportTypeApiLiteral = ReportGenerateRequestApi['report_type'];
export type RedactionProfileApiLiteral = ReportGenerateRequestApi['redaction_profile'];

export function fetchCaseAnalytics(
  grievanceId: string,
  signal?: AbortSignal,
): Promise<CaseAnalyticsApiResponse> {
  return apiRequest<CaseAnalyticsApiResponse>(
    `/api/v1/grievances/${encodeURIComponent(grievanceId)}/analytics`,
    { signal },
  );
}

export function previewCaseReport(
  grievanceId: string,
  payload: ReportGenerateRequestApi,
): Promise<CaseReportPreviewApiResponse> {
  return apiRequest<CaseReportPreviewApiResponse>(
    `/api/v1/grievances/${encodeURIComponent(grievanceId)}/reports/preview`,
    { method: 'POST', body: payload },
  );
}

export function downloadCaseReportPdf(
  grievanceId: string,
  payload: ReportGenerateRequestApi,
): Promise<{ blob: Blob; filename: string }> {
  return apiDownloadBlob(
    `/api/v1/grievances/${encodeURIComponent(grievanceId)}/reports/pdf`,
    {
      method: 'POST',
      body: payload,
      fallbackFilename: `${grievanceId}_${payload.report_type.toLowerCase()}.pdf`,
    },
  );
}

export function downloadCaseExport(
  grievanceId: string,
  payload: ExportGenerateRequestApi,
): Promise<{ blob: Blob; filename: string }> {
  return apiDownloadBlob(
    `/api/v1/grievances/${encodeURIComponent(grievanceId)}/exports`,
    {
      method: 'POST',
      body: payload,
      fallbackFilename: `${grievanceId}_${payload.report_type.toLowerCase()}.${payload.export_format.toLowerCase()}`,
    },
  );
}
