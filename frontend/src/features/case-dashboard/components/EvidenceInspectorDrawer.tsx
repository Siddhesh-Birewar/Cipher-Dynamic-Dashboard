import {
  Download,
  Eye,
  History,
  Lock,
  ScanText,
  ShieldCheck,
  Volume2,
} from 'lucide-react';
import { resolveApiAssetUrl } from '@/shared/api';
import {
  EditorialDrawer,
  EditorialLine,
  EditorialNotice,
} from '@/shared/components/editorial';
import { Button } from '@/shared/components/ui';
import type {
  EvidenceAccessEventItem,
  EvidenceMetadataItem,
  EvidenceOcrRecord,
} from './evidenceContracts';
import { formatCaseTimestamp } from './formatCaseDate';

export interface EvidenceInspectorDrawerProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  item: EvidenceMetadataItem | null;
  ocrRecord: EvidenceOcrRecord | null;
  accessHistory: EvidenceAccessEventItem[];
  isRescanning?: boolean;
  isRunningOcr?: boolean;
  onRescanEvidence?: (evidenceId: string) => void;
  onRunOcr?: (evidenceId: string) => void;
}

export function EvidenceInspectorDrawer({
  open,
  onOpenChange,
  item,
  ocrRecord,
  accessHistory,
  isRescanning = false,
  isRunningOcr = false,
  onRescanEvidence,
  onRunOcr,
}: EvidenceInspectorDrawerProps) {
  if (!item) return null;

  const isMissingObject = item.availability_status === 'MISSING_STORAGE_OBJECT';
  const canStreamOrPreview =
    item.availability_status === 'AVAILABLE' && item.scan_status === 'CLEAN';

  return (
    <EditorialDrawer
      open={open}
      onOpenChange={onOpenChange}
      title={item.original_display_filename}
      description={`${item.validated_mime_type} · ${item.media_kind.toUpperCase()} · ${formatCaseTimestamp(item.uploaded_at).conciseDisplay}`}
    >
      <div className="space-y-5 text-xs">
        <div className="space-y-2 border-b border-[var(--cipher-editorial-line)] pb-4">
          <p className="text-[11px] font-semibold uppercase tracking-[0.07em] text-[var(--cipher-text-muted)]">
            Integrity &amp; Scan Status
          </p>
          <EditorialLine
            label="Storage Status"
            value={
              isMissingObject ? 'Object Absent from Store' : item.availability_status
            }
          />
          <EditorialLine
            label="Malware & Quarantine"
            value={`${item.scan_status} · ${item.quarantine_state}`}
          />
          <EditorialLine label="Sensitivity Tier" value={item.sensitivity_level} />
          <details className="pt-1">
            <summary className="cursor-pointer select-none text-[11px] font-medium text-[var(--cipher-text-secondary)] hover:text-[var(--cipher-text-primary)]">
              Security &amp; hash details
            </summary>
            <div className="mt-2 space-y-1 rounded-[var(--cipher-radius-xs)] border border-[var(--cipher-editorial-line)] bg-[var(--cipher-bg)] px-2.5 py-2">
              <EditorialLine
                label="Scanner Engine"
                value={
                  item.scanner_id
                    ? `${item.scanner_id} ${item.scanner_version ?? ''}`.trim()
                    : 'No verified scan recorded'
                }
              />
              <EditorialLine
                label="SHA-256 Digest"
                value={
                  <span className="break-all font-mono text-[11px]">
                    {item.sha256_checksum}
                  </span>
                }
              />
              <EditorialLine
                label="Opaque Storage Ref"
                value={
                  <span className="break-all font-mono text-[11px]">
                    {item.storage_reference_id}
                  </span>
                }
              />
              <EditorialLine
                label="Uploaded Timestamp"
                value={formatCaseTimestamp(item.uploaded_at).localDisplay}
              />
            </div>
          </details>
        </div>

        {item.rescan_allowed && typeof onRescanEvidence === 'function' ? (
          <div>
            <Button
              type="button"
              size="sm"
              variant="secondary"
              disabled={isRescanning}
              onClick={() => {
                onRescanEvidence(item.evidence_id);
              }}
            >
              <ShieldCheck className="h-3.5 w-3.5" aria-hidden="true" />
              {isRescanning ? 'Scanning Quarantine…' : 'Re-run Malware Scan'}
            </Button>
          </div>
        ) : null}

        <div className="space-y-2 border-b border-[var(--cipher-editorial-line)] pb-4">
          <p className="text-[11px] font-semibold uppercase tracking-[0.07em] text-[var(--cipher-text-muted)]">
            Authorized Media &amp; Download
          </p>
          {!canStreamOrPreview ? (
            <EditorialNotice tone="warning">
              <span className="inline-flex items-center gap-1.5">
                <Lock className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                {isMissingObject
                  ? 'Preview and downloads are unavailable because the backing object is absent from storage.'
                  : 'Preview, streaming playback, and downloads remain blocked until malware scanning confirms CLEAN.'}
              </span>
            </EditorialNotice>
          ) : (
            <div className="space-y-2.5">
              <div className="flex flex-wrap gap-2">
                {item.preview_url && item.supports_inline_preview ? (
                  <Button variant="secondary" size="sm" asChild>
                    <a
                      href={resolveApiAssetUrl(item.preview_url)}
                      target="_blank"
                      rel="noopener noreferrer"
                    >
                      <Eye className="h-3.5 w-3.5" aria-hidden="true" />
                      Open Authorized Preview
                    </a>
                  </Button>
                ) : null}
                {item.download_url ? (
                  <Button variant="outline" size="sm" asChild>
                    <a href={resolveApiAssetUrl(item.download_url)} download>
                      <Download className="h-3.5 w-3.5" aria-hidden="true" />
                      Download Verified Copy
                    </a>
                  </Button>
                ) : null}
              </div>

              {item.media_kind === 'audio' && item.stream_url ? (
                <div className="space-y-1.5 pt-1">
                  <p className="inline-flex items-center gap-1.5 font-medium text-[var(--cipher-text-primary)]">
                    <Volume2 className="h-3.5 w-3.5" aria-hidden="true" />
                    Authenticated Audio Playback (HTTP Range Stream)
                  </p>
                  <audio
                    controls
                    preload="metadata"
                    crossOrigin="use-credentials"
                    src={resolveApiAssetUrl(item.stream_url)}
                    className="w-full"
                  />
                </div>
              ) : item.media_kind === 'video' && item.stream_url ? (
                <video
                  controls
                  preload="metadata"
                  crossOrigin="use-credentials"
                  src={resolveApiAssetUrl(item.stream_url)}
                  className="max-h-64 w-full rounded-[var(--cipher-radius-xs)]"
                />
              ) : null}
            </div>
          )}
        </div>

        <div className="space-y-2 border-b border-[var(--cipher-editorial-line)] pb-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <p className="inline-flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-[0.07em] text-[var(--cipher-text-muted)]">
              <ScanText className="h-3.5 w-3.5" aria-hidden="true" />
              OCR Extraction ({ocrRecord?.ocr_status ?? 'UNAVAILABLE'})
            </p>
            {item.ocr_allowed && typeof onRunOcr === 'function' ? (
              <Button
                type="button"
                size="sm"
                variant="outline"
                disabled={isRunningOcr}
                onClick={() => {
                  onRunOcr(item.evidence_id);
                }}
              >
                {isRunningOcr
                  ? 'Extracting OCR…'
                  : ocrRecord?.ocr_status === 'COMPLETED'
                    ? 'Re-run OCR Extraction'
                    : 'Run PDF / Local OCR'}
              </Button>
            ) : null}
          </div>
          {ocrRecord?.ocr_status === 'COMPLETED' ? (
            <div className="space-y-1.5">
              <EditorialNotice tone="brass">
                Untrusted OCR output ({ocrRecord.extraction_mode}) — verify against
                original attachment.
              </EditorialNotice>
              <pre className="max-h-48 overflow-y-auto whitespace-pre-wrap rounded-[var(--cipher-radius-xs)] border border-[var(--cipher-editorial-line)] bg-[var(--cipher-bg)] p-2.5 font-mono text-[11px] text-[var(--cipher-text-primary)]">
                {ocrRecord.extracted_text}
              </pre>
            </div>
          ) : (
            <p className="text-[var(--cipher-text-secondary)]">
              {ocrRecord?.failure_reason ??
                ocrRecord?.unavailable_reason ??
                'OCR extraction unavailable or not executed for this file.'}
            </p>
          )}
        </div>

        <div className="space-y-2">
          <p className="inline-flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-[0.07em] text-[var(--cipher-text-muted)]">
            <History className="h-3.5 w-3.5" aria-hidden="true" />
            Evidence Access History ({String(accessHistory.length)})
          </p>
          {accessHistory.length === 0 ? (
            <p className="italic text-[var(--cipher-text-secondary)]">
              No recorded preview or download events yet.
            </p>
          ) : (
            <ul className="space-y-1.5 text-[var(--cipher-text-secondary)]">
              {accessHistory.map((evt) => (
                <li
                  key={evt.audit_id}
                  className="border-b border-[var(--cipher-editorial-row)] pb-1.5 last:border-b-0"
                >
                  <span className="font-semibold text-[var(--cipher-text-primary)]">
                    {evt.action}
                  </span>{' '}
                  ({evt.outcome}
                  {evt.reason_code ? ` · ${evt.reason_code}` : ''}) · {evt.actor_label} ·{' '}
                  {formatCaseTimestamp(evt.occurred_at).localDisplay}
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>
    </EditorialDrawer>
  );
}
