import {
  AssignmentWidget,
  CaseHeaderWidget,
  EvidencePlaceholderWidget,
  FinancialKpiWidget,
  HistoricalUnavailableWidget,
  KeyValuePlaceholderWidget,
  OriginalSummaryWidget,
  PredictionAvailabilityWidget,
  PriorityStatusStripWidget,
  RestrictedNoticeWidget,
  SlaAvailabilityWidget,
  TimelineFeedWidget,
  WorkflowProgressWidget,
  type RegisteredWidgetComponent,
} from './caseWidgets';

/**
 * Explicit allowlisted widget registry mapping config widget_type identifiers to React components.
 * Zero arbitrary HTML/JS execution or dynamic imports from untrusted JSON configs.
 */
export const WIDGET_REGISTRY: Record<string, RegisteredWidgetComponent> = {
  CASE_HEADER: CaseHeaderWidget,
  PRIORITY_STATUS_STRIP: PriorityStatusStripWidget,
  ASSIGNMENT_PANEL: AssignmentWidget,
  ORIGINAL_GRIEVANCE_SUMMARY: OriginalSummaryWidget,
  KEY_VALUE_DETAILS: KeyValuePlaceholderWidget,
  KPI_CARD: FinancialKpiWidget,
  SLA_AVAILABILITY: SlaAvailabilityWidget,
  WORKFLOW_PROGRESS: WorkflowProgressWidget,
  TIMELINE_FEED: TimelineFeedWidget,
  EVIDENCE_PLACEHOLDER: EvidencePlaceholderWidget,
  HISTORICAL_CASE_AVAILABILITY: HistoricalUnavailableWidget,
  PREDICTION_AVAILABILITY: PredictionAvailabilityWidget,
  RESTRICTED_NOTICE: RestrictedNoticeWidget,
};
