import {
  AlertCircle,
  CheckCircle2,
  ClipboardCheck,
  Eye,
  FileCheck2,
  FilePlus2,
} from 'lucide-react';
import type {
  CaseWorkflowWorkspaceApiResponse,
  GrievanceDetail,
  ResolutionProposalDecisionApi,
} from '@/shared/api';
import {
  resolveAdministratorName,
  useAdminNameOverrides,
} from '@/shared/auth/administratorAliases';
import { EditorialSection } from '@/shared/components/editorial';
import { Button } from '@/shared/components/ui';
import { computeResolutionReadiness, formatHumanLabel } from './CaseWorkflowHelpers';

export interface CaseResolutionSectionProps {
  workflow: CaseWorkflowWorkspaceApiResponse;
  detail?: GrievanceDetail;
  isMutating: boolean;
  onOpenDrawer: (mode: 'list' | 'propose' | 'review' | 'outcome') => void;
  onDecideProposal?: (
    proposalId: string,
    decision: ResolutionProposalDecisionApi['decision'],
    recordVersion: number,
  ) => void;
  onOpenManageStatus?: () => void;
}

export function CaseResolutionSection({
  workflow,
  detail,
  isMutating,
  onOpenDrawer,
  onDecideProposal,
  onOpenManageStatus,
}: CaseResolutionSectionProps) {
  useAdminNameOverrides();
  const canMutate = workflow.can_mutate_workflow;
  const canSupervise = workflow.can_approve_checkpoints_and_resolutions;
  const proposals = workflow.resolution_proposals ?? [];
  const readiness = computeResolutionReadiness(workflow);

  const pendingProposals = proposals.filter((p) => p.status === 'PROPOSED');
  const approvedProposals = proposals.filter((p) => p.status === 'APPROVED');
  const rejectedProposals = proposals.filter((p) => p.status === 'REJECTED');

  const latestPending = pendingProposals[0] ?? null;
  const latestApproved = approvedProposals[0] ?? null;
  const latestRejected = rejectedProposals[0] ?? null;

  const isResolvedOrClosed = detail?.status === 'RESOLVED' || detail?.status === 'CLOSED';
  const canReviewClosure = Boolean(
    detail?.status === 'RESOLVED' &&
    detail.can_current_user_mutate &&
    onOpenManageStatus &&
    (detail.allowed_next_statuses?.includes('CLOSED') ||
      detail.allowed_next_statuses?.includes('REOPENED')),
  );

  const sectionStatusLabel =
    readiness.pendingCount > 0
      ? `${String(readiness.pendingCount)} pending supervisory review`
      : readiness.approvedCount > 0
        ? `${String(readiness.approvedCount)} accepted`
        : readiness.rejectedCount > 0
          ? `${String(readiness.rejectedCount)} returned for revision`
          : 'No proposals recorded';

  return (
    <EditorialSection
      title="Case resolution"
      description={`${String(readiness.totalProposals)} proposal${
        readiness.totalProposals === 1 ? '' : 's'
      } recorded · ${sectionStatusLabel}`}
      actions={
        readiness.pendingCount > 0 && canSupervise && onDecideProposal ? (
          <Button
            size="sm"
            variant="primary"
            onClick={() => {
              onOpenDrawer('review');
            }}
          >
            <ClipboardCheck className="h-3.5 w-3.5" aria-hidden="true" />
            Review resolution
          </Button>
        ) : null
      }
    >
      <div className="space-y-4" data-testid="case-resolution-section">
        <div className="flex flex-wrap items-center gap-x-5 gap-y-1.5 text-xs text-[var(--cipher-text-secondary)]">
          <span>
            Pending review:{' '}
            <strong className="font-semibold text-[var(--cipher-text-primary)]">
              {String(readiness.pendingCount)}
            </strong>
          </span>
          <span>
            Accepted:{' '}
            <strong className="font-semibold text-[var(--cipher-text-primary)]">
              {String(readiness.approvedCount)}
            </strong>
          </span>
          <span>
            Returned:{' '}
            <strong className="font-semibold text-[var(--cipher-text-primary)]">
              {String(readiness.rejectedCount)}
            </strong>
          </span>
          <span>
            Investigation readiness:{' '}
            <strong className="font-semibold text-[var(--cipher-text-primary)]">
              {readiness.requirementsSatisfied
                ? 'Prerequisites satisfied'
                : `${String(readiness.remainingRequiredTasksCount)} required task${
                    readiness.remainingRequiredTasksCount === 1 ? '' : 's'
                  }, ${String(readiness.unapprovedCheckpointsCount)} checkpoint${
                    readiness.unapprovedCheckpointsCount === 1 ? '' : 's'
                  } outstanding`}
            </strong>
          </span>
        </div>

        {!readiness.requirementsSatisfied ? (
          <div className="flex items-start gap-2.5 rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-editorial-line)] bg-[var(--cipher-bg)] px-3.5 py-2.5 text-xs text-[var(--cipher-text-secondary)]">
            <AlertCircle
              className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[var(--cipher-brass-link)]"
              aria-hidden="true"
            />
            <p>
              Investigation prerequisites remain incomplete (
              {String(readiness.remainingRequiredTasksCount)} required task
              {readiness.remainingRequiredTasksCount === 1 ? '' : 's'}
              {readiness.unapprovedCheckpointsCount > 0
                ? `, ${String(readiness.unapprovedCheckpointsCount)} supervisory checkpoint${
                    readiness.unapprovedCheckpointsCount === 1 ? '' : 's'
                  }`
                : ''}
              ). Complete remaining stages or record an authorized exceptional resolution
              proposal with supporting findings.
            </p>
          </div>
        ) : null}

        {latestPending ? (
          <div className="rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-notice-border)] bg-[var(--cipher-notice-bg)] px-4 py-3 text-xs">
            <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
              <div className="min-w-0 space-y-1">
                <p className="font-semibold text-[var(--cipher-notice-text)]">
                  Pending supervisory review ·{' '}
                  {formatHumanLabel(latestPending.outcome_category)}
                </p>
                <p className="text-sm font-medium text-[var(--cipher-text-primary)]">
                  {latestPending.findings_summary}
                </p>
                <p className="text-[var(--cipher-text-secondary)]">
                  Action taken: {latestPending.action_taken} · Proposed by{' '}
                  {resolveAdministratorName(latestPending.proposed_by_name, {
                    actorId: latestPending.proposed_by_actor_id,
                  })}
                  {(latestPending.evidence_ids?.length ?? 0) > 0
                    ? ` · ${String(latestPending.evidence_ids?.length ?? 0)} evidence reference${
                        (latestPending.evidence_ids?.length ?? 0) === 1 ? '' : 's'
                      }`
                    : ''}
                </p>
              </div>
              {canSupervise && onDecideProposal ? (
                <div className="flex shrink-0 flex-wrap gap-1.5">
                  <Button
                    size="sm"
                    variant="primary"
                    disabled={isMutating}
                    onClick={() => {
                      onDecideProposal(
                        latestPending.proposal_id,
                        'APPROVED',
                        latestPending.record_version,
                      );
                    }}
                  >
                    Approve resolution
                  </Button>
                  <Button
                    size="sm"
                    variant="outline"
                    disabled={isMutating}
                    onClick={() => {
                      onDecideProposal(
                        latestPending.proposal_id,
                        'REJECTED',
                        latestPending.record_version,
                      );
                    }}
                  >
                    Return
                  </Button>
                </div>
              ) : null}
            </div>
          </div>
        ) : null}

        {latestApproved ? (
          <div className="rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-success-border)] bg-[var(--cipher-success-bg)] px-4 py-3 text-xs">
            <div className="flex items-start gap-2">
              <CheckCircle2
                className="mt-0.5 h-4 w-4 shrink-0 text-[var(--cipher-success)]"
                aria-hidden="true"
              />
              <div className="min-w-0 space-y-1">
                <p className="font-semibold text-[var(--cipher-success)]">
                  Accepted resolution outcome ·{' '}
                  {formatHumanLabel(latestApproved.outcome_category)}
                </p>
                <p className="text-sm font-medium text-[var(--cipher-text-primary)]">
                  {latestApproved.findings_summary}
                </p>
                <p className="text-[var(--cipher-text-secondary)]">
                  Action taken: {latestApproved.action_taken}
                  {latestApproved.reviewed_by_name
                    ? ` · Approved by ${resolveAdministratorName(
                        latestApproved.reviewed_by_name,
                        { actorId: latestApproved.reviewed_by_actor_id },
                      )}`
                    : ''}
                </p>
                {latestApproved.review_note ? (
                  <p className="text-[var(--cipher-text-muted)]">
                    Review note: {latestApproved.review_note}
                  </p>
                ) : null}
              </div>
            </div>
          </div>
        ) : null}

        {!latestPending && !latestApproved && latestRejected ? (
          <div className="rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-editorial-line)] bg-[var(--cipher-bg)] px-4 py-3 text-xs">
            <p className="font-semibold text-[var(--cipher-text-primary)]">
              Returned proposal · {formatHumanLabel(latestRejected.outcome_category)}
            </p>
            <p className="mt-1 text-[var(--cipher-text-secondary)]">
              {latestRejected.review_note
                ? `Supervisory feedback: ${latestRejected.review_note}`
                : latestRejected.findings_summary}
            </p>
          </div>
        ) : null}

        <div className="flex flex-wrap items-center gap-2 border-t border-[var(--cipher-editorial-line)] pt-3">
          {readiness.totalProposals > 0 ? (
            <Button
              size="sm"
              variant="outline"
              onClick={() => {
                onOpenDrawer('list');
              }}
            >
              <FileCheck2 className="h-3.5 w-3.5" aria-hidden="true" />
              Open resolution proposals ({String(readiness.totalProposals)})
            </Button>
          ) : null}

          {canMutate ? (
            <Button
              size="sm"
              variant={readiness.totalProposals === 0 ? 'primary' : 'outline'}
              onClick={() => {
                onOpenDrawer('propose');
              }}
            >
              <FilePlus2 className="h-3.5 w-3.5" aria-hidden="true" />
              Propose resolution
            </Button>
          ) : null}

          {readiness.approvedCount > 0 || isResolvedOrClosed ? (
            <Button
              size="sm"
              variant="outline"
              onClick={() => {
                onOpenDrawer('outcome');
              }}
            >
              <Eye className="h-3.5 w-3.5" aria-hidden="true" />
              View resolution outcome
            </Button>
          ) : null}

          {canReviewClosure && onOpenManageStatus ? (
            <Button size="sm" variant="primary" onClick={onOpenManageStatus}>
              Review closure
            </Button>
          ) : null}
        </div>
      </div>
    </EditorialSection>
  );
}
