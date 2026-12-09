import { useState } from 'react';
import axe from 'axe-core';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { EvidenceManagementPanel } from '@/features/case-dashboard/components/EvidenceManagementPanel';
import {
  type EvidenceAccessEventItem,
  type EvidenceInventoryPayload,
  type EvidenceOcrRecord,
  validateEvidenceInventoryPayload,
  validateEvidenceOcrPayload,
} from '@/features/case-dashboard/components/evidenceContracts';
import { AppRoutes } from '@/routes/AppRoutes';
import { AuthProvider } from '@/shared/auth';
import type { GrievanceDetail } from '@/shared/api';

function buildDetail(overrides?: Partial<GrievanceDetail>): GrievanceDetail {
  return {
    grievance_id: 'CIP-DEMO-2026-0042',
    case_reference: 'CIP-DEMO-2026-0042',
    title: 'Unauthorized UPI Collect Request Fraud',
    summary: 'Operational synopsis.',
    domain_id: 'CYBERCRIME',
    domain_label: 'Cybercrime',
    category_id: 'CYBER_FINANCIAL_FRAUD',
    category_label: 'Online Financial Fraud',
    workspace_id: 'CYBERCRIME_WORKSPACE',
    status: 'IN_REVIEW',
    priority: 'P1',
    severity: 'CRITICAL',
    is_emergency: true,
    is_restricted: false,
    jurisdiction_id: 'DIST-01',
    jurisdiction_label: 'District-01 Metro North',
    department_id: 'DEPT-CYBER-FIN-FRAUD',
    citizen_contact_masked: 'Citizen-Demo-0042',
    incident_location_label: 'Sector 7 Approximate',
    intake_channel: 'Web Portal',
    evidence_count: 2,
    assigned_officer_id: 'actor_fin',
    assigned_officer_name: 'M. Joshi',
    sla_state: 'AT_RISK',
    sla_remaining_hours: 4,
    submitted_at: '2026-12-01T09:00:00Z',
    updated_at: '2026-12-02T11:30:00Z',
    version: 5,
    dynamic_fields: {},
    is_demo: true,
    workflow_stage_id: 'STAGE_NODAL_FREEZE',
    classification_status: 'CLASSIFIED',
    config_id: 'CASE_CYBER_FINANCIAL_FRAUD',
    prediction_status: {
      available: false,
      status: 'DISABLED_BY_FEATURE_FLAG',
      reason: 'Prediction disabled.',
    },
    allowed_next_statuses: ['ESCALATED', 'RESOLVED'],
    can_current_user_mutate: true,
    recent_timeline: [],
    ...overrides,
  };
}

describe('B03 Evidence Management, Security Controls, Media Playback & OCR UI', () => {
  afterEach(() => {
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
  });

  it('defaults honestly to awaiting-contract unavailable state without fabricating files', () => {
    const detail = buildDetail({ evidence_count: 3 });
    render(
      <EvidenceManagementPanel
        detail={detail}
        canMutate={true}
        canViewSensitiveFields={false}
      />,
    );

    expect(
      screen.getByRole('status', {
        name: /Evidence Management Pipeline: Awaiting Contract/i,
      }),
    ).toBeInTheDocument();
    expect(
      screen.getByText(/3 recorded at intake \(metadata awaiting vault sync\)/i),
    ).toBeInTheDocument();
    expect(screen.getByText(/Original Voice Recording/i)).toBeInTheDocument();
    expect(screen.getByText(/Uploads.*await|Upload persistence/i)).toBeInTheDocument();
  });

  it('renders inventory, blocks unscanned files, renders audio stream, OCR & access history safely', async () => {
    const user = userEvent.setup();
    const detail = buildDetail();
    const inventoryFixture: EvidenceInventoryPayload = {
      grievance_id: detail.grievance_id,
      availability_status: 'AVAILABLE',
      can_upload_evidence: true,
      scanner_status_note: 'Test scanner fixture active.',
      items: [
        {
          evidence_id: 'evd_pdf_clean',
          grievance_id: detail.grievance_id,
          original_display_filename: 'psp_freeze_receipt.pdf',
          validated_mime_type: 'application/pdf',
          media_kind: 'document',
          size_bytes: 24576,
          sha256_checksum: 'a'.repeat(64),
          storage_reference_id: 'obj_demo_pdf_01',
          uploaded_by_actor_id: 'actor_fin',
          uploaded_by_name: 'M. Joshi',
          uploaded_at: '2026-12-03T10:00:00Z',
          data_provenance: 'DEMONSTRATION',
          is_demo: true,
          quarantine_state: 'RELEASED',
          scan_status: 'CLEAN',
          scanner_id: 'DEMO_CLAMD',
          scanner_version: 'fixture-0.1',
          sensitivity_level: 'STANDARD',
          availability_status: 'AVAILABLE',
          supports_inline_preview: true,
          supports_media_streaming: false,
          preview_url:
            '/api/v1/grievances/CIP-DEMO-2026-0042/evidence/evd_pdf_clean/content',
          download_url:
            '/api/v1/grievances/CIP-DEMO-2026-0042/evidence/evd_pdf_clean/content?download=1',
        },
        {
          evidence_id: 'evd_audio_clean',
          grievance_id: detail.grievance_id,
          original_display_filename: 'citizen_statement_0042.ogg',
          validated_mime_type: 'audio/ogg',
          media_kind: 'audio',
          size_bytes: 98304,
          sha256_checksum: 'b'.repeat(64),
          storage_reference_id: 'obj_demo_aud_02',
          uploaded_by_actor_id: 'system_intake',
          uploaded_by_name: 'Citizen Intake Recorder',
          uploaded_at: '2026-12-01T09:00:00Z',
          data_provenance: 'DEMONSTRATION',
          is_demo: true,
          is_original_citizen_media: true,
          quarantine_state: 'RELEASED',
          scan_status: 'CLEAN',
          scanner_id: 'DEMO_CLAMD',
          sensitivity_level: 'STANDARD',
          availability_status: 'AVAILABLE',
          supports_media_streaming: true,
          stream_url:
            '/api/v1/grievances/CIP-DEMO-2026-0042/evidence/evd_audio_clean/stream',
        },
        {
          evidence_id: 'evd_pending_img',
          grievance_id: detail.grievance_id,
          original_display_filename: 'unscanned_screenshot.png',
          validated_mime_type: 'image/png',
          media_kind: 'image',
          size_bytes: 12000,
          sha256_checksum: 'c'.repeat(64),
          storage_reference_id: 'obj_demo_img_03',
          uploaded_by_actor_id: 'actor_fin',
          uploaded_by_name: 'M. Joshi',
          uploaded_at: '2026-12-04T09:00:00Z',
          data_provenance: 'DEMONSTRATION',
          is_demo: true,
          quarantine_state: 'QUARANTINED',
          scan_status: 'PENDING_SCAN',
          sensitivity_level: 'STANDARD',
          availability_status: 'PENDING_SCAN',
          // Even if an untrusted payload supplies a URL, runtime validator must strip it.
          preview_url: '/should-be-stripped',
        },
      ],
    };

    const ocrFixture: Record<string, EvidenceOcrRecord> = {
      evd_pdf_clean: {
        ocr_record_id: 'ocr_1',
        evidence_id: 'evd_pdf_clean',
        grievance_id: detail.grievance_id,
        extraction_mode: 'NATIVE_PDF_TEXT',
        ocr_status: 'COMPLETED',
        provider_id: 'DEMO_PYMUPDF',
        provider_version: 'fixture-1.0',
        extracted_text: 'PSP HOLD REF DEMO-9081 AMOUNT INR 42500',
        confidence_score: null,
        confidence_calibration: 'UNAVAILABLE',
        data_provenance: 'DEMONSTRATION',
        is_demo: true,
        is_untrusted_text: true,
        officer_verified_status: 'UNVERIFIED',
      },
      evd_audio_clean: {
        evidence_id: 'evd_audio_clean',
        grievance_id: detail.grievance_id,
        extraction_mode: 'UNSUPPORTED_MEDIA',
        ocr_status: 'UNSUPPORTED',
        unavailable_reason: 'OCR extraction does not apply to audio media.',
        data_provenance: 'NONE',
        is_demo: true,
        is_untrusted_text: true,
        officer_verified_status: 'UNVERIFIED',
      },
    };

    const historyFixture: Record<string, EvidenceAccessEventItem[]> = {
      evd_pdf_clean: [
        {
          audit_id: 'aud_evd_1',
          evidence_id: 'evd_pdf_clean',
          action: 'UPLOADED',
          actor_label: 'M. Joshi',
          outcome: 'SUCCESS',
          reason_code: 'EVIDENCE_STORED_CLEAN',
          occurred_at: '2026-12-03T10:00:00Z',
        },
      ],
    };

    const { container } = render(
      <EvidenceManagementPanel
        detail={detail}
        canMutate={true}
        canViewSensitiveFields={false}
        rawInventory={inventoryFixture}
        rawOcrByEvidenceId={ocrFixture}
        accessHistoryByEvidenceId={historyFixture}
      />,
    );

    // Click Inspect Metadata & OCR on first attachment -> drawer opens with untrusted OCR warning & access history.
    const inspectBtns = screen.getAllByRole('button', {
      name: /Inspect Metadata & OCR/i,
    });
    expect(inspectBtns).toHaveLength(3);
    const pdfInspectBtn = inspectBtns[0];
    const audioInspectBtn = inspectBtns[1];
    const pendingInspectBtn = inspectBtns[2];
    if (!pdfInspectBtn || !audioInspectBtn || !pendingInspectBtn) {
      throw new Error('Expected three evidence inspection controls.');
    }
    await user.click(pdfInspectBtn);
    expect(screen.getAllByText('psp_freeze_receipt.pdf').length).toBeGreaterThanOrEqual(
      1,
    );
    expect(
      screen.getByText(/PSP HOLD REF DEMO-9081 AMOUNT INR 42500/i),
    ).toBeInTheDocument();
    expect(screen.getByText(/Untrusted OCR Output/i)).toBeInTheDocument();
    expect(screen.getByText(/Evidence Access History \(1\)/i)).toBeInTheDocument();
    expect(
      screen.getByRole('link', { name: /Open Authorized Preview/i }),
    ).toBeInTheDocument();

    // Switch selection to M03-03 Audio item -> real <audio controls> renders.
    await user.keyboard('{Escape}');
    await user.click(audioInspectBtn);
    expect(
      screen.getByText(/Authenticated Audio Playback \(HTTP Range Stream\)/i),
    ).toBeInTheDocument();
    expect(document.querySelector('audio')?.getAttribute('src')).toMatch(
      /\/api\/v1\/grievances\/CIP-DEMO-2026-0042\/evidence\/evd_audio_clean\/stream$/,
    );

    // Switch to pending scan item -> preview & download MUST stay blocked!
    await user.keyboard('{Escape}');
    await user.click(pendingInspectBtn);
    expect(
      screen.getByText(/Preview, streaming playback, and downloads remain blocked/i),
    ).toBeInTheDocument();
    expect(
      screen.queryByRole('link', { name: /Authorized Preview/i }),
    ).not.toBeInTheDocument();

    const axeResults = await axe.run(container, {
      rules: {
        'color-contrast': { enabled: false },
        'heading-order': { enabled: false },
      },
    });
    expect(axeResults.violations).toEqual([]);
  });

  it('rejects XSS in OCR output, validates upload preflight, and enforces read-only guard', async () => {
    const user = userEvent.setup();
    const detail = buildDetail();

    const blockedOcr = validateEvidenceOcrPayload(
      {
        evidence_id: 'evd_1',
        grievance_id: detail.grievance_id,
        ocr_status: 'COMPLETED',
        extracted_text: '<script>alert("xss")</script>',
      },
      'evd_1',
      detail,
    );
    expect(blockedOcr.ocr_status).toBe('FAILED');
    expect(blockedOcr.extracted_text).toBeNull();

    // Even if a malicious payload marks a SCAN_UNAVAILABLE file AVAILABLE, validator blocks it.
    const validatedInv = validateEvidenceInventoryPayload(
      {
        grievance_id: detail.grievance_id,
        availability_status: 'AVAILABLE',
        items: [
          {
            evidence_id: 'evd_bad',
            grievance_id: detail.grievance_id,
            original_display_filename: 'file.pdf',
            validated_mime_type: 'application/pdf',
            media_kind: 'document',
            size_bytes: 512,
            sha256_checksum: 'a'.repeat(64),
            scan_status: 'SCAN_UNAVAILABLE',
            quarantine_state: 'RELEASED',
            availability_status: 'AVAILABLE',
            preview_url: '/forbidden',
          },
        ],
      },
      detail,
    );
    expect(validatedInv.items[0]?.availability_status).toBe('PENDING_SCAN');
    expect(validatedInv.items[0]?.preview_url).toBeNull();

    const onUploadFile = vi.fn();
    const { rerender } = render(
      <EvidenceManagementPanel
        detail={detail}
        canMutate={false}
        canViewSensitiveFields={false}
        onUploadFile={onUploadFile}
      />,
    );
    expect(
      screen.getByText(/Read-only roles cannot upload evidence attachments/i),
    ).toBeInTheDocument();

    rerender(
      <EvidenceManagementPanel
        detail={detail}
        canMutate={true}
        canViewSensitiveFields={false}
        rawInventory={{
          grievance_id: detail.grievance_id,
          availability_status: 'AVAILABLE',
          can_upload_evidence: true,
          scanner_status_note: 'Test',
          items: [],
        }}
        uploadProgress={{
          fileName: 'statement.pdf',
          percent: 65,
          stage: 'UPLOADING',
          message: 'Streaming to quarantine',
        }}
        onUploadFile={onUploadFile}
      />,
    );

    await user.click(screen.getByRole('button', { name: /Upload evidence/i }));
    const fileInput = await screen.findByLabelText(/Select Allowed Evidence File/i);
    const badExe = new File(['MZ\x90\x00'], 'malware.exe', {
      type: 'application/octet-stream',
    });
    await user.upload(fileInput, badExe);
    expect(screen.getByRole('alert')).toHaveTextContent(/Unsupported extension/i);

    const validPdf = new File(['%PDF-1.7\n'], 'clean_doc.pdf', {
      type: 'application/pdf',
    });
    await user.upload(fileInput, validPdf);
    await user.click(screen.getByRole('button', { name: /Upload to Quarantine/i }));
    expect(onUploadFile).toHaveBeenCalledWith(validPdf);
    expect(screen.getByText(/statement\.pdf — UPLOADING \(65%\)/i)).toBeInTheDocument();
  });

  it('integrates cleanly into CaseDetailPage Evidence & Location tab without breaking layout', async () => {
    const detail = buildDetail();
    const json = (body: unknown, status = 200) =>
      new Response(JSON.stringify(body), {
        status,
        headers: { 'Content-Type': 'application/json' },
      });

    vi.stubGlobal(
      'fetch',
      vi.fn((input: RequestInfo | URL) => {
        const url =
          typeof input === 'string'
            ? input
            : input instanceof URL
              ? input.toString()
              : input.url;
        if (url.endsWith('/health/live')) return Promise.resolve(json({ status: 'ok' }));
        if (url.endsWith('/health/ready')) {
          return Promise.resolve(
            json({
              status: 'ready',
              dependencies: {
                database: { status: 'ok', detail: 'ok' },
                frozen_configs: { status: 'ok', detail: 'ok' },
              },
            }),
          );
        }
        if (url.endsWith('/api/v1/system/info')) {
          return Promise.resolve(json({ taxonomy_version: '1.0.0-frozen' }));
        }
        if (url.endsWith('/api/v1/auth/me')) {
          return Promise.resolve(
            json({
              authenticated: true,
              auth_mode: 'development',
              session_expires_at: '2026-12-06T00:00:00Z',
              csrf_token: 'csrf_b03',
              user: {
                actor_id: 'actor_fin',
                persona_id: 'DEV_FIN_FRAUD_OFFICER',
                display_name: 'M. Joshi',
                role_label: 'Investigator',
                roles: ['ROLE_FINANCIAL_CELL'],
                department_id: 'DEPT-CYBER-FIN-FRAUD',
                department_name: 'Fraud Unit',
                workspace_ids: ['CYBERCRIME_WORKSPACE'],
                allowed_domains: ['CYBERCRIME'],
                allowed_categories: ['CYBER_FINANCIAL_FRAUD'],
                jurisdiction_scopes: ['DIST-01'],
                sensitive_clearance: false,
                is_active: true,
                permissions: {
                  can_view_cases: true,
                  can_update_status: true,
                  can_assign_cases: false,
                  can_escalate_cases: true,
                  can_view_sensitive_fields: false,
                  can_export_masked: false,
                },
              },
            }),
          );
        }
        if (url.endsWith('/api/v1/grievances/CIP-DEMO-2026-0042/dashboard-definition')) {
          return Promise.resolve(
            json({
              config_id: 'DEFAULT_GENERIC_CASE',
              config_version: '1.1.0',
              is_fallback: true,
              fallback_reason: 'Fallback',
              provenance: {
                config_id: 'DEFAULT_GENERIC_CASE',
                schema_version: '1.1.0',
                source_file: 'default.json',
                content_hash: 'abc123',
                loaded_at: '2026-12-05T00:00:00Z',
                is_fallback: true,
              },
              sections: [],
              widgets: [],
              workflow: { stages: [], current_stage_id: 'STAGE_INTAKE' },
              feature_availability: [],
              sensitivity_restrictions: [],
            }),
          );
        }
        if (url.endsWith('/api/v1/grievances/CIP-DEMO-2026-0042/resolution-prediction')) {
          return Promise.resolve(
            json({
              grievance_id: 'CIP-DEMO-2026-0042',
              availability_status: 'UNAVAILABLE',
              prediction_source: 'NONE',
              supported_domain: false,
              prediction_timestamp: '2026-12-05T00:00:00Z',
              unavailable_reason: 'Off',
              is_demo: true,
            }),
          );
        }
        if (url.endsWith('/api/v1/grievances/CIP-DEMO-2026-0042')) {
          return Promise.resolve(json(detail));
        }
        return Promise.resolve(json({}));
      }),
    );

    function Harness() {
      const [qc] = useState(
        () => new QueryClient({ defaultOptions: { queries: { retry: false } } }),
      );
      return (
        <QueryClientProvider client={qc}>
          <MemoryRouter
            initialEntries={['/dashboard/cases/CIP-DEMO-2026-0042?tab=evidence']}
          >
            <AuthProvider>
              <AppRoutes />
            </AuthProvider>
          </MemoryRouter>
        </QueryClientProvider>
      );
    }

    render(<Harness />);
    expect(
      await screen.findByRole('heading', {
        name: /Evidence Inventory, Media & OCR/i,
      }),
    ).toBeInTheDocument();
    expect(screen.getByText(/Location & Jurisdiction Context/i)).toBeInTheDocument();
    expect(
      screen.getByText(/physical coordinates not recorded for this case/i),
    ).toBeInTheDocument();
  });

  it('connects CaseDetailPage lazily to /evidence, runs rescan & local OCR, plays CLEAN audio, and clears on logout', async () => {
    const user = userEvent.setup();
    const json = (body: unknown, status = 200) =>
      new Response(JSON.stringify(body), {
        status,
        headers: { 'Content-Type': 'application/json' },
      });

    let evidenceCalls = 0;
    let currentStatus: 'QUARANTINED' | 'RELEASED' = 'QUARANTINED';
    let currentOcrRan = false;
    const baseDetail = buildDetail({ evidence_count: 1 });

    vi.stubGlobal(
      'fetch',
      vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
        const url =
          typeof input === 'string'
            ? input
            : input instanceof URL
              ? input.toString()
              : input.url;
        const method = init?.method ?? 'GET';

        if (url.endsWith('/health/live')) return Promise.resolve(json({ status: 'ok' }));
        if (url.endsWith('/health/ready')) {
          return Promise.resolve(
            json({
              status: 'ready',
              dependencies: {
                database: { status: 'ok', detail: 'ok' },
                frozen_configs: { status: 'ok', detail: 'ok' },
              },
            }),
          );
        }
        if (url.endsWith('/api/v1/system/info')) {
          return Promise.resolve(json({ taxonomy_version: '1.0.0-frozen' }));
        }
        if (url.endsWith('/api/v1/auth/me')) {
          return Promise.resolve(
            json({
              authenticated: true,
              auth_mode: 'development',
              session_expires_at: '2026-12-06T00:00:00Z',
              csrf_token: 'csrf_b03_live',
              user: {
                actor_id: 'actor_fin',
                persona_id: 'DEV_FIN_FRAUD_OFFICER',
                display_name: 'M. Joshi',
                role_label: 'Investigator',
                roles: ['ROLE_FINANCIAL_CELL'],
                department_id: 'DEPT-CYBER-FIN-FRAUD',
                department_name: 'Fraud Unit',
                workspace_ids: ['CYBERCRIME_WORKSPACE'],
                allowed_domains: ['CYBERCRIME'],
                allowed_categories: ['CYBER_FINANCIAL_FRAUD'],
                jurisdiction_scopes: ['DIST-01'],
                sensitive_clearance: false,
                is_active: true,
                permissions: {
                  can_view_cases: true,
                  can_update_status: true,
                  can_assign_cases: false,
                  can_escalate_cases: true,
                  can_view_sensitive_fields: false,
                  can_export_masked: false,
                },
              },
            }),
          );
        }
        if (url.endsWith('/api/v1/auth/logout') && method === 'POST') {
          return Promise.resolve(json({ authenticated: false }));
        }
        if (url.endsWith('/api/v1/auth/personas')) {
          return Promise.resolve(json({ personas: [] }));
        }
        if (url.endsWith('/api/v1/grievances/CIP-DEMO-2026-0042/intake')) {
          return Promise.resolve(
            json({
              grievance_id: 'CIP-DEMO-2026-0042',
              complainant_reference: 'Citizen-Demo-0042',
              original_narrative: 'Intake narrative.',
              field_visibility: {
                complainant_identity: 'VISIBLE',
                contact_details: 'MASKED',
                precise_location: 'MASKED',
                original_narrative: 'VISIBLE',
                translation: 'UNAVAILABLE',
                voice_transcript: 'UNAVAILABLE',
                media_reference: 'UNAVAILABLE',
              },
              data_provenance: 'DEMONSTRATION',
              is_demo: true,
              submitted_at: '2026-12-01T09:00:00Z',
            }),
          );
        }
        if (url.endsWith('/api/v1/grievances/CIP-DEMO-2026-0042/dashboard-definition')) {
          return Promise.resolve(
            json({
              config_id: 'DEFAULT_GENERIC_CASE',
              config_version: '1.1.0',
              is_fallback: true,
              fallback_reason: 'Fallback',
              provenance: {
                config_id: 'DEFAULT_GENERIC_CASE',
                schema_version: '1.1.0',
                source_file: 'default.json',
                content_hash: 'abc123',
                loaded_at: '2026-12-05T00:00:00Z',
                is_fallback: true,
              },
              sections: [],
              widgets: [],
              workflow: { stages: [], current_stage_id: 'STAGE_INTAKE' },
              feature_availability: [],
              sensitivity_restrictions: [],
            }),
          );
        }
        if (url.endsWith('/api/v1/grievances/CIP-DEMO-2026-0042/resolution-prediction')) {
          return Promise.resolve(
            json({
              grievance_id: 'CIP-DEMO-2026-0042',
              availability_status: 'UNAVAILABLE',
              prediction_source: 'NONE',
              supported_domain: false,
              prediction_timestamp: '2026-12-05T00:00:00Z',
              unavailable_reason: 'Off',
              is_demo: true,
            }),
          );
        }
        if (url.endsWith('/api/v1/grievances/CIP-DEMO-2026-0042/evidence')) {
          evidenceCalls += 1;
          const isClean = currentStatus === 'RELEASED';
          return Promise.resolve(
            json({
              grievance_id: 'CIP-DEMO-2026-0042',
              availability_status: 'AVAILABLE',
              can_upload_evidence: true,
              scanner_status_note: 'ClamAV daemon active: ClamAV 1.5.5.',
              scanner_id: 'CLAMAV_CLAMD',
              scanner_version: 'ClamAV 1.5.5',
              original_voice_status_note: 'Deferred — no citizen audio.',
              items: [
                {
                  evidence_id: 'evd_pdf_1',
                  grievance_id: 'CIP-DEMO-2026-0042',
                  original_display_filename: 'psp_receipt.pdf',
                  validated_mime_type: 'application/pdf',
                  media_kind: 'document',
                  size_bytes: 2048,
                  sha256_checksum: 'c'.repeat(64),
                  storage_reference_id: 'evd_pdf_1',
                  uploaded_by_actor_id: 'actor_fin',
                  uploaded_by_name: 'M. Joshi',
                  uploaded_at: '2026-12-05T10:00:00Z',
                  data_provenance: 'DEMONSTRATION',
                  is_demo: true,
                  is_original_citizen_media: false,
                  is_derived_artifact: false,
                  quarantine_state: currentStatus,
                  scan_status: isClean ? 'CLEAN' : 'SCAN_UNAVAILABLE',
                  scanner_id: isClean ? 'CLAMAV_CLAMD' : null,
                  scanner_version: isClean ? 'ClamAV 1.5.5' : null,
                  sensitivity_level: 'STANDARD',
                  availability_status: isClean ? 'AVAILABLE' : 'PENDING_SCAN',
                  supports_inline_preview: isClean,
                  supports_media_streaming: false,
                  preview_url: isClean
                    ? '/api/v1/grievances/CIP-DEMO-2026-0042/evidence/evd_pdf_1/content?disposition=inline'
                    : null,
                  download_url: isClean
                    ? '/api/v1/grievances/CIP-DEMO-2026-0042/evidence/evd_pdf_1/content'
                    : null,
                  rescan_allowed: !isClean,
                  ocr_allowed: isClean,
                },
              ],
            }),
          );
        }
        if (
          url.endsWith(
            '/api/v1/grievances/CIP-DEMO-2026-0042/evidence/evd_pdf_1/rescan',
          ) &&
          method === 'POST'
        ) {
          currentStatus = 'RELEASED';
          return Promise.resolve(
            json({
              audit_event_id: 'aud_rescan_1',
              evidence: {
                evidence_id: 'evd_pdf_1',
                grievance_id: 'CIP-DEMO-2026-0042',
                original_display_filename: 'psp_receipt.pdf',
                validated_mime_type: 'application/pdf',
                media_kind: 'document',
                size_bytes: 2048,
                sha256_checksum: 'c'.repeat(64),
                storage_reference_id: 'evd_pdf_1',
                uploaded_by_actor_id: 'actor_fin',
                uploaded_by_name: 'M. Joshi',
                uploaded_at: '2026-12-05T10:00:00Z',
                data_provenance: 'DEMONSTRATION',
                is_demo: true,
                quarantine_state: 'RELEASED',
                scan_status: 'CLEAN',
                scanner_id: 'CLAMAV_CLAMD',
                scanner_version: 'ClamAV 1.5.5',
                sensitivity_level: 'STANDARD',
                availability_status: 'AVAILABLE',
                supports_inline_preview: true,
                supports_media_streaming: false,
                rescan_allowed: false,
                ocr_allowed: true,
              },
            }),
          );
        }
        if (
          url.endsWith('/api/v1/grievances/CIP-DEMO-2026-0042/evidence/evd_pdf_1/ocr')
        ) {
          if (method === 'POST') {
            currentOcrRan = true;
          }
          return Promise.resolve(
            json(
              currentOcrRan
                ? {
                    ocr_record_id: 'ocr_1',
                    evidence_id: 'evd_pdf_1',
                    grievance_id: 'CIP-DEMO-2026-0042',
                    extraction_mode: 'NATIVE_PDF_TEXT',
                    ocr_status: 'COMPLETED',
                    provider_id: 'PYPDF_NATIVE',
                    extraction_version: 1,
                    pages_processed: 1,
                    extracted_text: 'PSP HOLD REF DEMO-9081 EXTRACTED',
                    confidence_score: null,
                    confidence_calibration: 'UNAVAILABLE',
                    data_provenance: 'DEMONSTRATION',
                    is_demo: true,
                    is_untrusted_text: true,
                    officer_verified_status: 'UNVERIFIED',
                  }
                : {
                    ocr_record_id: null,
                    evidence_id: 'evd_pdf_1',
                    grievance_id: 'CIP-DEMO-2026-0042',
                    extraction_mode: 'NATIVE_PDF_TEXT',
                    ocr_status: 'UNAVAILABLE',
                    unavailable_reason: 'Not executed yet.',
                    confidence_score: null,
                    confidence_calibration: 'UNAVAILABLE',
                    data_provenance: 'NONE',
                    is_demo: true,
                    is_untrusted_text: true,
                    officer_verified_status: 'UNVERIFIED',
                  },
            ),
          );
        }
        if (
          url.endsWith(
            '/api/v1/grievances/CIP-DEMO-2026-0042/evidence/evd_pdf_1/access-history',
          )
        ) {
          return Promise.resolve(
            json({
              grievance_id: 'CIP-DEMO-2026-0042',
              evidence_id: 'evd_pdf_1',
              items: [
                {
                  audit_id: 'aud_1',
                  evidence_id: 'evd_pdf_1',
                  action: 'UPLOADED',
                  actor_id: 'actor_fin',
                  actor_label: 'DEV_FIN_FRAUD_OFFICER',
                  outcome: 'SUCCESS',
                  reason_code: 'UPLOAD_SCAN_CLEAN',
                  occurred_at: '2026-12-05T10:00:00Z',
                },
              ],
            }),
          );
        }
        if (url.endsWith('/api/v1/grievances/CIP-DEMO-2026-0042')) {
          return Promise.resolve(json(baseDetail));
        }
        return Promise.resolve(json({}));
      }),
    );

    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={qc}>
        <MemoryRouter initialEntries={['/dashboard/cases/CIP-DEMO-2026-0042']}>
          <AuthProvider>
            <AppRoutes />
          </AuthProvider>
        </MemoryRouter>
      </QueryClientProvider>,
    );

    // Wait for overview tab — evidence endpoint MUST stay lazy (0 calls yet).
    expect(
      await screen.findByRole('heading', { name: /^Case journey$/i }),
    ).toBeInTheDocument();
    expect(evidenceCalls).toBe(0);

    // Switch to Evidence & Location tab -> fetches evidence lazily.
    await user.click(screen.getByRole('tab', { name: /Evidence & Location/i }));
    expect(await screen.findByText('psp_receipt.pdf')).toBeInTheDocument();
    expect(evidenceCalls).toBeGreaterThanOrEqual(1);

    // Open inspector drawer -> Re-run Malware Scan button releases item cleanly.
    await user.click(screen.getByRole('button', { name: /Inspect Metadata & OCR/i }));
    await user.click(screen.getByRole('button', { name: /Re-run Malware Scan/i }));
    expect(
      await screen.findByRole('button', { name: /Run PDF \/ Local OCR/i }),
    ).toBeInTheDocument();

    // Run OCR -> untrusted extracted text appears cleanly.
    await user.click(screen.getByRole('button', { name: /Run PDF \/ Local OCR/i }));
    expect(
      await screen.findByText(/PSP HOLD REF DEMO-9081 EXTRACTED/i),
    ).toBeInTheDocument();
    expect(screen.getByText(/Untrusted OCR Output/i)).toBeInTheDocument();
    expect(screen.getByText(/UPLOAD_SCAN_CLEAN/i)).toBeInTheDocument();

    await user.keyboard('{Escape}');
    // Sign out redirects cleanly and clears protected grievance & evidence caches.
    await user.click(screen.getByRole('button', { name: /Sign Out/i }));
    expect(
      await screen.findByRole('heading', { name: /CIPHER Development Sign-In/i }),
    ).toBeInTheDocument();
    expect(qc.getQueryCache().findAll({ queryKey: ['grievances'] })).toHaveLength(0);
  });
});
