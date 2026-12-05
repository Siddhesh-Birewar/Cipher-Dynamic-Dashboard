import type { GrievanceDetail } from '@/shared/api';

export type HistoricalSourceKind = 'OPERATIONAL_CASE' | 'DATASET_CORPUS' | 'SOP_DOCUMENT';
export type HistoricalAvailabilityStatus =
  'AVAILABLE' | 'UNAVAILABLE' | 'RESTRICTED_REDACTION' | 'PROVIDER_ERROR';
export type HistoricalDataProvenance =
  'NONE' | 'DEMONSTRATION' | 'SYNTHETIC' | 'VERIFIED_REAL';
export type SimilarityScoreSemantics =
  | 'COSINE_EMBEDDING_SIMILARITY'
  | 'LEXICAL_BM25_RANK'
  | 'HYBRID_RANK_UNSPECIFIED'
  | 'UNAVAILABLE';
export type ResolutionAvailabilityStatus =
  | 'VERIFIED_OPERATIONAL_RESOLUTION'
  | 'UNAVAILABLE_CORPUS_TEXT_ONLY'
  | 'NOT_RECORDED'
  | 'NOT_APPLICABLE_SOP';

export type DuplicateAvailabilityStatus =
  | 'AVAILABLE'
  | 'UNAVAILABLE'
  | 'INSUFFICIENT_INFORMATION'
  | 'RESTRICTED_REDACTION'
  | 'PROVIDER_ERROR';
export type DuplicateRelationshipType =
  | 'POTENTIAL_DUPLICATE'
  | 'CONFIRMED_DUPLICATE'
  | 'RELATED_INCIDENT'
  | 'DISMISSED'
  | 'INSUFFICIENT_INFORMATION';
export type DuplicateReviewStatus =
  | 'UNREVIEWED_CANDIDATE'
  | 'CONFIRMED_DUPLICATE'
  | 'CONFIRMED_RELATED'
  | 'DISMISSED'
  | 'REVERSED';

export interface HistoricalRetrievalFilters {
  domain_id: string | null;
  category_id: string | null;
  source_kind: 'ALL' | 'OPERATIONAL_CASE' | 'DATASET_CORPUS' | 'SOP_DOCUMENT';
  verified_resolution_only: boolean;
  time_window_days: number | null;
  jurisdiction_scope: 'ALL_AUTHORIZED' | 'SAME_JURISDICTION';
  limit: number;
}

export interface HistoricalSimilarityIndicator {
  score: number | null;
  score_semantics: SimilarityScoreSemantics;
  model_version: string | null;
  retrieved_at: string | null;
  is_probability_of_correctness: false;
  interpretation_note: string;
}

export interface HistoricalComparisonRow {
  field_label: string;
  active_case_value: string;
  active_claim_status: 'OFFICER_VERIFIED' | 'CITIZEN_REPORTED' | 'SYSTEM_METADATA';
  candidate_value: string;
  candidate_provenance:
    'VERIFIED_OPERATIONAL' | 'UNVERIFIED_CITIZEN_OR_CORPUS' | 'SOP_POLICY_REFERENCE';
  comparison_note?: string | null;
}

export interface HistoricalCaseMatchItem {
  match_id: string;
  source_record_id: string;
  source_kind: 'OPERATIONAL_CASE' | 'DATASET_CORPUS';
  source_dataset_or_system: string;
  data_provenance: HistoricalDataProvenance;
  domain_id: string;
  category_id: string | null;
  workspace_id: string | null;
  jurisdiction_id: string | null;
  relevant_excerpt: string;
  excerpt_is_redacted: boolean;
  similarity: HistoricalSimilarityIndicator;
  outcome_available: boolean;
  resolution_status: ResolutionAvailabilityStatus;
  resolution_summary: string | null;
  resolution_provenance: string | null;
  precedent_notes: string | null;
  referenced_grievance_id: string | null;
  referenced_case_reference: string | null;
  can_open_reference: boolean;
  sensitivity_flags: string[];
  recorded_at: string | null;
  comparison_rows: HistoricalComparisonRow[];
}

export interface SopPrecedentReference {
  doc_id: string;
  domain: string;
  filename: string;
  relative_path: string;
  section_or_clause: string | null;
  excerpt: string | null;
  intended_use: 'RAG_POLICY_AND_OPA_GROUNDING';
  similarity: HistoricalSimilarityIndicator | null;
}

export interface CaseHistoricalMemoryPayload {
  grievance_id: string;
  availability_status: HistoricalAvailabilityStatus;
  unavailable_reason: string | null;
  provider_id: string | null;
  model_version: string | null;
  retrieved_at: string | null;
  data_provenance: HistoricalDataProvenance;
  is_demo: boolean;
  opa_workspace_enforced: boolean;
  corpus_resolution_limitation_note: string;
  applied_filters: HistoricalRetrievalFilters;
  matches: HistoricalCaseMatchItem[];
  sop_references: SopPrecedentReference[];
}

export interface DuplicateSemanticSignal {
  score: number;
  score_semantics: SimilarityScoreSemantics;
  model_version: string;
  retrieved_at: string;
}

export interface DuplicateTemporalSignal {
  delta_hours: number;
  time_basis: 'INCIDENT_OCCURRED_AT' | 'REGISTERED_AT';
  within_window: boolean;
}

export interface DuplicateGeographicSignal {
  distance_meters: number;
  precision_a: string;
  precision_b: string;
  is_uncertain_distance_match: boolean;
  uncertainty_note?: string | null;
}

export interface DuplicateMatchingSignals {
  exact_normalized_text_match: boolean;
  shared_authorized_references: string[];
  semantic_similarity: DuplicateSemanticSignal | null;
  temporal_proximity: DuplicateTemporalSignal | null;
  geographic_proximity: DuplicateGeographicSignal | null;
  domain_category_compatibility:
    | 'EXACT_CATEGORY_MATCH'
    | 'SAME_DOMAIN_DIFFERENT_CATEGORY'
    | 'CROSS_DOMAIN_RELATED'
    | 'INCOMPATIBLE';
  no_composite_probability_note: string;
}

export interface DuplicateReviewHistoryItem {
  review_id: string;
  link_id: string;
  previous_relationship_type: DuplicateRelationshipType | null;
  new_relationship_type: DuplicateRelationshipType;
  actor_id: string;
  actor_name: string;
  actor_role: string;
  reason: string;
  source_version_at_review: number;
  target_version_at_review: number;
  link_version_after: number;
  reviewed_at: string;
}

export interface DuplicateCandidateItem {
  link_id: string | null;
  canonical_low_grievance_id: string;
  canonical_high_grievance_id: string;
  target_grievance_id: string;
  target_case_reference: string;
  target_title: string;
  target_domain_id: string;
  target_category_label: string;
  target_status: string;
  target_priority: string;
  target_jurisdiction_id: string;
  target_version: number;
  excerpt_redacted: string;
  excerpt_is_redacted: boolean;
  relationship_type: DuplicateRelationshipType;
  review_status: DuplicateReviewStatus;
  candidate_provenance:
    'RULE_BASED_SIGNALS' | 'RAG_SEMANTIC_PROVIDER' | 'OFFICER_MANUAL_LINK';
  link_version: number;
  cluster_id: string | null;
  signals: DuplicateMatchingSignals;
  last_reviewed_by_actor_id: string | null;
  last_reviewed_at: string | null;
  last_review_reason: string | null;
  can_open_target: boolean;
}

export interface CaseDuplicateDetectionPayload {
  grievance_id: string;
  source_grievance_version: number;
  availability_status: DuplicateAvailabilityStatus;
  unavailable_reason: string | null;
  provider_id: string | null;
  model_version: string | null;
  retrieved_at: string | null;
  data_provenance: HistoricalDataProvenance;
  is_demo: boolean;
  original_records_preserved: true;
  auto_mutation_prohibited: true;
  confirmed_duplicate_cluster_id: string | null;
  confirmed_duplicate_cluster_size: number;
  b04_recurrence_deduplication_note: string;
  candidates: DuplicateCandidateItem[];
  review_history: DuplicateReviewHistoryItem[];
}

export interface DuplicateReviewDecisionInput {
  source_grievance_id: string;
  target_grievance_id: string;
  target_relationship_type: DuplicateRelationshipType;
  reason: string;
  expected_source_version: number;
  expected_target_version: number;
  expected_link_version: number | null;
}

export const DEFAULT_HISTORICAL_FILTERS: HistoricalRetrievalFilters = {
  domain_id: null,
  category_id: null,
  source_kind: 'ALL',
  verified_resolution_only: false,
  time_window_days: null,
  jurisdiction_scope: 'ALL_AUTHORIZED',
  limit: 10,
};

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

function isFiniteBoundedScore(value: unknown): boolean {
  return typeof value === 'number' && Number.isFinite(value) && value >= 0 && value <= 1;
}

export function buildUnavailableHistoricalMemory(
  detail: GrievanceDetail,
  filters: HistoricalRetrievalFilters = DEFAULT_HISTORICAL_FILTERS,
): CaseHistoricalMemoryPayload {
  return {
    grievance_id: detail.grievance_id,
    availability_status: 'UNAVAILABLE',
    unavailable_reason:
      'No live RAG historical retrieval provider or indexed View B vector store is active; teammate 99,214-record case memory and 12-document SOP index await B05 backend integration.',
    provider_id: null,
    model_version: null,
    retrieved_at: null,
    data_provenance: 'NONE',
    is_demo: detail.is_demo,
    opa_workspace_enforced: false,
    corpus_resolution_limitation_note:
      'CIPHER V1 case_memory_corpus.parquet (99,214 rows) contains grievance narratives and taxonomy metadata only; verified resolutions remain unavailable unless matched to resolved operational records.',
    applied_filters: filters,
    matches: [],
    sop_references: [],
  };
}

export function buildUnavailableDuplicateDetection(
  detail: GrievanceDetail,
): CaseDuplicateDetectionPayload {
  return {
    grievance_id: detail.grievance_id,
    source_grievance_version: detail.version,
    availability_status: 'UNAVAILABLE',
    unavailable_reason:
      'Duplicate candidate retrieval and persistent relationship storage await approved B05 backend routes and PostgreSQL tables.',
    provider_id: null,
    model_version: null,
    retrieved_at: null,
    data_provenance: 'NONE',
    is_demo: detail.is_demo,
    original_records_preserved: true,
    auto_mutation_prohibited: true,
    confirmed_duplicate_cluster_id: null,
    confirmed_duplicate_cluster_size: 1,
    b04_recurrence_deduplication_note:
      'Confirmed duplicates inside caller scope collapse to one incident cluster in deduplicated recurrence metrics once B05 persistence is approved; suspected candidates are never auto-excluded.',
    candidates: [],
    review_history: [],
  };
}

export function validateHistoricalMemoryPayload(
  raw: unknown,
  expectedGrievanceId: string,
): { payload: CaseHistoricalMemoryPayload; valid: boolean } {
  if (!isRecord(raw) || raw.grievance_id !== expectedGrievanceId) {
    return {
      valid: false,
      payload: {
        grievance_id: expectedGrievanceId,
        availability_status: 'PROVIDER_ERROR',
        unavailable_reason:
          'Historical memory payload failed structural validation or target grievance verification.',
        provider_id: null,
        model_version: null,
        retrieved_at: null,
        data_provenance: 'NONE',
        is_demo: true,
        opa_workspace_enforced: false,
        corpus_resolution_limitation_note: 'Validation failed safely.',
        applied_filters: DEFAULT_HISTORICAL_FILTERS,
        matches: [],
        sop_references: [],
      },
    };
  }

  const matchesRaw = Array.isArray(raw.matches) ? raw.matches : [];
  for (const m of matchesRaw) {
    if (!isRecord(m) || !isRecord(m.similarity)) {
      return {
        valid: false,
        payload: {
          ...(raw as unknown as CaseHistoricalMemoryPayload),
          availability_status: 'PROVIDER_ERROR',
          unavailable_reason:
            'Malformed historical match entry rejected by runtime validator.',
          matches: [],
          sop_references: [],
        },
      };
    }
    if (
      m.similarity.score !== null &&
      m.similarity.score !== undefined &&
      !isFiniteBoundedScore(m.similarity.score)
    ) {
      return {
        valid: false,
        payload: {
          ...(raw as unknown as CaseHistoricalMemoryPayload),
          availability_status: 'PROVIDER_ERROR',
          unavailable_reason:
            'Out-of-range or non-finite similarity score rejected safely.',
          matches: [],
          sop_references: [],
        },
      };
    }
    if (
      m.source_kind === 'DATASET_CORPUS' &&
      (m.outcome_available === true ||
        m.resolution_status === 'VERIFIED_OPERATIONAL_RESOLUTION' ||
        m.can_open_reference === true)
    ) {
      return {
        valid: false,
        payload: {
          ...(raw as unknown as CaseHistoricalMemoryPayload),
          availability_status: 'PROVIDER_ERROR',
          unavailable_reason:
            'Corpus provenance invariant violated: dataset corpus rows cannot claim verified operational resolutions or openable grievance links.',
          matches: [],
          sop_references: [],
        },
      };
    }
  }

  return {
    valid: true,
    payload: raw as unknown as CaseHistoricalMemoryPayload,
  };
}

export function validateDuplicateDetectionPayload(
  raw: unknown,
  expectedGrievanceId: string,
): { payload: CaseDuplicateDetectionPayload; valid: boolean } {
  if (!isRecord(raw) || raw.grievance_id !== expectedGrievanceId) {
    return {
      valid: false,
      payload: {
        grievance_id: expectedGrievanceId,
        source_grievance_version: 1,
        availability_status: 'PROVIDER_ERROR',
        unavailable_reason:
          'Duplicate detection payload failed structural validation or target grievance verification.',
        provider_id: null,
        model_version: null,
        retrieved_at: null,
        data_provenance: 'NONE',
        is_demo: true,
        original_records_preserved: true,
        auto_mutation_prohibited: true,
        confirmed_duplicate_cluster_id: null,
        confirmed_duplicate_cluster_size: 1,
        b04_recurrence_deduplication_note: 'Validation failed safely.',
        candidates: [],
        review_history: [],
      },
    };
  }

  const cands = Array.isArray(raw.candidates) ? raw.candidates : [];
  const seenTargets = new Set<string>();
  for (const cand of cands) {
    if (!isRecord(cand) || !isRecord(cand.signals)) {
      return {
        valid: false,
        payload: {
          ...(raw as unknown as CaseDuplicateDetectionPayload),
          availability_status: 'PROVIDER_ERROR',
          unavailable_reason:
            'Malformed duplicate candidate rejected by runtime validator.',
          candidates: [],
          review_history: [],
        },
      };
    }
    const targetId =
      typeof cand.target_grievance_id === 'string' ? cand.target_grievance_id : '';
    if (targetId === expectedGrievanceId || seenTargets.has(targetId)) {
      return {
        valid: false,
        payload: {
          ...(raw as unknown as CaseDuplicateDetectionPayload),
          availability_status: 'PROVIDER_ERROR',
          unavailable_reason:
            'Invalid self-link or duplicate target relationship rejected safely.',
          candidates: [],
          review_history: [],
        },
      };
    }
    seenTargets.add(targetId);

    const sem = cand.signals.semantic_similarity;
    if (isRecord(sem) && !isFiniteBoundedScore(sem.score)) {
      return {
        valid: false,
        payload: {
          ...(raw as unknown as CaseDuplicateDetectionPayload),
          availability_status: 'PROVIDER_ERROR',
          unavailable_reason: 'Invalid semantic similarity signal rejected safely.',
          candidates: [],
          review_history: [],
        },
      };
    }
  }

  return {
    valid: true,
    payload: raw as unknown as CaseDuplicateDetectionPayload,
  };
}

export function filterHistoricalMemoryItems(
  matches: HistoricalCaseMatchItem[],
  sops: SopPrecedentReference[],
  filters: HistoricalRetrievalFilters,
  activeJurisdictionId: string,
): {
  matches: HistoricalCaseMatchItem[];
  sops: SopPrecedentReference[];
} {
  const filteredMatches = matches.filter((item) => {
    if (filters.domain_id && item.domain_id !== filters.domain_id) return false;
    if (filters.category_id && item.category_id !== filters.category_id) return false;
    if (
      (filters.source_kind === 'OPERATIONAL_CASE' ||
        filters.source_kind === 'DATASET_CORPUS') &&
      item.source_kind !== filters.source_kind
    ) {
      return false;
    }
    if (filters.source_kind === 'SOP_DOCUMENT') return false;
    if (filters.verified_resolution_only && !item.outcome_available) return false;
    if (
      filters.jurisdiction_scope === 'SAME_JURISDICTION' &&
      item.jurisdiction_id !== activeJurisdictionId
    ) {
      return false;
    }
    return true;
  });

  const filteredSops =
    filters.source_kind === 'ALL' || filters.source_kind === 'SOP_DOCUMENT'
      ? sops.filter((sop) => {
          if (filters.verified_resolution_only) return false;
          if (
            filters.domain_id &&
            sop.domain.toUpperCase() !== filters.domain_id.toUpperCase()
          ) {
            return false;
          }
          return true;
        })
      : [];

  return {
    matches: filteredMatches.slice(0, filters.limit),
    sops: filteredSops.slice(0, filters.limit),
  };
}
