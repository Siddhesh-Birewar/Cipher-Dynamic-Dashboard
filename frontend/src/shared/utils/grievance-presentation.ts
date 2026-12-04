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
