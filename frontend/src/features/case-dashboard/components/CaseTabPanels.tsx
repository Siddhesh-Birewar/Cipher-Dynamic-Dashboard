import type { SyntheticEvent } from 'react';
import {
  FeatureAvailabilityRenderer,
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
import { InformationCard, KeyValueList } from '@/shared/components/data-display';
import { EditorialFacts, EditorialSection } from '@/shared/components/editorial';
import { EmptyState, ErrorState, LoadingSkeleton } from '@/shared/components/feedback';
import { ContentGrid } from '@/shared/components/layout';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/shared/components/ui';
import {
  formatStageLabel,
  formatStatusHuman,
} from '@/shared/utils/grievance-presentation';
import { CaseActionsPanel } from './CaseActionsPanel';
import { CaseAnalyticsReportsPanel } from './CaseAnalyticsReportsPanel';
import { CaseCommunicationAuditPanel } from './CaseCommunicationAuditPanel';
import { CaseSlaPanel } from './CaseSlaPanel';
import { CaseWorkflowWorkspacePanel } from './CaseWorkflowWorkspacePanel';
import { AiCaseSummaryPanel } from './AiCaseSummaryPanel';
import { ComplainantInformation } from './ComplainantInformation';
import { CaseUnavailablePanel } from './CaseUnavailablePanel';
import { EvidenceManagementPanel } from './EvidenceManagementPanel';
import {
  buildUnavailableAiIntelligence,
  buildUnavailablePriorityAssessment,
  type OfficerReviewDecisionInput,
  type PriorityOverrideInput,
} from './caseIntelligenceContracts';
import { CASE_TABS, type CaseTabId } from './caseTabsMeta';
import { OriginalGrievance } from './OriginalGrievance';
import { PriorityAssessmentPanel } from './PriorityAssessmentPanel';
import { DuplicateDetectionPanel } from './DuplicateDetectionPanel';
import { HistoricalCaseMemoryPanel } from './HistoricalCaseMemoryPanel';
import { LocationIntelligencePanel } from './LocationIntelligencePanel';
import { ResearchPredictionPreviewPanel } from './ResearchPredictionPreviewPanel';
import type {
  DuplicateReviewDecisionInput,
  HistoricalRetrievalFilters,
} from './historicalDuplicateContracts';
import type {
  CaseLocationUpdatePayload,
  LocationIntelligenceFilterState,
  LocationRecurrenceReviewPayload,
} from './locationContracts';
import type { EvidenceAccessEventItem, UploadProgressState } from './evidenceContracts';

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
  onChangeTimelineScope?: (scope: 'OFFICER_INTERNAL' | 'CITIZEN_SAFE') => void;
  onChangeTimelineCategory?: (category: string | null) => void;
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
  onChangeTimelineScope,
  onChangeTimelineCategory,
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
  effectiveSelectedStatus,
  onSelectStatus,
  reason,
  onChangeReason,
  isUpdatingStatus,
  mutationFeedback,
  mutationError,
  onSubmitStatus,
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
  const fieldValues = (detail.dynamic_fields ?? {}) as Record<string, unknown>;
  const caseContext: Record<string, unknown> = {
    grievance_id: detail.grievance_id,
    status: detail.status,
    priority: detail.priority,
    is_emergency: detail.is_emergency,
  };

  const widgets = definition?.widgets ?? [];
  const workflowWidget = widgets.find((w) => w.widget_type === 'WORKFLOW_PROGRESS');
  const assignmentWidget = widgets.find((w) => w.widget_type === 'ASSIGNMENT_PANEL');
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
  const defaultAiIntel = buildUnavailableAiIntelligence(detail);
  const defaultPriorityAssessment = buildUnavailablePriorityAssessment(detail);

  const renderDefinitionFallbackNotice = () => {
    if (definitionLoading) {
      return (
        <InformationCard title="Resolving Domain Configuration">
          <LoadingSkeleton lines={4} label="Loading schema-driven case configuration" />
        </InformationCard>
      );
    }
    if (definitionErrorMessage) {
      return (
        <ErrorState
          title="Dynamic Configuration Unavailable"
          description={definitionErrorMessage}
          onRetry={onRetryDefinition}
        />
      );
    }
    return null;
  };

  const renderActionsCard = () => (
    <CaseActionsPanel
      detail={detail}
      effectiveSelectedStatus={effectiveSelectedStatus}
      onSelectStatus={onSelectStatus}
      reason={reason}
      onChangeReason={onChangeReason}
      isSubmitting={isUpdatingStatus}
      mutationFeedback={mutationFeedback}
      mutationError={mutationError}
      onSubmit={onSubmitStatus}
    />
  );

  return (
    <Tabs
      value={activeTab}
      onValueChange={(nextVal) => {
        onTabChange(nextVal as CaseTabId);
      }}
      className="space-y-4"
    >
      <div className="overflow-x-auto border-b border-[var(--cipher-editorial-line)]">
        <TabsList
          aria-label="Case intelligence workspace sections"
          className="flex w-max min-w-full items-center gap-6 rounded-none border-0 bg-transparent p-0"
        >
          {CASE_TABS.map((tab) => (
            <TabsTrigger
              key={tab.id}
              value={tab.id}
              aria-label={tab.label}
              title={tab.modules}
              className="cipher-editorial-tab rounded-none border-0 border-b-2 border-transparent bg-transparent px-1 py-2.5 text-xs font-medium shadow-none data-[state=active]:border-[var(--cipher-brass)] data-[state=active]:bg-transparent data-[state=active]:font-semibold data-[state=active]:text-[var(--cipher-text-primary)] data-[state=active]:shadow-none"
            >
              {tab.shortLabel}
            </TabsTrigger>
          ))}
        </TabsList>
      </div>

      {/* TAB 1: Overview, Complainant/Header Metadata, Original Grievance & Dynamic Sections */}
      <TabsContent value="overview" className="space-y-2 pt-2">
        <h2 className="sr-only">Overview &amp; Intake</h2>

        <EditorialSection
          eyebrow="Case Snapshot"
          title="Current Posture & Workload"
          description="Authoritative overview across dynamic intake fields, attached evidence, and current stage."
        >
          <EditorialFacts
            columns={4}
            items={[
              {
                label: 'Current Stage',
                value: formatStageLabel(detail.workflow_stage_id),
                hint: formatStatusHuman(detail.status),
              },
              {
                label: 'Telemetry Populated',
                value: `${String(populatedCount)} / ${String(totalVisibleFields)}`,
                hint: definition?.is_fallback
                  ? 'Fallback schema active'
                  : 'Domain schema active',
              },
              {
                label: 'Evidence Files',
                value: String(detail.evidence_count),
                hint: 'Vault attachments',
              },
              {
                label: 'SLA Posture',
                value: caseSla
                  ? caseSla.sla_state === 'BREACHED'
                    ? `${String(Number(caseSla.overdue_hours.toFixed(1)))}h`
                    : `${String(Number((caseSla.remaining_hours ?? 0).toFixed(1)))}h`
                  : `${String(Math.abs(detail.sla_remaining_hours))}h`,
                tone:
                  (caseSla?.sla_state ?? detail.sla_state) === 'BREACHED'
                    ? 'critical'
                    : (caseSla?.sla_state ?? detail.sla_state) === 'AT_RISK'
                      ? 'warning'
                      : 'default',
                hint:
                  (caseSla?.sla_state ?? detail.sla_state) === 'BREACHED'
                    ? 'Overdue'
                    : 'Remaining target',
              },
            ]}
          />
        </EditorialSection>

        {renderDefinitionFallbackNotice()}

        {definition ? (
          <FeatureAvailabilityRenderer
            features={definition.feature_availability}
            sensitivityRestrictions={definition.sensitivity_restrictions}
            isFallback={definition.is_fallback}
            fallbackReason={definition.fallback_reason}
          />
        ) : null}

        <EditorialSection eyebrow="Intake Record" title="Citizen Submission & Statement">
          <div className="grid gap-4 lg:grid-cols-12 lg:items-start">
            <div className="lg:col-span-5">
              <ComplainantInformation
                detail={detail}
                canViewSensitiveFields={canViewSensitiveFields}
                intake={intake}
                intakeLoading={intakeLoading}
                intakeErrorMessage={intakeErrorMessage}
                onRetryIntake={onRetryIntake}
              />
            </div>
            <div className="lg:col-span-7">
              <OriginalGrievance
                detail={detail}
                intake={intake}
                intakeLoading={intakeLoading}
                intakeErrorMessage={intakeErrorMessage}
                onRetryIntake={onRetryIntake}
              />
            </div>
          </div>
        </EditorialSection>

        {definition ? (
          <EditorialSection
            eyebrow="Schema-Driven Fields"
            title="Domain Telemetry & Structured Intake"
          >
            {visibleSections.length === 0 ? (
              <EmptyState
                title="No Visible Domain Telemetry Sections"
                description="No schema-driven fields match your current role permissions or case conditions."
              />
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
            )}
          </EditorialSection>
        ) : null}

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

        <EditorialSection
          eyebrow="Readiness & Next Step"
          title="Module Readiness & Workflow Transition"
        >
          <div className="space-y-4">
            <InformationCard
              title="Case Intelligence & Priority Readiness Summary"
              description="Cross-module availability across AI summarization (M04), dynamic schema fields (M05), and priority assessment (M06)"
            >
              <KeyValueList
                items={[
                  {
                    label: 'AI Summary & Extractions (M04)',
                    value:
                      aiIntelligence !== undefined && aiIntelligence !== null
                        ? 'Validated Provider Payload Loaded (See AI & Intelligence tab)'
                        : `${defaultAiIntel.availability_status} (${defaultAiIntel.review_status})`,
                  },
                  {
                    label: 'Priority & Severity Intelligence (M06)',
                    value:
                      priorityAssessment !== undefined && priorityAssessment !== null
                        ? `Current: ${detail.priority} / ${detail.severity} · Assessment Loaded`
                        : `Current: ${detail.priority} / ${detail.severity} · Advisory ${defaultPriorityAssessment.availability_status}`,
                  },
                  {
                    label: 'Domain Telemetry Completeness (M05)',
                    value: `${String(populatedCount)} / ${String(totalVisibleFields)} visible fields populated`,
                  },
                  {
                    label: 'Fallback Mode',
                    value: definition?.is_fallback
                      ? 'Active (DEFAULT_GENERIC_CASE)'
                      : 'Domain-Specific Schema Active',
                  },
                ]}
              />
            </InformationCard>

            {renderActionsCard()}
          </div>
        </EditorialSection>
      </TabsContent>

      {/* TAB 2: Evidence & Location Intelligence */}
      <TabsContent value="evidence" className="space-y-2 pt-2">
        <h2 className="sr-only">Evidence &amp; Location</h2>
        <EditorialSection
          eyebrow="Evidence Vault (M07)"
          title="Quarantined & Verified Attachments"
          description="Server-verified upload, SHA-256 digests, malware scans, OCR extraction, and access audit trail."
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

        <EditorialSection
          eyebrow="Spatial Context (M08)"
          title="Location & Recurrence Intelligence"
        >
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
      <TabsContent value="intelligence" className="space-y-2 pt-2">
        <h2 className="sr-only">AI &amp; Intelligence</h2>
        <EditorialSection
          eyebrow="AI Assistance & Triage (M04 · M06)"
          title="Summarization & Priority Assessment"
        >
          <div className="space-y-4">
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

        <EditorialSection
          eyebrow="Cross-Case Memory & Deduplication (M09 · M10)"
          title="Historical Precedents & Duplicate Candidates"
        >
          <div className="space-y-4">
            <HistoricalCaseMemoryPanel
              detail={detail}
              rawHistoricalMemory={historicalMemory ?? undefined}
              isLoading={historicalMemoryLoading}
              errorMessage={historicalMemoryErrorMessage}
              filters={historicalFilters}
              onChangeFilters={onChangeHistoricalFilters}
              onRetry={onRetryHistoricalMemory}
            />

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
            grievanceVersion={detail.version}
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
            isMutating={isMutatingCaseWorkflow}
            actionFeedback={caseWorkflowFeedback}
            actionError={caseWorkflowActionError}
          />
        ) : (
          <>
            <ContentGrid columns={2}>
              {workflowWidget ? (
                <WidgetRenderer
                  widget={workflowWidget}
                  grievance={detail}
                  workflow={definition?.workflow}
                  prediction={prediction}
                />
              ) : (
                <CaseUnavailablePanel
                  title="Category Workflow Stages"
                  moduleCode="M13"
                  milestone="B07"
                  reason="Dynamic workflow configuration did not supply stage definitions for this record."
                />
              )}

              {assignmentWidget ? (
                <WidgetRenderer
                  widget={assignmentWidget}
                  grievance={detail}
                  workflow={definition?.workflow}
                  prediction={prediction}
                />
              ) : (
                <InformationCard
                  title="Department & Officer Ownership"
                  description="Current server-authorized owner"
                >
                  <KeyValueList
                    items={[
                      { label: 'Department ID', value: detail.department_id, mono: true },
                      {
                        label: 'Assigned Officer',
                        value: detail.assigned_officer_name ?? 'Unassigned',
                      },
                    ]}
                  />
                </InformationCard>
              )}
            </ContentGrid>

            <CaseUnavailablePanel
              title="AI Action Recommendations"
              moduleCode="M14"
              milestone="B07"
              description="Assistive next-step suggestions requiring explicit human sign-off"
              reason="AI investigation recommendations and accept/modify/dismiss controls arrive in milestone B07. Autonomous execution remains strictly prohibited."
            />
          </>
        )}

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
        />

        {renderActionsCard()}
      </TabsContent>

      {/* TAB 5: Prediction & SLA Monitoring */}
      <TabsContent value="prediction" className="space-y-4">
        <h2 className="sr-only">Prediction &amp; SLA</h2>
        {predictionLoading && !prediction ? (
          <LoadingSkeleton lines={4} label="Loading resolution prediction status" />
        ) : null}
        {predictionErrorMessage ? (
          <ErrorState
            title="Unable to load resolution prediction status"
            description={predictionErrorMessage}
            onRetry={onRetryPrediction}
          />
        ) : null}
        {!predictionLoading || prediction ? (
          <ContentGrid columns={2}>
            {predictionWidget ? (
              <WidgetRenderer
                widget={predictionWidget}
                grievance={detail}
                workflow={definition?.workflow}
                prediction={prediction}
              />
            ) : (
              <CaseUnavailablePanel
                title="Empirical Resolution Prediction"
                moduleCode="M11"
                milestone="B06 / T13"
                reason={prediction?.unavailable_reason ?? detail.prediction_status.reason}
              />
            )}

            {caseSla && 'policy' in caseSla && Boolean(caseSla.policy) ? (
              <CaseSlaPanel
                sla={caseSla}
                isLoading={caseSlaLoading}
                errorMessage={caseSlaErrorMessage}
                onRetry={
                  onRetryCaseSla ??
                  onRetryPrediction ??
                  (() => {
                    /* noop */
                  })
                }
                onPause={onPauseCaseSla}
                onResume={onResumeCaseSla}
                onRequestExtension={onRequestCaseSlaExtension}
                onDecideExtension={onDecideCaseSlaExtension}
                onActEscalation={onActCaseSlaEscalation}
                isMutating={isMutatingCaseSla}
                actionFeedback={caseSlaFeedback}
                actionError={caseSlaActionError}
              />
            ) : slaWidget ? (
              <WidgetRenderer
                widget={slaWidget}
                grievance={detail}
                workflow={definition?.workflow}
                prediction={prediction}
              />
            ) : caseSlaLoading || caseSlaErrorMessage ? (
              <CaseSlaPanel
                sla={caseSla}
                isLoading={caseSlaLoading}
                errorMessage={caseSlaErrorMessage}
                onRetry={
                  onRetryCaseSla ??
                  onRetryPrediction ??
                  (() => {
                    /* noop */
                  })
                }
              />
            ) : (
              <CaseUnavailablePanel
                title="SLA Policy & Escalations"
                moduleCode="M12"
                milestone="B06"
                reason="SLA monitoring status unavailable."
              />
            )}
          </ContentGrid>
        ) : null}

        {canViewResearchPreview && detail.is_demo && !researchPreviewHiddenOrDisabled ? (
          <ResearchPredictionPreviewPanel
            canViewResearchPreview={canViewResearchPreview}
            preview={researchPreview}
            isLoading={researchPreviewLoading}
            isHiddenOrDisabled={researchPreviewHiddenOrDisabled}
            errorMessage={researchPreviewErrorMessage}
            requestedMode={researchPreviewMode}
            onChangeMode={(next) => onChangeResearchPreviewMode?.(next)}
            onRetry={() => onRetryResearchPreview?.()}
          />
        ) : (
          <InformationCard
            title="Isolated Synthetic Research Preview (T13 Governance Boundary)"
            description="Non-production synthetic research diagnostics are visible only to explicitly authorized dev/test reviewers on synthetic demo cases."
          >
            <p className="text-xs text-[var(--cipher-text-secondary)]">
              Operational numerical predictions remain strictly disabled because genuine
              prospective validation is pending. Statutory SLA breach prediction remains
              UNIMPLEMENTED, and experimental synthetic preview curves are withheld for
              your role or environment configuration.
            </p>
          </InformationCard>
        )}

        <InformationCard
          title="Lifecycle Timestamps & Scientific Separation (T00–T14)"
          description="Administrative triage events remain strictly separated from statistical resolution estimates."
        >
          <KeyValueList
            items={[
              { label: 'Submitted At (UTC)', value: detail.submitted_at, mono: true },
              { label: 'Last Updated (UTC)', value: detail.updated_at, mono: true },
              {
                label: 'Training Eligibility',
                value: detail.is_demo
                  ? 'False (Demo fixture excluded from ML)'
                  : 'Verified Operational',
              },
              {
                label: 'Current Workflow Stage',
                value: detail.workflow_stage_id,
                mono: true,
              },
            ]}
          />
        </InformationCard>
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
                title="Case Timeline Feed"
                moduleCode="M18"
                milestone="B08"
                reason="No timeline entries recorded yet."
              />
            )}

            <div className="space-y-4">
              <CaseUnavailablePanel
                title="Citizen Communication & Clarifications"
                moduleCode="M17"
                milestone="B08"
                description="Multilingual templates and citizen clarification thread"
                reason="Citizen communication workspace unavailable."
              />

              <InformationCard
                title="Audit & Accountability Summary (M19)"
                description="Server-enforced optimistic version lock & durable mutation trail"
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

      {/* TAB 7: Case Analytics & Reports */}
      <TabsContent value="reports" className="space-y-4">
        <h2 className="sr-only">Analytics &amp; Reports</h2>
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
        />
      </TabsContent>
    </Tabs>
  );
}
