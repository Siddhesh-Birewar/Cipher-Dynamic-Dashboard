import { useId, useMemo, useState } from 'react';
import { FileSearch, RefreshCw, ShieldAlert, Upload } from 'lucide-react';
import type { GrievanceDetail } from '@/shared/api';
import { InformationCard, KeyValueList } from '@/shared/components/data-display';
import { EditorialDrawer } from '@/shared/components/editorial';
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
  const [uploadDrawerOpen, setUploadDrawerOpen] = useState(false);
  const [mediaFilter, setMediaFilter] = useState<string>('ALL');
  const [scanFilter, setScanFilter] = useState<string>('ALL');
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [preflightError, setPreflightError] = useState<string | null>(null);

  const inventory: EvidenceInventoryPayload =
    rawInventory !== undefined && rawInventory !== null
      ? validateEvidenceInventoryPayload(rawInventory, detail)
      : buildUnavailableEvidenceInventory(detail);

  const filteredItems = useMemo(() => {
    return inventory.items.filter((item) => {
      if (mediaFilter !== 'ALL' && item.media_kind !== mediaFilter) {
        return false;
      }
      if (scanFilter === 'CLEAN' && item.scan_status !== 'CLEAN') {
        return false;
      }
      if (scanFilter === 'HELD' && item.scan_status === 'CLEAN') {
        return false;
      }
      return true;
    });
  }, [inventory.items, mediaFilter, scanFilter]);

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
      title="Evidence Inventory, Media & OCR"
      description="Security-scanned case attachments, media playback, and OCR inspection"
      headerAction={
        <div className="flex flex-wrap items-center gap-2">
          <span className="text-xs font-medium text-[var(--cipher-text-secondary)]">
            {String(
              inventory.items.length > 0 ? inventory.items.length : detail.evidence_count,
            )}{' '}
            file
            {(inventory.items.length > 0
              ? inventory.items.length
              : detail.evidence_count) === 1
              ? ''
              : 's'}
          </span>
          {inventory.items.length > 0 ? (
            <>
              <select
                aria-label="Filter evidence type"
                value={mediaFilter}
                onChange={(e) => {
                  setMediaFilter(e.target.value);
                }}
                className="h-8 rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-border)] bg-[var(--cipher-surface)] px-2 text-xs text-[var(--cipher-text-primary)]"
              >
                <option value="ALL">All types</option>
                <option value="document">Documents</option>
                <option value="image">Images</option>
                <option value="audio">Audio</option>
                <option value="video">Video</option>
              </select>
              <select
                aria-label="Filter scan status"
                value={scanFilter}
                onChange={(e) => {
                  setScanFilter(e.target.value);
                }}
                className="h-8 rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-border)] bg-[var(--cipher-surface)] px-2 text-xs text-[var(--cipher-text-primary)]"
              >
                <option value="ALL">All scans</option>
                <option value="CLEAN">Clean</option>
                <option value="HELD">Pending / Held</option>
              </select>
            </>
          ) : null}
          {typeof onRefresh === 'function' ? (
            <Button
              type="button"
              size="sm"
              variant="outline"
              onClick={onRefresh}
              disabled={isLoading}
            >
              <RefreshCw className="h-3 w-3" aria-hidden="true" />
              Refresh
            </Button>
          ) : null}
          {canMutate ? (
            <Button
              type="button"
              size="sm"
              variant="primary"
              onClick={() => {
                setUploadDrawerOpen(true);
              }}
            >
              <Upload className="h-3.5 w-3.5" aria-hidden="true" />
              Upload evidence
            </Button>
          ) : null}
        </div>
      }
      footer={
        <span>
          Original uploaded bytes remain read-only; extracted OCR text requires officer
          verification.
        </span>
      }
    >
      <div className="space-y-4">
        {!canMutate ? (
          <p className="inline-flex items-center gap-1.5 text-xs text-[var(--cipher-info)]">
            <ShieldAlert className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
            Read-only roles cannot upload evidence attachments.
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
              title="Evidence Management Pipeline"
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
                  label: 'Original Voice Recording',
                  value:
                    'Unavailable / Deferred — authenticated media stream awaits approved clean storage object',
                },
                {
                  label: 'Uploads',
                  value: 'Upload persistence awaits approved B03 upload handler.',
                },
                {
                  label: 'Malware Scan Policy',
                  value: inventory.scanner_status_note,
                },
              ]}
            />
          </div>
        ) : inventory.items.length === 0 ? (
          <EmptyState
            title="No Evidence Attachments Uploaded"
            description="Upload scanned documents, screenshots, or citizen media to begin inspection."
            action={
              canMutate ? (
                <Button
                  type="button"
                  size="sm"
                  variant="outline"
                  onClick={() => {
                    setUploadDrawerOpen(true);
                  }}
                >
                  <Upload className="h-3.5 w-3.5" aria-hidden="true" />
                  Upload first file
                </Button>
              ) : undefined
            }
          />
        ) : (
          <div className="space-y-3">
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

            {filteredItems.length === 0 ? (
              <p className="py-4 text-center text-xs text-[var(--cipher-text-muted)]">
                No evidence files match the selected type or scan filter.
              </p>
            ) : (
              <div className="space-y-2.5">
                {filteredItems.map((item) => {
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
                        uploadedAt={uploadedTs.conciseDisplay}
                        scanStatus={cardScan}
                        restrictedReason={blockedReason}
                        onPreview={() => {
                          handleSelectEvidence(item.evidence_id);
                          setDrawerOpen(true);
                        }}
                      />
                      <div className="mt-1 flex flex-wrap items-center justify-between gap-2 px-1 text-[11px] text-[var(--cipher-text-secondary)]">
                        <span>
                          Added by {item.uploaded_by_name} ·{' '}
                          {item.is_derived_artifact ? 'Derived' : 'Original'}
                          {item.is_original_citizen_media ? ' · Citizen Voice' : ''}
                        </span>
                        <Button
                          type="button"
                          size="sm"
                          variant="outline"
                          onClick={() => {
                            handleSelectEvidence(item.evidence_id);
                            setDrawerOpen(true);
                          }}
                        >
                          <FileSearch className="h-3 w-3" aria-hidden="true" />
                          Inspect Metadata &amp; OCR
                        </Button>
                      </div>
                    </div>
                  );
                })}
              </div>
            )}
          </div>
        )}
      </div>

      <EditorialDrawer
        open={uploadDrawerOpen}
        onOpenChange={setUploadDrawerOpen}
        title="Upload Evidence Attachment"
        description="Files pass server magic-byte checks, 10 MiB limit, and quarantine malware scan."
      >
        {!canUploadUi ? (
          <p className="text-xs text-[var(--cipher-text-secondary)]">
            {!canMutate
              ? 'Read-only roles cannot upload evidence attachments.'
              : 'Upload persistence requires an authorized officer session with case mutation permission.'}
          </p>
        ) : (
          <div className="space-y-3">
            <div className="space-y-1.5">
              <label
                htmlFor={fileInputId}
                className="block text-xs font-medium text-[var(--cipher-text-secondary)]"
              >
                Select Allowed Evidence File (PDF, PNG/JPEG/WEBP, Audio/Video, UTF-8 TXT)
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
            <Button
              type="button"
              size="sm"
              variant="primary"
              disabled={!selectedFile || Boolean(preflightError)}
              onClick={handleUploadClick}
            >
              <Upload className="h-3.5 w-3.5" aria-hidden="true" />
              Upload to Quarantine
            </Button>
          </div>
        )}
      </EditorialDrawer>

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
