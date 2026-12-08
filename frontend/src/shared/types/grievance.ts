export type SemanticTone =
  'neutral' | 'info' | 'success' | 'warning' | 'critical' | 'accent';

/** Canonical core grievance statuses defined in D01 docs/database-design.md */
export type KnownGrievanceStatus =
  | 'SUBMITTED'
  | 'TRIAGE'
  | 'IN_REVIEW'
  | 'CLARIFICATION_REQUESTED'
  | 'ASSIGNED'
  | 'ESCALATED'
  | 'RESOLVED'
  | 'REOPENED'
  | 'CLOSED';

export type GrievanceStatus = KnownGrievanceStatus | (string & {});

export type KnownPriorityLevel =
  'P1' | 'P2' | 'P3' | 'P4' | 'CRITICAL' | 'HIGH' | 'MEDIUM' | 'LOW';
export type PriorityLevel = KnownPriorityLevel | (string & {});

export type KnownSeverityLevel = 'CRITICAL' | 'HIGH' | 'MODERATE' | 'MEDIUM' | 'LOW';
export type SeverityLevel = KnownSeverityLevel | (string & {});

/** Frozen V1 domains from shared/configs/taxonomy/v1/CIPHER_V1_TAXONOMY.json + generic triage */
export type KnownDomainId =
  | 'CYBERCRIME'
  | 'WOMEN_SAFETY'
  | 'CHILD_PROTECTION'
  | 'PROPERTY_THEFT'
  | 'GENERAL_GRIEVANCES';

export type DomainId = KnownDomainId | (string & {});

export type KnownSlaState =
  | 'ON_TRACK'
  | 'AT_RISK'
  | 'BREACHED'
  | 'EXTENDED'
  | 'PAUSED'
  | 'COMPLETED'
  | 'UNAVAILABLE'
  | 'NOT_APPLICABLE';

export type SlaState = KnownSlaState | (string & {});

export type KnownPredictionAvailability = 'AVAILABLE' | 'LIMITED' | 'UNAVAILABLE';
export type PredictionAvailability = KnownPredictionAvailability | (string & {});

export type WorkflowStepStatus = 'completed' | 'active' | 'pending' | 'blocked';
