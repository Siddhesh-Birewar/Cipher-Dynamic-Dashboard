import type { GrievanceDetail } from '@/shared/api';

export type EvidenceMediaKind = 'document' | 'image' | 'audio' | 'video';
export type EvidenceQuarantineState = 'QUARANTINED' | 'RELEASED' | 'REJECTED';
export type EvidenceScanStatus =
  'PENDING_SCAN' | 'SCAN_UNAVAILABLE' | 'CLEAN' | 'INFECTED' | 'SCAN_FAILED';
export type EvidenceAvailabilityStatus =
  | 'AVAILABLE'
  | 'PENDING_SCAN'
  | 'SCAN_BLOCKED'
  | 'UNAVAILABLE'
  | 'MISSING_STORAGE_OBJECT'
  | 'RESTRICTED_REDACTION';
export type EvidenceSensitivityLevel =
  'STANDARD' | 'SENSITIVE_PII' | 'RESTRICTED_SAFEGUARDING';
export type EvidenceProvenance = 'NONE' | 'DEMONSTRATION' | 'SYNTHETIC' | 'VERIFIED_REAL';

export type OcrMode =
  'NATIVE_PDF_TEXT' | 'SCANNED_DOCUMENT_OCR' | 'IMAGE_OCR' | 'UNSUPPORTED_MEDIA';
export type OcrStatus =
  'UNAVAILABLE' | 'PENDING' | 'COMPLETED' | 'FAILED' | 'UNSUPPORTED';

export interface EvidenceMetadataItem {
  evidence_id: string;
  grievance_id: string;
  original_display_filename: string;
  validated_mime_type: string;
  media_kind: EvidenceMediaKind;
  size_bytes: number;
  sha256_checksum: string;
  storage_reference_id: string;
  uploaded_by_actor_id: string;
  uploaded_by_name: string;
  uploaded_at: string;
  data_provenance: EvidenceProvenance;
  is_demo: boolean;
  is_original_citizen_media?: boolean;
  is_derived_artifact?: boolean;
  quarantine_state: EvidenceQuarantineState;
  scan_status: EvidenceScanStatus;
  scanner_id?: string | null;
  scanner_version?: string | null;
  scanner_definitions_info?: string | null;
  scanned_at?: string | null;
  sensitivity_level: EvidenceSensitivityLevel;
  availability_status: EvidenceAvailabilityStatus;
  unavailable_reason?: string | null;
  supports_inline_preview?: boolean;
  supports_media_streaming?: boolean;
  preview_url?: string | null;
  download_url?: string | null;
  stream_url?: string | null;
  rescan_allowed?: boolean;
  ocr_allowed?: boolean;
  retention_policy_code?: string | null;
  legal_hold_active?: boolean;
}

export interface EvidenceOcrRecord {
  ocr_record_id?: string | null;
  evidence_id: string;
  grievance_id: string;
  extraction_mode: OcrMode;
  ocr_status: OcrStatus;
  unavailable_reason?: string | null;
  provider_id?: string | null;
  provider_version?: string | null;
  model_name?: string | null;
  extraction_version?: number;
  source_sha256_checksum?: string | null;
  pages_processed?: number | null;
  page_limit_applied?: boolean;
  truncated_output?: boolean;
  extracted_text?: string | null;
  confidence_score?: number | null;
  confidence_calibration?: 'CALIBRATED' | 'UNCALIBRATED' | 'UNAVAILABLE';
  data_provenance: EvidenceProvenance;
  is_demo: boolean;
  is_untrusted_text: true;
  officer_verified_status: 'UNVERIFIED' | 'OFFICER_VERIFIED';
  processed_at?: string | null;
  failure_reason?: string | null;
}

export interface EvidenceAccessEventItem {
  audit_id: string;
  evidence_id: string;
  action:
    | 'UPLOADED'
    | 'SCAN_UPDATED'
    | 'PREVIEWED'
    | 'DOWNLOADED'
    | 'STREAMED'
    | 'OCR_ACCESSED'
    | 'OCR_EXECUTED'
    | 'DENIED';
  actor_id?: string | null;
  actor_label: string;
  outcome: 'SUCCESS' | 'DENIED';
  reason_code: string;
  occurred_at: string;
}

export interface EvidenceInventoryPayload {
  grievance_id: string;
  availability_status: 'AVAILABLE' | 'UNAVAILABLE' | 'RESTRICTED_REDACTION';
  unavailable_reason?: string | null;
  can_upload_evidence: boolean;
  scanner_status_note: string;
  scanner_id?: string | null;
  scanner_version?: string | null;
  original_voice_evidence_id?: string | null;
  original_voice_status_note?: string | null;
  items: EvidenceMetadataItem[];
}

export interface UploadProgressState {
  fileName: string;
  percent: number;
  stage: 'VALIDATING' | 'UPLOADING' | 'QUARANTINED' | 'COMPLETED' | 'REJECTED';
  message?: string;
}

export const DEFAULT_MAX_UPLOAD_BYTES = 10 * 1024 * 1024;
export const ALLOWED_EVIDENCE_EXTENSIONS = new Set([
  '.pdf',
  '.png',
  '.jpg',
  '.jpeg',
  '.webp',
  '.wav',
  '.ogg',
  '.mp3',
  '.mp4',
  '.m4a',
  '.webm',
  '.txt',
  '.log',
  '.csv',
]);

const UNSAFE_MARKUP_RE = /<\s*script|javascript:|onerror\s*=|onload\s*=/i;
const VALID_MEDIA_KINDS = new Set<EvidenceMediaKind>([
  'document',
  'image',
  'audio',
  'video',
]);
const VALID_SCAN_STATUSES = new Set<EvidenceScanStatus>([
  'PENDING_SCAN',
  'SCAN_UNAVAILABLE',
  'CLEAN',
  'INFECTED',
  'SCAN_FAILED',
]);

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

function isSafeString(value: unknown): value is string {
  return typeof value === 'string' && !UNSAFE_MARKUP_RE.test(value);
}

export function formatEvidenceSize(bytes: number): string {
  if (!Number.isFinite(bytes) || bytes < 0) return '0 B';
  if (bytes < 1024) return `${String(bytes)} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

export function validateUploadPreflight(
  file: { name: string; size: number },
  maxBytes: number = DEFAULT_MAX_UPLOAD_BYTES,
): { ok: true; safeName: string } | { ok: false; error: string } {
  const trimmed = file.name.trim();
  if (
    !trimmed ||
    trimmed.includes('..') ||
    trimmed.includes('/') ||
    trimmed.includes('\\')
  ) {
    return {
      ok: false,
      error: 'Unsafe filename or path traversal characters rejected.',
    };
  }
  const dotIdx = trimmed.lastIndexOf('.');
  const ext = dotIdx >= 0 ? trimmed.slice(dotIdx).toLowerCase() : '';
  if (!ALLOWED_EVIDENCE_EXTENSIONS.has(ext)) {
    return {
      ok: false,
      error: `Unsupported extension '${ext || 'none'}'. Executables, HTML, and SVG are blocked.`,
    };
  }
  if (file.size <= 0) {
    return { ok: false, error: 'Empty files cannot be uploaded as evidence.' };
  }
  if (file.size > maxBytes) {
    return {
      ok: false,
      error: `File exceeds ${formatEvidenceSize(maxBytes)} upload limit.`,
    };
  }
  return { ok: true, safeName: trimmed };
}

export function buildUnavailableEvidenceInventory(
  detail: GrievanceDetail,
  reason?: string,
): EvidenceInventoryPayload {
  return {
    grievance_id: detail.grievance_id,
    availability_status: 'UNAVAILABLE',
    unavailable_reason:
      reason ??
      'Evidence vault API persistence and malware scanning pipeline await B03 shared contract approval.',
    can_upload_evidence: false,
    scanner_status_note:
      'Malware scanner unavailable (Fail-closed: unscanned uploads remain quarantined).',
    items: [],
  };
}

export function validateEvidenceInventoryPayload(
  raw: unknown,
  detail: GrievanceDetail,
): EvidenceInventoryPayload {
  if (!isRecord(raw) || raw.grievance_id !== detail.grievance_id) {
    return buildUnavailableEvidenceInventory(
      detail,
      'Evidence inventory failed schema verification and was isolated.',
    );
  }
  const rawItems = Array.isArray(raw.items) ? raw.items : [];
  const validItems: EvidenceMetadataItem[] = [];

  for (const entry of rawItems) {
    if (
      !isRecord(entry) ||
      entry.grievance_id !== detail.grievance_id ||
      !isSafeString(entry.evidence_id) ||
      !isSafeString(entry.original_display_filename) ||
      !isSafeString(entry.validated_mime_type) ||
      !VALID_MEDIA_KINDS.has(entry.media_kind as EvidenceMediaKind) ||
      !VALID_SCAN_STATUSES.has(entry.scan_status as EvidenceScanStatus) ||
      typeof entry.size_bytes !== 'number'
    ) {
      continue;
    }

    const scanStatus = entry.scan_status as EvidenceScanStatus;
    const quarantineState =
      entry.quarantine_state === 'RELEASED' ||
      entry.quarantine_state === 'QUARANTINED' ||
      entry.quarantine_state === 'REJECTED'
        ? entry.quarantine_state
        : 'QUARANTINED';

    // Never allow client display to treat quarantined/unscanned items as AVAILABLE.
    const safeAvailability: EvidenceAvailabilityStatus =
      scanStatus === 'CLEAN' && quarantineState === 'RELEASED'
        ? ((entry.availability_status as EvidenceAvailabilityStatus | undefined) ??
          'AVAILABLE')
        : scanStatus === 'INFECTED' || scanStatus === 'SCAN_FAILED'
          ? 'SCAN_BLOCKED'
          : 'PENDING_SCAN';

    validItems.push({
      evidence_id: entry.evidence_id,
      grievance_id: detail.grievance_id,
      original_display_filename: entry.original_display_filename,
      validated_mime_type: entry.validated_mime_type,
      media_kind: entry.media_kind as EvidenceMediaKind,
      size_bytes: entry.size_bytes,
      sha256_checksum: isSafeString(entry.sha256_checksum)
        ? entry.sha256_checksum
        : 'unverified',
      storage_reference_id: isSafeString(entry.storage_reference_id)
        ? entry.storage_reference_id
        : 'opaque',
      uploaded_by_actor_id: isSafeString(entry.uploaded_by_actor_id)
        ? entry.uploaded_by_actor_id
        : 'unknown',
      uploaded_by_name: isSafeString(entry.uploaded_by_name)
        ? entry.uploaded_by_name
        : 'Authorized Officer',
      uploaded_at: isSafeString(entry.uploaded_at)
        ? entry.uploaded_at
        : detail.submitted_at,
      data_provenance:
        entry.data_provenance === 'DEMONSTRATION' ||
        entry.data_provenance === 'SYNTHETIC' ||
        entry.data_provenance === 'VERIFIED_REAL'
          ? entry.data_provenance
          : 'NONE',
      is_demo: Boolean(entry.is_demo ?? detail.is_demo),
      is_original_citizen_media: Boolean(entry.is_original_citizen_media),
      is_derived_artifact: Boolean(entry.is_derived_artifact),
      quarantine_state: quarantineState,
      scan_status: scanStatus,
      scanner_id: isSafeString(entry.scanner_id) ? entry.scanner_id : null,
      scanner_version: isSafeString(entry.scanner_version) ? entry.scanner_version : null,
      scanner_definitions_info: isSafeString(entry.scanner_definitions_info)
        ? entry.scanner_definitions_info
        : null,
      scanned_at: isSafeString(entry.scanned_at) ? entry.scanned_at : null,
      sensitivity_level:
        entry.sensitivity_level === 'SENSITIVE_PII' ||
        entry.sensitivity_level === 'RESTRICTED_SAFEGUARDING'
          ? entry.sensitivity_level
          : 'STANDARD',
      availability_status: safeAvailability,
      unavailable_reason: isSafeString(entry.unavailable_reason)
        ? entry.unavailable_reason
        : null,
      supports_inline_preview:
        Boolean(entry.supports_inline_preview) && safeAvailability === 'AVAILABLE',
      supports_media_streaming:
        Boolean(entry.supports_media_streaming) && safeAvailability === 'AVAILABLE',
      preview_url:
        safeAvailability === 'AVAILABLE' && isSafeString(entry.preview_url)
          ? entry.preview_url
          : null,
      download_url:
        safeAvailability === 'AVAILABLE' && isSafeString(entry.download_url)
          ? entry.download_url
          : null,
      stream_url:
        safeAvailability === 'AVAILABLE' && isSafeString(entry.stream_url)
          ? entry.stream_url
          : null,
      rescan_allowed: Boolean(entry.rescan_allowed),
      ocr_allowed: Boolean(entry.ocr_allowed) && safeAvailability === 'AVAILABLE',
      retention_policy_code: isSafeString(entry.retention_policy_code)
        ? entry.retention_policy_code
        : null,
      legal_hold_active: Boolean(entry.legal_hold_active),
    });
  }

  return {
    grievance_id: detail.grievance_id,
    availability_status:
      raw.availability_status === 'AVAILABLE' ||
      raw.availability_status === 'RESTRICTED_REDACTION'
        ? raw.availability_status
        : 'UNAVAILABLE',
    unavailable_reason: isSafeString(raw.unavailable_reason)
      ? raw.unavailable_reason
      : null,
    can_upload_evidence: Boolean(raw.can_upload_evidence),
    scanner_status_note: isSafeString(raw.scanner_status_note)
      ? raw.scanner_status_note
      : 'Malware scan gating enforced prior to access.',
    scanner_id: isSafeString(raw.scanner_id) ? raw.scanner_id : null,
    scanner_version: isSafeString(raw.scanner_version) ? raw.scanner_version : null,
    original_voice_evidence_id: isSafeString(raw.original_voice_evidence_id)
      ? raw.original_voice_evidence_id
      : null,
    original_voice_status_note: isSafeString(raw.original_voice_status_note)
      ? raw.original_voice_status_note
      : null,
    items: validItems,
  };
}

export function validateEvidenceOcrPayload(
  raw: unknown,
  evidenceId: string,
  detail: GrievanceDetail,
): EvidenceOcrRecord {
  if (
    !isRecord(raw) ||
    raw.evidence_id !== evidenceId ||
    raw.grievance_id !== detail.grievance_id ||
    (raw.extracted_text !== null &&
      raw.extracted_text !== undefined &&
      !isSafeString(raw.extracted_text))
  ) {
    return {
      ocr_record_id: null,
      evidence_id: evidenceId,
      grievance_id: detail.grievance_id,
      extraction_mode: 'SCANNED_DOCUMENT_OCR',
      ocr_status: 'FAILED',
      extracted_text: null,
      confidence_score: null,
      failure_reason:
        'OCR output failed safety or attribution validation and was blocked.',
      data_provenance: 'NONE',
      is_demo: detail.is_demo,
      is_untrusted_text: true,
      officer_verified_status: 'UNVERIFIED',
    };
  }

  const ocrStatus: OcrStatus =
    raw.ocr_status === 'COMPLETED' ||
    raw.ocr_status === 'PENDING' ||
    raw.ocr_status === 'FAILED' ||
    raw.ocr_status === 'UNSUPPORTED'
      ? raw.ocr_status
      : 'UNAVAILABLE';

  const hasTextForbidden =
    ocrStatus !== 'COMPLETED' && Boolean(raw.extracted_text || raw.confidence_score);
  if (hasTextForbidden) {
    return {
      ocr_record_id: null,
      evidence_id: evidenceId,
      grievance_id: detail.grievance_id,
      extraction_mode: 'SCANNED_DOCUMENT_OCR',
      ocr_status: 'FAILED',
      extracted_text: null,
      confidence_score: null,
      failure_reason: 'Non-completed OCR response illegally attached extracted output.',
      data_provenance: 'NONE',
      is_demo: detail.is_demo,
      is_untrusted_text: true,
      officer_verified_status: 'UNVERIFIED',
    };
  }

  return {
    ocr_record_id: isSafeString(raw.ocr_record_id) ? raw.ocr_record_id : null,
    evidence_id: evidenceId,
    grievance_id: detail.grievance_id,
    extraction_mode:
      raw.extraction_mode === 'NATIVE_PDF_TEXT' ||
      raw.extraction_mode === 'IMAGE_OCR' ||
      raw.extraction_mode === 'UNSUPPORTED_MEDIA'
        ? raw.extraction_mode
        : 'SCANNED_DOCUMENT_OCR',
    ocr_status: ocrStatus,
    unavailable_reason: isSafeString(raw.unavailable_reason)
      ? raw.unavailable_reason
      : null,
    provider_id: isSafeString(raw.provider_id) ? raw.provider_id : null,
    provider_version: isSafeString(raw.provider_version) ? raw.provider_version : null,
    model_name: isSafeString(raw.model_name) ? raw.model_name : null,
    extraction_version:
      typeof raw.extraction_version === 'number' ? raw.extraction_version : 1,
    source_sha256_checksum: isSafeString(raw.source_sha256_checksum)
      ? raw.source_sha256_checksum
      : null,
    pages_processed: typeof raw.pages_processed === 'number' ? raw.pages_processed : null,
    page_limit_applied: Boolean(raw.page_limit_applied),
    truncated_output: Boolean(raw.truncated_output),
    extracted_text: isSafeString(raw.extracted_text) ? raw.extracted_text : null,
    confidence_score:
      typeof raw.confidence_score === 'number' &&
      Number.isFinite(raw.confidence_score) &&
      raw.confidence_score >= 0 &&
      raw.confidence_score <= 1
        ? raw.confidence_score
        : null,
    confidence_calibration:
      raw.confidence_calibration === 'CALIBRATED' ||
      raw.confidence_calibration === 'UNCALIBRATED'
        ? raw.confidence_calibration
        : 'UNAVAILABLE',
    data_provenance:
      raw.data_provenance === 'DEMONSTRATION' ||
      raw.data_provenance === 'SYNTHETIC' ||
      raw.data_provenance === 'VERIFIED_REAL'
        ? raw.data_provenance
        : 'NONE',
    is_demo: Boolean(raw.is_demo ?? detail.is_demo),
    is_untrusted_text: true,
    officer_verified_status:
      raw.officer_verified_status === 'OFFICER_VERIFIED'
        ? 'OFFICER_VERIFIED'
        : 'UNVERIFIED',
    processed_at: isSafeString(raw.processed_at) ? raw.processed_at : null,
    failure_reason: isSafeString(raw.failure_reason) ? raw.failure_reason : null,
  };
}
