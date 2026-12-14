import { useMemo, useState } from 'react';
import { Mail, MessageSquarePlus, Settings2, ShieldCheck } from 'lucide-react';
import type {
  CaseAuditHistoryApiResponse,
  CaseCommunicationWorkspaceApiResponse,
  ConsolidatedTimelineApiResponse,
  CreateCommunicationMessageRequestApi,
  RetryDeliveryRequestApi,
  ReviewCitizenResponseRequestApi,
  UpdateContactPreferencesRequestApi,
} from '@/shared/api';
import { InformationCard } from '@/shared/components/data-display';
import {
  resolveAdministratorName,
  rewriteAdministratorText,
  useAdminNameOverrides,
} from '@/shared/auth/administratorAliases';
import { formatActorDisplay } from '@/shared/utils/grievance-presentation';
import {
  EditorialDrawer,
  EditorialNotice,
  EditorialSection,
} from '@/shared/components/editorial';
import { ErrorState, LoadingSkeleton } from '@/shared/components/feedback';
import { ContentGrid } from '@/shared/components/layout';
import { Button, Input, Label } from '@/shared/components/ui';
import {
  humanizeCommsChannel,
  humanizeCommsKind,
  humanizeCommsStatus,
} from '@/shared/utils/ds03-presentation';
import { formatCaseTimestamp } from './formatCaseDate';

export interface CaseCommunicationAuditPanelProps {
  caseReference: string;
  grievanceVersion: number;
  communications: CaseCommunicationWorkspaceApiResponse | null;
  communicationsLoading: boolean;
  communicationsError: string | null;
  onRetryCommunications: () => void;
  onUpdateContactPreferences?: (payload: UpdateContactPreferencesRequestApi) => void;
  onCreateMessage?: (payload: CreateCommunicationMessageRequestApi) => void;
  onRetryDelivery?: (messageId: string, payload: RetryDeliveryRequestApi) => void;
  onReviewResponse?: (
    messageId: string,
    payload: ReviewCitizenResponseRequestApi,
  ) => void;
  isMutating?: boolean;
  actionFeedback?: string | null;
  actionError?: string | null;
  timeline: ConsolidatedTimelineApiResponse | null;
  timelineLoading: boolean;
  timelineScope: 'OFFICER_INTERNAL' | 'CITIZEN_SAFE';
  timelineCategory: string | null;
  onChangeTimelineScope: (scope: 'OFFICER_INTERNAL' | 'CITIZEN_SAFE') => void;
  onChangeTimelineCategory: (category: string | null) => void;
  auditHistory: CaseAuditHistoryApiResponse | null;
  auditLoading: boolean;
  mode?: 'full' | 'communication';
}

function StatusChip({
  tone,
  children,
}: {
  tone: 'success' | 'info' | 'warning' | 'danger' | 'neutral';
  children: React.ReactNode;
}) {
  const toneClass =
    tone === 'success'
      ? 'border-[var(--cipher-status-success-border)] bg-[var(--cipher-status-success-bg)] text-[var(--cipher-status-success-text)]'
      : tone === 'danger'
        ? 'border-[var(--cipher-status-danger-border)] bg-[var(--cipher-status-danger-bg)] text-[var(--cipher-status-danger-text)]'
        : tone === 'warning'
          ? 'border-[var(--cipher-status-warning-border)] bg-[var(--cipher-status-warning-bg)] text-[var(--cipher-status-warning-text)]'
          : tone === 'info'
            ? 'border-[var(--cipher-status-info-border)] bg-[var(--cipher-status-info-bg)] text-[var(--cipher-status-info-text)]'
            : 'border-[var(--cipher-border)] bg-[var(--cipher-surface)] text-[var(--cipher-text-secondary)]';
  return (
    <span
      className={`inline-flex items-center rounded-[var(--cipher-radius-sm)] border px-1.5 py-0.5 font-mono text-[10px] font-semibold ${toneClass}`}
    >
      {children}
    </span>
  );
}

export function CaseAuditHistorySection({
  auditHistory,
  auditLoading,
}: {
  auditHistory: CaseAuditHistoryApiResponse | null;
  auditLoading: boolean;
}) {
  useAdminNameOverrides();
  const [auditDrawerOpen, setAuditDrawerOpen] = useState(false);
  const items = auditHistory?.items ?? [];
  const hasEntries = items.length > 0;
  const resolvedChainNote =
    hasEntries && auditHistory?.chain_note === 'No chained audit entries recorded yet.'
      ? `SHA-256 tamper-evident hash chain active (${String(auditHistory.total)} entries recorded).`
      : (auditHistory?.chain_note ??
        'Append-only tamper-evident audit ledger excluding tokens and raw PII.');
  const latestEntry = items[0] ?? items[items.length - 1] ?? null;

  return (
    <div className="space-y-3">
      {/* J06 & J07: Simple tamper-evident integrity strip + expandable hashes + drawer */}
      <div className="flex flex-col gap-3 rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-editorial-line)] bg-[var(--cipher-surface)] px-4 py-3 sm:flex-row sm:items-center sm:justify-between">
        <div className="space-y-1 text-xs">
          <div className="flex flex-wrap items-center gap-2">
            <ShieldCheck
              className={`h-4 w-4 shrink-0 ${
                auditHistory?.chain_verified
                  ? 'text-[var(--cipher-success)]'
                  : 'text-[var(--cipher-warning)]'
              }`}
              aria-hidden="true"
            />
            <span className="font-semibold text-[var(--cipher-text-primary)]">
              Tamper-evident SHA-256 audit ledger:{' '}
              {auditHistory
                ? auditHistory.chain_verified
                  ? 'Integrity verified'
                  : 'Verification check needed'
                : auditLoading
                  ? 'Loading…'
                  : 'Unavailable'}
            </span>
            {auditHistory ? (
              <span className="text-[var(--cipher-text-secondary)]">
                ({String(auditHistory.total)} entries)
              </span>
            ) : null}
          </div>
          <p className="text-[var(--cipher-text-secondary)]">{resolvedChainNote}</p>
        </div>

        <Button
          type="button"
          size="sm"
          variant="outline"
          onClick={() => {
            setAuditDrawerOpen(true);
          }}
        >
          Inspect audit history
        </Button>
      </div>

      {auditHistory ? (
        <details className="rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-editorial-line)] bg-[var(--cipher-bg)] px-3.5 py-2 text-xs">
          <summary className="cursor-pointer select-none font-medium text-[var(--cipher-text-secondary)] hover:text-[var(--cipher-text-primary)]">
            Integrity verification &amp; hash details
          </summary>
          <div className="mt-2 space-y-1 font-mono text-[11px] text-[var(--cipher-text-secondary)]">
            <p>
              Verification Status:{' '}
              <span>{auditHistory.chain_verified ? 'VERIFIED' : 'CHECK FAILED'}</span> ·
              Total Entries: {String(auditHistory.total)}
            </p>
            {latestEntry ? (
              <p className="break-all">
                Latest Entry #{String(latestEntry.sequence_number ?? '—')}:{' '}
                {latestEntry.entry_hash} (Prev: {latestEntry.prev_entry_hash})
              </p>
            ) : null}
          </div>
        </details>
      ) : null}

      <EditorialDrawer
        open={auditDrawerOpen}
        onOpenChange={setAuditDrawerOpen}
        title="Authorized Case Audit History"
        description="Chronological tamper-evident application ledger linked via SHA-256 hashes (not claimed immutable against database superuser manipulation)."
      >
        {auditLoading && !auditHistory ? (
          <LoadingSkeleton lines={5} label="Loading audit history" />
        ) : items.length === 0 ? (
          <p className="text-xs text-[var(--cipher-text-muted)]">
            No case-scoped audit entries recorded yet.
          </p>
        ) : (
          <div className="space-y-2.5">
            {items.map((entry) => (
              <div
                key={entry.audit_entry_id}
                className="rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-editorial-line)] bg-[var(--cipher-bg)] p-3"
              >
                <div className="flex flex-wrap items-center justify-between gap-1.5">
                  <div className="flex flex-wrap items-center gap-1.5">
                    <StatusChip tone={entry.outcome === 'SUCCESS' ? 'success' : 'danger'}>
                      {entry.event_type}
                    </StatusChip>
                    {entry.sequence_number !== null &&
                    entry.sequence_number !== undefined ? (
                      <span className="font-mono text-[10px] text-[var(--cipher-text-muted)]">
                        #{String(entry.sequence_number)}
                      </span>
                    ) : null}
                  </div>
                  <span className="text-[11px] text-[var(--cipher-text-muted)]">
                    {formatCaseTimestamp(entry.created_at).localDisplay}
                  </span>
                </div>
                <p className="mt-1 text-xs text-[var(--cipher-text-primary)]">
                  {rewriteAdministratorText(entry.reason)}
                </p>
                <p className="mt-1 text-[11px] text-[var(--cipher-text-muted)]">
                  Actor:{' '}
                  {entry.actor_id
                    ? formatActorDisplay(undefined, entry.actor_role, entry.actor_id)
                    : 'system'}{' '}
                  ({entry.actor_role})
                </p>
                <details className="mt-1.5 text-[11px] text-[var(--cipher-text-muted)]">
                  <summary className="cursor-pointer select-none hover:text-[var(--cipher-text-secondary)]">
                    Technical hash &amp; correlation
                  </summary>
                  <p className="mt-1 break-all font-mono">
                    Correlation: {entry.correlation_id} · Hash: {entry.entry_hash} · Prev:{' '}
                    {entry.prev_entry_hash}
                  </p>
                </details>
              </div>
            ))}
          </div>
        )}
      </EditorialDrawer>
    </div>
  );
}

export function CaseCommunicationAuditPanel({
  caseReference,
  grievanceVersion,
  communications,
  communicationsLoading,
  communicationsError,
  onRetryCommunications,
  onUpdateContactPreferences,
  onCreateMessage,
  onRetryDelivery,
  onReviewResponse,
  isMutating = false,
  actionFeedback = null,
  actionError = null,
  timeline,
  timelineLoading,
  timelineScope,
  timelineCategory,
  onChangeTimelineScope,
  onChangeTimelineCategory,
  auditHistory,
  auditLoading,
  mode = 'full',
}: CaseCommunicationAuditPanelProps) {
  useAdminNameOverrides();
  const [composeDrawerOpen, setComposeDrawerOpen] = useState(false);
  const [prefsDrawerOpen, setPrefsDrawerOpen] = useState(false);

  const [channel, setChannel] = useState<'INTERNAL_PORTAL' | 'EMAIL' | 'SMS'>(
    'INTERNAL_PORTAL',
  );
  const [language, setLanguage] = useState<'en' | 'hi' | 'mr'>('en');
  const [messageKind, setMessageKind] = useState<
    | 'OFFICER_REPLY'
    | 'STATUS_UPDATE'
    | 'INFO_REQUEST'
    | 'EVIDENCE_REQUEST'
    | 'RESOLUTION_NOTICE'
    | 'INTERNAL_DRAFT'
  >('OFFICER_REPLY');
  const [templateId, setTemplateId] = useState<string>('');
  const [subject, setSubject] = useState('');
  const [body, setBody] = useState('');
  const [saveAsDraft, setSaveAsDraft] = useState(false);

  const profilePref = communications?.contact_profile;
  const [prefLanguage, setPrefLanguage] = useState<'en' | 'hi' | 'mr'>('en');
  const [prefChannel, setPrefChannel] = useState<'INTERNAL_PORTAL' | 'EMAIL' | 'SMS'>(
    'INTERNAL_PORTAL',
  );
  const [prefAllowPortal, setPrefAllowPortal] = useState(true);
  const [prefAllowEmail, setPrefAllowEmail] = useState(true);
  const [prefAllowSms, setPrefAllowSms] = useState(true);
  const [prefReason, setPrefReason] = useState('');

  const chronologicalMessages = useMemo(() => {
    const list = [...(communications?.messages ?? [])];
    list.sort((a, b) => Date.parse(a.created_at) - Date.parse(b.created_at));
    return list;
  }, [communications?.messages]);

  if (communicationsLoading && !communications) {
    return <LoadingSkeleton lines={5} label="Loading citizen communication workspace" />;
  }

  if (communicationsError && !communications) {
    return (
      <ErrorState
        title="Unable to load citizen communication workspace"
        description={communicationsError}
        onRetry={onRetryCommunications}
      />
    );
  }

  if (!communications) {
    return null;
  }

  const profile = profilePref ?? communications.contact_profile;
  const canMutate = communications.can_mutate_communications;
  const providerStatuses = communications.provider_statuses ?? [];
  const messages = chronologicalMessages;
  const templates = communications.templates ?? [];
  const providerByChannel = new Map(providerStatuses.map((p) => [p.channel, p]));
  const selectedProvider = providerByChannel.get(channel);
  const pendingClarifications = messages.filter(
    (m) =>
      (m.direction === 'INBOUND_CITIZEN' && m.review_status === 'PENDING_REVIEW') ||
      m.message_kind === 'INFO_REQUEST' ||
      m.message_kind === 'EVIDENCE_REQUEST',
  );

  function openPreferencesDrawer() {
    setPrefLanguage(profile.preferred_language as 'en' | 'hi' | 'mr');
    setPrefChannel(profile.preferred_channel);
    setPrefAllowPortal(profile.allow_portal_messages);
    setPrefAllowEmail(profile.allow_email_messages);
    setPrefAllowSms(profile.allow_sms_messages);
    setPrefReason('');
    setPrefsDrawerOpen(true);
  }

  return (
    <div className="space-y-4" data-testid="case-communication-audit-workspace">
      {actionFeedback ? (
        <div
          role="status"
          className="rounded-[var(--cipher-radius-md)] border border-[var(--cipher-status-success-border)] bg-[var(--cipher-status-success-bg)] px-3 py-2 text-xs text-[var(--cipher-status-success-text)]"
        >
          <strong>Communication recorded:</strong> {actionFeedback}
        </div>
      ) : null}
      {actionError ? (
        <div
          role="alert"
          className="rounded-[var(--cipher-radius-md)] border border-[var(--cipher-status-danger-border)] bg-[var(--cipher-status-danger-bg)] px-3 py-2 text-xs text-[var(--cipher-status-danger-text)]"
        >
          <strong>Communication action failed:</strong> {actionError}
        </div>
      ) : null}

      {/* I01-I07: Conversation-first layout with compact channel strip and drawers */}
      <EditorialSection
        title={`Citizen communication (${String(messages.length)})`}
        description={`Contact: ${profile.display_name_authorized ?? `${profile.display_name_masked} (Masked)`} · ${profile.citizen_identifier} · Preferred: ${profile.preferred_language.toUpperCase()} (${humanizeCommsChannel(profile.preferred_channel)})`}
        actions={
          <div className="flex flex-wrap items-center gap-2">
            {communications.can_update_contact_preferences &&
            onUpdateContactPreferences ? (
              <Button
                type="button"
                size="sm"
                variant="outline"
                onClick={openPreferencesDrawer}
              >
                <Settings2 className="h-3.5 w-3.5" aria-hidden="true" />
                Contact preferences
              </Button>
            ) : null}
            {canMutate && onCreateMessage ? (
              <Button
                type="button"
                size="sm"
                variant="primary"
                onClick={() => {
                  setComposeDrawerOpen(true);
                }}
              >
                <MessageSquarePlus className="h-3.5 w-3.5" aria-hidden="true" />
                Compose message
              </Button>
            ) : null}
          </div>
        }
      >
        <div className="space-y-4">
          {profile.communication_restriction_note ? (
            <EditorialNotice tone="warning" title="Restricted communication policy">
              {profile.communication_restriction_note}
            </EditorialNotice>
          ) : null}

          {/* I02 & I03: Compact Channel Availability Strip + Channel Diagnostics Disclosure */}
          <div className="space-y-2 rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-editorial-line)] bg-[var(--cipher-bg)] px-3.5 py-2.5 text-xs">
            <div
              aria-label="Communication channel availability"
              className="flex flex-wrap items-center justify-between gap-2"
            >
              <div className="flex flex-wrap items-center gap-x-4 gap-y-1">
                {providerStatuses.map((prov) => {
                  const statusText = prov.available
                    ? prov.is_simulated
                      ? 'Simulated (Local)'
                      : 'Available'
                    : 'Unavailable';
                  const textTone = !prov.available
                    ? 'text-[var(--cipher-warning)]'
                    : prov.is_simulated
                      ? 'text-[var(--cipher-info)]'
                      : 'text-[var(--cipher-success)]';
                  return (
                    <span key={prov.channel} className="inline-flex items-center gap-1.5">
                      <span className="font-medium text-[var(--cipher-text-primary)]">
                        {humanizeCommsChannel(prov.channel)}:
                      </span>
                      <span className={`font-semibold ${textTone}`}>{statusText}</span>
                    </span>
                  );
                })}
              </div>
              {pendingClarifications.length > 0 ? (
                <span className="font-medium text-[var(--cipher-brass-link)]">
                  {String(pendingClarifications.length)} clarification item
                  {pendingClarifications.length === 1 ? '' : 's'}
                </span>
              ) : null}
            </div>

            <details className="border-t border-[var(--cipher-editorial-line)] pt-2">
              <summary className="cursor-pointer select-none font-medium text-[var(--cipher-text-secondary)] hover:text-[var(--cipher-text-primary)]">
                Channel diagnostics &amp; delivery limitations
              </summary>
              <div className="mt-2.5 space-y-2 text-[var(--cipher-text-secondary)]">
                <p>{communications.citizen_portal_dependency_notice}</p>
                <p>{communications.template_provenance_notice}</p>
                <div className="grid gap-2 sm:grid-cols-2">
                  <div>
                    <span className="font-semibold text-[var(--cipher-text-primary)]">
                      Verified Contact Modes:{' '}
                    </span>
                    Phone [{profile.phone_verification_status}] · Email [
                    {profile.email_verification_status}]
                  </div>
                </div>
                <ul className="space-y-1">
                  {providerStatuses.map((prov) => (
                    <li key={prov.channel}>
                      <span className="font-semibold text-[var(--cipher-text-primary)]">
                        {humanizeCommsChannel(prov.channel)} ({prov.provider_label}):
                      </span>{' '}
                      <span className="font-mono text-[11px]">
                        {prov.available
                          ? prov.is_simulated
                            ? 'SIMULATED'
                            : 'AVAILABLE'
                          : 'UNAVAILABLE'}
                      </span>{' '}
                      — {prov.reason}
                    </li>
                  ))}
                </ul>
              </div>
            </details>
          </div>

          {/* I06: Chronological Conversation Thread */}
          <div className="space-y-2.5">
            {messages.length === 0 ? (
              <div className="rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-editorial-line)] bg-[var(--cipher-surface)] px-4 py-6 text-center text-xs text-[var(--cipher-text-muted)]">
                <Mail className="mx-auto mb-1.5 h-5 w-5 opacity-60" aria-hidden="true" />
                No communication messages recorded for {caseReference} yet.
              </div>
            ) : (
              messages.map((msg) => {
                const msgTs = formatCaseTimestamp(msg.created_at);
                const isInbound = msg.direction === 'INBOUND_CITIZEN';
                const kindLabel = humanizeCommsKind(msg.message_kind);
                const channelLabel = humanizeCommsChannel(msg.channel);
                const statusLabel = humanizeCommsStatus(msg.delivery_status);
                const statusToneClass =
                  msg.delivery_status === 'DELIVERED' || msg.delivery_status === 'SENT'
                    ? 'text-[var(--cipher-success)]'
                    : msg.delivery_status === 'FAILED'
                      ? 'text-[var(--cipher-critical)]'
                      : msg.delivery_status === 'UNAVAILABLE'
                        ? 'text-[var(--cipher-warning)]'
                        : 'text-[var(--cipher-info)]';

                return (
                  <article
                    key={msg.message_id}
                    className={`rounded-[var(--cipher-radius-sm)] border p-3.5 ${
                      isInbound
                        ? 'border-[var(--cipher-brass)]/50 bg-[var(--cipher-soft-brass,var(--cipher-bg))]'
                        : !msg.is_citizen_visible
                          ? 'border-[var(--cipher-editorial-line)] bg-[var(--cipher-bg)]'
                          : 'border-[var(--cipher-editorial-line)] bg-[var(--cipher-surface)]'
                    }`}
                  >
                    <div className="flex flex-wrap items-start justify-between gap-2">
                      <div className="min-w-0 space-y-0.5">
                        <div className="flex flex-wrap items-center gap-x-2 gap-y-1 text-xs">
                          <span className="font-semibold text-[var(--cipher-text-primary)]">
                            {msg.subject}
                          </span>
                          <span className="text-[var(--cipher-text-secondary)]">
                            {kindLabel}
                          </span>
                          <span
                            aria-hidden="true"
                            className="text-[var(--cipher-text-muted)]"
                          >
                            ·
                          </span>
                          <span className="text-[var(--cipher-text-secondary)]">
                            {channelLabel}
                          </span>
                          <span
                            aria-hidden="true"
                            className="text-[var(--cipher-text-muted)]"
                          >
                            ·
                          </span>
                          <span className={`font-medium ${statusToneClass}`}>
                            {statusLabel}
                          </span>
                          {msg.is_simulated ? (
                            <span className="text-[11px] font-medium text-[var(--cipher-info)]">
                              · Simulated
                            </span>
                          ) : null}
                          {!msg.is_citizen_visible ? (
                            <span className="text-[11px] font-medium text-[var(--cipher-warning)]">
                              · Internal only
                            </span>
                          ) : null}
                        </div>
                      </div>

                      <div className="flex shrink-0 flex-wrap items-center gap-2">
                        <time
                          dateTime={msg.created_at}
                          title={msgTs.localDisplay}
                          className="text-xs text-[var(--cipher-text-muted)]"
                        >
                          {msgTs.conciseDisplay}
                        </time>
                        {canMutate &&
                        onRetryDelivery &&
                        msg.direction !== 'INTERNAL_DRAFT' &&
                        (msg.delivery_status === 'QUEUED' ||
                          msg.delivery_status === 'FAILED' ||
                          msg.delivery_status === 'UNAVAILABLE') &&
                        msg.retry_count < msg.max_retries ? (
                          <Button
                            size="sm"
                            variant="outline"
                            disabled={isMutating}
                            onClick={() => {
                              onRetryDelivery(msg.message_id, {
                                reason: 'Officer triggered manual delivery retry.',
                                expected_record_version: msg.record_version,
                              });
                            }}
                          >
                            Retry ({String(msg.retry_count)}/{String(msg.max_retries)})
                          </Button>
                        ) : null}
                        {canMutate &&
                        onReviewResponse &&
                        isInbound &&
                        msg.review_status === 'PENDING_REVIEW' ? (
                          <Button
                            size="sm"
                            variant="primary"
                            disabled={isMutating}
                            onClick={() => {
                              onReviewResponse(msg.message_id, {
                                decision: 'ACCEPTED',
                                review_note: 'Citizen clarification verified by officer.',
                                resume_investigation: false,
                                expected_message_version: msg.record_version,
                              });
                            }}
                          >
                            Accept Citizen Response
                          </Button>
                        ) : null}
                      </div>
                    </div>

                    <p className="mt-2 whitespace-pre-wrap text-sm leading-relaxed text-[var(--cipher-text-primary)]">
                      {msg.original_body}
                    </p>

                    <div className="mt-2 flex flex-wrap items-center justify-between gap-2 text-xs text-[var(--cipher-text-muted)]">
                      <span>
                        {isInbound
                          ? `Citizen: ${msg.sender_display_name}`
                          : `Officer: ${resolveAdministratorName(msg.sender_display_name)}`}{' '}
                        · {msg.language.toUpperCase()}
                        {msg.failure_reason ? ` · Note: ${msg.failure_reason}` : ''}
                      </span>
                      <details className="text-[11px]">
                        <summary className="cursor-pointer select-none hover:text-[var(--cipher-text-secondary)]">
                          Delivery details
                        </summary>
                        <span className="font-mono">
                          Provider: {msg.provider_name}
                          {msg.provider_message_ref
                            ? ` (${msg.provider_message_ref})`
                            : ''}
                          {' · '}Status: {msg.delivery_status}
                        </span>
                      </details>
                    </div>
                  </article>
                );
              })
            )}
          </div>
        </div>
      </EditorialSection>

      {/* I05: Compose Message Drawer */}
      {canMutate && onCreateMessage ? (
        <EditorialDrawer
          open={composeDrawerOpen}
          onOpenChange={setComposeDrawerOpen}
          title="Compose message"
          description="Send a portal clarification request, officer reply, or save an internal draft. External email/SMS limitations and simulated modes remain enforced."
        >
          <form
            onSubmit={(e) => {
              e.preventDefault();
              if (isMutating || subject.trim().length < 3 || body.trim().length < 5) {
                return;
              }
              onCreateMessage({
                message_kind: saveAsDraft ? 'INTERNAL_DRAFT' : messageKind,
                channel,
                language,
                save_as_draft: saveAsDraft,
                send_immediately: !saveAsDraft,
                subject: subject.trim(),
                body: body.trim(),
                translation_reviewed: false,
                transition_to_clarification: false,
                expected_grievance_version: grievanceVersion,
                idempotency_key: `ui_${String(Date.now())}_${String(Math.random()).slice(2, 8)}`,
              });
              setSubject('');
              setBody('');
              setTemplateId('');
              setSaveAsDraft(false);
              setComposeDrawerOpen(false);
            }}
            className="space-y-3"
          >
            <div className="grid gap-2.5 sm:grid-cols-2">
              <div className="space-y-1">
                <Label htmlFor="comm-channel">Channel</Label>
                <select
                  id="comm-channel"
                  value={channel}
                  onChange={(e) => {
                    setChannel(e.target.value as 'INTERNAL_PORTAL' | 'EMAIL' | 'SMS');
                  }}
                  aria-label="Communication channel"
                  className="h-9 w-full rounded-[var(--cipher-radius-xs)] border border-[var(--cipher-border)] bg-[var(--cipher-bg)] px-2 text-xs text-[var(--cipher-text-primary)]"
                >
                  <option value="INTERNAL_PORTAL">Internal Portal Thread</option>
                  <option value="EMAIL" disabled={!profile.allow_email_messages}>
                    Email {profile.allow_email_messages ? '' : '(Perm Disabled)'}
                  </option>
                  <option value="SMS" disabled={!profile.allow_sms_messages}>
                    SMS {profile.allow_sms_messages ? '' : '(Perm Disabled)'}
                  </option>
                </select>
              </div>
              <div className="space-y-1">
                <Label htmlFor="comm-language">Language</Label>
                <select
                  id="comm-language"
                  value={language}
                  onChange={(e) => {
                    setLanguage(e.target.value as 'en' | 'hi' | 'mr');
                  }}
                  aria-label="Communication language"
                  className="h-9 w-full rounded-[var(--cipher-radius-xs)] border border-[var(--cipher-border)] bg-[var(--cipher-bg)] px-2 text-xs text-[var(--cipher-text-primary)]"
                >
                  <option value="en">English (en)</option>
                  <option value="hi">Hindi (hi)</option>
                  <option value="mr">Marathi (mr)</option>
                </select>
              </div>
            </div>

            <div className="grid gap-2.5 sm:grid-cols-2">
              <div className="space-y-1">
                <Label htmlFor="comm-kind">Message kind</Label>
                <select
                  id="comm-kind"
                  value={messageKind}
                  onChange={(e) => {
                    setMessageKind(
                      e.target.value as
                        | 'OFFICER_REPLY'
                        | 'STATUS_UPDATE'
                        | 'INFO_REQUEST'
                        | 'EVIDENCE_REQUEST'
                        | 'RESOLUTION_NOTICE'
                        | 'INTERNAL_DRAFT',
                    );
                  }}
                  aria-label="Communication message kind"
                  className="h-9 w-full rounded-[var(--cipher-radius-xs)] border border-[var(--cipher-border)] bg-[var(--cipher-bg)] px-2 text-xs text-[var(--cipher-text-primary)]"
                >
                  <option value="OFFICER_REPLY">Officer Reply</option>
                  <option value="STATUS_UPDATE">Status Update</option>
                  <option value="INFO_REQUEST">Information Request</option>
                  <option value="EVIDENCE_REQUEST">Evidence Request</option>
                  <option value="RESOLUTION_NOTICE">Resolution Notice</option>
                  <option value="INTERNAL_DRAFT">Internal Draft</option>
                </select>
              </div>
              <div className="space-y-1">
                <Label htmlFor="comm-template">Template</Label>
                <select
                  id="comm-template"
                  value={templateId}
                  onChange={(e) => {
                    const nextId = e.target.value;
                    setTemplateId(nextId);
                    const found = templates.find((t) => t.template_id === nextId);
                    if (found) {
                      const variants = found.variants ?? {};
                      const v = variants[language] ?? variants.en;
                      if (v) {
                        setSubject(`${found.label} — ${caseReference} (DEMONSTRATION)`);
                        setBody(
                          `${found.label} (${language.toUpperCase()}) for ${caseReference}: please review portal instructions.`,
                        );
                      }
                    }
                  }}
                  aria-label="Demonstration template selector"
                  className="h-9 w-full rounded-[var(--cipher-radius-xs)] border border-[var(--cipher-border)] bg-[var(--cipher-bg)] px-2 text-xs text-[var(--cipher-text-primary)]"
                >
                  <option value="">Custom Message (No Template)</option>
                  {templates.map((t) => (
                    <option key={t.template_id} value={t.template_id}>
                      [DEMO] {t.label}
                    </option>
                  ))}
                </select>
              </div>
            </div>

            {selectedProvider && !selectedProvider.available ? (
              <p className="text-xs text-[var(--cipher-status-warning-text)]">
                Channel {humanizeCommsChannel(channel)} is currently unavailable:{' '}
                {selectedProvider.reason}
              </p>
            ) : selectedProvider?.is_simulated ? (
              <p className="text-xs text-[var(--cipher-info)]">
                {humanizeCommsChannel(channel)} runs in simulated local mode; records do
                not reach external telecom or email gateways.
              </p>
            ) : null}

            <div className="space-y-1">
              <Label htmlFor="comm-subject">Subject</Label>
              <Input
                id="comm-subject"
                type="text"
                value={subject}
                onChange={(e) => {
                  setSubject(e.target.value);
                }}
                placeholder="Subject (min 3 characters)"
                aria-label="Communication subject"
              />
            </div>

            <div className="space-y-1">
              <Label htmlFor="comm-body">Message</Label>
              <textarea
                id="comm-body"
                rows={4}
                value={body}
                onChange={(e) => {
                  setBody(e.target.value);
                }}
                placeholder="Message body (template injection syntax rejected)"
                aria-label="Communication body"
                className="w-full rounded-[var(--cipher-radius-xs)] border border-[var(--cipher-border)] bg-[var(--cipher-bg)] px-2.5 py-2 text-xs text-[var(--cipher-text-primary)]"
              />
            </div>

            <label className="flex items-center gap-2 text-xs text-[var(--cipher-text-secondary)]">
              <input
                type="checkbox"
                checked={saveAsDraft}
                onChange={(e) => {
                  setSaveAsDraft(e.target.checked);
                }}
              />
              Save as internal draft (not citizen-visible)
            </label>

            <div className="flex flex-wrap justify-end gap-2 pt-2">
              <Button
                type="button"
                size="sm"
                variant="ghost"
                onClick={() => {
                  setComposeDrawerOpen(false);
                }}
              >
                Cancel
              </Button>
              <Button
                type="submit"
                size="sm"
                variant="primary"
                disabled={
                  isMutating || subject.trim().length < 3 || body.trim().length < 5
                }
              >
                {saveAsDraft ? 'Save Internal Draft' : `Send via ${channel}`}
              </Button>
            </div>
          </form>
        </EditorialDrawer>
      ) : null}

      {/* I07: Contact Preferences Drawer */}
      {communications.can_update_contact_preferences && onUpdateContactPreferences ? (
        <EditorialDrawer
          open={prefsDrawerOpen}
          onOpenChange={setPrefsDrawerOpen}
          title="Contact preferences"
          description="Consolidates preferred language, primary outreach channel, and citizen contact consent."
        >
          <form
            onSubmit={(e) => {
              e.preventDefault();
              if (isMutating || prefReason.trim().length < 5) return;
              onUpdateContactPreferences({
                preferred_language: prefLanguage,
                preferred_channel: prefChannel,
                allow_portal_messages: prefAllowPortal,
                allow_email_messages: prefAllowEmail,
                allow_sms_messages: prefAllowSms,
                reason: prefReason.trim(),
                expected_record_version: profile.record_version,
              });
              setPrefsDrawerOpen(false);
            }}
            className="space-y-4"
          >
            <div className="rounded-[var(--cipher-radius-xs)] border border-[var(--cipher-editorial-line)] bg-[var(--cipher-bg)] p-3 text-xs text-[var(--cipher-text-secondary)]">
              <p>
                <strong className="text-[var(--cipher-text-primary)]">Phone:</strong>{' '}
                {profile.phone_authorized ?? profile.phone_masked ?? 'Not provided'} [
                {profile.phone_verification_status}]
              </p>
              <p className="mt-1">
                <strong className="text-[var(--cipher-text-primary)]">Email:</strong>{' '}
                {profile.email_authorized ?? profile.email_masked ?? 'Not provided'} [
                {profile.email_verification_status}]
              </p>
            </div>

            <div className="space-y-1.5">
              <Label>Preferred language</Label>
              <div className="flex flex-wrap gap-2">
                {(['en', 'hi', 'mr'] as const).map((langOpt) => (
                  <Button
                    key={langOpt}
                    type="button"
                    size="sm"
                    variant={prefLanguage === langOpt ? 'primary' : 'outline'}
                    onClick={() => {
                      setPrefLanguage(langOpt);
                    }}
                  >
                    {langOpt.toUpperCase()}
                  </Button>
                ))}
              </div>
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="pref-channel">Preferred contact channel</Label>
              <select
                id="pref-channel"
                value={prefChannel}
                onChange={(e) => {
                  setPrefChannel(e.target.value as 'INTERNAL_PORTAL' | 'EMAIL' | 'SMS');
                }}
                className="h-9 w-full rounded-[var(--cipher-radius-xs)] border border-[var(--cipher-border)] bg-[var(--cipher-bg)] px-2 text-xs text-[var(--cipher-text-primary)]"
              >
                <option value="INTERNAL_PORTAL">Internal Portal Thread</option>
                <option value="EMAIL">Email</option>
                <option value="SMS">SMS</option>
              </select>
            </div>

            <div className="space-y-2 text-xs text-[var(--cipher-text-primary)]">
              <label className="flex items-center gap-2">
                <input
                  type="checkbox"
                  checked={prefAllowPortal}
                  onChange={(e) => {
                    setPrefAllowPortal(e.target.checked);
                  }}
                />
                Allow portal messages
              </label>
              <label className="flex items-center gap-2">
                <input
                  type="checkbox"
                  checked={prefAllowEmail}
                  onChange={(e) => {
                    setPrefAllowEmail(e.target.checked);
                  }}
                />
                Allow email updates
              </label>
              <label className="flex items-center gap-2">
                <input
                  type="checkbox"
                  checked={prefAllowSms}
                  onChange={(e) => {
                    setPrefAllowSms(e.target.checked);
                  }}
                />
                Allow SMS updates
              </label>
            </div>

            <div className="space-y-1">
              <Label htmlFor="pref-reason">Audit Reason (min 5 chars)</Label>
              <Input
                id="pref-reason"
                value={prefReason}
                onChange={(e) => {
                  setPrefReason(e.target.value);
                }}
                placeholder="Document citizen request or verification basis..."
              />
            </div>

            <div className="flex flex-wrap justify-end gap-2">
              <Button
                type="button"
                size="sm"
                variant="ghost"
                onClick={() => {
                  setPrefsDrawerOpen(false);
                }}
              >
                Cancel
              </Button>
              <Button
                type="submit"
                size="sm"
                variant="primary"
                disabled={isMutating || prefReason.trim().length < 5}
              >
                Save Contact Preferences
              </Button>
            </div>
          </form>
        </EditorialDrawer>
      ) : null}

      {/* M18 Consolidated Chronological Timeline & M19 Audit History (full standalone mode only) */}
      {mode === 'full' ? (
        <ContentGrid columns={2}>
          <InformationCard
            title="Consolidated Case Timeline"
            description="Unified chronological feed across registration, triage, SLA, workflow, evidence, and communications."
          >
            <div className="space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex gap-1.5">
                  <Button
                    size="sm"
                    variant={
                      timelineScope === 'OFFICER_INTERNAL' ? 'primary' : 'secondary'
                    }
                    onClick={() => {
                      onChangeTimelineScope('OFFICER_INTERNAL');
                    }}
                  >
                    Officer View
                  </Button>
                  <Button
                    size="sm"
                    variant={timelineScope === 'CITIZEN_SAFE' ? 'primary' : 'secondary'}
                    onClick={() => {
                      onChangeTimelineScope('CITIZEN_SAFE');
                    }}
                  >
                    Citizen-Safe View
                  </Button>
                </div>
                <select
                  value={timelineCategory ?? ''}
                  onChange={(e) => {
                    onChangeTimelineCategory(e.target.value || null);
                  }}
                  aria-label="Filter consolidated timeline by category"
                  className="rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-border)] bg-[var(--cipher-surface-alt)] px-2 py-1 text-xs text-[var(--cipher-text-primary)]"
                >
                  <option value="">All Categories</option>
                  <option value="COMMUNICATION">Communication</option>
                  <option value="WORKFLOW">Workflow</option>
                  <option value="SLA">SLA</option>
                  <option value="ASSIGNMENT">Assignment</option>
                  <option value="RESOLUTION">Resolution</option>
                </select>
              </div>
              {timelineLoading && !timeline ? (
                <LoadingSkeleton lines={4} label="Loading consolidated timeline" />
              ) : (
                <div className="max-h-96 space-y-2 overflow-y-auto pr-1">
                  {(timeline?.items ?? []).map((ev) => (
                    <div
                      key={ev.event_id}
                      className="rounded-[var(--cipher-radius-md)] border border-[var(--cipher-border)] bg-[var(--cipher-surface-alt)] p-2.5"
                    >
                      <div className="flex flex-wrap items-center gap-1.5">
                        <StatusChip tone="info">{ev.category}</StatusChip>
                        <span className="text-xs font-semibold text-[var(--cipher-text-primary)]">
                          {ev.title}
                        </span>
                        {ev.is_internal_only ? (
                          <StatusChip tone="warning">INTERNAL</StatusChip>
                        ) : null}
                      </div>
                      <p className="mt-1 text-xs text-[var(--cipher-text-secondary)]">
                        {rewriteAdministratorText(ev.description)}
                      </p>
                      <p className="mt-1 text-[11px] text-[var(--cipher-text-muted)]">
                        {resolveAdministratorName(ev.actor_name, {
                          actorId: ev.actor_id,
                        })}{' '}
                        · {ev.occurred_at} · {ev.source_provenance}
                      </p>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </InformationCard>

          <CaseAuditHistorySection
            auditHistory={auditHistory}
            auditLoading={auditLoading}
          />
        </ContentGrid>
      ) : null}
    </div>
  );
}
