import { fireEvent, render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import { CaseCommunicationAuditPanel } from '../src/features/case-dashboard/components/CaseCommunicationAuditPanel';
import type {
  CaseAuditHistoryApiResponse,
  CaseCommunicationWorkspaceApiResponse,
  ConsolidatedTimelineApiResponse,
} from '../src/shared/api';

const sampleWorkspace: CaseCommunicationWorkspaceApiResponse = {
  grievance_id: 'CIP-DEMO-2026-0042',
  contact_profile: {
    grievance_id: 'CIP-DEMO-2026-0042',
    citizen_identifier: 'CIT-DEMO-0042',
    display_name_masked: 'A*** S***',
    display_name_authorized: null,
    is_identity_masked: true,
    phone_masked: '******3210',
    phone_authorized: null,
    phone_verification_status: 'UNVERIFIED',
    email_masked: 'a***@example.invalid',
    email_authorized: null,
    email_verification_status: 'UNVERIFIED',
    preferred_language: 'en',
    preferred_channel: 'INTERNAL_PORTAL',
    allow_portal_messages: true,
    allow_email_messages: false,
    allow_sms_messages: false,
    communication_restriction_note: 'External email/SMS require explicit verification.',
    contact_provenance: 'CIPHER_B01_DEV_FIXTURE',
    record_version: 1,
    updated_at: '2026-12-08T00:00:00Z',
  },
  provider_statuses: [
    {
      channel: 'INTERNAL_PORTAL',
      available: true,
      mode: 'INTERNAL_PORTAL',
      is_simulated: false,
      provider_label: 'CIPHER Internal Portal Thread',
      reason: 'Always available for internal threads.',
    },
    {
      channel: 'EMAIL',
      available: false,
      mode: 'UNCONFIGURED',
      is_simulated: false,
      provider_label: 'Unconfigured External Email Provider',
      reason: 'External delivery disabled by default.',
    },
    {
      channel: 'SMS',
      available: false,
      mode: 'UNCONFIGURED',
      is_simulated: false,
      provider_label: 'Unconfigured External SMS Provider',
      reason: 'External delivery disabled by default.',
    },
  ],
  templates: [
    {
      template_id: 'TPL_INFO_REQUEST',
      template_version: '1.0.0',
      message_kind: 'INFO_REQUEST',
      label: 'Request for Additional Information',
      provenance: 'DEMONSTRATION',
      is_verified_official_notice: false,
      allowed_variables: ['case_reference'],
      variants: {
        en: {
          language: 'en',
          subject: 'Info requested {{case_reference}}',
          body: 'Please clarify details.',
        },
      },
    },
  ],
  template_provenance_notice: 'Demonstration templates only.',
  citizen_portal_integration_available: false,
  citizen_portal_dependency_notice: 'External citizen portal not yet integrated.',
  can_mutate_communications: true,
  can_update_contact_preferences: true,
  messages: [
    {
      message_id: 'msg_001',
      grievance_id: 'CIP-DEMO-2026-0042',
      thread_id: 'thr_001',
      direction: 'OUTBOUND_OFFICER',
      message_kind: 'OFFICER_REPLY',
      is_citizen_visible: true,
      channel: 'INTERNAL_PORTAL',
      language: 'en',
      sender_type: 'OFFICER',
      sender_id: 'actor_dev_cyber_admin',
      sender_display_name: 'R. Kulkarni',
      recipient_ref: 'CIT-DEMO-0042',
      subject: 'Initial clarification logged',
      original_body: 'Please share UTR reference.',
      translation_provenance: 'NONE',
      attachment_evidence_ids: [],
      delivery_status: 'SENT',
      delivery_mode_label: 'INTERNAL_PORTAL',
      is_simulated: false,
      delivery_processing_model:
        'SYNCHRONOUS_REQUEST_OR_SIGNED_WEBHOOK (no background worker)',
      provider_name: 'INTERNAL_PORTAL_INBOX',
      provider_message_ref: 'portal_msg_001',
      retry_count: 0,
      max_retries: 3,
      correlation_id: 'req_1',
      idempotency_key: 'idem_1',
      required_evidence_items: [],
      review_status: 'NOT_APPLICABLE',
      record_version: 1,
      created_at: '2026-12-08T00:00:00Z',
      updated_at: '2026-12-08T00:00:00Z',
      delivery_attempts: [],
    },
  ],
};

const sampleTimeline: ConsolidatedTimelineApiResponse = {
  grievance_id: 'CIP-DEMO-2026-0042',
  visibility_scope: 'OFFICER_INTERNAL',
  total: 1,
  page: 1,
  page_size: 25,
  has_next: false,
  items: [
    {
      event_id: 'evt_1',
      grievance_id: 'CIP-DEMO-2026-0042',
      category: 'COMMUNICATION',
      event_type: 'COMMUNICATION_SENT',
      title: 'Officer Reply (INTERNAL_PORTAL)',
      description: 'Message msg_001 recorded (SENT).',
      actor_id: 'actor_dev_cyber_admin',
      actor_name: 'R. Kulkarni',
      actor_role: 'Supervisor',
      source_provenance: 'INTERNAL_PORTAL_INBOX',
      is_internal_only: false,
      occurred_at: '2026-12-08T00:00:00Z',
      metadata: {},
    },
  ],
};

const sampleAudit: CaseAuditHistoryApiResponse = {
  grievance_id: 'CIP-DEMO-2026-0042',
  total: 1,
  page: 1,
  page_size: 25,
  has_next: false,
  chain_verified: true,
  chain_note: 'Verified 1 hash-linked application audit entries.',
  items: [
    {
      audit_entry_id: 'audc_1',
      grievance_id: 'CIP-DEMO-2026-0042',
      sequence_number: 1,
      event_type: 'COMMUNICATION_SENT',
      outcome: 'SUCCESS',
      actor_id: 'actor_dev_cyber_admin',
      actor_role: 'ROLE_CYBER_SUPERVISOR',
      target_resource: 'grievance:CIP-DEMO-2026-0042:communication:msg_001',
      previous_value: {},
      updated_value: { delivery_status: 'SENT' },
      reason: 'OFFICER_REPLY via INTERNAL_PORTAL (SENT)',
      correlation_id: 'req_1',
      relevant_record_version: 1,
      source_provenance: 'INTERNAL_PORTAL_INBOX',
      prev_entry_hash: 'GENESIS',
      entry_hash: 'abc123',
      created_at: '2026-12-08T00:00:00Z',
    },
  ],
};

describe('CaseCommunicationAuditPanel (B08)', () => {
  it('renders masked contact, provider unavailability, message composition, timeline & verified audit chain', () => {
    const onCreateMessage = vi.fn();
    const onChangeScope = vi.fn();

    render(
      <CaseCommunicationAuditPanel
        caseReference="CIP-DEMO-2026-0042"
        grievanceVersion={1}
        communications={sampleWorkspace}
        communicationsLoading={false}
        communicationsError={null}
        onRetryCommunications={vi.fn()}
        onCreateMessage={onCreateMessage}
        timeline={sampleTimeline}
        timelineLoading={false}
        timelineScope="OFFICER_INTERNAL"
        timelineCategory={null}
        onChangeTimelineScope={onChangeScope}
        onChangeTimelineCategory={vi.fn()}
        auditHistory={sampleAudit}
        auditLoading={false}
      />,
    );

    expect(screen.getByTestId('case-communication-audit-workspace')).toBeInTheDocument();
    expect(screen.getByText(/CIT-DEMO-0042/)).toBeInTheDocument();
    expect(screen.getByText(/A\*\*\* S\*\*\* \(Masked\)/)).toBeInTheDocument();
    expect(screen.getAllByText('UNAVAILABLE').length).toBeGreaterThanOrEqual(2);
    expect(screen.getByText('VERIFIED')).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: /Compose message/i }));
    fireEvent.change(screen.getByLabelText('Communication subject'), {
      target: { value: 'Follow-up UTR query' },
    });
    fireEvent.change(screen.getByLabelText('Communication body'), {
      target: { value: 'Please confirm your transaction timestamp.' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'Send via INTERNAL_PORTAL' }));
    expect(onCreateMessage).toHaveBeenCalledTimes(1);

    fireEvent.click(screen.getByRole('button', { name: 'Citizen-Safe View' }));
    expect(onChangeScope).toHaveBeenCalledWith('CITIZEN_SAFE');
  });
});
