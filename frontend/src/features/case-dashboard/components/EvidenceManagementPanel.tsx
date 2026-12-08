import { useId, useState } from 'react';
import {
  Download,
  Eye,
  FileSearch,
  History,
  Lock,
  RefreshCw,
  ScanText,
  ShieldAlert,
  ShieldCheck,
  Upload,
  Volume2,
} from 'lucide-react';
import { resolveApiAssetUrl, type GrievanceDetail } from '@/shared/api';
import { InformationCard, KeyValueList } from '@/shared/components/data-display';
import {
  EmptyState,
  ErrorState,
  LoadingSkeleton,
  UnavailableState,
} from '@/shared/components/feedback';
import { EvidenceFileCard } from '@/shared/components/grievance';
import { Button } from '@/shared/components/ui';
import { cn } from '@/shared/utils/cn';
import { EvidenceInspectorDrawer } from './EvidenceInspectorDrawer';
import {
  buildUnavailableEvidenceInventory,
  type EvidenceAccessEventItem,
  type EvidenceInventoryPayload,
  type EvidenceMetadataItem,
  type EvidenceOcrRecord,
  formatEvidenceSize,
  type UploadProgressState,
  validateEvidenceInventoryPayload,
  validateEvidenceOcrPayload,
  validateUploadPreflight,
} from './evidenceContracts';
import { formatCaseTimestamp } from './formatCaseDate';

export interface EvidenceManagementPanelProps {
  detail: GrievanceDetail;
  canMutate: boolean;
  canViewSensitiveFields: boolean;
  rawInventory?: unknown;
  rawOcrByEvidenceId?: Record<string, unknown>;
  accessHistoryByEvidenceId?: Record<string, EvidenceAccessEventItem[]>;
  isLoading?: boolean;
  errorMessage?: string | null;
  uploadProgress?: UploadProgressState | null;
  selectedEvidenceId?: string | null;
  onSelectEvidenceId?: (evidenceId: string) => void;
  onRetry?: () => void;
  onRefresh?: () => void;
  onUploadFile?: (file: File) => void;
  onRescanEvidence?: (evidenceId: string) => void;
  isRescanningEvidence?: boolean;
  onRunOcr?: (evidenceId: string) => void;
  isRunningOcr?: boolean;
  actionFeedback?: string | null;
  actionError?: string | null;
  className?: string;
}

function mapCardScanStatus(
  item: EvidenceMetadataItem,
): 'CLEAN' | 'PENDING' | 'RESTRICTED' | 'MISSING' {
  if (item.availability_status === 'MISSING_STORAGE_OBJECT') {
    return 'MISSING';
  }
  if (
    item.scan_status === 'INFECTED' ||
    item.scan_status === 'SCAN_FAILED' ||
    item.availability_status === 'RESTRICTED_REDACTION' ||
    item.sensitivity_level === 'RESTRICTED_SAFEGUARDING'
  ) {
    return 'RESTRICTED';
  }
  if (item.scan_status === 'CLEAN' && item.quarantine_state === 'RELEASED') {
    return 'CLEAN';
  }
  return 'PENDING';
}

function describeBlockedEvidence(item: EvidenceMetadataItem): string | undefined {
  if (item.unavailable_reason) {
    return item.unavailable_reason;
  }
  if (item.scan_status === 'INFECTED') {
    return 'Malware detected — file quarantined and permanently blocked from preview/download.';
  }
  if (item.scan_status === 'SCAN_UNAVAILABLE') {
    return 'Malware scanner unavailable — access stays blocked until verified CLEAN scan.';
  }
  if (item.scan_status === 'PENDING_SCAN' || item.quarantine_state === 'QUARANTINED') {
    return 'Evidence is quarantined pending malware scan completion.';
  }
  if (item.availability_status === 'MISSING_STORAGE_OBJECT') {
    return 'Expected storage object could not be located in private evidence store.';
  }
  return undefined;
}

export function EvidenceManagementPanel({
  detail,
  canMutate,
  canViewSensitiveFields,
  rawInventory,
  rawOcrByEvidenceId = {},
  accessHistoryByEvidenceId = {},
  isLoading = false,
  errorMessage = null,
  uploadProgress = null,
  selectedEvidenceId: controlledSelectedId,
  onSelectEvidenceId,
  onRetry,
  onRefresh,
  onUploadFile,
  onRescanEvidence,
  isRescanningEvidence = false,
  onRunOcr,
  isRunningOcr = false,
  actionFeedback = null,
  actionError = null,
  className,
}: EvidenceManagementPanelProps) {
  const fileInputId = useId();
  const [internalSelectedId, setInternalSelectedId] = useState<string | null>(null);
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [preflightError, setPreflightError] = useState<string | null>(null);

  const inventory: EvidenceInventoryPayload =
    rawInventory !== undefined && rawInventory !== null
      ? validateEvidenceInventoryPayload(rawInventory, detail)
      : buildUnavailableEvidenceInventory(detail);

  const effectiveSelectedId = controlledSelectedId ?? internalSelectedId;
  const activeItem =
    inventory.items.find((item) => item.evidence_id === effectiveSelectedId) ??
    inventory.items[0] ??
    null;

  function handleSelectEvidence(evidenceId: string) {
    setInternalSelectedId(evidenceId);
    onSelectEvidenceId?.(evidenceId);
  }

  const rawOcr = activeItem ? rawOcrByEvidenceId[activeItem.evidence_id] : undefined;
  const ocrRecord: EvidenceOcrRecord | null =
    activeItem && rawOcr !== undefined
      ? validateEvidenceOcrPayload(rawOcr, activeItem.evidence_id, detail)
      : null;

  const activeHistory: EvidenceAccessEventItem[] = activeItem
    ? (accessHistoryByEvidenceId[activeItem.evidence_id] ?? [])
    : [];

  function handleFileChange(event: React.ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0] ?? null;
    setSelectedFile(file);
    if (!file) {
      setPreflightError(null);
      return;
    }
    const check = validateUploadPreflight(file);
    setPreflightError(check.ok ? null : check.error);
  }

  function handleUploadClick() {
    if (!selectedFile || !onUploadFile || !canMutate) {
      return;
    }
    const check = validateUploadPreflight(selectedFile);
    if (!check.ok) {
      setPreflightError(check.error);
      return;
    }
    setPreflightError(null);
    onUploadFile(selectedFile);
  }

  const canUploadUi =
    canMutate && inventory.can_upload_evidence && typeof onUploadFile === 'function';

  return (
    <InformationCard
      className={className}
      title="Evidence Vault, Media & OCR Foundation (M07 · M03-03)"
      description="Private quarantine-gated storage, integrity verification, authenticated streaming, and untrusted OCR boundary"
      headerAction={
        <div className="flex items-center gap-2">
          {typeof onRefresh === 'function' ? (
            <Button
              type="button"
              size="sm"
              variant="outline"
              onClick={onRefresh}
              disabled={isLoading}
            >
              <RefreshCw className="h-3 w-3" aria-hidden="true" />
              Refresh Vault
            </Button>
          ) : null}
          <span className="rounded-[var(--cipher-radius-xs)] border border-[var(--cipher-border-strong)] bg-[var(--cipher-surface-elevated)] px-2 py-0.5 font-mono text-[11px] text-[var(--cipher-text-secondary)]">
            {String(
              inventory.items.length > 0 ? inventory.items.length : detail.evidence_count,
            )}{' '}
            Ref(s)
          </span>
        </div>
      }
      footer={
        <span>
          Original uploaded bytes remain immutable; OCR text is untrusted input requiring
          officer verification.
        </span>
      }
    >
      <div className="space-y-4">
        {isLoading ? (
          <LoadingSkeleton
            lines={4}
            label="Loading evidence vault inventory and scan states"
          />
        ) : errorMessage ? (
          <ErrorState
            title="Evidence Service Error"
            description={errorMessage}
            onRetry={onRetry}
          />
        ) : inventory.availability_status === 'RESTRICTED_REDACTION' &&
          !canViewSensitiveFields ? (
          <UnavailableState
            title="Restricted Safeguarding Evidence Protected"
            badgeText="Restricted"
            reason={
              inventory.unavailable_reason ??
              'Explicit safeguarding clearance is required to inspect restricted attachments.'
            }
          />
        ) : inventory.availability_status === 'UNAVAILABLE' &&
          inventory.items.length === 0 ? (
          <div className="space-y-3">
            <UnavailableState
              title="Evidence Management Pipeline (M07 · M03-03)"
              badgeText="Awaiting Contract"
              reason={
                inventory.unavailable_reason ??
                'Evidence persistence routes await B03 shared contract approval.'
              }
            />
            <KeyValueList
              items={[
                {
                  label: 'Intake Attachment References',
                  value: `${String(detail.evidence_count)} recorded at intake (metadata awaiting vault sync)`,
                },
                {
                  label: 'Original Voice Recording (M03-03)',
                  value:
                    'Unavailable / Deferred — authenticated media stream awaits approved clean storage object',
                },
                {
                  label: 'Malware Scan Policy',
                  value: inventory.scanner_status_note,
                },
              ]}
            />
          </div>
        ) : inventory.items.length === 0 ? (
          <div className="space-y-3">
            <EmptyState
              title="No Evidence Attachments Uploaded"
              description="No digital documents, images, audio, or video files are currently stored for this grievance."
            />
            <KeyValueList
              items={[
                {
                  label: 'Malware Scan Policy',
                  value: inventory.scanner_status_note,
                },
                {
                  label: 'Original Voice Recording (M03-03)',
                  value:
                    inventory.original_voice_status_note ??
                    'Unavailable / Deferred — no authorized citizen voice recording object attached.',
                },
              ]}
            />
          </div>
        ) : (
          <div className="space-y-4">
            <KeyValueList
              items={[
                {
                  label: 'Malware Scan Status',
                  value: inventory.scanner_status_note,
                },
                ...(inventory.original_voice_status_note
                  ? [
                      {
                        label: 'Original Voice Recording (M03-03)',
                        value: inventory.original_voice_status_note,
                      },
                    ]
                  : []),
              ]}
            />
            {actionFeedback ? (
              <p
                role="status"
                className="rounded-[var(--cipher-radius-xs)] border border-[var(--cipher-success)]/40 bg-[var(--cipher-success-subtle)] px-2.5 py-1.5 text-xs text-[var(--cipher-success)]"
              >
                {actionFeedback}
              </p>
            ) : null}
            {actionError ? (
              <p
                role="alert"
                className="rounded-[var(--cipher-radius-xs)] border border-[var(--cipher-critical)]/40 bg-[var(--cipher-critical-subtle)] px-2.5 py-1.5 text-xs text-[var(--cipher-critical)]"
              >
                {actionError}
              </p>
            ) : null}
            {/* Evidence Inventory List */}
            <div className="space-y-2.5">
              {inventory.items.map((item) => {
                const uploadedTs = formatCaseTimestamp(item.uploaded_at);
                const cardScan = mapCardScanStatus(item);
                const blockedReason = describeBlockedEvidence(item);
                const isSelected = activeItem?.evidence_id === item.evidence_id;
                return (
                  <div
                    key={item.evidence_id}
                    className={cn(
                      'rounded-[var(--cipher-radius-md)] transition-colors',
                      isSelected && 'ring-1 ring-[var(--cipher-accent)]/60',
                    )}
                  >
                    <EvidenceFileCard
                      fileName={item.original_display_filename}
                      mediaType={item.media_kind}
                      sizeLabel={`${formatEvidenceSize(item.size_bytes)} · ${item.validated_mime_type}`}
                      uploadedAt={uploadedTs.localDisplay}
                      scanStatus={cardScan}
                      checksumShort={`${item.sha256_checksum.slice(0, 12)}…`}
                      restrictedReason={blockedReason}
                      onPreview={() => {
                        handleSelectEvidence(item.evidence_id);
                      }}
                    />
                    <div className="mt-1 flex flex-wrap items-center justify-between gap-2 px-1 text-[11px] text-[var(--cipher-text-secondary)]">
                      <span>
                        Uploaded by {item.uploaded_by_name} (UTC: {uploadedTs.utcIso}) ·{' '}
                        {item.is_derived_artifact
                          ? 'Derived Artifact'
                          : 'Immutable Original'}
                        {item.is_original_citizen_media
                          ? ' · Citizen Voice Submission (M03-03)'
                          : ''}
                      </span>
                      <div className="flex flex-wrap items-center gap-1.5">
                        {item.is_demo ? (
                          <span className="rounded-[var(--cipher-radius-xs)] border border-[var(--cipher-warning)]/45 bg-[var(--cipher-warning-subtle)] px-1.5 py-0.5 text-[10px] font-semibold uppercase text-[var(--cipher-warning)]">
                            {item.data_provenance}
                          </span>
                        ) : null}
                        <Button
                          type="button"
                          size="sm"
                          variant="outline"
                          onClick={() => {
                            handleSelectEvidence(item.evidence_id);
                          }}
                        >
                          <FileSearch className="h-3 w-3" aria-hidden="true" />
                          Inspect Metadata &amp; OCR
                        </Button>
                        <Button
                          type="button"
                          size="sm"
                          variant="ghost"
                          onClick={() => {
                            handleSelectEvidence(item.evidence_id);
                            setDrawerOpen(true);
                          }}
                        >
                          Open Drawer
                        </Button>
                      </div>
                    </div>
                  </div>
                );
              })}
            </div>

            {/* Active Evidence Detail, Media Player, OCR & Access History */}
            {activeItem ? (
              <div className="space-y-3 rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-border)] bg-[var(--cipher-bg)] p-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-[var(--cipher-text-primary)]">
                    {activeItem.availability_status === 'AVAILABLE' &&
                    activeItem.scan_status === 'CLEAN' &&
                    activeItem.quarantine_state === 'RELEASED' ? (
                      <ShieldCheck
                        className="h-3.5 w-3.5 text-[var(--cipher-success)]"
                        aria-hidden="true"
                      />
                    ) : (
                      <ShieldAlert
                        className="h-3.5 w-3.5 text-[var(--cipher-warning)]"
                        aria-hidden="true"
                      />
                    )}
                    Selected Evidence: {activeItem.original_display_filename}
                  </span>
                  <span className="font-mono text-[11px] text-[var(--cipher-text-secondary)]">
                    {activeItem.availability_status === 'MISSING_STORAGE_OBJECT'
                      ? 'OBJECT ABSENT'
                      : `${activeItem.scan_status} · ${activeItem.quarantine_state}`}
                  </span>
                </div>

                <KeyValueList
                  items={[
                    {
                      label: 'SHA-256 Digest',
                      value: activeItem.sha256_checksum,
                      mono: true,
                    },
                    {
                      label: 'Storage Ref (Opaque)',
                      value: activeItem.storage_reference_id,
                      mono: true,
                    },
                    {
                      label: 'Sensitivity Tier',
                      value: activeItem.sensitivity_level,
                    },
                    {
                      label: 'Scanner Audit',
                      value: activeItem.scanner_id
                        ? `${activeItem.scanner_id} ${activeItem.scanner_version ?? ''}`.trim()
                        : 'No verified malware scan recorded',
                    },
                  ]}
                />

                {activeItem.rescan_allowed && typeof onRescanEvidence === 'function' ? (
                  <Button
                    type="button"
                    size="sm"
                    variant="secondary"
                    disabled={isRescanningEvidence}
                    onClick={() => {
                      onRescanEvidence(activeItem.evidence_id);
                    }}
                  >
                    <ShieldCheck className="h-3.5 w-3.5" aria-hidden="true" />
                    {isRescanningEvidence
                      ? 'Scanning Quarantine…'
                      : 'Re-run Malware Scan'}
                  </Button>
                ) : null}

                {/* Preview / Download / Media Player Boundary */}
                {activeItem.availability_status !== 'AVAILABLE' ||
                activeItem.scan_status !== 'CLEAN' ? (
                  <p
                    role="status"
                    className="inline-flex items-center gap-1.5 text-xs text-[var(--cipher-warning)]"
                  >
                    <Lock className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                    {activeItem.availability_status === 'MISSING_STORAGE_OBJECT'
                      ? 'Preview, streaming playback, and downloads are unavailable because the backing storage object is missing.'
                      : 'Preview, streaming playback, and downloads are blocked until malware scanning confirms CLEAN.'}
                  </p>
                ) : (
                  <div className="space-y-2.5">
                    <div className="flex flex-wrap gap-2">
                      {activeItem.preview_url && activeItem.supports_inline_preview ? (
                        <Button variant="secondary" size="sm" asChild>
                          <a
                            href={resolveApiAssetUrl(activeItem.preview_url)}
                            target="_blank"
                            rel="noopener noreferrer"
                          >
                            <Eye className="h-3.5 w-3.5" aria-hidden="true" />
                            Authorized Preview
                          </a>
                        </Button>
                      ) : null}
                      {activeItem.download_url ? (
                        <Button variant="outline" size="sm" asChild>
                          <a href={resolveApiAssetUrl(activeItem.download_url)} download>
                            <Download className="h-3.5 w-3.5" aria-hidden="true" />
                            Download Verified Copy
                          </a>
                        </Button>
                      ) : null}
                    </div>

                    {activeItem.media_kind === 'audio' && activeItem.stream_url ? (
                      <div className="rounded-[var(--cipher-radius-xs)] border border-[var(--cipher-border)] bg-[var(--cipher-surface)] p-2.5">
                        <p className="mb-1.5 inline-flex items-center gap-1.5 text-xs font-medium text-[var(--cipher-text-primary)]">
                          <Volume2 className="h-3.5 w-3.5" aria-hidden="true" />
                          Authenticated Audio Playback (HTTP Range Stream)
                        </p>
                        <audio
                          controls
                          preload="metadata"
                          crossOrigin="use-credentials"
                          src={resolveApiAssetUrl(activeItem.stream_url)}
                          className="w-full"
                        />
                      </div>
                    ) : activeItem.media_kind === 'video' && activeItem.stream_url ? (
                      <div className="rounded-[var(--cipher-radius-xs)] border border-[var(--cipher-border)] bg-[var(--cipher-surface)] p-2.5">
                        <video
                          controls
                          preload="metadata"
                          crossOrigin="use-credentials"
                          src={resolveApiAssetUrl(activeItem.stream_url)}
                          className="max-h-72 w-full rounded-[var(--cipher-radius-xs)]"
                        />
                      </div>
                    ) : null}
                  </div>
                )}

                {/* OCR Extraction Display (Untrusted Data Boundary) */}
                <div className="rounded-[var(--cipher-radius-xs)] border border-[var(--cipher-border)] bg-[var(--cipher-surface)] p-2.5">
                  <div className="mb-1.5 flex flex-wrap items-center justify-between gap-2">
                    <h4 className="inline-flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-[var(--cipher-text-secondary)]">
                      <ScanText className="h-3.5 w-3.5" aria-hidden="true" />
                      OCR Extraction ({ocrRecord?.ocr_status ?? 'UNAVAILABLE'})
                    </h4>
                    {activeItem.ocr_allowed && typeof onRunOcr === 'function' ? (
                      <Button
                        type="button"
                        size="sm"
                        variant="outline"
                        disabled={isRunningOcr}
                        onClick={() => {
                          onRunOcr(activeItem.evidence_id);
                        }}
                      >
                        <ScanText className="h-3 w-3" aria-hidden="true" />
                        {isRunningOcr
                          ? 'Running Local OCR…'
                          : ocrRecord?.ocr_status === 'COMPLETED'
                            ? 'Re-run OCR Extraction'
                            : 'Run PDF / Local OCR'}
                      </Button>
                    ) : null}
                  </div>
                  {!ocrRecord || ocrRecord.ocr_status !== 'COMPLETED' ? (
                    <p className="text-xs text-[var(--cipher-text-secondary)]">
                      {ocrRecord?.failure_reason ??
                        ocrRecord?.unavailable_reason ??
                        'OCR extraction unavailable or not run for this attachment.'}
                    </p>
                  ) : (
                    <div className="space-y-1.5 text-xs">
                      <p className="font-semibold text-[var(--cipher-warning)]">
                        Untrusted OCR Output ({ocrRecord.extraction_mode} ·{' '}
                        {ocrRecord.model_name ?? ocrRecord.provider_id ?? 'OCR'} · v
                        {String(ocrRecord.extraction_version ?? 1)} · Status:{' '}
                        {ocrRecord.officer_verified_status}) — Verify against original
                        file.
                      </p>
                      {ocrRecord.page_limit_applied || ocrRecord.truncated_output ? (
                        <p className="text-[11px] text-[var(--cipher-text-secondary)]">
                          Bounded extraction:{' '}
                          {ocrRecord.pages_processed
                            ? `${String(ocrRecord.pages_processed)} page(s) processed. `
                            : ''}
                          {ocrRecord.page_limit_applied ? 'Page limit applied. ' : ''}
                          {ocrRecord.truncated_output ? 'Output text clipped.' : ''}
                        </p>
                      ) : null}
                      <pre className="whitespace-pre-wrap rounded-[var(--cipher-radius-xs)] border border-[var(--cipher-border)] bg-[var(--cipher-bg)] p-2 font-mono text-[11px] text-[var(--cipher-text-primary)]">
                        {ocrRecord.extracted_text}
                      </pre>
                    </div>
                  )}
                </div>

                {/* Access History */}
                <div className="rounded-[var(--cipher-radius-xs)] border border-[var(--cipher-border)] bg-[var(--cipher-surface)] p-2.5">
                  <h4 className="mb-1 inline-flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-[var(--cipher-text-secondary)]">
                    <History className="h-3.5 w-3.5" aria-hidden="true" />
                    Evidence Access History ({String(activeHistory.length)})
                  </h4>
                  {activeHistory.length === 0 ? (
                    <p className="text-xs italic text-[var(--cipher-text-secondary)]">
                      No recorded preview or download events yet.
                    </p>
                  ) : (
                    <ul className="space-y-1 text-xs text-[var(--cipher-text-secondary)]">
                      {activeHistory.map((evt) => (
                        <li key={evt.audit_id}>
                          <span className="font-semibold text-[var(--cipher-text-primary)]">
                            {evt.action}
                          </span>{' '}
                          ({evt.outcome}) · {evt.actor_label} ·{' '}
                          {formatCaseTimestamp(evt.occurred_at).localDisplay} ·{' '}
                          {evt.reason_code}
                        </li>
                      ))}
                    </ul>
                  )}
                </div>
              </div>
            ) : null}
          </div>
        )}

        {/* Authorized Evidence Upload Controls */}
        <div className="rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-border)] bg-[var(--cipher-bg)] p-3">
          <h4 className="mb-1.5 text-xs font-semibold uppercase tracking-wider text-[var(--cipher-text-secondary)]">
            Authorized Evidence Upload (Quarantine &amp; Scan Gated · M07-04)
          </h4>
          {!canMutate ? (
            <p className="inline-flex items-center gap-1.5 text-xs text-[var(--cipher-info)]">
              <ShieldAlert className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
              Read-only roles cannot upload evidence attachments.
            </p>
          ) : !canUploadUi ? (
            <p className="text-xs text-[var(--cipher-text-secondary)]">
              Upload persistence requires an authorized officer session with case mutation
              permission. Server magic-byte checks, 10 MiB limit, and malware scanning
              remain mandatory.
            </p>
          ) : (
            <div className="space-y-2.5">
              <div className="flex flex-wrap items-center gap-2">
                <label
                  htmlFor={fileInputId}
                  className="text-xs font-medium text-[var(--cipher-text-secondary)]"
                >
                  Select Allowed Evidence File (PDF, PNG/JPEG/WEBP, Audio/Video, UTF-8
                  TXT)
                </label>
                <input
                  id={fileInputId}
                  type="file"
                  onChange={handleFileChange}
                  className="block w-full text-xs text-[var(--cipher-text-primary)] file:mr-3 file:rounded-[var(--cipher-radius-xs)] file:border file:border-[var(--cipher-border)] file:bg-[var(--cipher-surface-elevated)] file:px-2.5 file:py-1 file:text-xs file:font-medium file:text-[var(--cipher-text-primary)]"
                />
              </div>
              {preflightError ? (
                <p role="alert" className="text-xs text-[var(--cipher-critical)]">
                  {preflightError}
                </p>
              ) : null}
              {uploadProgress ? (
                <div
                  role="status"
                  className="rounded-[var(--cipher-radius-xs)] border border-[var(--cipher-border)] bg-[var(--cipher-surface)] p-2 text-xs"
                >
                  <p className="font-medium text-[var(--cipher-text-primary)]">
                    {uploadProgress.fileName} — {uploadProgress.stage} (
                    {String(uploadProgress.percent)}%)
                  </p>
                  {uploadProgress.message ? (
                    <p className="text-[11px] text-[var(--cipher-text-secondary)]">
                      {uploadProgress.message}
                    </p>
                  ) : null}
                </div>
              ) : null}
              <Button
                type="button"
                size="sm"
                variant="secondary"
                disabled={!selectedFile || Boolean(preflightError)}
                onClick={handleUploadClick}
              >
                <Upload className="h-3.5 w-3.5" aria-hidden="true" />
                Upload to Quarantine
              </Button>
            </div>
          )}
        </div>
      </div>

      <EvidenceInspectorDrawer
        open={drawerOpen}
        onOpenChange={setDrawerOpen}
        item={activeItem}
        ocrRecord={ocrRecord}
        accessHistory={activeHistory}
        isRescanning={isRescanningEvidence}
        isRunningOcr={isRunningOcr}
        onRescanEvidence={onRescanEvidence}
        onRunOcr={onRunOcr}
      />
    </InformationCard>
  );
}
