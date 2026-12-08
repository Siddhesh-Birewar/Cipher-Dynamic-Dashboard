/**
 * Shared DS03 humanization helpers for turning raw backend identifiers into
 * calm, domain-accurate labels while keeping raw identifiers available inside
 * progressive-disclosure technical inspection views.
 */

const WORKSPACE_LABELS: Record<string, string> = {
  DISTRICT_OVERVIEW: 'District Overview',
  CYBERCRIME_WORKSPACE: 'Cybercrime Investigation',
  GENERAL_GRIEVANCES: 'General Grievances',
  WOMEN_SAFETY: 'Women Safety Cell',
  CHILD_PROTECTION: 'Child Safeguarding Cell',
  SENSITIVE_CONTENT_REVIEW: 'Sensitive Content Review',
};

const JURISDICTION_LABELS: Record<string, string> = {
  'DIST-01': 'District 01',
  'DIST-02': 'District 02',
  'DIST-03': 'District 03',
};

const EVENT_TYPE_LABELS: Record<string, string> = {
  GRIEVANCE_SUBMITTED: 'Grievance submitted',
  STATUS_CHANGED: 'Case status updated',
  CASE_ASSIGNED: 'Case assigned',
  PRIORITY_OVERRIDDEN: 'Priority updated',
  AI_REVIEW_SUBMITTED: 'AI assessment reviewed',
  WORKFLOW_INITIALIZED: 'Investigation workflow initialized',
  WORKFLOW_STAGE_TRANSITIONED: 'Investigation stage advanced',
  TASK_INITIALIZED: 'Investigation task created',
  TASK_CREATED: 'Investigation task created',
  TASK_COMPLETED: 'Investigation task completed',
  TASK_CANCELLED: 'Investigation task cancelled',
  WORKFLOW_NOTE_ADDED: 'Investigation note added',
  INFO_REQUEST_CREATED: 'Citizen information requested',
  INTER_UNIT_COORDINATION_CREATED: 'Inter-unit coordination logged',
  RESOLUTION_PROPOSED: 'Resolution proposed',
  RESOLUTION_APPROVED: 'Resolution approved',
  RESOLUTION_REJECTED: 'Resolution returned for revision',
  VERIFIED_CLOSURE: 'Verified case closure',
  EVIDENCE_UPLOADED: 'Evidence uploaded',
  EVIDENCE_SCANNED: 'Evidence security scan completed',
  EVIDENCE_OCR_COMPLETED: 'Evidence text extracted',
  LOCATION_UPDATED: 'Location details updated',
  SLA_PAUSED: 'SLA timer paused',
  SLA_RESUMED: 'SLA timer resumed',
  SLA_EXTENSION_REQUESTED: 'SLA extension requested',
  SLA_EXTENSION_APPROVED: 'SLA extension approved',
  SLA_EXTENSION_REJECTED: 'SLA extension rejected',
  SLA_ESCALATED: 'SLA escalation triggered',
  SLA_BREACHED: 'SLA deadline breached',
  DUPLICATE_CANDIDATE_REVIEWED: 'Related case reviewed',
  COMMUNICATION_SENT: 'Message sent to citizen',
  COMMUNICATION_DRAFTED: 'Message draft saved',
  COMMUNICATION_RECEIVED: 'Citizen reply recorded',
  CITIZEN_PREFERENCES_UPDATED: 'Contact preferences updated',
  REPORT_EXPORTED: 'Report exported',
};

const COMMS_CHANNEL_LABELS: Record<string, string> = {
  PORTAL: 'Web Portal',
  SMS: 'SMS (Simulated)',
  EMAIL: 'Email (Simulated)',
  IN_PERSON: 'In-Person Desk',
};

const COMMS_KIND_LABELS: Record<string, string> = {
  STATUS_UPDATE: 'Status update',
  CLARIFICATION_REQUEST: 'Clarification request',
  ACKNOWLEDGEMENT: 'Acknowledgement',
  CLOSURE_NOTICE: 'Closure notice',
  CITIZEN_REPLY: 'Citizen reply',
  GENERAL_OUTREACH: 'General outreach',
};

const COMMS_STATUS_LABELS: Record<string, string> = {
  SENT: 'Delivered (Portal)',
  SIMULATED_DELIVERED: 'Simulated delivery',
  DELIVERED: 'Delivered',
  DRAFT: 'Draft',
  FAILED: 'Delivery failed',
  RECEIVED: 'Received from citizen',
  QUEUED: 'Queued',
};

const LOCATION_VALUE_LABELS: Record<string, string> = {
  EXACT_PIN: 'Exact pin',
  GPS_VERIFIED: 'GPS verified',
  STREET_LEVEL: 'Street level',
  APPROXIMATE: 'Approximate area',
  COARSE_GRID: 'Coarse grid',
  ONLINE_ONLY: 'Online incident (no physical location)',
  UNVERIFIED: 'Unverified',
  CITIZEN_REPORTED: 'Citizen reported',
  OFFICER_VERIFIED: 'Officer verified',
  DEMONSTRATION: 'Synthetic demonstration record',
  UNRESOLVED: 'Jurisdiction pending confirmation',
  RESOLVED: 'Jurisdiction confirmed',
  AMBIGUOUS: 'Jurisdiction requires triage',
};

function titleCaseCode(raw: string): string {
  return raw
    .trim()
    .replace(/[_-]+/g, ' ')
    .toLowerCase()
    .replace(/\b[a-z]/g, (ch) => ch.toUpperCase());
}

/**
 * Formats an individual jurisdiction scope code (e.g. `DIST-01` -> `District 01`).
 */
export function formatJurisdictionCodeHuman(code: string | null | undefined): string {
  if (!code) return 'Unassigned jurisdiction';
  const trimmed = code.trim();
  if (!trimmed) return 'Unassigned jurisdiction';
  if (JURISDICTION_LABELS[trimmed]) return JURISDICTION_LABELS[trimmed];
  const distMatch = /^DIST-0*(\d+)$/i.exec(trimmed);
  if (distMatch?.[1]) {
    return `District ${distMatch[1].padStart(2, '0')}`;
  }
  return titleCaseCode(trimmed);
}

/**
 * Formats an array of jurisdiction codes into a concise human string (`Districts 01 & 02`).
 */
export function formatJurisdictionScopeLabel(
  codes: readonly string[] | null | undefined,
): string {
  if (!codes || codes.length === 0) {
    return 'No district scope';
  }
  const distNumbers = codes
    .map((c) => /^DIST-0*(\d+)$/i.exec(c.trim())?.[1])
    .filter((v): v is string => Boolean(v))
    .map((n) => n.padStart(2, '0'));
  if (distNumbers.length === codes.length) {
    if (distNumbers.length === 1 && distNumbers[0] !== undefined) {
      return `District ${distNumbers[0]}`;
    }
    if (
      distNumbers.length === 2 &&
      distNumbers[0] !== undefined &&
      distNumbers[1] !== undefined
    ) {
      return `Districts ${distNumbers[0]} & ${distNumbers[1]}`;
    }
    const last = distNumbers[distNumbers.length - 1];
    if (last !== undefined) {
      return `Districts ${distNumbers.slice(0, -1).join(', ')} & ${last}`;
    }
  }
  return codes.map(formatJurisdictionCodeHuman).join(', ');
}

/**
 * Formats a backend workspace identifier into a readable workspace label.
 */
export function formatWorkspaceHumanLabel(code: string | null | undefined): string {
  if (!code) return 'Authorized Workspace';
  const trimmed = code.trim();
  return WORKSPACE_LABELS[trimmed] ?? titleCaseCode(trimmed);
}

/**
 * Humanizes raw timeline/audit `event_type` and internal lifecycle observation titles.
 */
export function humanizeEventTitle(
  eventType: string | null | undefined,
  fallbackTitle?: string | null,
): string {
  const normalizedType = (eventType ?? '').trim().toUpperCase();
  if (normalizedType && EVENT_TYPE_LABELS[normalizedType]) {
    if (fallbackTitle && /^Status updated:/i.test(fallbackTitle)) {
      return fallbackTitle;
    }
    return EVENT_TYPE_LABELS[normalizedType];
  }
  if (fallbackTitle && fallbackTitle.trim()) {
    const trimmed = fallbackTitle.trim();
    if (/^[A-Z0-9_]+$/.test(trimmed)) {
      return titleCaseCode(trimmed);
    }
    return trimmed;
  }
  return normalizedType ? titleCaseCode(normalizedType) : 'Case event';
}

/**
 * Maps lexical cosine similarity scores into conservative qualitative overlap bands
 * without representing lexical similarity as a calibrated probability.
 */
export function humanizeSimilarityTier(score: number | null | undefined): string {
  if (typeof score !== 'number' || Number.isNaN(score)) {
    return 'Lexical overlap unavailable';
  }
  if (score >= 0.8) return 'High lexical overlap';
  if (score >= 0.55) return 'Moderate lexical overlap';
  return 'Low lexical overlap';
}

export function humanizeCommsChannel(channel: string | null | undefined): string {
  if (!channel) return 'Channel';
  const key = channel.trim().toUpperCase();
  return COMMS_CHANNEL_LABELS[key] ?? titleCaseCode(key);
}

export function humanizeCommsKind(kind: string | null | undefined): string {
  if (!kind) return 'Message';
  const key = kind.trim().toUpperCase();
  return COMMS_KIND_LABELS[key] ?? titleCaseCode(key);
}

export function humanizeCommsStatus(status: string | null | undefined): string {
  if (!status) return 'Recorded';
  const key = status.trim().toUpperCase();
  return COMMS_STATUS_LABELS[key] ?? titleCaseCode(key);
}

export function humanizeLocationLabel(value: string | null | undefined): string {
  if (!value) return 'Not specified';
  const key = value.trim().toUpperCase();
  return LOCATION_VALUE_LABELS[key] ?? titleCaseCode(key);
}
