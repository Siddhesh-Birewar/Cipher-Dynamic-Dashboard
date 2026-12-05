import type { GrievanceDetail } from '@/shared/api';

export type DataProvenance = 'NONE' | 'DEMONSTRATION' | 'SYNTHETIC' | 'VERIFIED_REAL';
export type IntelligenceAvailabilityStatus =
  | 'AVAILABLE'
  | 'UNAVAILABLE'
  | 'NOT_ASSESSED'
  | 'PROVIDER_ERROR'
  | 'RESTRICTED_REDACTION';
export type IntelligenceReviewStatus =
  'NOT_ASSESSED' | 'REVIEW_PENDING' | 'ACCEPTED' | 'CORRECTED' | 'REJECTED';
export type ClaimType = 'CITIZEN_REPORTED' | 'AI_SUGGESTED' | 'OFFICER_VERIFIED';
export type ConfidenceCalibration = 'CALIBRATED' | 'UNCALIBRATED' | 'UNAVAILABLE';

export interface SourceReferenceItem {
  source_kind: 'INTAKE_NARRATIVE' | 'TRANSLATION' | 'TRANSCRIPT' | 'EVIDENCE_REF';
  source_id: string;
  excerpt_label: string;
  referenced_grievance_id?: string | null;
  requires_sensitive_clearance?: boolean;
}

export interface ExtractedFactItem {
  fact_id: string;
  statement: string;
  claim_type: ClaimType;
  source_reference?: SourceReferenceItem | null;
  is_sensitive_pii?: boolean;
  is_masked?: boolean;
}

export interface ExtractedEntityItem {
  entity_id: string;
  entity_type:
    | 'PERSON_REF'
    | 'ORGANIZATION'
    | 'PAYMENT_INSTRUMENT'
    | 'PLATFORM_HANDLE'
    | 'LOCATION_REF'
    | 'IDENTIFIER'
    | 'OTHER';
  display_value: string;
  claim_type: ClaimType;
  source_reference?: SourceReferenceItem | null;
  is_sensitive_pii?: boolean;
  is_masked?: boolean;
}

export interface ExtractedEventItem {
  event_id: string;
  event_label: string;
  reported_time_note?: string | null;
  claim_type: ClaimType;
  source_reference?: SourceReferenceItem | null;
}

export interface MissingInfoItem {
  gap_id: string;
  missing_item: string;
  importance: 'CRITICAL' | 'HIGH' | 'MEDIUM' | 'LOW';
  policy_basis?: string | null;
}

export interface OfficerReviewRecord {
  assessment_id?: string | null;
  assessment_version?: number;
  review_status: IntelligenceReviewStatus;
  reviewer_actor_id?: string | null;
  reviewer_name?: string | null;
  reviewed_at?: string | null;
  previous_summary_reference?: string | null;
  corrected_summary_text?: string | null;
  correction_reason?: string | null;
  record_version: number;
}

export interface AiReviewHistoryItem {
  review_event_id: string;
  assessment_id: string;
  assessment_version: number;
  actor_id: string;
  actor_name: string;
  actor_role: string;
  previous_review_status: IntelligenceReviewStatus;
  updated_review_status: 'ACCEPTED' | 'CORRECTED' | 'REJECTED';
  correction_reason: string;
  corrected_summary_text?: string | null;
  reviewed_at: string;
}

export interface OfficerReviewDecisionInput {
  decision: 'ACCEPTED' | 'CORRECTED' | 'REJECTED';
  corrected_summary_text?: string | null;
  reason: string;
  expected_version: number;
  assessment_id?: string | null;
  expected_assessment_version?: number | null;
}

export interface CaseAiIntelligenceResponse {
  grievance_id: string;
  assessment_id?: string | null;
  assessment_version?: number;
  source_grievance_version?: number;
  is_active?: boolean;
  is_stale?: boolean;
  stale_reason?: string | null;
  availability_status: IntelligenceAvailabilityStatus;
  unavailable_reason?: string | null;
  provider_id?: string | null;
  model_version?: string | null;
  data_provenance: DataProvenance;
  is_demo: boolean;
  assessed_at?: string | null;
  created_at?: string | null;
  record_version: number;

  suggested_domain_id?: string | null;
  suggested_category_id?: string | null;
  summary_text?: string | null;
  summary_has_sensitive_pii?: boolean;
  summary_is_masked?: boolean;
  classification_confidence?: number | null;
  classification_confidence_calibration?: ConfidenceCalibration;
  confidence_unavailable_reason?: string | null;
  schema_validation_note?: string;

  extracted_facts: ExtractedFactItem[];
  extracted_entities: ExtractedEntityItem[];
  extracted_events: ExtractedEventItem[];
  missing_information: MissingInfoItem[];
  source_references: SourceReferenceItem[];

  review_status: IntelligenceReviewStatus;
  officer_review: OfficerReviewRecord;
  review_history?: AiReviewHistoryItem[];
}

export interface UrgencyAssessmentItem {
  level: 'IMMEDIATE' | 'HIGH' | 'MODERATE' | 'STANDARD';
  summary: string;
  basis: string;
}

export interface AffectedPopulationItem {
  scope_label: string;
  estimated_count_note?: string | null;
}

export interface PriorityOverrideRecord {
  override_id?: string | null;
  assessment_id?: string | null;
  previous_priority: GrievanceDetail['priority'];
  updated_priority: GrievanceDetail['priority'];
  actor_id: string;
  actor_name?: string | null;
  actor_role?: string | null;
  reason: string;
  overridden_at: string;
  record_version: number;
}

export interface PriorityOverrideInput {
  new_priority: GrievanceDetail['priority'];
  reason: string;
  expected_version: number;
}

export interface CasePriorityAssessmentResponse {
  grievance_id: string;
  assessment_id?: string | null;
  assessment_version?: number;
  source_grievance_version?: number;
  is_active?: boolean;
  is_stale?: boolean;
  stale_reason?: string | null;
  current_priority: GrievanceDetail['priority'];
  current_severity: GrievanceDetail['severity'];
  is_emergency: boolean;
  record_version: number;

  availability_status: IntelligenceAvailabilityStatus;
  unavailable_reason?: string | null;
  recommended_priority?: GrievanceDetail['priority'] | null;
  recommended_severity?: GrievanceDetail['severity'] | null;
  urgency_assessment?: UrgencyAssessmentItem | null;
  affected_population?: AffectedPopulationItem | null;
  assessment_explanation?: string | null;
  assessment_source?: string | null;
  policy_or_model_version?: string | null;
  data_provenance: DataProvenance;
  is_demo: boolean;
  assessed_at?: string | null;
  created_at?: string | null;
  review_status: IntelligenceReviewStatus;
  latest_override?: PriorityOverrideRecord | null;
  override_history?: PriorityOverrideRecord[];
}

const VALID_AVAILABILITY = new Set<IntelligenceAvailabilityStatus>([
  'AVAILABLE',
  'UNAVAILABLE',
  'NOT_ASSESSED',
  'PROVIDER_ERROR',
  'RESTRICTED_REDACTION',
]);
const VALID_PROVENANCE = new Set<DataProvenance>([
  'NONE',
  'DEMONSTRATION',
  'SYNTHETIC',
  'VERIFIED_REAL',
]);
const VALID_REVIEW_STATUS = new Set<IntelligenceReviewStatus>([
  'NOT_ASSESSED',
  'REVIEW_PENDING',
  'ACCEPTED',
  'CORRECTED',
  'REJECTED',
]);
const VALID_PRIORITIES = new Set<GrievanceDetail['priority']>(['P1', 'P2', 'P3', 'P4']);
const VALID_SEVERITIES = new Set<GrievanceDetail['severity']>([
  'CRITICAL',
  'HIGH',
  'MEDIUM',
  'LOW',
  'UNKNOWN',
]);
const UNSAFE_MARKUP_RE = /<\s*script|javascript:|onerror\s*=|onload\s*=/i;

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

function isSafeString(value: unknown): value is string {
  return typeof value === 'string' && !UNSAFE_MARKUP_RE.test(value);
}

export function buildUnavailableAiIntelligence(
  detail: GrievanceDetail,
  overrideStatus: 'UNAVAILABLE' | 'NOT_ASSESSED' | 'PROVIDER_ERROR' = 'UNAVAILABLE',
  reason?: string,
): CaseAiIntelligenceResponse {
  return {
    grievance_id: detail.grievance_id,
    availability_status: overrideStatus,
    unavailable_reason:
      reason ??
      detail.classification_confidence_note ??
      'No validated AI case summary or entity extraction provider is active for this record.',
    provider_id: null,
    model_version: null,
    data_provenance: 'NONE',
    is_demo: detail.is_demo,
    assessed_at: null,
    record_version: 1,
    suggested_domain_id: null,
    suggested_category_id: null,
    summary_text: null,
    classification_confidence: null,
    confidence_unavailable_reason: 'No AI provider confidence recorded.',
    extracted_facts: [],
    extracted_entities: [],
    extracted_events: [],
    missing_information: [],
    source_references: [],
    review_status: 'NOT_ASSESSED',
    officer_review: {
      review_status: 'NOT_ASSESSED',
      record_version: 1,
    },
  };
}

export function buildUnavailablePriorityAssessment(
  detail: GrievanceDetail,
  overrideStatus: 'UNAVAILABLE' | 'NOT_ASSESSED' | 'PROVIDER_ERROR' = 'UNAVAILABLE',
  reason?: string,
): CasePriorityAssessmentResponse {
  return {
    grievance_id: detail.grievance_id,
    current_priority: detail.priority,
    current_severity: detail.severity,
    is_emergency: detail.is_emergency,
    record_version: detail.version,
    availability_status: overrideStatus,
    unavailable_reason:
      reason ??
      'No validated priority assessment policy or model provider is connected; recorded priority remains authoritative.',
    recommended_priority: null,
    recommended_severity: null,
    urgency_assessment: null,
    affected_population: null,
    assessment_explanation: null,
    assessment_source: null,
    policy_or_model_version: null,
    data_provenance: 'NONE',
    is_demo: detail.is_demo,
    assessed_at: null,
    review_status: 'NOT_ASSESSED',
    latest_override: null,
  };
}

/**
 * Runtime boundary validator treating all AI payloads as untrusted data.
 * Rejects malformed schemas, out-of-range confidence scores, script markup, or fabricated fields.
 */
export function validateCaseAiIntelligencePayload(
  raw: unknown,
  detail: GrievanceDetail,
): CaseAiIntelligenceResponse {
  if (!isRecord(raw) || raw.grievance_id !== detail.grievance_id) {
    return buildUnavailableAiIntelligence(
      detail,
      'PROVIDER_ERROR',
      'AI intelligence response failed contract verification and was blocked.',
    );
  }

  const avail = raw.availability_status;
  const prov = raw.data_provenance;
  const review = raw.review_status;

  if (
    typeof avail !== 'string' ||
    !VALID_AVAILABILITY.has(avail as IntelligenceAvailabilityStatus) ||
    typeof prov !== 'string' ||
    !VALID_PROVENANCE.has(prov as DataProvenance) ||
    typeof review !== 'string' ||
    !VALID_REVIEW_STATUS.has(review as IntelligenceReviewStatus)
  ) {
    return buildUnavailableAiIntelligence(
      detail,
      'PROVIDER_ERROR',
      'AI provider returned unrecognized availability, provenance, or review status.',
    );
  }

  if (
    raw.classification_confidence !== null &&
    raw.classification_confidence !== undefined
  ) {
    if (
      typeof raw.classification_confidence !== 'number' ||
      !Number.isFinite(raw.classification_confidence) ||
      raw.classification_confidence < 0 ||
      raw.classification_confidence > 1
    ) {
      return buildUnavailableAiIntelligence(
        detail,
        'PROVIDER_ERROR',
        'AI provider supplied an invalid confidence value outside [0, 1].',
      );
    }
  }

  if (
    (raw.summary_text !== null &&
      raw.summary_text !== undefined &&
      !isSafeString(raw.summary_text)) ||
    (raw.unavailable_reason !== null &&
      raw.unavailable_reason !== undefined &&
      !isSafeString(raw.unavailable_reason))
  ) {
    return buildUnavailableAiIntelligence(
      detail,
      'PROVIDER_ERROR',
      'AI provider response rejected by content safety guardrails.',
    );
  }

  const facts = Array.isArray(raw.extracted_facts) ? raw.extracted_facts : [];
  const entities = Array.isArray(raw.extracted_entities) ? raw.extracted_entities : [];
  const events = Array.isArray(raw.extracted_events) ? raw.extracted_events : [];
  const missing = Array.isArray(raw.missing_information) ? raw.missing_information : [];
  const sources = Array.isArray(raw.source_references) ? raw.source_references : [];

  if (
    (avail === 'UNAVAILABLE' || avail === 'NOT_ASSESSED' || avail === 'PROVIDER_ERROR') &&
    (raw.summary_text ||
      raw.classification_confidence !== null ||
      facts.length > 0 ||
      entities.length > 0 ||
      events.length > 0)
  ) {
    return buildUnavailableAiIntelligence(
      detail,
      'PROVIDER_ERROR',
      'Provider violated unavailable-state invariant by attaching unverified outputs.',
    );
  }

  for (const fact of facts) {
    if (!isRecord(fact) || !isSafeString(fact.statement) || !isSafeString(fact.fact_id)) {
      return buildUnavailableAiIntelligence(
        detail,
        'PROVIDER_ERROR',
        'Malformed extracted fact rejected by runtime validator.',
      );
    }
  }

  for (const entity of entities) {
    if (
      !isRecord(entity) ||
      !isSafeString(entity.display_value) ||
      !isSafeString(entity.entity_id)
    ) {
      return buildUnavailableAiIntelligence(
        detail,
        'PROVIDER_ERROR',
        'Malformed extracted entity rejected by runtime validator.',
      );
    }
  }

  const reviewObj = isRecord(raw.officer_review)
    ? (raw.officer_review as unknown as OfficerReviewRecord)
    : { review_status: review as IntelligenceReviewStatus, record_version: 1 };
  const calibrationRaw = raw.classification_confidence_calibration;
  const calibration: ConfidenceCalibration =
    typeof raw.classification_confidence === 'number'
      ? calibrationRaw === 'CALIBRATED' || calibrationRaw === 'UNCALIBRATED'
        ? calibrationRaw
        : 'UNCALIBRATED'
      : 'UNAVAILABLE';
  const reviewHistory = Array.isArray(raw.review_history)
    ? (raw.review_history as AiReviewHistoryItem[])
    : [];

  return {
    grievance_id: detail.grievance_id,
    assessment_id: isSafeString(raw.assessment_id) ? raw.assessment_id : null,
    assessment_version:
      typeof raw.assessment_version === 'number' ? raw.assessment_version : 0,
    source_grievance_version:
      typeof raw.source_grievance_version === 'number'
        ? raw.source_grievance_version
        : detail.version,
    is_active: typeof raw.is_active === 'boolean' ? raw.is_active : true,
    is_stale: Boolean(raw.is_stale),
    stale_reason: isSafeString(raw.stale_reason) ? raw.stale_reason : null,
    availability_status: avail as IntelligenceAvailabilityStatus,
    unavailable_reason: isSafeString(raw.unavailable_reason)
      ? raw.unavailable_reason
      : null,
    provider_id: isSafeString(raw.provider_id) ? raw.provider_id : null,
    model_version: isSafeString(raw.model_version) ? raw.model_version : null,
    data_provenance: prov as DataProvenance,
    is_demo: Boolean(raw.is_demo ?? detail.is_demo),
    assessed_at: isSafeString(raw.assessed_at) ? raw.assessed_at : null,
    created_at: isSafeString(raw.created_at) ? raw.created_at : null,
    record_version: typeof raw.record_version === 'number' ? raw.record_version : 1,
    suggested_domain_id: isSafeString(raw.suggested_domain_id)
      ? raw.suggested_domain_id
      : null,
    suggested_category_id: isSafeString(raw.suggested_category_id)
      ? raw.suggested_category_id
      : null,
    summary_text: isSafeString(raw.summary_text) ? raw.summary_text : null,
    summary_has_sensitive_pii: Boolean(raw.summary_has_sensitive_pii),
    summary_is_masked: Boolean(raw.summary_is_masked),
    classification_confidence:
      typeof raw.classification_confidence === 'number'
        ? raw.classification_confidence
        : null,
    classification_confidence_calibration: calibration,
    confidence_unavailable_reason: isSafeString(raw.confidence_unavailable_reason)
      ? raw.confidence_unavailable_reason
      : null,
    schema_validation_note: isSafeString(raw.schema_validation_note)
      ? raw.schema_validation_note
      : 'Schema-validated structure only; AI outputs do not establish factual verification without explicit officer review.',
    extracted_facts: facts as ExtractedFactItem[],
    extracted_entities: entities as ExtractedEntityItem[],
    extracted_events: events as ExtractedEventItem[],
    missing_information: missing as MissingInfoItem[],
    source_references: sources as SourceReferenceItem[],
    review_status: review as IntelligenceReviewStatus,
    officer_review: reviewObj,
    review_history: reviewHistory,
  };
}

/**
 * Runtime validator for Priority & Severity Assessment responses.
 * Always pins operational priority/severity/emergency flags to backend GrievanceDetail truth.
 */
export function validatePriorityAssessmentPayload(
  raw: unknown,
  detail: GrievanceDetail,
): CasePriorityAssessmentResponse {
  if (!isRecord(raw) || raw.grievance_id !== detail.grievance_id) {
    return buildUnavailablePriorityAssessment(
      detail,
      'PROVIDER_ERROR',
      'Priority assessment failed schema validation; operational values remain authoritative.',
    );
  }

  const avail = raw.availability_status;
  const prov = raw.data_provenance;
  const review = raw.review_status;

  if (
    typeof avail !== 'string' ||
    !VALID_AVAILABILITY.has(avail as IntelligenceAvailabilityStatus) ||
    typeof prov !== 'string' ||
    !VALID_PROVENANCE.has(prov as DataProvenance) ||
    typeof review !== 'string' ||
    !VALID_REVIEW_STATUS.has(review as IntelligenceReviewStatus)
  ) {
    return buildUnavailablePriorityAssessment(
      detail,
      'PROVIDER_ERROR',
      'Priority assessment returned invalid status or provenance.',
    );
  }

  if (
    raw.recommended_priority !== null &&
    raw.recommended_priority !== undefined &&
    (typeof raw.recommended_priority !== 'string' ||
      !VALID_PRIORITIES.has(raw.recommended_priority as GrievanceDetail['priority']))
  ) {
    return buildUnavailablePriorityAssessment(
      detail,
      'PROVIDER_ERROR',
      'Invalid recommended priority value rejected.',
    );
  }

  if (
    raw.recommended_severity !== null &&
    raw.recommended_severity !== undefined &&
    (typeof raw.recommended_severity !== 'string' ||
      !VALID_SEVERITIES.has(raw.recommended_severity as GrievanceDetail['severity']))
  ) {
    return buildUnavailablePriorityAssessment(
      detail,
      'PROVIDER_ERROR',
      'Invalid recommended severity value rejected.',
    );
  }

  if (
    (avail === 'UNAVAILABLE' || avail === 'NOT_ASSESSED' || avail === 'PROVIDER_ERROR') &&
    (raw.recommended_priority || raw.recommended_severity || raw.urgency_assessment)
  ) {
    return buildUnavailablePriorityAssessment(
      detail,
      'PROVIDER_ERROR',
      'Unavailable priority assessment illegally included fabricated recommendations.',
    );
  }

  const overrideHistory = Array.isArray(raw.override_history)
    ? (raw.override_history as PriorityOverrideRecord[])
    : [];

  return {
    grievance_id: detail.grievance_id,
    assessment_id: isSafeString(raw.assessment_id) ? raw.assessment_id : null,
    assessment_version:
      typeof raw.assessment_version === 'number' ? raw.assessment_version : 0,
    source_grievance_version:
      typeof raw.source_grievance_version === 'number'
        ? raw.source_grievance_version
        : detail.version,
    is_active: typeof raw.is_active === 'boolean' ? raw.is_active : true,
    is_stale: Boolean(raw.is_stale),
    stale_reason: isSafeString(raw.stale_reason) ? raw.stale_reason : null,
    current_priority: detail.priority,
    current_severity: detail.severity,
    is_emergency: detail.is_emergency,
    record_version: detail.version,
    availability_status: avail as IntelligenceAvailabilityStatus,
    unavailable_reason: isSafeString(raw.unavailable_reason)
      ? raw.unavailable_reason
      : null,
    recommended_priority:
      (raw.recommended_priority as GrievanceDetail['priority'] | null | undefined) ??
      null,
    recommended_severity:
      (raw.recommended_severity as GrievanceDetail['severity'] | null | undefined) ??
      null,
    urgency_assessment: isRecord(raw.urgency_assessment)
      ? (raw.urgency_assessment as unknown as UrgencyAssessmentItem)
      : null,
    affected_population: isRecord(raw.affected_population)
      ? (raw.affected_population as unknown as AffectedPopulationItem)
      : null,
    assessment_explanation: isSafeString(raw.assessment_explanation)
      ? raw.assessment_explanation
      : null,
    assessment_source: isSafeString(raw.assessment_source) ? raw.assessment_source : null,
    policy_or_model_version: isSafeString(raw.policy_or_model_version)
      ? raw.policy_or_model_version
      : null,
    data_provenance: prov as DataProvenance,
    is_demo: Boolean(raw.is_demo ?? detail.is_demo),
    assessed_at: isSafeString(raw.assessed_at) ? raw.assessed_at : null,
    created_at: isSafeString(raw.created_at) ? raw.created_at : null,
    review_status: review as IntelligenceReviewStatus,
    latest_override: isRecord(raw.latest_override)
      ? (raw.latest_override as unknown as PriorityOverrideRecord)
      : null,
    override_history: overrideHistory,
  };
}
