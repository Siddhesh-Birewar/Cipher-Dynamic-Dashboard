import { type SyntheticEvent, useState } from 'react';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { AlertTriangle, CheckCircle2, RefreshCw, ShieldAlert } from 'lucide-react';
import {
  ApiClientError,
  cipherQueryKeys,
  updateGrievanceStatus,
  type GrievanceDetail,
  type KnownGrievanceStatusApi,
} from '@/shared/api';
import { useAuthSession } from '@/shared/auth';
import {
  Button,
  ConfirmationDialog,
  Label,
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
  Textarea,
} from '@/shared/components/ui';
import {
  ALLOWED_STATUS_TRANSITIONS,
  formatStatusOptionLabel,
} from '../utils/adminQueueHelpers';

export interface QuickTriageActionsProps {
  detail: GrievanceDetail;
  onRefreshCase: () => void;
  onEscalateDialogOpenChange?: (open: boolean) => void;
}

export function QuickTriageActions({
  detail,
  onRefreshCase,
  onEscalateDialogOpenChange,
}: QuickTriageActionsProps) {
  const queryClient = useQueryClient();
  const { user, refreshSession } = useAuthSession();

  const [selectedStatus, setSelectedStatus] = useState<string>('');
  const [reason, setReason] = useState<string>('');
  const [escalateOpen, setEscalateOpen] = useState(false);
  const [escalateReason, setEscalateReason] = useState<string>('');
  const [mutationFeedback, setMutationFeedback] = useState<string | null>(null);
  const [mutationError, setMutationError] = useState<string | null>(null);
  const [isVersionConflict, setIsVersionConflict] = useState(false);

  const canMutate =
    Boolean(user?.permissions.can_update_status) &&
    !user?.roles.includes('ROLE_READONLY_AUDITOR') &&
    detail.can_current_user_mutate;

  const serverAllowedNext = detail.allowed_next_statuses ?? [];
  const allowedNext: string[] =
    serverAllowedNext.length > 0
      ? serverAllowedNext
      : [...(ALLOWED_STATUS_TRANSITIONS[detail.status] ?? [])];

  const effectiveSelectedStatus = allowedNext.includes(selectedStatus)
    ? selectedStatus
    : (allowedNext[0] ?? '');

  const canEscalate =
    canMutate &&
    Boolean(user?.permissions.can_escalate_cases) &&
    allowedNext.includes('ESCALATED');

  function setEscalateDialogState(open: boolean) {
    setEscalateOpen(open);
    onEscalateDialogOpenChange?.(open);
  }

  const statusMutation = useMutation({
    mutationFn: (input: {
      newStatus: KnownGrievanceStatusApi;
      transitionReason: string;
      expectedVersion: number;
    }) =>
      updateGrievanceStatus(detail.grievance_id, {
        new_status: input.newStatus,
        reason: input.transitionReason,
        expected_version: input.expectedVersion,
      }),
    onSuccess: (response) => {
      setIsVersionConflict(false);
      setMutationError(null);
      setMutationFeedback(
        `Status updated to ${formatStatusOptionLabel(response.grievance.status)} (Audit ${response.audit_event_id}).`,
      );
      setReason('');
      setEscalateReason('');
      queryClient.setQueryData(
        cipherQueryKeys.grievanceDetail(detail.grievance_id),
        response.grievance,
      );
      void queryClient.invalidateQueries({ queryKey: cipherQueryKeys.grievanceLists });
      void queryClient.invalidateQueries({ queryKey: cipherQueryKeys.overview });
      void queryClient.invalidateQueries({
        queryKey: cipherQueryKeys.grievanceDetail(detail.grievance_id),
      });
      void queryClient.invalidateQueries({
        queryKey: cipherQueryKeys.grievanceTimeline(detail.grievance_id),
      });
    },
    onError: (err) => {
      setMutationFeedback(null);
      if (err instanceof ApiClientError) {
        if (err.status === 401) {
          void refreshSession();
        }
        setIsVersionConflict(err.status === 409);
        setMutationError(err.message);
      } else {
        setIsVersionConflict(false);
        setMutationError('Unable to update grievance status.');
      }
    },
  });

  function handleStatusSubmit(event: SyntheticEvent) {
    event.preventDefault();
    if (!effectiveSelectedStatus) {
      return;
    }
    const trimmed = reason.trim();
    if (trimmed.length < 5) {
      setIsVersionConflict(false);
      setMutationFeedback(null);
      setMutationError('Please provide an officer reason of at least 5 characters.');
      return;
    }
    setIsVersionConflict(false);
    setMutationError(null);
    statusMutation.mutate({
      newStatus: effectiveSelectedStatus as KnownGrievanceStatusApi,
      transitionReason: trimmed,
      expectedVersion: detail.version,
    });
  }

  function handleEscalateConfirm() {
    const trimmed = escalateReason.trim();
    if (trimmed.length < 5) {
      setIsVersionConflict(false);
      setMutationFeedback(null);
      setMutationError('Escalation reason must contain at least 5 characters.');
      return;
    }
    setIsVersionConflict(false);
    setMutationError(null);
    statusMutation.mutate({
      newStatus: 'ESCALATED',
      transitionReason: trimmed,
      expectedVersion: detail.version,
    });
  }

  if (!canMutate) {
    return (
      <div className="space-y-1.5 rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-border)] bg-[var(--cipher-bg)] p-3 text-xs text-[var(--cipher-text-secondary)]">
        <div className="flex items-center gap-2 font-semibold text-[var(--cipher-text-primary)]">
          <ShieldAlert className="h-4 w-4 text-[var(--cipher-info)]" aria-hidden="true" />
          <span>Read-Only Inspection Mode</span>
        </div>
        <p>
          Your active role permits viewing this grievance record but cannot modify case
          status or trigger escalations.
        </p>
      </div>
    );
  }

  return (
    <div className="space-y-3 rounded-[var(--cipher-radius-md)] border border-[var(--cipher-border)] bg-[var(--cipher-bg)] p-3.5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h3 className="text-xs font-semibold uppercase tracking-wider text-[var(--cipher-text-primary)]">
            Quick Triage Actions
          </h3>
          <p className="text-[11px] text-[var(--cipher-text-secondary)]">
            Version {String(detail.version)} · Optimistic lock &amp; CSRF enforced
          </p>
        </div>

        {canEscalate ? (
          <Button
            type="button"
            variant="destructive"
            size="sm"
            disabled={statusMutation.isPending}
            onClick={() => {
              setMutationError(null);
              setEscalateDialogState(true);
            }}
          >
            <AlertTriangle className="h-3.5 w-3.5" aria-hidden="true" />
            Escalate Case
          </Button>
        ) : null}
      </div>

      {mutationFeedback ? (
        <div
          role="status"
          className="flex items-start gap-2 rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-success)]/45 bg-[var(--cipher-success-subtle)] px-3 py-2 text-xs text-[var(--cipher-success)]"
        >
          <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
          <span>{mutationFeedback}</span>
        </div>
      ) : null}

      {mutationError ? (
        <div
          role="alert"
          className="space-y-2 rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-critical)]/45 bg-[var(--cipher-critical-subtle)] px-3 py-2 text-xs text-[var(--cipher-critical)]"
        >
          <p>{mutationError}</p>
          {isVersionConflict ? (
            <Button
              type="button"
              variant="secondary"
              size="sm"
              onClick={() => {
                setIsVersionConflict(false);
                setMutationError(null);
                onRefreshCase();
              }}
            >
              <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
              Refresh Case
            </Button>
          ) : null}
        </div>
      ) : null}

      {allowedNext.length === 0 ? (
        <p className="text-xs text-[var(--cipher-text-secondary)]">
          No further status transitions are permitted from {detail.status}.
        </p>
      ) : (
        <form onSubmit={handleStatusSubmit} className="space-y-3">
          <div className="space-y-1.5">
            <Label htmlFor="quick-triage-next-status">Next Status</Label>
            <Select
              value={effectiveSelectedStatus}
              onValueChange={setSelectedStatus}
              disabled={statusMutation.isPending}
            >
              <SelectTrigger id="quick-triage-next-status" aria-label="Next Status">
                <SelectValue placeholder="Select next status" />
              </SelectTrigger>
              <SelectContent>
                {allowedNext.map((statusCode) => (
                  <SelectItem key={statusCode} value={statusCode}>
                    {formatStatusOptionLabel(statusCode)} ({statusCode})
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>

          <div className="space-y-1.5">
            <Label htmlFor="quick-triage-reason">Transition Reason (min 5 chars)</Label>
            <Textarea
              id="quick-triage-reason"
              value={reason}
              onChange={(event) => {
                setReason(event.target.value);
              }}
              placeholder="Document triage decision or justification..."
              minLength={5}
              maxLength={500}
              required
              disabled={statusMutation.isPending}
              className="min-h-[72px]"
            />
          </div>

          <div className="flex justify-end">
            <Button
              type="submit"
              variant="primary"
              size="sm"
              disabled={statusMutation.isPending}
            >
              {statusMutation.isPending ? 'Updating...' : 'Update Status'}
            </Button>
          </div>
        </form>
      )}

      <ConfirmationDialog
        open={escalateOpen}
        onOpenChange={setEscalateDialogState}
        title="Confirm Case Escalation"
        description={`Escalate ${detail.case_reference} from ${detail.status} to ESCALATED? Provide an audit justification below.`}
        confirmLabel="Confirm Escalation"
        destructive
        onConfirm={handleEscalateConfirm}
      >
        <div className="space-y-1.5">
          <Label htmlFor="quick-triage-escalate-reason">
            Escalation Reason (min 5 characters)
          </Label>
          <Textarea
            id="quick-triage-escalate-reason"
            value={escalateReason}
            onChange={(event) => {
              setEscalateReason(event.target.value);
            }}
            placeholder="State urgency or supervisory escalation reason..."
            minLength={5}
            maxLength={500}
            className="min-h-[76px]"
          />
        </div>
      </ConfirmationDialog>
    </div>
  );
}
