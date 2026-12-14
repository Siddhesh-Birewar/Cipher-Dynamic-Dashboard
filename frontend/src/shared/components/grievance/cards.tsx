import { type ReactNode } from 'react';
import {
  CheckCircle2,
  Circle,
  Clock,
  EyeOff,
  FileText,
  Film,
  Hash,
  Image as ImageIcon,
  Lock,
  ShieldAlert,
  Sparkles,
  User,
  Volume2,
} from 'lucide-react';
import {
  resolveAdministratorName,
  useAdminNameOverrides,
} from '@/shared/auth/administratorAliases';
import { Button } from '@/shared/components/ui/button';
import type { WorkflowStepStatus } from '@/shared/types/grievance';
import { cn } from '@/shared/utils/cn';

/* === CaseReference === */
export function CaseReference({
  trackingCode,
  internalId,
  className,
}: {
  trackingCode: string;
  internalId?: string;
  className?: string;
}) {
  return (
    <span className={cn('inline-flex items-center gap-1.5', className)}>
      <Hash className="h-3.5 w-3.5 text-[var(--cipher-accent)]" aria-hidden="true" />
      <span className="font-mono text-xs font-semibold text-[var(--cipher-text-primary)]">
        {trackingCode}
      </span>
      {internalId ? (
        <span className="font-mono text-[11px] text-[var(--cipher-text-secondary)]">
          ({internalId})
        </span>
      ) : null}
    </span>
  );
}

/* === AssignmentIndicator === */
export function AssignmentIndicator({
  department,
  officerName,
  unassignedLabel = 'Unassigned',
  className,
}: {
  department: string;
  officerName?: string | null;
  unassignedLabel?: string;
  className?: string;
}) {
  useAdminNameOverrides();
  const displayOfficerName = officerName ? resolveAdministratorName(officerName) : null;
  return (
    <div
      className={cn(
        'inline-flex flex-wrap items-center gap-1.5 text-xs text-[var(--cipher-text-secondary)]',
        className,
      )}
    >
      <User className="h-3.5 w-3.5 text-[var(--cipher-info)]" aria-hidden="true" />
      <span className="font-medium text-[var(--cipher-text-primary)]">{department}</span>
      <span aria-hidden="true">/</span>
      <span
        className={
          displayOfficerName
            ? 'text-[var(--cipher-text-primary)]'
            : 'italic text-[var(--cipher-warning)]'
        }
      >
        {displayOfficerName ?? unassignedLabel}
      </span>
    </div>
  );
}

/* === EvidenceFileCard === */
export interface EvidenceFileCardProps {
  fileName: string;
  mediaType: 'document' | 'image' | 'audio' | 'video';
  sizeLabel: string;
  uploadedAt: string;
  scanStatus: 'CLEAN' | 'PENDING' | 'RESTRICTED' | 'MISSING';
  checksumShort?: string;
  ocrSummary?: string;
  restrictedReason?: string;
  onPreview?: () => void;
  className?: string;
}

export function EvidenceFileCard({
  fileName,
  mediaType,
  sizeLabel,
  uploadedAt,
  scanStatus,
  checksumShort,
  ocrSummary,
  restrictedReason,
  onPreview,
  className,
}: EvidenceFileCardProps) {
  const MediaIcon =
    mediaType === 'image'
      ? ImageIcon
      : mediaType === 'audio'
        ? Volume2
        : mediaType === 'video'
          ? Film
          : FileText;

  return (
    <article
      className={cn(
        'rounded-[var(--cipher-radius-md)] border border-[var(--cipher-border)] bg-[var(--cipher-surface)] p-3.5',
        className,
      )}
    >
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div className="flex min-w-0 items-start gap-2.5">
          <div className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-border)] bg-[var(--cipher-surface-elevated)] text-[var(--cipher-info)]">
            <MediaIcon className="h-4 w-4" aria-hidden="true" />
          </div>
          <div className="min-w-0">
            <p className="truncate font-mono text-xs font-semibold text-[var(--cipher-text-primary)]">
              {fileName}
            </p>
            <p className="mt-0.5 text-xs text-[var(--cipher-text-secondary)]">
              {sizeLabel} · Uploaded {uploadedAt}
              {checksumShort ? ` · SHA-256 ${checksumShort}` : ''}
            </p>
          </div>
        </div>
        <span
          className={cn(
            'inline-flex items-center gap-1 rounded-[var(--cipher-radius-xs)] border px-2 py-0.5 text-[11px] font-medium',
            scanStatus === 'CLEAN'
              ? 'border-[var(--cipher-success)]/40 bg-[var(--cipher-success-subtle)] text-[var(--cipher-success)]'
              : scanStatus === 'RESTRICTED'
                ? 'border-[var(--cipher-critical)]/45 bg-[var(--cipher-critical-subtle)] text-[var(--cipher-critical)]'
                : scanStatus === 'MISSING'
                  ? 'border-[var(--cipher-border-strong)] bg-[var(--cipher-bg)] text-[var(--cipher-text-secondary)]'
                  : 'border-[var(--cipher-warning)]/40 bg-[var(--cipher-warning-subtle)] text-[var(--cipher-warning)]',
          )}
        >
          {scanStatus === 'RESTRICTED' ? (
            <Lock className="h-3 w-3" aria-hidden="true" />
          ) : null}
          {scanStatus === 'MISSING' ? 'OBJECT ABSENT' : scanStatus}
        </span>
      </div>
      {ocrSummary ? (
        <p className="mt-2.5 rounded-[var(--cipher-radius-xs)] border border-[var(--cipher-border)] bg-[var(--cipher-bg)] p-2 text-xs text-[var(--cipher-text-secondary)]">
          <span className="font-semibold text-[var(--cipher-text-primary)]">
            OCR Extract:{' '}
          </span>
          {ocrSummary}
        </p>
      ) : null}
      {restrictedReason ? (
        <p className="mt-2.5 flex items-center gap-1.5 text-xs text-[var(--cipher-critical)]">
          <ShieldAlert className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
          <span>{restrictedReason}</span>
        </p>
      ) : null}
      {onPreview ? (
        <div className="mt-3 flex justify-end">
          <Button
            variant="secondary"
            size="sm"
            onClick={onPreview}
            disabled={scanStatus === 'RESTRICTED'}
          >
            Preview Evidence
          </Button>
        </div>
      ) : null}
    </article>
  );
}

/* === TimelineItem === */
export interface TimelineItemProps {
  title: string;
  timestamp: string;
  actor: string;
  detail?: string;
  badge?: ReactNode;
  isLast?: boolean;
}

export function TimelineItem({
  title,
  timestamp,
  actor,
  detail,
  badge,
  isLast = false,
}: TimelineItemProps) {
  return (
    <li className="relative flex gap-3 pb-4 last:pb-0">
      {!isLast ? (
        <span
          aria-hidden="true"
          className="absolute top-5 left-[9px] h-[calc(100%-0.75rem)] w-px bg-[var(--cipher-border)]"
        />
      ) : null}
      <span
        aria-hidden="true"
        className="mt-1 flex h-5 w-5 shrink-0 items-center justify-center rounded-full border border-[var(--cipher-border-strong)] bg-[var(--cipher-surface-elevated)]"
      >
        <span className="h-2 w-2 rounded-full bg-[var(--cipher-accent)]" />
      </span>
      <div className="min-w-0 flex-1">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <span className="text-sm font-medium text-[var(--cipher-text-primary)]">
            {title}
          </span>
          <time className="tabular-nums text-xs text-[var(--cipher-text-secondary)]">
            {timestamp}
          </time>
        </div>
        <div className="mt-0.5 flex flex-wrap items-center gap-2 text-xs text-[var(--cipher-text-secondary)]">
          <span>Actor: {actor}</span>
          {badge}
        </div>
        {detail ? (
          <p className="mt-1 text-xs text-[var(--cipher-text-secondary)]">{detail}</p>
        ) : null}
      </div>
    </li>
  );
}

/* === WorkflowStep === */
export interface WorkflowStepProps {
  stepNumber: number;
  title: string;
  status: WorkflowStepStatus;
  description?: string;
  checkpointNote?: string;
}

export function WorkflowStep({
  stepNumber,
  title,
  status,
  description,
  checkpointNote,
}: WorkflowStepProps) {
  const Icon =
    status === 'completed'
      ? CheckCircle2
      : status === 'active'
        ? Clock
        : status === 'blocked'
          ? ShieldAlert
          : Circle;

  const statusText =
    status === 'completed'
      ? 'Completed'
      : status === 'active'
        ? 'Current Stage'
        : status === 'blocked'
          ? 'Blocked'
          : 'Pending';

  return (
    <li
      aria-current={status === 'active' ? 'step' : undefined}
      className={cn(
        'flex items-start gap-3 rounded-[var(--cipher-radius-sm)] border p-3',
        status === 'active'
          ? 'border-[var(--cipher-accent)]/60 bg-[var(--cipher-accent-subtle)]'
          : status === 'blocked'
            ? 'border-[var(--cipher-critical)]/50 bg-[var(--cipher-critical-subtle)]'
            : 'border-[var(--cipher-border)] bg-[var(--cipher-bg)]',
      )}
    >
      <Icon
        className={cn(
          'mt-0.5 h-4 w-4 shrink-0',
          status === 'completed'
            ? 'text-[var(--cipher-success)]'
            : status === 'active'
              ? 'text-[var(--cipher-accent)]'
              : status === 'blocked'
                ? 'text-[var(--cipher-critical)]'
                : 'text-[var(--cipher-text-secondary)]',
        )}
        aria-hidden="true"
      />
      <div className="min-w-0 flex-1">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <span className="text-sm font-medium text-[var(--cipher-text-primary)]">
            {stepNumber}. {title}
          </span>
          <span className="text-[11px] font-semibold uppercase tracking-wider text-[var(--cipher-text-secondary)]">
            {statusText}
          </span>
        </div>
        {description ? (
          <p className="mt-1 text-xs text-[var(--cipher-text-secondary)]">
            {description}
          </p>
        ) : null}
        {checkpointNote ? (
          <p className="mt-1 text-xs text-[var(--cipher-warning)]">
            Checkpoint: {checkpointNote}
          </p>
        ) : null}
      </div>
    </li>
  );
}

/* === ProgressIndicator === */
export function ProgressIndicator({
  label,
  completed,
  total,
  className,
}: {
  label: string;
  completed: number;
  total: number;
  className?: string;
}) {
  const safeTotal = Math.max(1, total);
  const clamped = Math.max(0, Math.min(safeTotal, completed));
  const pct = Math.round((clamped / safeTotal) * 100);

  return (
    <div className={cn('space-y-1.5', className)}>
      <div className="flex items-center justify-between text-xs">
        <span className="font-medium text-[var(--cipher-text-secondary)]">{label}</span>
        <span className="tabular-nums font-semibold text-[var(--cipher-text-primary)]">
          {clamped}/{safeTotal} ({pct}%)
        </span>
      </div>
      <div
        role="progressbar"
        aria-label={label}
        aria-valuenow={pct}
        aria-valuemin={0}
        aria-valuemax={100}
        className="h-2 w-full overflow-hidden rounded-[var(--cipher-radius-xs)] bg-[var(--cipher-bg)]"
      >
        <div
          className="h-full bg-[var(--cipher-accent)] transition-all duration-[var(--cipher-duration-normal)]"
          style={{ width: `${String(pct)}%` }}
        />
      </div>
    </div>
  );
}

/* === SensitiveDataPlaceholder === */
export interface SensitiveDataPlaceholderProps {
  fieldLabel: string;
  maskedPreview: string;
  reason?: string;
  onRequestReveal?: () => void;
  revealLabel?: string;
  className?: string;
}

export function SensitiveDataPlaceholder({
  fieldLabel,
  maskedPreview,
  reason = 'Masked server-side per workspace clearance & PII policy',
  onRequestReveal,
  revealLabel = 'Request Authorized View',
  className,
}: SensitiveDataPlaceholderProps) {
  return (
    <div
      role="group"
      aria-label={`${fieldLabel} protected value`}
      className={cn(
        'flex flex-wrap items-center justify-between gap-2 rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-border-strong)] bg-[var(--cipher-bg)] px-3 py-2',
        className,
      )}
    >
      <div className="flex items-center gap-2">
        <EyeOff
          className="h-4 w-4 shrink-0 text-[var(--cipher-warning)]"
          aria-hidden="true"
        />
        <div>
          <span className="block text-[11px] font-semibold uppercase tracking-wider text-[var(--cipher-text-secondary)]">
            {fieldLabel}
          </span>
          <span className="font-mono text-xs text-[var(--cipher-text-primary)]">
            {maskedPreview}
          </span>
          <span className="block text-[11px] text-[var(--cipher-text-secondary)]">
            {reason}
          </span>
        </div>
      </div>
      {onRequestReveal ? (
        <Button variant="outline" size="sm" onClick={onRequestReveal}>
          {revealLabel}
        </Button>
      ) : null}
    </div>
  );
}

/* === AIRecommendationCard === */
export interface AIRecommendationCardProps {
  title: string;
  suggestion: string;
  rationale: string;
  isDemo?: boolean;
  confidenceLabel?: string;
  onAccept?: () => void;
  onDismiss?: () => void;
  className?: string;
}

export function AIRecommendationCard({
  title,
  suggestion,
  rationale,
  isDemo = true,
  confidenceLabel,
  onAccept,
  onDismiss,
  className,
}: AIRecommendationCardProps) {
  return (
    <article
      className={cn(
        'rounded-[var(--cipher-radius-md)] border border-[var(--cipher-info)]/35 bg-[var(--cipher-surface)] p-3.5',
        className,
      )}
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-1.5 text-sm font-semibold text-[var(--cipher-text-primary)]">
          <Sparkles className="h-4 w-4 text-[var(--cipher-info)]" aria-hidden="true" />
          <span>{title}</span>
        </div>
        <div className="flex flex-wrap items-center gap-1.5">
          {isDemo ? (
            <span className="rounded-[var(--cipher-radius-xs)] border border-[var(--cipher-warning)]/45 bg-[var(--cipher-warning-subtle)] px-1.5 py-0.5 text-[10px] font-semibold uppercase tracking-wider text-[var(--cipher-warning)]">
              Demo / Advisory Only
            </span>
          ) : null}
          {confidenceLabel ? (
            <span className="text-xs text-[var(--cipher-text-secondary)]">
              {confidenceLabel}
            </span>
          ) : null}
        </div>
      </div>
      <p className="mt-2 text-sm text-[var(--cipher-text-primary)]">{suggestion}</p>
      <p className="mt-1 text-xs text-[var(--cipher-text-secondary)]">
        <span className="font-semibold text-[var(--cipher-text-primary)]">
          Explanation:{' '}
        </span>
        {rationale}
      </p>
      <div className="mt-3 flex flex-wrap items-center justify-between gap-2 border-t border-[var(--cipher-border)] pt-2.5">
        <span className="text-[11px] text-[var(--cipher-text-secondary)]">
          Human officer authorization required — no autonomous action taken.
        </span>
        {onAccept || onDismiss ? (
          <div className="flex items-center gap-2">
            {onDismiss ? (
              <Button variant="ghost" size="sm" onClick={onDismiss}>
                Dismiss
              </Button>
            ) : null}
            {onAccept ? (
              <Button variant="secondary" size="sm" onClick={onAccept}>
                Review &amp; Apply
              </Button>
            ) : null}
          </div>
        ) : null}
      </div>
    </article>
  );
}

/* === AuditEventCard === */
export interface AuditEventCardProps {
  action: string;
  actor: string;
  timestamp: string;
  decision: 'ALLOW' | 'DENY';
  previousValue?: string;
  updatedValue?: string;
  reason?: string;
  className?: string;
}

export function AuditEventCard({
  action,
  actor,
  timestamp,
  decision,
  previousValue,
  updatedValue,
  reason,
  className,
}: AuditEventCardProps) {
  return (
    <article
      className={cn(
        'rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-border)] bg-[var(--cipher-bg)] p-3 text-xs',
        className,
      )}
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <span className="font-mono font-semibold text-[var(--cipher-text-primary)]">
          {action}
        </span>
        <span
          className={cn(
            'rounded-[var(--cipher-radius-xs)] border px-1.5 py-0.5 text-[10px] font-semibold uppercase',
            decision === 'ALLOW'
              ? 'border-[var(--cipher-success)]/40 bg-[var(--cipher-success-subtle)] text-[var(--cipher-success)]'
              : 'border-[var(--cipher-critical)]/45 bg-[var(--cipher-critical-subtle)] text-[var(--cipher-critical)]',
          )}
        >
          {decision}
        </span>
      </div>
      <div className="mt-1 flex flex-wrap justify-between gap-2 text-[var(--cipher-text-secondary)]">
        <span>Actor: {actor}</span>
        <time className="tabular-nums">{timestamp}</time>
      </div>
      {previousValue !== undefined || updatedValue !== undefined ? (
        <div className="mt-2 grid grid-cols-1 gap-1 rounded-[var(--cipher-radius-xs)] border border-[var(--cipher-border)] bg-[var(--cipher-surface)] p-2 sm:grid-cols-2">
          <div>
            <span className="text-[10px] uppercase text-[var(--cipher-text-secondary)]">
              Previous:{' '}
            </span>
            <span className="font-mono text-[var(--cipher-text-primary)]">
              {previousValue ?? '—'}
            </span>
          </div>
          <div>
            <span className="text-[10px] uppercase text-[var(--cipher-text-secondary)]">
              Updated:{' '}
            </span>
            <span className="font-mono text-[var(--cipher-text-primary)]">
              {updatedValue ?? '—'}
            </span>
          </div>
        </div>
      ) : null}
      {reason ? (
        <p className="mt-1.5 text-[var(--cipher-text-secondary)]">
          <span className="font-semibold text-[var(--cipher-text-primary)]">
            Reason:{' '}
          </span>
          {reason}
        </p>
      ) : null}
    </article>
  );
}
