import { useState } from 'react';
import { FileText, Languages, Lock, Radio, ShieldAlert, Volume2 } from 'lucide-react';
import type { CaseIntakeResponse, GrievanceDetail } from '@/shared/api';
import { InformationCard, KeyValueList } from '@/shared/components/data-display';
import {
  ErrorState,
  LoadingSkeleton,
  UnavailableState,
} from '@/shared/components/feedback';
import { Button } from '@/shared/components/ui';
import { formatCaseTimestamp } from './formatCaseDate';

export interface OriginalGrievanceProps {
  detail: GrievanceDetail;
  intake?: CaseIntakeResponse | null;
  intakeLoading?: boolean;
  intakeErrorMessage?: string | null;
  onRetryIntake?: () => void;
  className?: string;
}

type NarrativeViewMode = 'original' | 'translated' | 'side-by-side';

function formatAudioDuration(seconds: number | null | undefined): string | null {
  if (typeof seconds !== 'number' || !Number.isFinite(seconds) || seconds <= 0) {
    return null;
  }
  const mins = Math.floor(seconds / 60);
  const secs = Math.floor(seconds % 60);
  return `${String(mins)}m ${String(secs).padStart(2, '0')}s`;
}

export function OriginalGrievance({
  detail,
  intake,
  intakeLoading = false,
  intakeErrorMessage = null,
  onRetryIntake,
  className,
}: OriginalGrievanceProps) {
  const [viewMode, setViewMode] = useState<NarrativeViewMode>('original');

  const submittedTs = formatCaseTimestamp(intake?.submitted_at ?? detail.submitted_at);
  const fieldVisibility = intake?.field_visibility as
    Partial<CaseIntakeResponse['field_visibility']> | undefined;
  const narrativeVis = fieldVisibility?.original_narrative ?? 'UNAVAILABLE';
  const hasIntakeRecord = Boolean(intake?.intake_available);
  const originalText =
    hasIntakeRecord &&
    intake?.original_complaint_text &&
    intake.original_complaint_text.trim().length > 0
      ? intake.original_complaint_text
      : null;

  const translationVis = fieldVisibility?.translation ?? 'UNAVAILABLE';
  const hasTranslation =
    hasIntakeRecord &&
    Boolean(intake?.translated_complaint_text) &&
    (intake?.translated_complaint_text?.trim().length ?? 0) > 0;

  const transcriptVis = fieldVisibility?.voice_transcript ?? 'UNAVAILABLE';
  const hasTranscript =
    hasIntakeRecord &&
    Boolean(intake?.voice_transcript_text) &&
    (intake?.voice_transcript_text?.trim().length ?? 0) > 0;

  const mediaVis = fieldVisibility?.media_reference ?? 'UNAVAILABLE';
  const hasAuthorizedAudio =
    hasIntakeRecord &&
    mediaVis === 'VISIBLE' &&
    Boolean(intake?.voice_recording_available) &&
    Boolean(
      intake?.voice_media_stream_path && intake.voice_media_stream_path.trim().length > 0,
    );

  const audioDurationLabel = formatAudioDuration(
    intake?.voice_recording_duration_seconds,
  );
  const effectiveViewMode: NarrativeViewMode = hasTranslation ? viewMode : 'original';

  return (
    <InformationCard
      className={className}
      title="Original Citizen Statement"
      description="Read-only citizen submission narrative, language provenance, translation, and voice intake"
      headerAction={
        <span className="inline-flex items-center gap-1 text-xs font-medium text-[var(--cipher-text-muted)]">
          <Lock className="h-3 w-3 text-[var(--cipher-brass-link)]" aria-hidden="true" />
          Read-only record
        </span>
      }
      footer={
        <span>
          Original complaint narrative, translation, and voice transcript remain separate
          from assistive AI summaries.
        </span>
      }
    >
      <div className="space-y-4">
        <KeyValueList
          items={[
            {
              label: 'Submission Channel',
              value: (
                <span className="inline-flex items-center gap-1.5">
                  <Radio
                    className="h-3.5 w-3.5 text-[var(--cipher-info)]"
                    aria-hidden="true"
                  />
                  <span>{intake?.intake_channel ?? detail.intake_channel}</span>
                </span>
              ),
            },
            {
              label: 'Submitted',
              value: (
                <time dateTime={intake?.submitted_at ?? detail.submitted_at}>
                  {submittedTs.localDisplay}
                </time>
              ),
            },
            {
              label: 'Original Language',
              value:
                intake?.original_language ?? 'Not recorded (No language tag available)',
            },
            {
              label: 'Translation Status',
              value: hasTranslation
                ? `${intake?.original_language ?? 'Source'} -> ${intake?.translation_target_language ?? 'Translated'} (${intake?.translation_method ?? 'Recorded'})`
                : translationVis === 'REDACTED'
                  ? 'Redacted by Server Policy'
                  : 'Not available',
            },
          ]}
        />

        {intakeLoading ? (
          <LoadingSkeleton lines={4} label="Loading citizen grievance narrative" />
        ) : intakeErrorMessage ? (
          <ErrorState
            title="Authorized Intake Record Unavailable"
            description={intakeErrorMessage}
            onRetry={onRetryIntake}
          />
        ) : originalText ? (
          <div className="space-y-2 rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-border)] bg-[var(--cipher-bg)] p-3">
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[var(--cipher-border)] pb-2">
              <div className="flex items-center gap-1.5 text-xs font-semibold text-[var(--cipher-text-primary)]">
                <FileText
                  className="h-3.5 w-3.5 text-[var(--cipher-accent)]"
                  aria-hidden="true"
                />
                <span>
                  {narrativeVis === 'MASKED'
                    ? 'Original Complaint (Server-Masked PII)'
                    : 'Original Complaint Narrative'}
                </span>
              </div>
              {hasTranslation ? (
                <div
                  role="group"
                  aria-label="Complaint narrative language view"
                  className="flex flex-wrap items-center gap-1"
                >
                  <Button
                    type="button"
                    size="sm"
                    variant={effectiveViewMode === 'original' ? 'primary' : 'outline'}
                    aria-pressed={effectiveViewMode === 'original'}
                    onClick={() => {
                      setViewMode('original');
                    }}
                  >
                    Original
                  </Button>
                  <Button
                    type="button"
                    size="sm"
                    variant={effectiveViewMode === 'translated' ? 'primary' : 'outline'}
                    aria-pressed={effectiveViewMode === 'translated'}
                    onClick={() => {
                      setViewMode('translated');
                    }}
                  >
                    <Languages className="h-3.5 w-3.5" aria-hidden="true" />
                    Translation
                  </Button>
                  <Button
                    type="button"
                    size="sm"
                    variant={effectiveViewMode === 'side-by-side' ? 'primary' : 'outline'}
                    aria-pressed={effectiveViewMode === 'side-by-side'}
                    onClick={() => {
                      setViewMode('side-by-side');
                    }}
                  >
                    Side-by-Side
                  </Button>
                </div>
              ) : null}
            </div>

            {narrativeVis === 'MASKED' ? (
              <p className="inline-flex items-center gap-1.5 text-[11px] font-medium text-[var(--cipher-warning)]">
                <ShieldAlert className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                Sensitive contact references within the narrative were redacted
                server-side.
              </p>
            ) : null}

            {effectiveViewMode === 'side-by-side' && hasTranslation ? (
              <div className="grid gap-3 pt-1 md:grid-cols-2">
                <div className="rounded-[var(--cipher-radius-xs)] border border-[var(--cipher-border)] bg-[var(--cipher-surface)] p-2.5">
                  <p className="mb-1 text-[11px] font-semibold uppercase tracking-wider text-[var(--cipher-text-secondary)]">
                    Original ({intake?.original_language ?? 'Source'})
                  </p>
                  <blockquote className="devanagari-safe whitespace-pre-wrap text-sm text-[var(--cipher-text-primary)]">
                    {originalText}
                  </blockquote>
                </div>
                <div className="rounded-[var(--cipher-radius-xs)] border border-[var(--cipher-info)]/35 bg-[var(--cipher-surface)] p-2.5">
                  <p className="mb-1 text-[11px] font-semibold uppercase tracking-wider text-[var(--cipher-info)]">
                    Translated ({intake?.translation_target_language ?? 'Target'})
                  </p>
                  <p className="devanagari-safe whitespace-pre-wrap text-sm text-[var(--cipher-text-primary)]">
                    {intake?.translated_complaint_text}
                  </p>
                </div>
              </div>
            ) : effectiveViewMode === 'translated' && hasTranslation ? (
              <div className="pt-1">
                <p className="mb-1 text-[11px] font-semibold uppercase tracking-wider text-[var(--cipher-info)]">
                  Translated Narrative ({intake?.translation_target_language ?? 'Target'}
                  {intake?.translation_method ? ` · ${intake.translation_method}` : ''})
                </p>
                <p className="devanagari-safe whitespace-pre-wrap text-sm text-[var(--cipher-text-primary)]">
                  {intake?.translated_complaint_text}
                </p>
              </div>
            ) : (
              <blockquote className="devanagari-safe whitespace-pre-wrap pt-1 text-sm text-[var(--cipher-text-primary)]">
                {originalText}
              </blockquote>
            )}

            {detail.optional_fields_notes ? (
              <p className="border-t border-[var(--cipher-border)]/70 pt-2 text-xs text-[var(--cipher-text-secondary)]">
                Intake Note: {detail.optional_fields_notes}
              </p>
            ) : null}
            {detail.classification_confidence_note ? (
              <p className="text-xs text-[var(--cipher-text-secondary)]">
                Classification Provenance: {detail.classification_confidence_note}
              </p>
            ) : null}
          </div>
        ) : (
          <UnavailableState
            title="Original Complaint Unavailable"
            badgeText={narrativeVis === 'REDACTED' ? 'Redacted' : 'Unavailable'}
            reason={
              intake?.unavailable_reason ??
              'No immutable citizen complaint record exists or is cleared for view on this grievance.'
            }
          />
        )}

        {/* Distinct Operational Case Summary — never presented as verbatim original complaint */}
        <div
          aria-label="Case Summary (Operational Synopsis)"
          className="rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-border)] bg-[var(--cipher-surface-elevated)]/40 px-3 py-2.5"
        >
          <p className="text-[11px] font-semibold uppercase tracking-wider text-[var(--cipher-text-secondary)]">
            Case Summary (Operational Synopsis · Separate from Original Complaint)
          </p>
          <p className="mt-1 text-xs text-[var(--cipher-text-primary)]">
            {detail.summary}
          </p>
        </div>

        {/* Translation, Voice Recording & Transcription — concise single-row availability when absent */}
        {!intakeLoading && !intakeErrorMessage ? (
          <div className="space-y-2.5">
            {!hasTranslation ? (
              <div
                role="status"
                aria-label={`Translated Complaint: ${translationVis === 'REDACTED' ? 'Redacted' : 'Unavailable'}`}
                className="flex flex-wrap items-center justify-between gap-2 rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-editorial-line)] bg-[var(--cipher-bg)] px-3 py-2 text-xs"
              >
                <span className="font-medium text-[var(--cipher-text-primary)]">
                  Translated Complaint:{' '}
                  <span className="font-normal text-[var(--cipher-text-secondary)]">
                    {translationVis === 'REDACTED'
                      ? 'Withheld without sensitive clearance.'
                      : 'No translated complaint narrative recorded.'}
                  </span>
                </span>
                <span className="font-medium text-[var(--cipher-text-muted)]">
                  {translationVis === 'REDACTED' ? 'Redacted' : 'Unavailable'}
                </span>
              </div>
            ) : null}

            <div className="grid gap-2.5 md:grid-cols-2">
              {hasAuthorizedAudio && intake?.voice_media_stream_path ? (
                <div className="rounded-[var(--cipher-radius-md)] border border-[var(--cipher-border)] bg-[var(--cipher-surface)] p-3.5">
                  <div className="mb-2 flex items-center justify-between gap-2">
                    <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-[var(--cipher-text-primary)]">
                      <Volume2
                        className="h-4 w-4 text-[var(--cipher-info)]"
                        aria-hidden="true"
                      />
                      Authorized Voice Recording
                    </span>
                    {audioDurationLabel ? (
                      <span className="font-mono text-[11px] text-[var(--cipher-text-secondary)]">
                        {audioDurationLabel}
                      </span>
                    ) : null}
                  </div>
                  <audio
                    controls
                    preload="none"
                    aria-label="Original citizen voice recording"
                    className="w-full"
                    src={intake.voice_media_stream_path}
                  />
                </div>
              ) : (
                <div
                  role="status"
                  aria-label={`Original Voice Recording: ${intake?.voice_recording_available ? 'Playback Deferred' : 'Unavailable'}`}
                  className="flex flex-wrap items-center justify-between gap-2 rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-editorial-line)] bg-[var(--cipher-bg)] px-3 py-2 text-xs"
                >
                  <span className="font-medium text-[var(--cipher-text-primary)]">
                    Original Voice Recording:{' '}
                    <span className="font-normal text-[var(--cipher-text-secondary)]">
                      {intake?.voice_recording_available
                        ? `Recorded${audioDurationLabel ? ` (${audioDurationLabel})` : ''}; direct media playback currently unavailable.`
                        : 'No voice recording submitted.'}
                    </span>
                  </span>
                  <span className="font-medium text-[var(--cipher-text-muted)]">
                    {intake?.voice_recording_available
                      ? 'Playback Deferred'
                      : 'Unavailable'}
                  </span>
                </div>
              )}

              {hasTranscript ? (
                <div className="rounded-[var(--cipher-radius-md)] border border-[var(--cipher-border)] bg-[var(--cipher-surface)] p-3.5">
                  <div className="mb-1.5 flex items-center justify-between gap-2">
                    <span className="text-xs font-semibold text-[var(--cipher-text-primary)]">
                      Voice Transcript
                    </span>
                    {intake?.voice_transcript_language ? (
                      <span className="text-[11px] text-[var(--cipher-text-secondary)]">
                        {intake.voice_transcript_language}
                      </span>
                    ) : null}
                  </div>
                  <p className="whitespace-pre-wrap text-xs text-[var(--cipher-text-secondary)]">
                    {intake?.voice_transcript_text}
                  </p>
                </div>
              ) : (
                <div
                  role="status"
                  aria-label={`Voice Transcription: ${transcriptVis === 'REDACTED' ? 'Redacted' : 'Unavailable'}`}
                  className="flex flex-wrap items-center justify-between gap-2 rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-editorial-line)] bg-[var(--cipher-bg)] px-3 py-2 text-xs"
                >
                  <span className="font-medium text-[var(--cipher-text-primary)]">
                    Voice Transcription:{' '}
                    <span className="font-normal text-[var(--cipher-text-secondary)]">
                      {transcriptVis === 'REDACTED'
                        ? 'Withheld without sensitive clearance.'
                        : 'No transcription recorded.'}
                    </span>
                  </span>
                  <span className="font-medium text-[var(--cipher-text-muted)]">
                    {transcriptVis === 'REDACTED' ? 'Redacted' : 'Unavailable'}
                  </span>
                </div>
              )}
            </div>
          </div>
        ) : null}
      </div>
    </InformationCard>
  );
}
