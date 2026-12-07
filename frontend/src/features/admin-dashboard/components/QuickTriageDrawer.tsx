import { useEffect, useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { ArrowUpRight, Info, MapPin, Phone, X } from 'lucide-react';
import { Link } from 'react-router-dom';
import {
  ApiClientError,
  cipherQueryKeys,
  fetchGrievanceDetail,
  fetchGrievanceTimeline,
} from '@/shared/api';
import { useAuthSession } from '@/shared/auth';
import {
  ErrorState,
  LoadingSkeleton,
  UnavailableState,
} from '@/shared/components/feedback';
import {
  AssignmentIndicator,
  CaseReference,
  DomainBadge,
  EmergencyIndicator,
  SLAIndicator,
  StatusBadge,
  TimelineItem,
} from '@/shared/components/grievance';
import { Button, IconButton } from '@/shared/components/ui';
import { formatShortTimestamp, formatSlaHours } from '../utils/adminQueueHelpers';
import { AdminPriorityBadge } from './AdminPriorityBadge';
import { QuickTriageActions } from './QuickTriageActions';

export interface QuickTriageDrawerProps {
  grievanceId: string | null;
  returnTo: string;
  onClose: () => void;
}

export function QuickTriageDrawer({
  grievanceId,
  returnTo,
  onClose,
}: QuickTriageDrawerProps) {
  const { refreshSession } = useAuthSession();
  const [escalateDialogOpen, setEscalateDialogOpen] = useState(false);

  const detailQuery = useQuery({
    queryKey: cipherQueryKeys.grievanceDetail(grievanceId ?? ''),
    queryFn: ({ signal }) => fetchGrievanceDetail(grievanceId ?? '', signal),
    enabled: Boolean(grievanceId),
  });

  const timelineQuery = useQuery({
    queryKey: cipherQueryKeys.grievanceTimeline(grievanceId ?? ''),
    queryFn: ({ signal }) => fetchGrievanceTimeline(grievanceId ?? '', signal),
    enabled: Boolean(grievanceId),
  });

  useEffect(() => {
    const err = detailQuery.error ?? timelineQuery.error;
    if (err instanceof ApiClientError && err.status === 401) {
      void refreshSession();
    }
  }, [detailQuery.error, refreshSession, timelineQuery.error]);

  useEffect(() => {
    if (!grievanceId) return;
    function handleKeyDown(event: KeyboardEvent) {
      if (event.key === 'Escape' && !escalateDialogOpen) {
        onClose();
      }
    }
    window.addEventListener('keydown', handleKeyDown);
    return () => {
      window.removeEventListener('keydown', handleKeyDown);
    };
  }, [escalateDialogOpen, grievanceId, onClose]);

  if (!grievanceId) {
    return null;
  }

  const detail = detailQuery.data;
  const rawEvents = timelineQuery.data?.events ?? detail?.recent_timeline ?? [];
  const timelinePreview = [...rawEvents]
    .sort((a, b) => new Date(b.created_at).getTime() - new Date(a.created_at).getTime())
    .slice(0, 5);

  function renderDrawerBody() {
    if (detailQuery.isPending) {
      return (
        <div className="space-y-4">
          <LoadingSkeleton lines={4} label="Loading grievance detail" />
          <LoadingSkeleton lines={5} label="Loading grievance timeline" />
        </div>
      );
    }

    if (detailQuery.error instanceof ApiClientError) {
      const err = detailQuery.error;
      if (err.status === 404) {
        return (
          <UnavailableState
            title="Case Not Found or Restricted"
            badgeText="404 Not Found"
            reason="This case ID does not exist in your authorized workspace or is protected inside a restricted cell."
          />
        );
      }
      return (
        <ErrorState
          title="Unable to Load Case Detail"
          description={err.message}
          onRetry={() => {
            void detailQuery.refetch();
            void timelineQuery.refetch();
          }}
        />
      );
    }

    if (detailQuery.error) {
      return (
        <ErrorState
          title="Unable to Load Case Detail"
          description="Unexpected error while fetching case intelligence."
          onRetry={() => {
            void detailQuery.refetch();
            void timelineQuery.refetch();
          }}
        />
      );
    }

    if (!detail) {
      return null;
    }

    return (
      <div className="space-y-5">
        <section aria-label="Case status and summary" className="space-y-3">
          <div className="flex flex-wrap items-center gap-1.5">
            {detail.is_emergency ? <EmergencyIndicator active label="Emergency" /> : null}
            {detail.is_restricted ? (
              <span className="rounded-[var(--cipher-radius-xs)] border border-[var(--cipher-critical)]/45 bg-[var(--cipher-critical-subtle)] px-1.5 py-0.5 text-[10px] font-semibold uppercase text-[var(--cipher-critical)]">
                Restricted
              </span>
            ) : null}
            <DomainBadge domain={detail.domain_id} />
            <AdminPriorityBadge priority={detail.priority} />
            <StatusBadge status={detail.status} compact />
            <SLAIndicator
              state={detail.sla_state}
              remainingLabel={formatSlaHours(
                detail.sla_remaining_hours,
                detail.sla_state,
              )}
            />
          </div>

          <div>
            <h3 className="text-base font-semibold leading-snug text-[var(--cipher-text-primary)]">
              {detail.title}
            </h3>
            <p className="mt-1 text-xs text-[var(--cipher-text-secondary)]">
              {detail.category_label} · {detail.jurisdiction_label} (
              {detail.jurisdiction_id})
            </p>
          </div>

          <div className="rounded-[var(--cipher-radius-md)] border border-[var(--cipher-border)] bg-[var(--cipher-bg)] p-3 text-xs leading-relaxed text-[var(--cipher-text-primary)]">
            {detail.summary}
          </div>

          <div className="grid gap-2 rounded-[var(--cipher-radius-md)] border border-[var(--cipher-border)] bg-[var(--cipher-surface-elevated)]/50 p-3 text-xs sm:grid-cols-2">
            <div className="flex items-start gap-2">
              <Phone
                className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[var(--cipher-text-secondary)]"
                aria-hidden="true"
              />
              <div>
                <p className="text-[11px] font-semibold uppercase tracking-wider text-[var(--cipher-text-secondary)]">
                  Complainant (Masked)
                </p>
                <p className="mt-0.5 text-[var(--cipher-text-primary)]">
                  {detail.citizen_contact_masked}
                </p>
              </div>
            </div>
            <div className="flex items-start gap-2">
              <MapPin
                className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[var(--cipher-text-secondary)]"
                aria-hidden="true"
              />
              <div>
                <p className="text-[11px] font-semibold uppercase tracking-wider text-[var(--cipher-text-secondary)]">
                  Location &amp; Channel
                </p>
                <p className="mt-0.5 text-[var(--cipher-text-primary)]">
                  {detail.incident_location_label} · {detail.intake_channel}
                </p>
              </div>
            </div>
          </div>
        </section>

        <section
          aria-label="Current unit and officer assignment"
          className="space-y-2 rounded-[var(--cipher-radius-md)] border border-[var(--cipher-border)] bg-[var(--cipher-surface-elevated)]/40 p-3"
        >
          <p className="text-[11px] font-semibold uppercase tracking-wider text-[var(--cipher-text-secondary)]">
            Current Unit &amp; Officer Assignment
          </p>
          <AssignmentIndicator
            department={detail.department_id}
            officerName={detail.assigned_officer_name}
          />
          <p className="flex items-start gap-1.5 text-[11px] text-[var(--cipher-text-secondary)]">
            <Info className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
            <span>
              Unit and officer reassignment requires the upcoming administrator assignment
              API.
            </span>
          </p>
        </section>

        <QuickTriageActions
          key={detail.grievance_id}
          detail={detail}
          onRefreshCase={() => {
            void detailQuery.refetch();
            void timelineQuery.refetch();
          }}
          onEscalateDialogOpenChange={setEscalateDialogOpen}
        />

        <section aria-label="Recent case timeline" className="space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h3 className="text-xs font-semibold uppercase tracking-wider text-[var(--cipher-text-primary)]">
              Recent Timeline
            </h3>
            <Link
              to={`/dashboard/cases/${detail.grievance_id}`}
              state={{ returnTo }}
              className="text-xs font-medium text-[var(--cipher-accent)] hover:underline"
            >
              View full history in Case Intelligence
            </Link>
          </div>

          {timelineQuery.isPending && timelinePreview.length === 0 ? (
            <LoadingSkeleton lines={3} label="Loading timeline events" />
          ) : timelineQuery.error instanceof ApiClientError ? (
            <ErrorState
              title="Unable to Load Timeline"
              description={timelineQuery.error.message}
              onRetry={() => {
                void timelineQuery.refetch();
              }}
            />
          ) : timelinePreview.length === 0 ? (
            <p className="text-xs text-[var(--cipher-text-secondary)]">
              No timeline events recorded yet.
            </p>
          ) : (
            <ol className="space-y-0">
              {timelinePreview.map((evt, idx) => (
                <TimelineItem
                  key={evt.event_id}
                  title={evt.title}
                  timestamp={formatShortTimestamp(evt.created_at)}
                  actor={`${evt.actor_name} (${evt.actor_role})`}
                  detail={evt.description}
                  isLast={idx === timelinePreview.length - 1}
                />
              ))}
            </ol>
          )}
        </section>
      </div>
    );
  }

  return (
    <div className="fixed inset-0 z-[var(--cipher-z-popover)] flex justify-end">
      <div
        data-testid="quick-triage-backdrop"
        aria-hidden="true"
        className="fixed inset-0 bg-black/60"
        onClick={onClose}
      />

      <aside
        role="dialog"
        aria-modal="true"
        aria-labelledby="quick-triage-drawer-title"
        className="relative z-10 flex h-full w-full max-w-xl flex-col border-l border-[var(--cipher-border-strong)] bg-[var(--cipher-surface)] shadow-[var(--cipher-shadow-lg)]"
      >
        <header className="flex items-start justify-between gap-3 border-b border-[var(--cipher-border)] bg-[var(--cipher-surface-elevated)] px-5 py-4">
          <div className="min-w-0 space-y-1">
            <p className="text-[11px] font-semibold uppercase tracking-wider text-[var(--cipher-text-secondary)]">
              Quick Triage Inspector
            </p>
            <h2
              id="quick-triage-drawer-title"
              className="flex flex-wrap items-center gap-2 text-base font-semibold text-[var(--cipher-text-primary)]"
            >
              <CaseReference trackingCode={detail?.case_reference ?? grievanceId} />
            </h2>
          </div>
          <IconButton
            aria-label="Close Quick Triage drawer"
            icon={<X className="h-4 w-4" aria-hidden="true" />}
            onClick={onClose}
          />
        </header>

        <div className="flex-1 overflow-y-auto px-5 py-4">{renderDrawerBody()}</div>

        <footer className="flex flex-wrap items-center justify-between gap-2 border-t border-[var(--cipher-border)] bg-[var(--cipher-surface-elevated)] px-5 py-3">
          <Button type="button" variant="ghost" size="sm" onClick={onClose}>
            Close
          </Button>
          <Button variant="primary" size="sm" asChild>
            <Link to={`/dashboard/cases/${grievanceId}`} state={{ returnTo }}>
              Open Full Case
              <ArrowUpRight className="h-3.5 w-3.5" aria-hidden="true" />
            </Link>
          </Button>
        </footer>
      </aside>
    </div>
  );
}
