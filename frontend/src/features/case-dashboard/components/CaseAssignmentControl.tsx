import { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { CheckCircle2, UserPlus } from 'lucide-react';
import {
  adminQueryKeys,
  listEligibleOfficers,
  updateGrievanceAssignment,
} from '@/features/admin-dashboard/api/adminApi';
import { ApiClientError, cipherQueryKeys, type GrievanceDetail } from '@/shared/api';
import {
  resolveAdministratorName,
  useAdminNameOverrides,
  useAuthSession,
} from '@/shared/auth';
import { MutationErrorBanner } from '@/shared/components/editorial';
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
import { formatDepartmentLabel } from '@/shared/utils/grievance-presentation';

export interface CaseAssignmentControlProps {
  detail: GrievanceDetail;
  onAssigned?: () => void;
  compact?: boolean;
}

export function CaseAssignmentControl({
  detail,
  onAssigned,
  compact = false,
}: CaseAssignmentControlProps) {
  const queryClient = useQueryClient();
  const { user } = useAuthSession();
  useAdminNameOverrides();
  const canAssign = Boolean(user?.permissions.can_assign_cases);

  const [selectedOfficerId, setSelectedOfficerId] = useState<string>(
    detail.assigned_officer_id ?? '',
  );
  const [reason, setReason] = useState('');
  const [confirmOpen, setConfirmOpen] = useState(false);
  const [feedback, setFeedback] = useState<string | null>(null);
  const [localError, setLocalError] = useState<unknown>(null);

  const officersQuery = useQuery({
    queryKey: adminQueryKeys.eligibleOfficers(detail.grievance_id),
    queryFn: ({ signal }) => listEligibleOfficers(detail.grievance_id, signal),
    enabled: canAssign && Boolean(detail.grievance_id),
  });

  const assignMutation = useMutation({
    mutationFn: (payload: {
      assigned_officer_id: string;
      reason: string;
      expected_version: number;
    }) => updateGrievanceAssignment(detail.grievance_id, payload),
    onSuccess: (res) => {
      setLocalError(null);
      setReason('');
      setFeedback(
        `Assigned to ${
          resolveAdministratorName(res.grievance.assigned_officer_name, {
            actorId: res.grievance.assigned_officer_id,
          }) || selectedOfficerId
        }.`,
      );
      void queryClient.invalidateQueries({
        queryKey: cipherQueryKeys.grievanceDetail(detail.grievance_id),
      });
      void queryClient.invalidateQueries({ queryKey: ['grievances', 'list'] });
      void queryClient.invalidateQueries({ queryKey: cipherQueryKeys.overview });
      void queryClient.invalidateQueries({
        queryKey: cipherQueryKeys.grievanceWorkflow(detail.grievance_id),
      });
      if (onAssigned) onAssigned();
    },
    onError: (err) => {
      setFeedback(null);
      setLocalError(err);
    },
  });

  const officers = officersQuery.data?.officers ?? [];
  const chosenOfficer = officers.find((o) => o.officer_id === selectedOfficerId);

  if (!canAssign) {
    return (
      <div className="space-y-1 text-xs text-[var(--cipher-text-secondary)]">
        <p className="font-medium text-[var(--cipher-text-primary)]">
          {detail.assigned_officer_name
            ? resolveAdministratorName(detail.assigned_officer_name, {
                actorId: detail.assigned_officer_id,
              })
            : 'Unassigned'}
        </p>
        <p>{formatDepartmentLabel(detail.department_id)}</p>
        <p className="text-[11px] text-[var(--cipher-text-muted)]">
          Supervisory assignment permission is required to reassign this case.
        </p>
      </div>
    );
  }

  function handleRequestAssign() {
    if (!selectedOfficerId) {
      setLocalError(new Error('Select an eligible officer before assigning.'));
      return;
    }
    if (reason.trim().length < 5) {
      setLocalError(new Error('Enter an assignment rationale of at least 5 characters.'));
      return;
    }
    setLocalError(null);
    setConfirmOpen(true);
  }

  return (
    <div className={compact ? 'space-y-2.5' : 'space-y-3'}>
      {feedback ? (
        <div
          role="status"
          className="flex items-center gap-2 rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-success-border)] bg-[var(--cipher-success-bg)] px-3 py-2 text-xs font-medium text-[var(--cipher-success)]"
        >
          <CheckCircle2 className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
          <span>{feedback}</span>
        </div>
      ) : null}

      <MutationErrorBanner
        error={localError}
        onDismiss={() => {
          setLocalError(null);
        }}
        onReloadLatest={() => {
          void queryClient.invalidateQueries({
            queryKey: cipherQueryKeys.grievanceDetail(detail.grievance_id),
          });
          setLocalError(null);
        }}
      />

      {officersQuery.isError ? (
        <p className="text-xs text-[var(--cipher-critical-text)]">
          {officersQuery.error instanceof ApiClientError
            ? officersQuery.error.message
            : 'Unable to load eligible officers.'}
        </p>
      ) : null}

      <div className="space-y-1.5">
        <Label htmlFor={`case-assign-select-${detail.grievance_id}`}>
          Assign Investigating Officer
        </Label>
        <Select
          value={selectedOfficerId}
          onValueChange={(value) => {
            setSelectedOfficerId(value);
            setFeedback(null);
          }}
        >
          <SelectTrigger
            id={`case-assign-select-${detail.grievance_id}`}
            aria-label="Assign Investigating Officer"
          >
            <SelectValue placeholder="Choose eligible officer" />
          </SelectTrigger>
          <SelectContent>
            {officers.map((officer) => (
              <SelectItem key={officer.officer_id} value={officer.officer_id}>
                {resolveAdministratorName(officer.display_name, {
                  actorId: officer.officer_id,
                })}{' '}
                · {formatDepartmentLabel(officer.department_id)}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
      </div>

      <div className="space-y-1.5">
        <Label htmlFor={`case-assign-reason-${detail.grievance_id}`}>
          Assignment Rationale
        </Label>
        <Textarea
          id={`case-assign-reason-${detail.grievance_id}`}
          rows={2}
          value={reason}
          onChange={(e) => {
            setReason(e.target.value);
          }}
          placeholder="Document why this officer or unit is being assigned..."
        />
      </div>

      <Button
        size="sm"
        variant="primary"
        disabled={
          assignMutation.isPending ||
          officersQuery.isPending ||
          officers.length === 0 ||
          !selectedOfficerId
        }
        onClick={handleRequestAssign}
      >
        <UserPlus className="h-3.5 w-3.5" aria-hidden="true" />
        {assignMutation.isPending ? 'Assigning...' : 'Confirm Assignment'}
      </Button>

      <ConfirmationDialog
        open={confirmOpen}
        onOpenChange={setConfirmOpen}
        title="Confirm Officer Assignment"
        description={`Assign ${detail.case_reference} to ${
          chosenOfficer
            ? resolveAdministratorName(chosenOfficer.display_name, {
                actorId: chosenOfficer.officer_id,
              })
            : selectedOfficerId
        }? An audit and timeline event will be recorded.`}
        confirmLabel="Assign Officer"
        onConfirm={() => {
          setConfirmOpen(false);
          assignMutation.mutate({
            assigned_officer_id: selectedOfficerId,
            reason: reason.trim(),
            expected_version: detail.version,
          });
        }}
      />
    </div>
  );
}
