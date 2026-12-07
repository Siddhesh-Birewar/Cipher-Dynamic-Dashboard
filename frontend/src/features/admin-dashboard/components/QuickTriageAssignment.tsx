import { type SyntheticEvent, useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { CheckCircle2, RefreshCw, ShieldAlert, UserCheck } from 'lucide-react';
import { ApiClientError, cipherQueryKeys, type GrievanceDetail } from '@/shared/api';
import { useAuthSession } from '@/shared/auth';
import { ErrorState, LoadingSkeleton } from '@/shared/components/feedback';
import { AssignmentIndicator } from '@/shared/components/grievance';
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
import {
  adminQueryKeys,
  listEligibleOfficers,
  updateGrievanceAssignment,
} from '../api/adminApi';

const UNASSIGN_SENTINEL = '__UNASSIGN__';

export interface QuickTriageAssignmentProps {
  detail: GrievanceDetail;
  onRefreshCase: () => void;
}

export function QuickTriageAssignment({
  detail,
  onRefreshCase,
}: QuickTriageAssignmentProps) {
  const queryClient = useQueryClient();
  const { user, refreshSession } = useAuthSession();

  const canAssign =
    Boolean(user?.permissions.can_assign_cases) &&
    !user?.roles.includes('ROLE_READONLY_AUDITOR');

  const [selectedTarget, setSelectedTarget] = useState<string>('');
  const [reason, setReason] = useState<string>('');
  const [feedback, setFeedback] = useState<string | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [isVersionConflict, setIsVersionConflict] = useState(false);

  const officersQuery = useQuery({
    queryKey: adminQueryKeys.eligibleOfficers(detail.grievance_id),
    queryFn: ({ signal }) => listEligibleOfficers(detail.grievance_id, signal),
    enabled: canAssign,
  });

  const officers = officersQuery.data?.officers ?? [];
  const validValues = new Set(officers.map((o) => o.officer_id));
  if (detail.assigned_officer_id !== null && detail.assigned_officer_id !== undefined) {
    validValues.add(UNASSIGN_SENTINEL);
  }

  const defaultSelection =
    detail.assigned_officer_id && validValues.has(detail.assigned_officer_id)
      ? detail.assigned_officer_id
      : (officers[0]?.officer_id ?? '');

  const effectiveSelection = validValues.has(selectedTarget)
    ? selectedTarget
    : defaultSelection;

  const assignMutation = useMutation({
    mutationFn: (input: {
      assignedOfficerId: string | null;
      assignReason: string;
      expectedVersion: number;
    }) =>
      updateGrievanceAssignment(detail.grievance_id, {
        assigned_officer_id: input.assignedOfficerId,
        reason: input.assignReason,
        expected_version: input.expectedVersion,
      }),
    onSuccess: (response) => {
      setIsVersionConflict(false);
      setErrorMessage(null);
      setReason('');
      setSelectedTarget('');
      setFeedback(
        response.grievance.assigned_officer_name
          ? `Assigned to ${response.grievance.assigned_officer_name} (Audit ${response.audit_event_id}).`
          : `Case unassigned (Audit ${response.audit_event_id}).`,
      );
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
      void queryClient.invalidateQueries({
        queryKey: adminQueryKeys.eligibleOfficersPrefix,
      });
    },
    onError: (err) => {
      setFeedback(null);
      if (err instanceof ApiClientError) {
        if (err.status === 401) {
          void refreshSession();
        }
        setIsVersionConflict(err.status === 409);
        setErrorMessage(err.message);
      } else {
        setIsVersionConflict(false);
        setErrorMessage('Unable to update officer assignment.');
      }
    },
  });

  function handleSubmit(event: SyntheticEvent) {
    event.preventDefault();
    if (!effectiveSelection) {
      return;
    }
    const trimmed = reason.trim();
    if (trimmed.length < 3) {
      setIsVersionConflict(false);
      setFeedback(null);
      setErrorMessage('Please provide an assignment reason of at least 3 characters.');
      return;
    }
    setIsVersionConflict(false);
    setErrorMessage(null);
    assignMutation.mutate({
      assignedOfficerId:
        effectiveSelection === UNASSIGN_SENTINEL ? null : effectiveSelection,
      assignReason: trimmed,
      expectedVersion: detail.version,
    });
  }

  return (
    <section
      aria-label="Officer Assignment"
      className="space-y-3 rounded-[var(--cipher-radius-md)] border border-[var(--cipher-border)] bg-[var(--cipher-surface-elevated)]/40 p-3.5"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="inline-flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-[var(--cipher-text-primary)]">
          <UserCheck
            className="h-3.5 w-3.5 text-[var(--cipher-info)]"
            aria-hidden="true"
          />
          <span>Officer Assignment</span>
        </p>
        <AssignmentIndicator
          department={detail.department_id}
          officerName={detail.assigned_officer_name}
        />
      </div>

      {!canAssign ? (
        <div className="flex items-start gap-2 rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-border)] bg-[var(--cipher-bg)] p-2.5 text-xs text-[var(--cipher-text-secondary)]">
          <ShieldAlert
            className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[var(--cipher-info)]"
            aria-hidden="true"
          />
          <span>
            Read-only assignment view: your active role does not permit officer
            reassignment.
          </span>
        </div>
      ) : officersQuery.isPending ? (
        <LoadingSkeleton lines={2} label="Loading eligible officers" />
      ) : officersQuery.error instanceof ApiClientError ? (
        <ErrorState
          title="Unable to Load Eligible Officers"
          description={officersQuery.error.message}
          onRetry={() => {
            void officersQuery.refetch();
          }}
        />
      ) : (
        <form onSubmit={handleSubmit} className="space-y-2.5">
          {feedback ? (
            <div
              role="status"
              className="flex items-start gap-2 rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-success)]/45 bg-[var(--cipher-success-subtle)] px-3 py-2 text-xs text-[var(--cipher-success)]"
            >
              <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
              <span>{feedback}</span>
            </div>
          ) : null}

          {errorMessage ? (
            <div
              role="alert"
              className="space-y-2 rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-critical)]/45 bg-[var(--cipher-critical-subtle)] px-3 py-2 text-xs text-[var(--cipher-critical)]"
            >
              <p>{errorMessage}</p>
              {isVersionConflict ? (
                <Button
                  type="button"
                  variant="secondary"
                  size="sm"
                  onClick={() => {
                    setIsVersionConflict(false);
                    setErrorMessage(null);
                    onRefreshCase();
                  }}
                >
                  <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
                  Refresh Case
                </Button>
              ) : null}
            </div>
          ) : null}

          <div className="space-y-1.5">
            <Label htmlFor="quick-triage-assign-officer">Assign Officer</Label>
            <Select
              value={effectiveSelection}
              onValueChange={setSelectedTarget}
              disabled={assignMutation.isPending || officers.length === 0}
            >
              <SelectTrigger id="quick-triage-assign-officer" aria-label="Assign Officer">
                <SelectValue placeholder="Select eligible officer" />
              </SelectTrigger>
              <SelectContent>
                {officers.map((officer) => (
                  <SelectItem key={officer.officer_id} value={officer.officer_id}>
                    {`${officer.display_name} (${officer.department_id}) · ${String(officer.open_case_count)} open (${String(officer.emergency_case_count)} emergency)`}
                  </SelectItem>
                ))}
                {detail.assigned_officer_id ? (
                  <SelectItem value={UNASSIGN_SENTINEL}>
                    Unassign Case (Clear Current Officer)
                  </SelectItem>
                ) : null}
              </SelectContent>
            </Select>
          </div>

          <div className="space-y-1.5">
            <Label htmlFor="quick-triage-assign-reason">
              Assignment Reason (min 3 chars)
            </Label>
            <Textarea
              id="quick-triage-assign-reason"
              value={reason}
              onChange={(event) => {
                setReason(event.target.value);
              }}
              placeholder="Document workload balancing or specialist routing reason..."
              minLength={3}
              maxLength={500}
              required
              disabled={assignMutation.isPending}
              className="min-h-[60px]"
            />
          </div>

          <div className="flex justify-end">
            <Button
              type="submit"
              variant="primary"
              size="sm"
              disabled={assignMutation.isPending || !effectiveSelection}
            >
              {assignMutation.isPending ? 'Saving...' : 'Save Assignment'}
            </Button>
          </div>
        </form>
      )}
    </section>
  );
}
