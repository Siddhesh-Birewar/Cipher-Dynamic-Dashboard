import { resolveAdministratorName } from '@/shared/auth/administratorAliases';
import type {
  DomainId,
  PredictionAvailability,
  PriorityLevel,
  SemanticTone,
  SeverityLevel,
  SlaState,
} from '@/shared/types/grievance';

export type IndicatorIconKey =
  | 'circle-dot'
  | 'clock'
  | 'eye'
  | 'help-circle'
  | 'user-check'
  | 'alert-triangle'
  | 'check-circle'
  | 'rotate-ccw'
  | 'archive'
  | 'shield-alert'
  | 'chevron-up'
  | 'minus'
  | 'chevron-down'
  | 'flame'
  | 'globe'
  | 'shield'
  | 'lock'
  | 'layers'
  | 'slash'
  | 'info';

export interface PresentationMeta {
  label: string;
  shortLabel: string;
  tone: SemanticTone;
  icon: IndicatorIconKey;
  isFallback: boolean;
  ariaLabel: string;
}

const STATUS_MAP: Record<string, Omit<PresentationMeta, 'isFallback' | 'ariaLabel'>> = {
  SUBMITTED: {
    label: 'Submitted',
    shortLabel: 'Submitted',
    tone: 'info',
    icon: 'circle-dot',
  },
  TRIAGE: {
    label: 'In Triage',
    shortLabel: 'Triage',
    tone: 'info',
    icon: 'layers',
  },
  IN_REVIEW: {
    label: 'In Review',
    shortLabel: 'In Review',
    tone: 'info',
    icon: 'eye',
  },
  CLARIFICATION_REQUESTED: {
    label: 'Clarification Requested',
    shortLabel: 'Clarification',
    tone: 'warning',
    icon: 'help-circle',
  },
  ASSIGNED: {
    label: 'Assigned',
    shortLabel: 'Assigned',
    tone: 'accent',
    icon: 'user-check',
  },
  ESCALATED: {
    label: 'Escalated',
    shortLabel: 'Escalated',
    tone: 'critical',
    icon: 'alert-triangle',
  },
  RESOLVED: {
    label: 'Resolved',
    shortLabel: 'Resolved',
    tone: 'success',
    icon: 'check-circle',
  },
  REOPENED: {
    label: 'Reopened',
    shortLabel: 'Reopened',
    tone: 'warning',
    icon: 'rotate-ccw',
  },
  CLOSED: {
    label: 'Closed',
    shortLabel: 'Closed',
    tone: 'neutral',
    icon: 'archive',
  },
};

const PRIORITY_MAP: Record<string, Omit<PresentationMeta, 'isFallback' | 'ariaLabel'>> = {
  P1: {
    label: 'P1 · Critical Priority',
    shortLabel: 'P1',
    tone: 'critical',
    icon: 'flame',
  },
  P2: {
    label: 'P2 · High Priority',
    shortLabel: 'P2',
    tone: 'warning',
    icon: 'alert-triangle',
  },
  P3: {
    label: 'P3 · Medium Priority',
    shortLabel: 'P3',
    tone: 'info',
    icon: 'chevron-up',
  },
  P4: {
    label: 'P4 · Low Priority',
    shortLabel: 'P4',
    tone: 'neutral',
    icon: 'chevron-down',
  },
  CRITICAL: {
    label: 'Critical Priority',
    shortLabel: 'Critical',
    tone: 'critical',
    icon: 'flame',
  },
  HIGH: {
    label: 'High Priority',
    shortLabel: 'High',
    tone: 'warning',
    icon: 'alert-triangle',
  },
  MEDIUM: {
    label: 'Medium Priority',
    shortLabel: 'Medium',
    tone: 'info',
    icon: 'chevron-up',
  },
  LOW: {
    label: 'Low Priority',
    shortLabel: 'Low',
    tone: 'neutral',
    icon: 'chevron-down',
  },
};

const SEVERITY_MAP: Record<string, Omit<PresentationMeta, 'isFallback' | 'ariaLabel'>> = {
  CRITICAL: {
    label: 'Critical Severity',
    shortLabel: 'Critical',
    tone: 'critical',
    icon: 'shield-alert',
  },
  HIGH: {
    label: 'High Severity',
    shortLabel: 'High',
    tone: 'warning',
    icon: 'alert-triangle',
  },
  MODERATE: {
    label: 'Moderate Severity',
    shortLabel: 'Moderate',
    tone: 'info',
    icon: 'minus',
  },
  MEDIUM: {
    label: 'Moderate Severity',
    shortLabel: 'Medium',
    tone: 'info',
    icon: 'minus',
  },
  LOW: {
    label: 'Low Severity',
    shortLabel: 'Low',
    tone: 'neutral',
    icon: 'chevron-down',
  },
};

const DOMAIN_MAP: Record<string, Omit<PresentationMeta, 'isFallback' | 'ariaLabel'>> = {
  CYBERCRIME: {
    label: 'Cybercrime',
    shortLabel: 'Cybercrime',
    tone: 'info',
    icon: 'globe',
  },
  WOMEN_SAFETY: {
    label: 'Women Safety (Restricted)',
    shortLabel: 'Women Safety',
    tone: 'warning',
    icon: 'lock',
  },
  CHILD_PROTECTION: {
    label: 'Child Protection (Safeguarding)',
    shortLabel: 'Child Protection',
    tone: 'critical',
    icon: 'shield-alert',
  },
  PROPERTY_THEFT: {
    label: 'Property & Theft',
    shortLabel: 'Property & Theft',
    tone: 'neutral',
    icon: 'shield',
  },
  GENERAL_GRIEVANCES: {
    label: 'General Grievances',
    shortLabel: 'General Intake',
    tone: 'neutral',
    icon: 'layers',
  },
};

const SLA_MAP: Record<string, Omit<PresentationMeta, 'isFallback' | 'ariaLabel'>> = {
  ON_TRACK: {
    label: 'SLA On Track',
    shortLabel: 'On Track',
    tone: 'success',
    icon: 'check-circle',
  },
  AT_RISK: {
    label: 'SLA At Risk',
    shortLabel: 'At Risk',
    tone: 'warning',
    icon: 'clock',
  },
  BREACHED: {
    label: 'SLA Breached',
    shortLabel: 'Breached',
    tone: 'critical',
    icon: 'alert-triangle',
  },
  EXTENDED: {
    label: 'SLA Extended',
    shortLabel: 'Extended',
    tone: 'info',
    icon: 'clock',
  },
  PAUSED: {
    label: 'SLA Paused',
    shortLabel: 'Paused',
    tone: 'neutral',
    icon: 'minus',
  },
  COMPLETED: {
    label: 'SLA Completed',
    shortLabel: 'Completed',
    tone: 'success',
    icon: 'check-circle',
  },
  UNAVAILABLE: {
    label: 'SLA Unavailable',
    shortLabel: 'Unavailable',
    tone: 'neutral',
    icon: 'slash',
  },
  NOT_APPLICABLE: {
    label: 'SLA Not Applicable',
    shortLabel: 'N/A',
    tone: 'neutral',
    icon: 'slash',
  },
};

const PREDICTION_AVAILABILITY_MAP: Record<
  string,
  Omit<PresentationMeta, 'isFallback' | 'ariaLabel'>
> = {
  AVAILABLE: {
    label: 'Prediction Available',
    shortLabel: 'Available',
    tone: 'success',
    icon: 'check-circle',
  },
  LIMITED: {
    label: 'Limited Calibration',
    shortLabel: 'Limited',
    tone: 'warning',
    icon: 'info',
  },
  UNAVAILABLE: {
    label: 'Prediction Unavailable',
    shortLabel: 'Unavailable',
    tone: 'neutral',
    icon: 'slash',
  },
};

function normalizeKey(value: string | null | undefined): string {
  return (value ?? '')
    .trim()
    .toUpperCase()
    .replace(/[\s-]+/g, '_');
}

function formatFallbackText(
  raw: string | null | undefined,
  defaultLabel: string,
): string {
  const cleaned = (raw ?? '').trim();
  if (!cleaned) {
    return defaultLabel;
  }
  return cleaned
    .replace(/[_-]+/g, ' ')
    .toLowerCase()
    .replace(/\b\w/g, (ch) => ch.toUpperCase());
}

function resolveWithFallback(
  rawValue: string | null | undefined,
  map: Record<string, Omit<PresentationMeta, 'isFallback' | 'ariaLabel'>>,
  categoryName: string,
  defaultLabel: string,
): PresentationMeta {
  const key = normalizeKey(rawValue);
  const entry = key ? map[key] : undefined;
  if (entry) {
    return {
      ...entry,
      isFallback: false,
      ariaLabel: `${categoryName}: ${entry.label}`,
    };
  }

  const formatted = formatFallbackText(rawValue, defaultLabel);
  return {
    label: `${formatted} (Unrecognized)`,
    shortLabel: formatted,
    tone: 'neutral',
    icon: 'help-circle',
    isFallback: true,
    ariaLabel: `${categoryName}: ${formatted} (unrecognized fallback)`,
  };
}

export function getStatusPresentation(
  status: string | null | undefined,
): PresentationMeta {
  return resolveWithFallback(status, STATUS_MAP, 'Status', 'Unknown Status');
}

export function getPriorityPresentation(
  priority: PriorityLevel | null | undefined,
): PresentationMeta {
  return resolveWithFallback(priority, PRIORITY_MAP, 'Priority', 'Unspecified Priority');
}

export function getSeverityPresentation(
  severity: SeverityLevel | null | undefined,
): PresentationMeta {
  return resolveWithFallback(severity, SEVERITY_MAP, 'Severity', 'Unspecified Severity');
}

export function getDomainPresentation(
  domain: DomainId | null | undefined,
): PresentationMeta {
  const key = normalizeKey(domain);
  const entry = key ? DOMAIN_MAP[key] : undefined;
  if (entry) {
    return {
      ...entry,
      isFallback: false,
      ariaLabel: `Domain: ${entry.label}`,
    };
  }
  const formatted = formatFallbackText(domain, 'Unclassified Domain');
  return {
    label: formatted,
    shortLabel: formatted,
    tone: 'neutral',
    icon: 'layers',
    isFallback: true,
    ariaLabel: `Domain: ${formatted} (generic fallback)`,
  };
}

export function getSlaPresentation(state: SlaState | null | undefined): PresentationMeta {
  return resolveWithFallback(state, SLA_MAP, 'SLA status', 'Unknown SLA');
}

export function getPredictionAvailabilityPresentation(
  availability: PredictionAvailability | null | undefined,
): PresentationMeta {
  return resolveWithFallback(
    availability,
    PREDICTION_AVAILABILITY_MAP,
    'Prediction availability',
    'Unavailable',
  );
}

const DEPARTMENT_LABELS: Record<string, string> = {
  DEPT_CYBER_FIN_FRAUD: 'Cyber Financial Fraud Cell',
  DEPT_CYBER_FORENSICS: 'Cyber Forensics Unit',
  DEPT_CYBER_CELL: 'Cybercrime Investigation Cell',
  DEPT_WOMEN_SAFETY: 'Women Safety Cell',
  DEPT_CHILD_PROTECTION: 'Child Protection Unit',
  DEPT_PROPERTY_THEFT: 'Property & Theft Unit',
  DEPT_GENERAL_INTAKE: 'General Intake Cell',
};

const STAGE_LABELS: Record<string, string> = {
  STAGE_INTAKE: 'Intake & Recording',
  STAGE_TRIAGE: 'Triage & Validation',
  STAGE_TRIAGE_VERIFY: 'Intake & Transaction Verification',
  STAGE_VERIFICATION: 'Verification & Review',
  STAGE_NODAL_FREEZE: 'Nodal Bank Freeze & Fund Trace',
  STAGE_DIGITAL_EVIDENCE: 'Digital Evidence & Account Trail Analysis',
  STAGE_INVESTIGATION: 'Investigation',
  STAGE_EVIDENCE_REVIEW: 'Evidence & Forensics',
  STAGE_ACTION_EXECUTION: 'Action Execution',
  STAGE_SUPERVISORY_REVIEW: 'Supervisory Review',
  STAGE_SUPERVISORY_APPROVAL: 'Supervisory Review Checkpoint',
  STAGE_PROTECTION_ACTION: 'Protection Action & Safety Planning',
  STAGE_SAFEGUARD_HOLD: 'Safeguarding Hold',
  STAGE_SPECIALIST_REVIEW: 'Specialist Review',
  STAGE_PLATFORM_NOTICE: 'Platform Preservation Notice',
  STAGE_LOG_PRESERVATION: 'Log Preservation',
  STAGE_THREAT_SCREEN: 'Threat Screening',
  STAGE_TRANSIT_RECOVERY: 'Transit Recovery',
  STAGE_FALLBACK_TRIAGE: 'General Intake & Triage',
  STAGE_RESOLUTION: 'Resolution & Closure',
};

const SLA_TRIGGER_LABELS: Record<string, string> = {
  BREACHED_DEADLINE: 'Overall deadline breached',
  STAGE_DELAY: 'Stage deadline exceeded',
  APPROACHING_DEADLINE: 'Approaching deadline threshold',
  AT_RISK_THRESHOLD: 'Approaching deadline threshold',
  UNASSIGNED_APPROACHING: 'Unassigned near deadline',
  UNASSIGNED_DELAY: 'Unassigned intake delay',
  SLA_PAUSED: 'Deadline timer paused',
  SLA_RESUMED: 'Deadline timer resumed',
};

const ROLE_LABELS: Record<string, string> = {
  ROLE_CYBER_SUPERVISOR: 'Cyber Supervisor',
  ROLE_FIN_FRAUD_OFFICER: 'Financial Fraud Officer',
  ROLE_WOMEN_SAFETY_OFFICER: 'Women Safety Officer',
  ROLE_CHILD_PROTECTION_OFFICER: 'Child Protection Officer',
  ROLE_DISTRICT_ADMIN: 'District Administrator',
  ROLE_GENERAL_ADMIN: 'General Administrator',
  ROLE_SENSITIVE_REVIEWER: 'Sensitive Content Reviewer',
  ROLE_READONLY_AUDITOR: 'Read-Only Auditor',
  SYSTEM: 'Automated Policy',
};

export function formatDepartmentLabel(code: string | null | undefined): string {
  const cleaned = (code ?? '').trim();
  if (!cleaned) return 'Unassigned unit';
  const normalized = normalizeKey(cleaned);
  if (DEPARTMENT_LABELS[normalized]) {
    return DEPARTMENT_LABELS[normalized];
  }
  return cleaned
    .replace(/^DEPT[_-]+/i, '')
    .replace(/[_-]+/g, ' ')
    .toLowerCase()
    .replace(/\b\w/g, (ch) => ch.toUpperCase());
}

export function formatStageLabel(code: string | null | undefined): string {
  const cleaned = (code ?? '').trim();
  if (!cleaned) return 'Unstaged';
  const normalized = normalizeKey(cleaned);
  if (STAGE_LABELS[normalized]) {
    return STAGE_LABELS[normalized];
  }
  return cleaned
    .replace(/^STAGE[_-]+/i, '')
    .replace(/[_-]+/g, ' ')
    .toLowerCase()
    .replace(/\b\w/g, (ch) => ch.toUpperCase());
}

/**
 * Replace embedded STAGE_* / DEPT_* tokens inside API strings with human-readable labels.
 */
export function humanizeStageTokens(
  text: string | null | undefined,
  stageLabelsById?: ReadonlyMap<string, string>,
): string {
  if (!text) return '';
  return text
    .replace(/\bSTAGE_[A-Z0-9_]+\b/g, (token) => {
      return stageLabelsById?.get(token) ?? formatStageLabel(token);
    })
    .replace(/\bDEPT_[A-Z0-9_]+\b/g, (token) => formatDepartmentLabel(token))
    .replace(/\bSLA-DEMO-[A-Z0-9-]+\b/g, 'active demonstration policy')
    .replace(/\bSLA-[A-Z0-9-]+\b/g, 'configured SLA policy');
}

export function formatSlaEscalationLabel(code: string | null | undefined): string {
  const normalized = normalizeKey(code);
  if (!normalized) return 'Policy alert';
  if (SLA_TRIGGER_LABELS[normalized]) {
    return SLA_TRIGGER_LABELS[normalized];
  }
  return normalized
    .replace(/[_-]+/g, ' ')
    .toLowerCase()
    .replace(/\b\w/g, (ch) => ch.toUpperCase());
}

export function formatRoleLabel(role: string | null | undefined): string {
  const normalized = normalizeKey(role);
  if (!normalized) return 'Authorized staff';
  if (ROLE_LABELS[normalized]) {
    return ROLE_LABELS[normalized];
  }
  return normalized
    .replace(/^ROLE[_-]+/i, '')
    .replace(/[_-]+/g, ' ')
    .toLowerCase()
    .replace(/\b\w/g, (ch) => ch.toUpperCase());
}

export function formatActorDisplay(
  actorName: string | null | undefined,
  actorRole?: string | null,
  actorId?: string | null,
): string {
  const trimmed = (actorName ?? '').trim();
  const isRawActorId =
    !trimmed ||
    /^actor_/i.test(trimmed) ||
    (/^ROLE_/i.test(trimmed) && !trimmed.includes(' ')) ||
    trimmed === 'SYSTEM';

  const resolvedId = actorId ?? (/^actor_/i.test(trimmed) ? trimmed : undefined);
  if (resolvedId) {
    const aliasFromId = resolveAdministratorName(undefined, { actorId: resolvedId });
    if (aliasFromId) {
      return aliasFromId;
    }
  }

  if (!isRawActorId) {
    return resolveAdministratorName(trimmed);
  }
  if (actorRole && actorRole.trim()) {
    return formatRoleLabel(actorRole);
  }
  if (!trimmed) {
    return 'Authorized officer';
  }
  return trimmed
    .replace(/^actor_(dev_)?/i, '')
    .replace(/[_-]+/g, ' ')
    .toLowerCase()
    .replace(/\b\w/g, (ch) => ch.toUpperCase());
}

export function formatDurationCompact(hours: number | null | undefined): string {
  if (typeof hours !== 'number' || !Number.isFinite(hours)) {
    return 'Unavailable';
  }
  const abs = Math.abs(hours);
  if (abs < 0.05) return '< 1m';
  if (abs < 1) return `${String(Math.round(abs * 60))}m`;
  if (abs >= 48) return `${hours.toFixed(1)}h (~${(hours / 24).toFixed(1)}d)`;
  return `${hours.toFixed(1)}h`;
}

export function formatStatusHuman(status: string | null | undefined): string {
  return getStatusPresentation(status).label;
}

export function formatRelativeElapsed(
  isoTimestamp: string | null | undefined,
  referenceNowMs: number = Date.now(),
): string {
  if (!isoTimestamp) return 'Unknown time';
  const parsed = Date.parse(isoTimestamp);
  if (Number.isNaN(parsed)) return isoTimestamp;
  const diffMs = referenceNowMs - parsed;
  const absMinutes = Math.round(Math.abs(diffMs) / 60000);
  if (absMinutes < 1) return 'Just now';
  const suffix = diffMs >= 0 ? 'ago' : 'from now';
  if (absMinutes < 60) return `${String(absMinutes)}m ${suffix}`;
  const hours = Math.floor(absMinutes / 60);
  const remMinutes = absMinutes % 60;
  if (hours < 24) {
    return remMinutes > 0
      ? `${String(hours)}h ${String(remMinutes)}m ${suffix}`
      : `${String(hours)}h ${suffix}`;
  }
  const days = Math.floor(hours / 24);
  const remHours = hours % 24;
  return remHours > 0
    ? `${String(days)}d ${String(remHours)}h ${suffix}`
    : `${String(days)}d ${suffix}`;
}
