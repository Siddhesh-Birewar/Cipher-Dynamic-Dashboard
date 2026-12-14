import { useState, type SyntheticEvent } from 'react';
import {
  SectionRenderer,
  WidgetRenderer,
  type CaseDashboardDefinition,
  type ResolutionPredictionContract,
} from '@/engine';
import type {
  CaseAnalyticsApiResponse,
  CaseAuditHistoryApiResponse,
  CaseCommunicationWorkspaceApiResponse,
  CaseIntakeResponse,
  CaseReportPreviewApiResponse,
  CaseSlaStatusApiResponse,
  CaseWorkflowWorkspaceApiResponse,
  ConsolidatedTimelineApiResponse,
  CoordinationRequestCreateApi,
  CoordinationRequestDecisionApi,
  CreateCommunicationMessageRequestApi,
  ExportGenerateRequestApi,
  GrievanceDetail,
  InfoRequestCreateApi,
  InvestigationNoteCreateRequestApi,
  InvestigationNoteReviseRequestApi,
  InvestigationTaskCreateRequestApi,
  InvestigationTaskUpdateRequestApi,
  RecommendationReviewRequestApi,
  ReportGenerateRequestApi,
  ResearchPreviewContract,
  ResolutionProposalCreateApi,
  ResolutionProposalDecisionApi,
  RetryDeliveryRequestApi,
  ReviewCitizenResponseRequestApi,
  UpdateContactPreferencesRequestApi,
  WorkflowCheckpointApprovalRequestApi,
  WorkflowStageTransitionRequestApi,
} from '@/shared/api';
import {
  rewriteAdministratorText,
  useAdminNameOverrides,
} from '@/shared/auth/administratorAliases';
import { InformationCard, KeyValueList } from '@/shared/components/data-display';
import { EditorialDrawer, EditorialSection } from '@/shared/components/editorial';
import { ErrorState, LoadingSkeleton } from '@/shared/components/feedback';
import { ContentGrid } from '@/shared/components/layout';
import { Button, Tabs, TabsContent, TabsList, TabsTrigger } from '@/shared/components/ui';
import {
  formatStageLabel,
  humanizeStageTokens,
} from '@/shared/utils/grievance-presentation';
import { humanizeEventTitle } from '@/shared/utils/ds03-presentation';
import { CaseAnalyticsReportsPanel } from './CaseAnalyticsReportsPanel';
import {
  CaseAuditHistorySection,
  CaseCommunicationAuditPanel,
} from './CaseCommunicationAuditPanel';
import { CaseTimelineSlaTab } from './CaseTimelineSlaTab';
import { deriveWorkflowGuidance } from './CaseWorkflowHelpers';
import { CaseWorkflowWorkspacePanel } from './CaseWorkflowWorkspacePanel';
import { AiCaseSummaryPanel } from './AiCaseSummaryPanel';
import { CaseUnavailablePanel } from './CaseUnavailablePanel';
import { EvidenceManagementPanel } from './EvidenceManagementPanel';
import { formatCaseTimestamp } from './formatCaseDate';
import { HorizontalCaseJourney } from './HorizontalCaseJourney';
import type {
  OfficerReviewDecisionInput,
  PriorityOverrideInput,
} from './caseIntelligenceContracts';
import { CASE_TABS, type CaseTabId } from './caseTabsMeta';
import { OriginalGrievance } from './OriginalGrievance';
import { PriorityAssessmentPanel } from './PriorityAssessmentPanel';
import { ResolutionIntelligenceCard } from './ResolutionIntelligenceCard';
import { DuplicateDetectionPanel } from './DuplicateDetectionPanel';
import { HistoricalCaseMemoryPanel } from './HistoricalCaseMemoryPanel';
import { LocationIntelligencePanel } from './LocationIntelligencePanel';
import type {
  DuplicateReviewDecisionInput,
  HistoricalRetrievalFilters,
} from './historicalDuplicateContracts';
import type {
  CaseLocationUpdatePayload,
  LocationIntelligenceFilterState,
  LocationRecurrenceReviewPayload,
} from './locationContracts';
import type {
  EvidenceAccessEventItem,
  EvidenceMetadataItem,
  UploadProgressState,
} from './evidenceContracts';

export interface CaseTabPanelsProps {
  activeTab: CaseTabId;
  onTabChange: (tab: CaseTabId) => void;
  detail: GrievanceDetail;
  canViewSensitiveFields: boolean;
  canEscalateCases?: boolean;
  intake?: CaseIntakeResponse | null;
  intakeLoading?: boolean;
  intakeErrorMessage?: string | null;
  onRetryIntake?: () => void;
  aiIntelligence?: unknown;
  aiIntelligenceLoading?: boolean;
  aiIntelligenceErrorMessage?: string | null;
  onRetryAiIntelligence?: () => void;
  onSubmitAiReview?: (input: OfficerReviewDecisionInput) => void;
  isSubmittingAiReview?: boolean;
  aiReviewFeedback?: string | null;
  aiReviewError?: string | null;
  priorityAssessment?: unknown;
  priorityAssessmentLoading?: boolean;
  priorityAssessmentErrorMessage?: string | null;
  onRetryPriorityAssessment?: () => void;
  onSubmitPriorityOverride?: (input: PriorityOverrideInput) => void;
  isSubmittingPriorityOverride?: boolean;
  priorityOverrideFeedback?: string | null;
  priorityOverrideError?: string | null;
  onEscalateEmergency?: (reason: string) => void;
  isEscalatingEmergency?: boolean;
  evidenceInventory?: unknown;
  evidenceLoading?: boolean;
  evidenceErrorMessage?: string | null;
  evidenceOcrById?: Record<string, unknown>;
  evidenceHistoryById?: Record<string, EvidenceAccessEventItem[]>;
  evidenceUploadProgress?: UploadProgressState | null;
  selectedEvidenceId?: string | null;
  onSelectEvidenceId?: (evidenceId: string) => void;
  onRetryEvidence?: () => void;
  onRefreshEvidence?: () => void;
  onUploadEvidence?: (file: File) => void;
  onRescanEvidence?: (evidenceId: string) => void;
  isRescanningEvidence?: boolean;
  onRunEvidenceOcr?: (evidenceId: string) => void;
  isRunningEvidenceOcr?: boolean;
  evidenceActionFeedback?: string | null;
  evidenceActionError?: string | null;
  locationIntelligence?: unknown;
  locationLoading?: boolean;
  locationErrorMessage?: string | null;
  locationFilters?: LocationIntelligenceFilterState;
  onChangeLocationFilters?: (next: LocationIntelligenceFilterState) => void;
  onRetryLocation?: () => void;
  onReviewLocationRecurrence?: (payload: LocationRecurrenceReviewPayload) => void;
  isReviewingLocationRecurrence?: boolean;
  locationRecurrenceFeedback?: string | null;
  locationRecurrenceError?: string | null;
  onUpdateLocation?: (payload: CaseLocationUpdatePayload) => void;
  isUpdatingLocation?: boolean;
  locationUpdateFeedback?: string | null;
  locationUpdateError?: string | null;
  historicalMemory?: unknown;
  historicalMemoryLoading?: boolean;
  historicalMemoryErrorMessage?: string | null;
  historicalFilters?: HistoricalRetrievalFilters;
  onChangeHistoricalFilters?: (next: HistoricalRetrievalFilters) => void;
  onRetryHistoricalMemory?: () => void;
  duplicateDetection?: unknown;
  duplicateDetectionLoading?: boolean;
  duplicateDetectionErrorMessage?: string | null;
  onRetryDuplicateDetection?: () => void;
  canReviewDuplicates?: boolean;
  onSubmitDuplicateReview?: (input: DuplicateReviewDecisionInput) => void;
  isSubmittingDuplicateReview?: boolean;
  duplicateReviewFeedback?: string | null;
  duplicateReviewError?: string | null;
  definition?: CaseDashboardDefinition;
  definitionLoading: boolean;
  definitionErrorMessage?: string | null;
  onRetryDefinition: () => void;
  prediction?: ResolutionPredictionContract | null;
  predictionLoading?: boolean;
  predictionErrorMessage?: string | null;
  onRetryPrediction?: () => void;
  caseSla?: CaseSlaStatusApiResponse | null;
  caseSlaLoading?: boolean;
  caseSlaErrorMessage?: string | null;
  onRetryCaseSla?: () => void;
  onPauseCaseSla?: (reason: string, expectedVersion: number) => void;
  onResumeCaseSla?: (reason: string, expectedVersion: number) => void;
  onRequestCaseSlaExtension?: (
    hours: number,
    reason: string,
    expectedVersion: number,
  ) => void;
  onDecideCaseSlaExtension?: (
    eventId: string,
    decision: 'APPROVE' | 'REJECT',
    reason: string,
    expectedVersion: number,
  ) => void;
  onActCaseSlaEscalation?: (
    escalationId: string,
    action: 'ACKNOWLEDGE' | 'RESOLVE',
    reason: string,
    expectedVersion: number,
  ) => void;
  isMutatingCaseSla?: boolean;
  caseSlaFeedback?: string | null;
  caseSlaActionError?: string | null;
  caseWorkflow?: CaseWorkflowWorkspaceApiResponse | null;
  caseWorkflowLoading?: boolean;
  caseWorkflowErrorMessage?: string | null;
  onRetryCaseWorkflow?: () => void;
  onTransitionWorkflowStage?: (payload: WorkflowStageTransitionRequestApi) => void;
  onApproveWorkflowCheckpoint?: (
    stageId: string,
    payload: WorkflowCheckpointApprovalRequestApi,
  ) => void;
  onCreateWorkflowTask?: (payload: InvestigationTaskCreateRequestApi) => void;
  onUpdateWorkflowTask?: (
    taskId: string,
    payload: InvestigationTaskUpdateRequestApi,
  ) => void;
  onCreateWorkflowNote?: (payload: InvestigationNoteCreateRequestApi) => void;
  onReviseWorkflowNote?: (
    noteId: string,
    payload: InvestigationNoteReviseRequestApi,
  ) => void;
  onReviewWorkflowRecommendation?: (payload: RecommendationReviewRequestApi) => void;
  onCreateWorkflowCoordination?: (payload: CoordinationRequestCreateApi) => void;
  onDecideWorkflowCoordination?: (
    requestId: string,
    payload: CoordinationRequestDecisionApi,
  ) => void;
  onSubmitWorkflowInfoRequest?: (payload: InfoRequestCreateApi) => void;
  onCreateWorkflowResolutionProposal?: (payload: ResolutionProposalCreateApi) => void;
  onDecideWorkflowResolutionProposal?: (
    proposalId: string,
    payload: ResolutionProposalDecisionApi,
  ) => void;
  isMutatingCaseWorkflow?: boolean;
  caseWorkflowFeedback?: string | null;
  caseWorkflowActionError?: string | null;
  caseCommunications?: CaseCommunicationWorkspaceApiResponse | null;
  caseCommunicationsLoading?: boolean;
  caseCommunicationsError?: string | null;
  onRetryCaseCommunications?: () => void;
  onUpdateContactPreferences?: (payload: UpdateContactPreferencesRequestApi) => void;
  onCreateCommunicationMessage?: (payload: CreateCommunicationMessageRequestApi) => void;
  onRetryCommunicationDelivery?: (
    messageId: string,
    payload: RetryDeliveryRequestApi,
  ) => void;
  onReviewCitizenResponse?: (
    messageId: string,
    payload: ReviewCitizenResponseRequestApi,
  ) => void;
  isMutatingCommunications?: boolean;
  communicationFeedback?: string | null;
  communicationActionError?: string | null;
  consolidatedTimeline?: ConsolidatedTimelineApiResponse | null;
  consolidatedTimelineLoading?: boolean;
  timelineScope?: 'OFFICER_INTERNAL' | 'CITIZEN_SAFE';
  timelineCategory?: string | null;
  timelinePage?: number;
  onChangeTimelineScope?: (scope: 'OFFICER_INTERNAL' | 'CITIZEN_SAFE') => void;
  onChangeTimelineCategory?: (category: string | null) => void;
  onChangeTimelinePage?: (page: number) => void;
  caseAuditHistory?: CaseAuditHistoryApiResponse | null;
  caseAuditLoading?: boolean;
  canViewResearchPreview?: boolean;
  researchPreview?: ResearchPreviewContract | null;
  researchPreviewLoading?: boolean;
  researchPreviewHiddenOrDisabled?: boolean;
  researchPreviewErrorMessage?: string | null;
  researchPreviewMode?: 'auto' | 'intake' | 'checkpoint';
  onChangeResearchPreviewMode?: (next: 'auto' | 'intake' | 'checkpoint') => void;
  onRetryResearchPreview?: () => void;
  actorContext: Record<string, unknown>;
  isSavingFields: boolean;
  saveFieldError: string | null;
  saveFieldSuccess: string | null;
  onFieldsDirtyChange?: (dirty: boolean) => void;
  onSaveFields: (values: Record<string, unknown>) => void;
  effectiveSelectedStatus: string;
  onSelectStatus: (status: string) => void;
  reason: string;
  onChangeReason: (reason: string) => void;
  isUpdatingStatus: boolean;
  mutationFeedback: string | null;
  mutationError: string | null;
  onSubmitStatus: (event: SyntheticEvent) => void;
  onQuickUpdateStatus?: (newStatus: string, transitionReason: string) => void;
  caseAnalytics?: CaseAnalyticsApiResponse | null;
  caseAnalyticsLoading?: boolean;
  caseAnalyticsError?: string | null;
  onRetryCaseAnalytics?: () => void;
  reportPreview?: CaseReportPreviewApiResponse | null;
  isPreviewingReport?: boolean;
  isDownloadingReport?: boolean;
  reportFeedback?: string | null;
  reportError?: string | null;
  onPreviewReport?: (payload: ReportGenerateRequestApi) => void;
  onDownloadPdf?: (payload: ReportGenerateRequestApi) => void;
  onDownloadExport?: (payload: ExportGenerateRequestApi) => void;
}

function isFieldPopulated(val: unknown): boolean {
  if (val === null || val === undefined) return false;
  if (typeof val === 'string') return val.trim().length > 0;
  if (Array.isArray(val)) return val.length > 0;
  return true;
}

export function CaseTabPanels({
  activeTab,
  onTabChange,
  detail,
  canViewSensitiveFields,
  canEscalateCases = false,
  intake,
  intakeLoading = false,
  intakeErrorMessage = null,
  onRetryIntake,
  aiIntelligence,
  aiIntelligenceLoading = false,
  aiIntelligenceErrorMessage = null,
  onRetryAiIntelligence,
  onSubmitAiReview,
  isSubmittingAiReview = false,
  aiReviewFeedback = null,
  aiReviewError = null,
  priorityAssessment,
  priorityAssessmentLoading = false,
  priorityAssessmentErrorMessage = null,
  onRetryPriorityAssessment,
  onSubmitPriorityOverride,
  isSubmittingPriorityOverride = false,
  priorityOverrideFeedback = null,
  priorityOverrideError = null,
  onEscalateEmergency,
  isEscalatingEmergency = false,
  evidenceInventory,
  evidenceLoading = false,
  evidenceErrorMessage = null,
  evidenceOcrById,
  evidenceHistoryById,
  evidenceUploadProgress = null,
  selectedEvidenceId = null,
  onSelectEvidenceId,
  onRetryEvidence,
  onRefreshEvidence,
  onUploadEvidence,
  onRescanEvidence,
  isRescanningEvidence = false,
  onRunEvidenceOcr,
  isRunningEvidenceOcr = false,
  evidenceActionFeedback = null,
  evidenceActionError = null,
  locationIntelligence = null,
  locationLoading = false,
  locationErrorMessage = null,
  locationFilters,
  onChangeLocationFilters,
  onRetryLocation,
  onReviewLocationRecurrence,
  isReviewingLocationRecurrence = false,
  locationRecurrenceFeedback = null,
  locationRecurrenceError = null,
  onUpdateLocation,
  isUpdatingLocation = false,
  locationUpdateFeedback = null,
  locationUpdateError = null,
  historicalMemory = null,
  historicalMemoryLoading = false,
  historicalMemoryErrorMessage = null,
  historicalFilters,
  onChangeHistoricalFilters,
  onRetryHistoricalMemory,
  duplicateDetection = null,
  duplicateDetectionLoading = false,
  duplicateDetectionErrorMessage = null,
  onRetryDuplicateDetection,
  canReviewDuplicates = true,
  onSubmitDuplicateReview,
  isSubmittingDuplicateReview = false,
  duplicateReviewFeedback = null,
  duplicateReviewError = null,
  definition,
  definitionLoading,
  definitionErrorMessage,
  onRetryDefinition,
  prediction,
  predictionLoading = false,
  predictionErrorMessage = null,
  onRetryPrediction,
  caseSla = null,
  caseSlaLoading = false,
  caseSlaErrorMessage = null,
  onRetryCaseSla,
  onPauseCaseSla,
  onResumeCaseSla,
  onRequestCaseSlaExtension,
  onDecideCaseSlaExtension,
  onActCaseSlaEscalation,
  isMutatingCaseSla = false,
  caseSlaFeedback = null,
  caseSlaActionError = null,
  caseWorkflow = null,
  caseWorkflowLoading = false,
  caseWorkflowErrorMessage = null,
  onRetryCaseWorkflow,
  onTransitionWorkflowStage,
  onApproveWorkflowCheckpoint,
  onCreateWorkflowTask,
  onUpdateWorkflowTask,
  onCreateWorkflowNote,
  onReviseWorkflowNote,
  onReviewWorkflowRecommendation,
  onCreateWorkflowCoordination,
  onDecideWorkflowCoordination,
  onSubmitWorkflowInfoRequest,
  onCreateWorkflowResolutionProposal,
  onDecideWorkflowResolutionProposal,
  isMutatingCaseWorkflow = false,
  caseWorkflowFeedback = null,
  caseWorkflowActionError = null,
  caseCommunications = null,
  caseCommunicationsLoading = false,
  caseCommunicationsError = null,
  onRetryCaseCommunications,
  onUpdateContactPreferences,
  onCreateCommunicationMessage,
  onRetryCommunicationDelivery,
  onReviewCitizenResponse,
  isMutatingCommunications = false,
  communicationFeedback = null,
  communicationActionError = null,
  consolidatedTimeline = null,
  consolidatedTimelineLoading = false,
  timelineScope = 'OFFICER_INTERNAL',
  timelineCategory = null,
  timelinePage = 1,
  onChangeTimelineScope,
  onChangeTimelineCategory,
  onChangeTimelinePage,
  caseAuditHistory = null,
  caseAuditLoading = false,
  canViewResearchPreview = false,
  researchPreview = null,
  researchPreviewLoading = false,
  researchPreviewHiddenOrDisabled = false,
  researchPreviewErrorMessage = null,
  researchPreviewMode = 'auto',
  onChangeResearchPreviewMode,
  onRetryResearchPreview,
  actorContext,
  isSavingFields,
  saveFieldError,
  saveFieldSuccess,
  onFieldsDirtyChange,
  onSaveFields,
  isUpdatingStatus,
  onQuickUpdateStatus,
  caseAnalytics = null,
  caseAnalyticsLoading = false,
  caseAnalyticsError = null,
  onRetryCaseAnalytics,
  reportPreview = null,
  isPreviewingReport = false,
  isDownloadingReport = false,
  reportFeedback = null,
  reportError = null,
  onPreviewReport,
  onDownloadPdf,
  onDownloadExport,
}: CaseTabPanelsProps) {
  useAdminNameOverrides();
  const [intakeDrawerOpen, setIntakeDrawerOpen] = useState(false);

  const fieldValues = (detail.dynamic_fields ?? {}) as Record<string, unknown>;
  const caseContext: Record<string, unknown> = {
    grievance_id: detail.grievance_id,
    status: detail.status,
    priority: detail.priority,
    is_emergency: detail.is_emergency,
  };

  const widgets = definition?.widgets ?? [];
  const predictionWidget = widgets.find(
    (w) => w.widget_type === 'PREDICTION_AVAILABILITY',
  );
  const slaWidget = widgets.find((w) => w.widget_type === 'SLA_AVAILABILITY');
  const timelineWidget = widgets.find((w) => w.widget_type === 'TIMELINE_FEED');

  const assignedTypes = new Set([
    'CASE_HEADER',
    'RESTRICTED_NOTICE',
    'PRIORITY_STATUS_STRIP',
    'ORIGINAL_GRIEVANCE_SUMMARY',
    'EVIDENCE_PLACEHOLDER',
    'HISTORICAL_CASE_AVAILABILITY',
    'WORKFLOW_PROGRESS',
    'ASSIGNMENT_PANEL',
    'PREDICTION_AVAILABILITY',
    'SLA_AVAILABILITY',
    'TIMELINE_FEED',
  ]);
  const overviewExtraWidgets = widgets.filter((w) => !assignedTypes.has(w.widget_type));

  const visibleSections = (definition?.sections ?? []).filter((s) => s.currently_visible);
  const visibleFields = visibleSections.flatMap((s) =>
    (s.fields ?? []).filter((f) => f.currently_visible),
  );
  const populatedCount = visibleFields.filter((f) =>
    isFieldPopulated(fieldValues[f.field_id]),
  ).length;
  const totalVisibleFields = visibleFields.length;

  const safeAnalytics =
    caseAnalytics &&
    typeof caseAnalytics === 'object' &&
    'completeness' in caseAnalytics &&
    'risk_indicators' in caseAnalytics
      ? caseAnalytics
      : null;
  const recentTimeline = detail.recent_timeline ?? [];
  const activeWorkflow =
    caseWorkflow && 'stages' in caseWorkflow && Array.isArray(caseWorkflow.stages)
      ? caseWorkflow
      : null;
  const workflowStageList = activeWorkflow?.stages ?? [];
  const workflowTaskList = activeWorkflow?.tasks ?? [];
  const completedTaskCount = workflowTaskList.filter(
    (t) => t.status === 'COMPLETED',
  ).length;
  const overviewStageLabels = new Map(
    workflowStageList.map((s) => [s.stage_id, s.label] as const),
  );
  const activeStageLabel = activeWorkflow
    ? (workflowStageList.find((s) => s.is_current)?.label ??
      formatStageLabel(activeWorkflow.current_stage_id))
    : formatStageLabel(detail.workflow_stage_id);
  const workflowProgressPct = activeWorkflow
    ? Math.max(0, Math.min(100, Math.round(activeWorkflow.progress_pct || 0)))
    : 0;
  const workflowGuidance = activeWorkflow
    ? deriveWorkflowGuidance(activeWorkflow, detail)
    : null;
  const nextInvestigationText = workflowGuidance
    ? workflowGuidance.readyToAdvance
      ? `${workflowGuidance.headline} ${workflowGuidance.detailText}`
      : workflowGuidance.detailText
    : 'Open investigation to review stage tasks and record findings.';
  const workflowEvidenceItems: EvidenceMetadataItem[] =
    evidenceInventory &&
    typeof evidenceInventory === 'object' &&
    'items' in evidenceInventory &&
    Array.isArray((evidenceInventory as { items?: unknown }).items)
      ? (evidenceInventory as { items: EvidenceMetadataItem[] }).items
      : [];

  const renderDefinitionFallbackNotice = () => {
    if (definitionLoading) {
      return (
        <InformationCard title="Loading Case Layout">
          <LoadingSkeleton lines={4} label="Loading case configuration" />
        </InformationCard>
      );
    }
    if (definitionErrorMessage) {
      return (
        <ErrorState
          title="Case Layout Unavailable"
          description={definitionErrorMessage}
          onRetry={onRetryDefinition}
        />
      );
    }
    return null;
  };

  return (
    <Tabs
      value={activeTab}
      onValueChange={(nextVal) => {
        onTabChange(nextVal as CaseTabId);
      }}
      className="min-w-0 space-y-4"
    >
      <div className="min-w-0 max-w-full overflow-x-auto border-b border-[var(--cipher-editorial-line)]">
        <TabsList
          aria-label="Case workspace sections"
          className="flex min-w-0 flex-wrap items-center gap-x-5 gap-y-1 rounded-none border-0 bg-transparent p-0"
        >
          {CASE_TABS.map((tab) => (
            <TabsTrigger
              key={tab.id}
              value={tab.id}
              aria-label={tab.label}
              className="cipher-editorial-tab rounded-none border-0 border-b-2 border-transparent bg-transparent px-1 py-2.5 text-sm font-medium shadow-none data-[state=active]:border-[var(--cipher-brass)] data-[state=active]:bg-transparent data-[state=active]:font-semibold data-[state=active]:text-[var(--cipher-text-primary)] data-[state=active]:shadow-none"
            >
              {tab.shortLabel}
            </TabsTrigger>
          ))}
        </TabsList>
      </div>

      {/* TAB 1: Concise Operational Overview */}
      <TabsContent value="overview" className="space-y-2 pt-2">
        <h2 className="sr-only">Overview &amp; Intake</h2>

        {/* 3. Horizontal Case Journey */}
        <HorizontalCaseJourney
          detail={detail}
          workflow={activeWorkflow}
          workflowLoading={caseWorkflowLoading}
          sla={caseSla}
          analytics={safeAnalytics}
          consolidatedTimeline={consolidatedTimeline}
          onOpenInvestigation={() => {
            onTabChange('workflow');
          }}
          onOpenTimeline={() => {
            onTabChange('prediction');
          }}
        />

        {/* 4. Resolution Intelligence */}
        <ResolutionIntelligenceCard
          detail={detail}
          sla={caseSla}
          slaLoading={caseSlaLoading}
          analytics={safeAnalytics}
          prediction={prediction}
          canViewResearchPreview={canViewResearchPreview}
          researchPreview={researchPreview}
          researchPreviewLoading={researchPreviewLoading}
          researchPreviewHiddenOrDisabled={researchPreviewHiddenOrDisabled}
          onOpenTimelineAndPrediction={() => {
            onTabChange('prediction');
          }}
        />

        {/* 5. Complaint Summary (+ contextual drawer for full intake statement, translation, audio, transcription & provenance) */}
        <EditorialSection
          title="Complaint summary"
          description={
            intake?.intake_available
              ? `Submitted via ${intake.intake_channel || detail.intake_channel}${intake.original_language ? ` · ${intake.original_language}` : ''}`
              : `Intake channel: ${detail.intake_channel}`
          }
          actions={
            <Button
              type="button"
              size="sm"
              variant="outline"
              aria-label="Full statement & provenance — Original statement"
              onClick={() => {
                setIntakeDrawerOpen(true);
              }}
            >
              Original statement
            </Button>
          }
        >
          {(() => {
            const validIntake = intake?.intake_available ? intake : null;
            const fieldVis = validIntake?.field_visibility as
              Partial<CaseIntakeResponse['field_visibility']> | undefined;
            const hasStatement = Boolean(validIntake?.original_complaint_text?.trim());
            const hasTranslation = Boolean(
              validIntake?.translated_complaint_text?.trim(),
            );
            const hasAudio = Boolean(validIntake?.voice_recording_available);
            const hasStreamableAudio = Boolean(
              hasAudio &&
              fieldVis?.media_reference === 'VISIBLE' &&
              validIntake?.voice_media_stream_path?.trim(),
            );
            const hasTranscript = Boolean(validIntake?.voice_transcript_text?.trim());

            const statementStatus = intakeLoading
              ? 'Loading…'
              : hasStatement
                ? 'Recorded'
                : fieldVis?.original_narrative === 'REDACTED'
                  ? 'Redacted'
                  : 'Unavailable';
            const translationStatus = hasTranslation
              ? `${validIntake?.original_language ?? 'Source'} → ${validIntake?.translation_target_language ?? 'Target'}`
              : fieldVis?.translation === 'REDACTED'
                ? 'Withheld'
                : 'Not recorded';
            const audioStatus = hasStreamableAudio
              ? 'Audio ready'
              : hasAudio
                ? 'Playback deferred'
                : 'None submitted';
            const transcriptStatus = hasTranscript
              ? 'Available'
              : fieldVis?.voice_transcript === 'REDACTED'
                ? 'Withheld'
                : 'Not recorded';

            return (
              <div className="space-y-3">
                <p className="max-w-[760px] text-sm leading-relaxed text-[var(--cipher-text-primary)]">
                  {detail.summary}
                </p>

                <div
                  aria-label="Intake artifact availability summary"
                  className="flex flex-wrap items-center gap-x-4 gap-y-1.5 rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-editorial-line)] bg-[var(--cipher-bg)] px-3.5 py-2 text-xs text-[var(--cipher-text-secondary)]"
                >
                  <span>
                    <strong className="font-medium text-[var(--cipher-text-primary)]">
                      Original statement:
                    </strong>{' '}
                    {statementStatus}
                  </span>
                  <span aria-hidden="true">·</span>
                  <span>
                    <strong className="font-medium text-[var(--cipher-text-primary)]">
                      Translation:
                    </strong>{' '}
                    {translationStatus}
                  </span>
                  <span aria-hidden="true">·</span>
                  <span>
                    <strong className="font-medium text-[var(--cipher-text-primary)]">
                      Voice audio:
                    </strong>{' '}
                    {audioStatus}
                  </span>
                  <span aria-hidden="true">·</span>
                  <span>
                    <strong className="font-medium text-[var(--cipher-text-primary)]">
                      Transcript:
                    </strong>{' '}
                    {transcriptStatus}
                  </span>
                </div>
              </div>
            );
          })()}

          <EditorialDrawer
            open={intakeDrawerOpen}
            onOpenChange={setIntakeDrawerOpen}
            title="Original Statement & Provenance"
            description="Complete read-only citizen narrative, translation, voice recording, and transcription"
          >
            <OriginalGrievance
              detail={detail}
              intake={intake}
              intakeLoading={intakeLoading}
              intakeErrorMessage={intakeErrorMessage}
              onRetryIntake={onRetryIntake}
            />
          </EditorialDrawer>
        </EditorialSection>

        {/* 6. Merged Current Stage & Next Action */}
        <EditorialSection
          title="Current stage & next action"
          description={
            activeWorkflow
              ? `${activeStageLabel} · ${String(completedTaskCount)} of ${String(
                  workflowTaskList.length,
                )} tasks complete`
              : activeStageLabel
          }
          actions={
            <Button
              type="button"
              size="sm"
              variant="primary"
              onClick={() => {
                onTabChange('workflow');
              }}
            >
              Open investigation
            </Button>
          }
        >
          <div className="space-y-2.5">
            <div className="cipher-editorial-bar">
              <i style={{ width: `${String(workflowProgressPct)}%` }} />
            </div>
            <p className="text-sm text-[var(--cipher-text-primary)]">
              {nextInvestigationText}
            </p>
          </div>
        </EditorialSection>

        {/* 7. Essential Dynamic Category-Specific Details */}
        <EditorialSection
          title="Essential category details"
          description={`${String(populatedCount)} of ${String(totalVisibleFields)} domain fields populated · ${String(detail.evidence_count)} evidence attachment${detail.evidence_count === 1 ? '' : 's'}`}
        >
          <div className="space-y-4">
            {renderDefinitionFallbackNotice()}

            {definition ? (
              visibleSections.length === 0 ? (
                <p className="text-sm text-[var(--cipher-text-muted)]">
                  No additional category fields are visible for your current access scope.
                </p>
              ) : (
                <div className="space-y-4">
                  {definition.sections.map((section) => (
                    <SectionRenderer
                      key={section.section_id}
                      section={section}
                      fieldValues={fieldValues}
                      caseContext={caseContext}
                      actorContext={actorContext}
                      isSavingFields={isSavingFields}
                      saveError={saveFieldError}
                      saveSuccess={saveFieldSuccess}
                      onDirtyChange={onFieldsDirtyChange}
                      onSaveFields={onSaveFields}
                    />
                  ))}
                </div>
              )
            ) : null}
          </div>
        </EditorialSection>

        {/* 8. Recent Activity & Contextual Links */}
        <EditorialSection
          title="Recent activity"
          actions={
            <div className="flex flex-wrap items-center gap-3 text-xs font-medium">
              <button
                type="button"
                onClick={() => {
                  onTabChange('evidence');
                }}
                className="cursor-pointer text-[var(--cipher-brass-link)] underline underline-offset-3"
              >
                Evidence ({String(detail.evidence_count)})
              </button>
              <button
                type="button"
                onClick={() => {
                  onTabChange('timeline');
                }}
                className="cursor-pointer text-[var(--cipher-brass-link)] underline underline-offset-3"
              >
                Communications
              </button>
              <button
                type="button"
                onClick={() => {
                  onTabChange('prediction');
                }}
                className="cursor-pointer text-[var(--cipher-brass-link)] underline underline-offset-3"
              >
                Full timeline &amp; SLA
              </button>
            </div>
          }
        >
          {recentTimeline.length === 0 ? (
            <p className="text-sm text-[var(--cipher-text-muted)]">
              No lifecycle events recorded yet.
            </p>
          ) : (
            <div className="divide-y divide-[var(--cipher-editorial-line)]">
              {recentTimeline.slice(0, 3).map((evt, index) => {
                const evtTs = formatCaseTimestamp(evt.created_at);
                const readableTitle = rewriteAdministratorText(
                  humanizeEventTitle(
                    undefined,
                    humanizeStageTokens(evt.title, overviewStageLabels),
                  ),
                );
                return (
                  <div
                    key={`${evt.created_at}-${String(index)}`}
                    className="flex flex-col gap-1 py-3 first:pt-0 last:pb-0 sm:flex-row sm:items-center sm:justify-between"
                  >
                    <div className="min-w-0">
                      <p className="text-sm font-medium text-[var(--cipher-text-primary)]">
                        {readableTitle}
                      </p>
                      <p className="text-xs text-[var(--cipher-text-secondary)]">
                        {rewriteAdministratorText(
                          humanizeStageTokens(evt.description, overviewStageLabels),
                        )}
                      </p>
                    </div>
                    <time
                      dateTime={evtTs.utcIso}
                      title={`${evtTs.localDisplay} · UTC: ${evtTs.utcIso}`}
                      className="shrink-0 text-xs text-[var(--cipher-text-muted)]"
                    >
                      {evtTs.conciseDisplay}
                    </time>
                  </div>
                );
              })}
            </div>
          )}
        </EditorialSection>

        {overviewExtraWidgets.length > 0 ? (
          <ContentGrid columns={2}>
            {overviewExtraWidgets.map((widget) => (
              <WidgetRenderer
                key={widget.widget_id}
                widget={widget}
                grievance={detail}
                workflow={definition?.workflow}
                prediction={prediction}
              />
            ))}
          </ContentGrid>
        ) : null}
      </TabsContent>

      {/* TAB 2: Evidence & Location Intelligence */}
      <TabsContent value="evidence" className="space-y-2 pt-2">
        <h2 className="sr-only">Evidence &amp; Location</h2>
        <EditorialSection
          title="Evidence inventory"
          description="Uploaded attachments, security scan verification, and optical text extraction."
        >
          <EvidenceManagementPanel
            key={`${detail.grievance_id}:${String(detail.can_current_user_mutate)}`}
            detail={detail}
            canMutate={detail.can_current_user_mutate}
            canViewSensitiveFields={canViewSensitiveFields}
            rawInventory={evidenceInventory}
            rawOcrByEvidenceId={evidenceOcrById}
            accessHistoryByEvidenceId={evidenceHistoryById}
            isLoading={evidenceLoading}
            errorMessage={evidenceErrorMessage}
            uploadProgress={evidenceUploadProgress}
            selectedEvidenceId={selectedEvidenceId}
            onSelectEvidenceId={onSelectEvidenceId}
            onRetry={onRetryEvidence}
            onRefresh={onRefreshEvidence}
            onUploadFile={onUploadEvidence}
            onRescanEvidence={onRescanEvidence}
            isRescanningEvidence={isRescanningEvidence}
            onRunOcr={onRunEvidenceOcr}
            isRunningOcr={isRunningEvidenceOcr}
            actionFeedback={evidenceActionFeedback}
            actionError={evidenceActionError}
          />
        </EditorialSection>

        <EditorialSection title="Incident location &amp; recurring patterns">
          <LocationIntelligencePanel
            detail={detail}
            canViewSensitiveFields={canViewSensitiveFields}
            canMutate={detail.can_current_user_mutate}
            rawLocationIntelligence={locationIntelligence}
            isLoading={locationLoading}
            errorMessage={locationErrorMessage}
            filters={locationFilters}
            onChangeFilters={onChangeLocationFilters}
            onRetry={onRetryLocation}
            onReviewRecurrence={onReviewLocationRecurrence}
            isReviewingRecurrence={isReviewingLocationRecurrence}
            recurrenceFeedback={locationRecurrenceFeedback}
            recurrenceError={locationRecurrenceError}
            onUpdateLocation={onUpdateLocation}
            isUpdatingLocation={isUpdatingLocation}
            locationUpdateFeedback={locationUpdateFeedback}
            locationUpdateError={locationUpdateError}
          />
        </EditorialSection>
      </TabsContent>

      {/* TAB 3: AI Summary, Priority Intelligence, Historical Memory & Duplicate Detection */}
      <TabsContent value="intelligence" className="space-y-4 pt-2">
        <h2 className="sr-only">AI &amp; Intelligence</h2>
        {(() => {
          const aiObj =
            aiIntelligence && typeof aiIntelligence === 'object'
              ? (aiIntelligence as {
                  availability_status?: string;
                  unavailable_reason?: string | null;
                })
              : null;
          const prioObj =
            priorityAssessment && typeof priorityAssessment === 'object'
              ? (priorityAssessment as {
                  availability_status?: string;
                  unavailable_reason?: string | null;
                })
              : null;
          const bothUnavailable =
            !aiIntelligenceLoading &&
            !priorityAssessmentLoading &&
            !aiIntelligenceErrorMessage &&
            !priorityAssessmentErrorMessage &&
            aiObj?.availability_status === 'UNAVAILABLE' &&
            prioObj?.availability_status === 'UNAVAILABLE';

          if (bothUnavailable) {
            return (
              <EditorialSection
                title="Automated intelligence unavailable"
                description="AI case summary and automated priority assessment are disabled or unavailable for this record."
              >
                <div className="space-y-4">
                  <div
                    role="status"
                    className="rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-editorial-line)] bg-[var(--cipher-bg)] px-3.5 py-2.5 text-xs text-[var(--cipher-text-secondary)]"
                  >
                    {aiObj.unavailable_reason ??
                      prioObj.unavailable_reason ??
                      'Automated inference is unavailable; human review and manual priority overrides remain active below.'}
                  </div>
                  <PriorityAssessmentPanel
                    detail={detail}
                    canMutate={detail.can_current_user_mutate}
                    canEscalate={canEscalateCases}
                    rawPriorityAssessment={priorityAssessment}
                    isLoading={priorityAssessmentLoading}
                    errorMessage={priorityAssessmentErrorMessage}
                    onRetry={onRetryPriorityAssessment}
                    onSubmitPriorityOverride={onSubmitPriorityOverride}
                    isSubmittingOverride={isSubmittingPriorityOverride}
                    overrideFeedback={priorityOverrideFeedback}
                    overrideError={priorityOverrideError}
                    onEscalateEmergency={onEscalateEmergency}
                    isEscalatingEmergency={isEscalatingEmergency}
                    suppressUnavailablePanel
                  />
                </div>
              </EditorialSection>
            );
          }

          return (
            <EditorialSection title="Case summary &amp; priority review">
              <div className="space-y-5">
                <AiCaseSummaryPanel
                  detail={detail}
                  canMutate={detail.can_current_user_mutate}
                  rawIntelligence={aiIntelligence}
                  isLoading={aiIntelligenceLoading}
                  errorMessage={aiIntelligenceErrorMessage}
                  onRetry={onRetryAiIntelligence}
                  onSubmitReview={onSubmitAiReview}
                  isSubmittingReview={isSubmittingAiReview}
                  reviewFeedback={aiReviewFeedback}
                  reviewError={aiReviewError}
                />

                <PriorityAssessmentPanel
                  detail={detail}
                  canMutate={detail.can_current_user_mutate}
                  canEscalate={canEscalateCases}
                  rawPriorityAssessment={priorityAssessment}
                  isLoading={priorityAssessmentLoading}
                  errorMessage={priorityAssessmentErrorMessage}
                  onRetry={onRetryPriorityAssessment}
                  onSubmitPriorityOverride={onSubmitPriorityOverride}
                  isSubmittingOverride={isSubmittingPriorityOverride}
                  overrideFeedback={priorityOverrideFeedback}
                  overrideError={priorityOverrideError}
                  onEscalateEmergency={onEscalateEmergency}
                  isEscalatingEmergency={isEscalatingEmergency}
                />
              </div>
            </EditorialSection>
          );
        })()}

        <EditorialSection
          title="Related cases &amp; precedents"
          description="Duplicate signal review and lexical precedent search preserve independent case records."
        >
          <div className="space-y-5">
            <DuplicateDetectionPanel
              detail={detail}
              canMutate={detail.can_current_user_mutate}
              canReviewDuplicates={canReviewDuplicates}
              rawDuplicateDetection={duplicateDetection ?? undefined}
              isLoading={duplicateDetectionLoading}
              errorMessage={duplicateDetectionErrorMessage}
              onRetry={onRetryDuplicateDetection}
              onSubmitDuplicateReview={onSubmitDuplicateReview}
              isSubmittingReview={isSubmittingDuplicateReview}
              reviewFeedback={duplicateReviewFeedback}
              reviewError={duplicateReviewError}
            />

            <HistoricalCaseMemoryPanel
              detail={detail}
              rawHistoricalMemory={historicalMemory ?? undefined}
              isLoading={historicalMemoryLoading}
              errorMessage={historicalMemoryErrorMessage}
              filters={historicalFilters}
              onChangeFilters={onChangeHistoricalFilters}
              onRetry={onRetryHistoricalMemory}
            />
          </div>
        </EditorialSection>
      </TabsContent>

      {/* TAB 4: Workflow, Assignment, AI Recommendations & Actions */}
      <TabsContent value="workflow" className="space-y-4">
        <h2 className="sr-only">Workflow &amp; Actions</h2>
        {caseWorkflow &&
        'stages' in caseWorkflow &&
        Array.isArray(caseWorkflow.stages) ? (
          <CaseWorkflowWorkspacePanel
            workflow={caseWorkflow}
            detail={detail}
            grievanceVersion={detail.version}
            evidenceItems={workflowEvidenceItems}
            isLoading={caseWorkflowLoading}
            errorMessage={caseWorkflowErrorMessage}
            onRetry={
              onRetryCaseWorkflow ??
              (() => {
                /* noop */
              })
            }
            onTransitionStage={onTransitionWorkflowStage}
            onApproveCheckpoint={onApproveWorkflowCheckpoint}
            onCreateTask={onCreateWorkflowTask}
            onUpdateTask={onUpdateWorkflowTask}
            onCreateNote={onCreateWorkflowNote}
            onReviseNote={onReviseWorkflowNote}
            onReviewRecommendation={onReviewWorkflowRecommendation}
            onCreateCoordination={onCreateWorkflowCoordination}
            onDecideCoordination={onDecideWorkflowCoordination}
            onSubmitInfoRequest={onSubmitWorkflowInfoRequest}
            onCreateResolutionProposal={onCreateWorkflowResolutionProposal}
            onDecideResolutionProposal={onDecideWorkflowResolutionProposal}
            onQuickUpdateStatus={onQuickUpdateStatus}
            isUpdatingStatus={isUpdatingStatus}
            isMutating={isMutatingCaseWorkflow}
            actionFeedback={caseWorkflowFeedback}
            actionError={caseWorkflowActionError}
          />
        ) : caseWorkflowLoading ? (
          <LoadingSkeleton lines={5} label="Loading dynamic investigation workflow" />
        ) : (
          <CaseUnavailablePanel
            title="Investigation Workflow"
            moduleCode="Workflow"
            milestone="Live"
            reason={
              caseWorkflowErrorMessage ??
              'Investigation workflow state is currently unavailable for this record.'
            }
          />
        )}
      </TabsContent>

      {/* TAB 5: Timeline, SLA Monitoring & Resolution Time Intelligence */}
      <TabsContent value="prediction" className="space-y-4">
        <CaseTimelineSlaTab
          detail={detail}
          definition={definition}
          predictionWidget={predictionWidget}
          slaWidget={slaWidget}
          prediction={prediction}
          predictionLoading={predictionLoading}
          predictionErrorMessage={predictionErrorMessage}
          onRetryPrediction={
            onRetryPrediction ??
            (() => {
              /* noop */
            })
          }
          caseSla={caseSla}
          caseSlaLoading={caseSlaLoading}
          caseSlaErrorMessage={caseSlaErrorMessage}
          onRetryCaseSla={onRetryCaseSla}
          onPauseCaseSla={onPauseCaseSla}
          onResumeCaseSla={onResumeCaseSla}
          onRequestCaseSlaExtension={onRequestCaseSlaExtension}
          onDecideCaseSlaExtension={onDecideCaseSlaExtension}
          onActCaseSlaEscalation={onActCaseSlaEscalation}
          isMutatingCaseSla={isMutatingCaseSla}
          caseSlaFeedback={caseSlaFeedback}
          caseSlaActionError={caseSlaActionError}
          caseWorkflow={
            caseWorkflow && 'stages' in caseWorkflow && Array.isArray(caseWorkflow.stages)
              ? caseWorkflow
              : null
          }
          caseAnalytics={safeAnalytics}
          consolidatedTimeline={
            consolidatedTimeline && 'items' in consolidatedTimeline
              ? consolidatedTimeline
              : null
          }
          consolidatedTimelineLoading={consolidatedTimelineLoading}
          timelineScope={timelineScope}
          timelineCategory={timelineCategory}
          timelinePage={timelinePage}
          onChangeTimelineScope={onChangeTimelineScope}
          onChangeTimelineCategory={onChangeTimelineCategory}
          onChangeTimelinePage={onChangeTimelinePage}
          canViewResearchPreview={canViewResearchPreview}
          researchPreview={researchPreview}
          researchPreviewLoading={researchPreviewLoading}
          researchPreviewHiddenOrDisabled={researchPreviewHiddenOrDisabled}
          researchPreviewErrorMessage={researchPreviewErrorMessage}
          researchPreviewMode={researchPreviewMode}
          onChangeResearchPreviewMode={onChangeResearchPreviewMode}
          onRetryResearchPreview={onRetryResearchPreview}
          onJumpTab={onTabChange}
        />
      </TabsContent>

      {/* TAB 6: Citizen Communication, Timeline & Audit Trail */}
      <TabsContent value="timeline" className="space-y-4">
        <h2 className="sr-only">Comms &amp; Timeline</h2>
        {caseCommunications &&
        'contact_profile' in caseCommunications &&
        Boolean(caseCommunications.contact_profile) ? (
          <CaseCommunicationAuditPanel
            caseReference={detail.case_reference}
            grievanceVersion={detail.version}
            communications={caseCommunications}
            communicationsLoading={caseCommunicationsLoading}
            communicationsError={caseCommunicationsError}
            onRetryCommunications={
              onRetryCaseCommunications ??
              (() => {
                /* noop */
              })
            }
            onUpdateContactPreferences={onUpdateContactPreferences}
            onCreateMessage={onCreateCommunicationMessage}
            onRetryDelivery={onRetryCommunicationDelivery}
            onReviewResponse={onReviewCitizenResponse}
            isMutating={isMutatingCommunications}
            actionFeedback={communicationFeedback}
            actionError={communicationActionError}
            timeline={
              consolidatedTimeline && 'items' in consolidatedTimeline
                ? consolidatedTimeline
                : null
            }
            timelineLoading={consolidatedTimelineLoading}
            timelineScope={timelineScope}
            timelineCategory={timelineCategory}
            onChangeTimelineScope={
              onChangeTimelineScope ??
              (() => {
                /* noop */
              })
            }
            onChangeTimelineCategory={
              onChangeTimelineCategory ??
              (() => {
                /* noop */
              })
            }
            auditHistory={
              caseAuditHistory && 'chain_verified' in caseAuditHistory
                ? caseAuditHistory
                : null
            }
            auditLoading={caseAuditLoading}
            mode="communication"
          />
        ) : (
          <ContentGrid columns={2}>
            {timelineWidget ? (
              <WidgetRenderer
                widget={timelineWidget}
                grievance={detail}
                workflow={definition?.workflow}
                prediction={prediction}
              />
            ) : (
              <CaseUnavailablePanel
                title="Case Timeline"
                moduleCode="Timeline"
                milestone="Unavailable"
                reason="No timeline entries recorded yet."
              />
            )}

            <div className="space-y-4">
              <CaseUnavailablePanel
                title="Citizen Communication"
                moduleCode="Communication"
                milestone="Unavailable"
                description="Message history and clarification requests"
                reason="Citizen communication workspace unavailable."
              />

              <InformationCard
                title="Audit Summary"
                description="Version tracking and tamper-evident record status"
              >
                <KeyValueList
                  items={[
                    {
                      label: 'Record Version',
                      value: `v${String(detail.version)}`,
                      mono: true,
                    },
                    {
                      label: 'Recorded Timeline Events',
                      value: String(recentTimeline.length),
                    },
                  ]}
                />
              </InformationCard>
            </div>
          </ContentGrid>
        )}
      </TabsContent>

      {/* TAB 7: Case Analytics, Reports & Audit Ledger */}
      <TabsContent value="reports" className="space-y-4 pt-2">
        <h2 className="sr-only">Analytics &amp; Reports</h2>
        <EditorialSection title="Case analytics &amp; redacted reports">
          <CaseAnalyticsReportsPanel
            analytics={safeAnalytics}
            analyticsLoading={caseAnalyticsLoading}
            analyticsError={caseAnalyticsError}
            onRetryAnalytics={() => {
              onRetryCaseAnalytics?.();
            }}
            reportPreview={reportPreview}
            isPreviewLoading={isPreviewingReport}
            isDownloadingReport={isDownloadingReport}
            reportFeedback={reportFeedback}
            reportError={reportError}
            onPreviewReport={onPreviewReport}
            onDownloadPdf={onDownloadPdf}
            onDownloadExport={onDownloadExport}
            onOpenIntelligence={() => {
              onTabChange('intelligence');
            }}
          />
        </EditorialSection>

        <EditorialSection
          title="Case audit history"
          description="Tamper-evident hash-linked ledger of officer actions and automated state checks."
        >
          <CaseAuditHistorySection
            auditHistory={
              caseAuditHistory && 'chain_verified' in caseAuditHistory
                ? caseAuditHistory
                : null
            }
            auditLoading={caseAuditLoading}
          />
        </EditorialSection>
      </TabsContent>
    </Tabs>
  );
}
