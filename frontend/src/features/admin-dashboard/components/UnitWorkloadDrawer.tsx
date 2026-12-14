import { useQuery } from '@tanstack/react-query';
import { ShieldCheck, Users } from 'lucide-react';
import { ApiClientError } from '@/shared/api';
import { resolveAdministratorName, useAdminNameOverrides } from '@/shared/auth';
import { EditorialDrawer, EditorialLine } from '@/shared/components/editorial';
import { ErrorState, LoadingSkeleton } from '@/shared/components/feedback';
import { formatDepartmentLabel } from '@/shared/utils/grievance-presentation';
import { adminQueryKeys, listEligibleOfficers } from '../api/adminApi';

export interface UnitWorkloadDrawerProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
}

export function UnitWorkloadDrawer({ open, onOpenChange }: UnitWorkloadDrawerProps) {
  useAdminNameOverrides();
  const officersQuery = useQuery({
    queryKey: adminQueryKeys.eligibleOfficers(),
    queryFn: ({ signal }) => listEligibleOfficers(undefined, signal),
    enabled: open,
  });

  const officers = officersQuery.data?.officers ?? [];

  return (
    <EditorialDrawer
      open={open}
      onOpenChange={onOpenChange}
      title="Department Officer Workload"
      description="Live open and emergency case allocation across scope-authorized officers."
    >
      {officersQuery.isPending ? (
        <LoadingSkeleton lines={5} label="Loading unit officer workloads" />
      ) : officersQuery.isError ? (
        <ErrorState
          title="Unable to Load Officer Workload"
          description={
            officersQuery.error instanceof ApiClientError
              ? officersQuery.error.message
              : 'Officer workload service unavailable.'
          }
          onRetry={() => {
            void officersQuery.refetch();
          }}
        />
      ) : officers.length === 0 ? (
        <p className="text-xs italic text-[var(--cipher-text-secondary)]">
          No eligible officers found in your current scope.
        </p>
      ) : (
        <div className="divide-y divide-[var(--cipher-editorial-line)]">
          {officers.map((officer) => (
            <div key={officer.officer_id} className="space-y-1.5 py-3 first:pt-0">
              <div className="flex items-center justify-between gap-2">
                <div className="flex min-w-0 items-center gap-2">
                  <Users
                    className="h-3.5 w-3.5 shrink-0 text-[var(--cipher-text-muted)]"
                    aria-hidden="true"
                  />
                  <span className="truncate text-sm font-semibold text-[var(--cipher-text-primary)]">
                    {resolveAdministratorName(officer.display_name, {
                      actorId: officer.officer_id,
                    })}
                  </span>
                </div>
                {officer.sensitive_clearance ? (
                  <span className="inline-flex items-center gap-1 rounded-[var(--cipher-radius-xs)] border border-[var(--cipher-success-border)] bg-[var(--cipher-success-bg)] px-1.5 py-0.5 text-[10px] font-medium text-[var(--cipher-success)]">
                    <ShieldCheck className="h-3 w-3" aria-hidden="true" />
                    Restricted Clearance
                  </span>
                ) : null}
              </div>
              <p className="text-xs text-[var(--cipher-text-secondary)]">
                {officer.role_label} · {formatDepartmentLabel(officer.department_id)}
              </p>
              <div className="grid grid-cols-2 gap-2 pt-0.5">
                <EditorialLine
                  label="Open cases"
                  value={String(officer.open_case_count)}
                />
                <EditorialLine
                  label="Emergency"
                  value={String(officer.emergency_case_count)}
                />
              </div>
            </div>
          ))}
        </div>
      )}
    </EditorialDrawer>
  );
}
