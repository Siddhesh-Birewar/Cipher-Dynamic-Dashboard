import { useState } from 'react';
import {
  InformationCard,
  KeyValueList,
  MetricCard,
} from '@/shared/components/data-display';
import { ErrorState, LoadingSkeleton } from '@/shared/components/feedback';
import { ContentGrid } from '@/shared/components/layout';
import { Button } from '@/shared/components/ui';
import { formatCaseTimestamp } from './formatCaseDate';
import type {
  CaseAuditHistoryApiResponse,
  CaseCommunicationWorkspaceApiResponse,
  ConsolidatedTimelineApiResponse,
  CreateCommunicationMessageRequestApi,
  RetryDeliveryRequestApi,
  ReviewCitizenResponseRequestApi,
  UpdateContactPreferencesRequestApi,
} from '@/shared/api';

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

function deliveryTone(
  status: string,
): 'success' | 'info' | 'warning' | 'danger' | 'neutral' {
  if (status === 'DELIVERED' || status === 'SENT') return 'success';
  if (status === 'QUEUED') return 'info';
  if (status === 'FAILED') return 'danger';
  if (status === 'UNAVAILABLE') return 'warning';
  return 'neutral';
}

export function CaseAuditHistorySection({
  auditHistory,
  auditLoading,
}: {
  auditHistory: CaseAuditHistoryApiResponse | null;
  auditLoading: boolean;
}) {
  const hasEntries = (auditHistory?.items?.length ?? 0) > 0;
  const resolvedChainNote =
    hasEntries && auditHistory?.chain_note === 'No chained audit entries recorded yet.'
      ? `SHA-256 tamper-evident ledger active (${String(auditHistory.total)} entries recorded).`
      : (auditHistory?.chain_note ??
        'Append-only structured audit trail excluding tokens and raw PII.');

  return (
    <InformationCard
      title="Authorized Case Audit History"
      description={resolvedChainNote}
    >
      <div className="space-y-3">
        {auditHistory ? (
          <ContentGrid columns={2}>
            <MetricCard
              label="Audit Entries"
              value={String(auditHistory.total)}
              helperText="Case-scoped records"
              tone="info"
            />
            <MetricCard
              label="SHA-256 Chain"
              value={auditHistory.chain_verified ? 'VERIFIED' : 'CHECK FAILED'}
              helperText="Application hash-chain"
              tone={auditHistory.chain_verified ? 'success' : 'warning'}
            />
          </ContentGrid>
        ) : null}
        {auditLoading && !auditHistory ? (
          <LoadingSkeleton lines={4} label="Loading audit history" />
        ) : (
          <div className="max-h-80 space-y-2 overflow-y-auto pr-1">
            {(auditHistory?.items ?? []).map((entry) => (
              <div
                key={entry.audit_entry_id}
                className="rounded-[var(--cipher-radius-md)] border border-[var(--cipher-border)] bg-[var(--cipher-surface-alt)] p-2.5"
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
                  <span className="font-mono text-[10px] text-[var(--cipher-text-muted)]">
                    {entry.correlation_id}
                  </span>
                </div>
                <p className="mt-1 text-xs text-[var(--cipher-text-primary)]">
                  {entry.reason}
                </p>
                <p className="mt-0.5 text-[11px] text-[var(--cipher-text-muted)]">
                  Actor: {entry.actor_id ?? 'system'} ·{' '}
                  {formatCaseTimestamp(entry.created_at).localDisplay}
                </p>
              </div>
            ))}
          </div>
        )}
      </div>
    </InformationCard>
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

  const profile = communications.contact_profile;
  const canMutate = communications.can_mutate_communications;
  const providerStatuses = communications.provider_statuses ?? [];
  const messages = communications.messages ?? [];
  const templates = communications.templates ?? [];
  const providerByChannel = new Map(providerStatuses.map((p) => [p.channel, p]));
  const selectedProvider = providerByChannel.get(channel);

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

      {/* Citizen Contact Contract & Channel Readiness */}
      <ContentGrid columns={2}>
        <InformationCard
          title="Citizen Contact &amp; Permissions"
          description={communications.citizen_portal_dependency_notice}
        >
          <div className="space-y-3">
            <KeyValueList
              items={[
                {
                  label: 'Citizen Identifier',
                  value: profile.citizen_identifier,
                  mono: true,
                },
                {
                  label: 'Identity',
                  value:
                    profile.display_name_authorized ??
                    `${profile.display_name_masked} (Masked)`,
                },
                {
                  label: 'Phone',
                  value: `${profile.phone_authorized ?? profile.phone_masked ?? 'Not provided'} [${profile.phone_verification_status}]`,
                },
                {
                  label: 'Email',
                  value: `${profile.email_authorized ?? profile.email_masked ?? 'Not provided'} [${profile.email_verification_status}]`,
                },
                {
                  label: 'Preferred Language / Channel',
                  value: `${profile.preferred_language.toUpperCase()} · ${profile.preferred_channel}`,
                },
              ]}
            />
            {profile.communication_restriction_note ? (
              <p className="text-xs text-[var(--cipher-status-warning-text)]">
                {profile.communication_restriction_note}
              </p>
            ) : null}
            {communications.can_update_contact_preferences &&
            onUpdateContactPreferences ? (
              <div className="flex flex-wrap items-center gap-2 pt-1">
                <span className="text-xs text-[var(--cipher-text-muted)]">
                  Set preferred language:
                </span>
                {(['en', 'hi', 'mr'] as const).map((langOpt) => (
                  <Button
                    key={langOpt}
                    size="sm"
                    variant={
                      profile.preferred_language === langOpt ? 'primary' : 'secondary'
                    }
                    disabled={isMutating}
                    onClick={() => {
                      onUpdateContactPreferences({
                        preferred_language: langOpt,
                        reason: `Officer updated citizen preferred language to ${langOpt}.`,
                        expected_record_version: profile.record_version,
                      });
                    }}
                  >
                    {langOpt.toUpperCase()}
                  </Button>
                ))}
              </div>
            ) : null}
          </div>
        </InformationCard>

        <InformationCard
          title="Communication Provider Readiness"
          description={communications.template_provenance_notice}
        >
          <div className="space-y-2">
            {providerStatuses.map((prov) => (
              <div
                key={prov.channel}
                className="rounded-[var(--cipher-radius-md)] border border-[var(--cipher-border)] bg-[var(--cipher-surface-alt)] p-2.5"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="text-xs font-semibold text-[var(--cipher-text-primary)]">
                    {prov.channel} — {prov.provider_label}
                  </span>
                  <StatusChip
                    tone={
                      !prov.available ? 'warning' : prov.is_simulated ? 'info' : 'success'
                    }
                  >
                    {prov.available
                      ? prov.is_simulated
                        ? 'SIMULATED (LOCAL TEST)'
                        : 'AVAILABLE'
                      : 'UNAVAILABLE'}
                  </StatusChip>
                </div>
                <p className="mt-1 text-xs text-[var(--cipher-text-secondary)]">
                  {prov.reason}
                </p>
              </div>
            ))}
          </div>
        </InformationCard>
      </ContentGrid>

      {/* Citizen Communication Thread & Composer */}
      <InformationCard
        title={`Citizen Communication & Clarifications — ${String(messages.length)} Messages`}
        description="Internal drafts and officer investigation notes remain separate from citizen-visible messages. Demonstration templates are labelled accordingly."
      >
        <div className="space-y-4">
          <div className="space-y-2">
            {messages.length === 0 ? (
              <p className="text-xs text-[var(--cipher-text-muted)]">
                No communication messages recorded for {caseReference} yet.
              </p>
            ) : (
              messages.map((msg) => (
                <div
                  key={msg.message_id}
                  className="rounded-[var(--cipher-radius-md)] border border-[var(--cipher-border)] bg-[var(--cipher-surface-alt)] p-3"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex flex-wrap items-center gap-1.5">
                      <span className="text-xs font-semibold text-[var(--cipher-text-primary)]">
                        {msg.subject}
                      </span>
                      <StatusChip tone="info">{msg.message_kind}</StatusChip>
                      <StatusChip tone="neutral">{msg.channel}</StatusChip>
                      <StatusChip tone="neutral">{msg.language.toUpperCase()}</StatusChip>
                      <StatusChip tone={deliveryTone(msg.delivery_status)}>
                        {msg.delivery_status}
                      </StatusChip>
                      {msg.is_simulated ? (
                        <StatusChip tone="info">SIMULATED</StatusChip>
                      ) : null}
                      {!msg.is_citizen_visible ? (
                        <StatusChip tone="warning">INTERNAL ONLY</StatusChip>
                      ) : null}
                    </div>
                    <div className="flex flex-wrap gap-1.5">
                      {canMutate &&
                      onRetryDelivery &&
                      msg.direction !== 'INTERNAL_DRAFT' &&
                      (msg.delivery_status === 'QUEUED' ||
                        msg.delivery_status === 'FAILED' ||
                        msg.delivery_status === 'UNAVAILABLE') &&
                      msg.retry_count < msg.max_retries ? (
                        <Button
                          size="sm"
                          variant="secondary"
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
                      msg.direction === 'INBOUND_CITIZEN' &&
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
                  <p className="mt-1.5 whitespace-pre-wrap text-xs text-[var(--cipher-text-primary)]">
                    {msg.original_body}
                  </p>
                  <p className="mt-1 text-[11px] text-[var(--cipher-text-muted)]">
                    From {msg.sender_display_name} · Provider: {msg.provider_name}
                    {msg.provider_message_ref ? ` (${msg.provider_message_ref})` : ''}
                    {msg.failure_reason ? ` · Note: ${msg.failure_reason}` : ''}
                  </p>
                </div>
              ))
            )}
          </div>

          {canMutate && onCreateMessage ? (
            <div className="space-y-2.5 rounded-[var(--cipher-radius-md)] border border-[var(--cipher-border)] bg-[var(--cipher-surface)] p-3">
              <p className="text-xs font-semibold text-[var(--cipher-text-primary)]">
                Compose Officer Message / Request
              </p>
              <div className="flex flex-wrap gap-2">
                <select
                  value={channel}
                  onChange={(e) => {
                    setChannel(e.target.value as 'INTERNAL_PORTAL' | 'EMAIL' | 'SMS');
                  }}
                  aria-label="Communication channel"
                  className="rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-border)] bg-[var(--cipher-surface-alt)] px-2 py-1 text-xs text-[var(--cipher-text-primary)]"
                >
                  <option value="INTERNAL_PORTAL">Internal Portal Thread</option>
                  <option value="EMAIL" disabled={!profile.allow_email_messages}>
                    Email {profile.allow_email_messages ? '' : '(Perm Disabled)'}
                  </option>
                  <option value="SMS" disabled={!profile.allow_sms_messages}>
                    SMS {profile.allow_sms_messages ? '' : '(Perm Disabled)'}
                  </option>
                </select>
                <select
                  value={language}
                  onChange={(e) => {
                    setLanguage(e.target.value as 'en' | 'hi' | 'mr');
                  }}
                  aria-label="Communication language"
                  className="rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-border)] bg-[var(--cipher-surface-alt)] px-2 py-1 text-xs text-[var(--cipher-text-primary)]"
                >
                  <option value="en">English (en)</option>
                  <option value="hi">Hindi (hi)</option>
                  <option value="mr">Marathi (mr)</option>
                </select>
                <select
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
                  className="rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-border)] bg-[var(--cipher-surface-alt)] px-2 py-1 text-xs text-[var(--cipher-text-primary)]"
                >
                  <option value="OFFICER_REPLY">Officer Reply</option>
                  <option value="STATUS_UPDATE">Status Update</option>
                  <option value="INFO_REQUEST">Information Request</option>
                  <option value="EVIDENCE_REQUEST">Evidence Request</option>
                  <option value="RESOLUTION_NOTICE">Resolution Notice</option>
                  <option value="INTERNAL_DRAFT">Internal Draft</option>
                </select>
                <select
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
                  className="rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-border)] bg-[var(--cipher-surface-alt)] px-2 py-1 text-xs text-[var(--cipher-text-primary)]"
                >
                  <option value="">Custom Message (No Template)</option>
                  {templates.map((t) => (
                    <option key={t.template_id} value={t.template_id}>
                      [DEMO] {t.label}
                    </option>
                  ))}
                </select>
              </div>
              {selectedProvider && !selectedProvider.available ? (
                <p className="text-xs text-[var(--cipher-status-warning-text)]">
                  Channel {channel} is currently UNAVAILABLE: {selectedProvider.reason}
                </p>
              ) : null}
              <input
                type="text"
                value={subject}
                onChange={(e) => {
                  setSubject(e.target.value);
                }}
                placeholder="Subject (min 3 characters)"
                aria-label="Communication subject"
                className="w-full rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-border)] bg-[var(--cipher-surface-alt)] px-2 py-1 text-xs text-[var(--cipher-text-primary)]"
              />
              <textarea
                rows={3}
                value={body}
                onChange={(e) => {
                  setBody(e.target.value);
                }}
                placeholder="Message body (template injection syntax rejected)"
                aria-label="Communication body"
                className="w-full rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-border)] bg-[var(--cipher-surface-alt)] px-2 py-1 text-xs text-[var(--cipher-text-primary)]"
              />
              <div className="flex flex-wrap items-center justify-between gap-2">
                <label className="flex items-center gap-1.5 text-xs text-[var(--cipher-text-secondary)]">
                  <input
                    type="checkbox"
                    checked={saveAsDraft}
                    onChange={(e) => {
                      setSaveAsDraft(e.target.checked);
                    }}
                  />
                  Save as internal draft (not citizen-visible)
                </label>
                <Button
                  size="sm"
                  variant="primary"
                  disabled={
                    isMutating || subject.trim().length < 3 || body.trim().length < 5
                  }
                  onClick={() => {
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
                  }}
                >
                  {saveAsDraft ? 'Save Internal Draft' : `Send via ${channel}`}
                </Button>
              </div>
            </div>
          ) : null}
        </div>
      </InformationCard>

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
                        {ev.description}
                      </p>
                      <p className="mt-1 text-[11px] text-[var(--cipher-text-muted)]">
                        {ev.actor_name} · {ev.occurred_at} · {ev.source_provenance}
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
