import { type SyntheticEvent } from 'react';
import { CheckCircle2, ShieldAlert } from 'lucide-react';
import type { GrievanceDetail } from '@/shared/api';
import { InformationCard } from '@/shared/components/data-display';
import { UnavailableState } from '@/shared/components/feedback';
import {
  Button,
  Label,
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
  Textarea,
} from '@/shared/components/ui';

export interface CaseActionsPanelProps {
  detail: GrievanceDetail;
  effectiveSelectedStatus: string;
  onSelectStatus: (status: string) => void;
  reason: string;
  onChangeReason: (reason: string) => void;
  isSubmitting: boolean;
  mutationFeedback: string | null;
  mutationError: string | null;
  onSubmit: (event: SyntheticEvent) => void;
}

export function CaseActionsPanel({
  detail,
  effectiveSelectedStatus,
  onSelectStatus,
  reason,
  onChangeReason,
  isSubmitting,
  mutationFeedback,
  mutationError,
  onSubmit,
}: CaseActionsPanelProps) {
  const allowedNext = detail.allowed_next_statuses ?? [];

  return (
    <InformationCard
      title="Authorized Workflow Status Transition"
      description="Protected by server RBAC+ABAC policy, optimistic version checks, and X-CSRF-Token verification. Escalation, manual priority overrides, and assignment modals arrive in B07."
    >
      {!detail.can_current_user_mutate ? (
        <div className="space-y-2 rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-border)] bg-[var(--cipher-bg)] p-3 text-xs text-[var(--cipher-text-secondary)]">
          <div className="flex items-center gap-2 font-semibold text-[var(--cipher-text-primary)]">
            <ShieldAlert
              className="h-4 w-4 text-[var(--cipher-info)]"
              aria-hidden="true"
            />
            Read-Only Inspection Mode
          </div>
          <p>
            Your active role permits viewing this grievance record but cannot modify
            grievance status or trigger workflow mutations.
          </p>
        </div>
      ) : allowedNext.length === 0 ? (
        <UnavailableState
          title="No Further Status Transitions Available"
          badgeText={detail.status}
          reason="No valid next workflow states are configured from the current status."
        />
      ) : (
        <form onSubmit={onSubmit} className="space-y-3">
          {mutationFeedback ? (
            <div
              role="status"
              className="flex items-center gap-2 rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-success)]/45 bg-[var(--cipher-success-subtle)] p-2.5 text-xs font-medium text-[var(--cipher-success)]"
            >
              <CheckCircle2 className="h-4 w-4 shrink-0" aria-hidden="true" />
              <span>{mutationFeedback}</span>
            </div>
          ) : null}

          {mutationError ? (
            <div
              role="alert"
              className="rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-critical)]/45 bg-[var(--cipher-critical-subtle)] p-2.5 text-xs font-medium text-[var(--cipher-critical)]"
            >
              {mutationError}
            </div>
          ) : null}

          <div className="space-y-1.5">
            <Label htmlFor="next-status-select">Next Workflow Status</Label>
            <Select value={effectiveSelectedStatus} onValueChange={onSelectStatus}>
              <SelectTrigger id="next-status-select" aria-label="Next Workflow Status">
                <SelectValue placeholder="Select next status" />
              </SelectTrigger>
              <SelectContent>
                {allowedNext.map((statusOption) => (
                  <SelectItem key={statusOption} value={statusOption}>
                    {statusOption}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>

          <div className="space-y-1.5">
            <Label htmlFor="transition-reason">Officer Justification (min 5 chars)</Label>
            <Textarea
              id="transition-reason"
              value={reason}
              onChange={(e) => {
                onChangeReason(e.target.value);
              }}
              placeholder="Enter verified officer rationale for audit log..."
            />
          </div>

          <Button
            type="submit"
            size="sm"
            disabled={isSubmitting || !effectiveSelectedStatus}
          >
            {isSubmitting ? 'Updating Status...' : 'Update Case Status'}
          </Button>
        </form>
      )}
    </InformationCard>
  );
}
