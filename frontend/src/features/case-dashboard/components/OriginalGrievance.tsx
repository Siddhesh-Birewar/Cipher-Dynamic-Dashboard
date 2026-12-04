import { useState } from 'react';
import { FileText, Languages, Lock, Radio, Volume2 } from 'lucide-react';
import type { GrievanceDetail } from '@/shared/api';
import { InformationCard, KeyValueList } from '@/shared/components/data-display';
import { UnavailableState } from '@/shared/components/feedback';
import { Button } from '@/shared/components/ui';
import type { CaseIntakeDetails } from './caseIntakeTypes';
import { formatCaseTimestamp } from './formatCaseDate';

export interface OriginalGrievanceProps {
  detail: GrievanceDetail;
  intake?: CaseIntakeDetails | null;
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

export function OriginalGrievance({ detail, intake, className }: OriginalGrievanceProps) {
  const [viewMode, setViewMode] = useState<NarrativeViewMode>('original');

  const submittedTs = formatCaseTimestamp(detail.submitted_at);
  const hasFullOriginalText = Boolean(
    intake?.original_complaint_text && intake.original_complaint_text.trim().length > 0,
  );
  const originalText = hasFullOriginalText
    ? (intake?.original_complaint_text ?? '')
    : detail.summary;

  const hasTranslation = Boolean(
    intake?.translated_complaint_text &&
    intake.translated_complaint_text.trim().length > 0,
  );

  const hasAuthorizedAudio =
    Boolean(intake?.voice_recording_available) &&
    Boolean(
      intake?.voice_media_stream_url && intake.voice_media_stream_url.trim().length > 0,
    );

  const hasTranscript = Boolean(
    intake?.voice_transcript_text && intake.voice_transcript_text.trim().length > 0,
  );

  const audioDurationLabel = formatAudioDuration(
    intake?.voice_recording_duration_seconds,
  );

  const effectiveViewMode: NarrativeViewMode = hasTranslation ? viewMode : 'original';

  return (
    <InformationCard
      className={className}
      title="Original Citizen Grievance Record"
      description="Immutable citizen intake statement, submission provenance, translation, and voice intake (M03)"
      headerAction={
        <span className="inline-flex items-center gap-1 rounded-[var(--cipher-radius-xs)] border border-[var(--cipher-border-strong)] bg-[var(--cipher-surface-elevated)] px-2 py-0.5 text-[11px] font-semibold text-[var(--cipher-text-primary)]">
          <Lock className="h-3 w-3 text-[var(--cipher-accent)]" aria-hidden="true" />
          Immutable Record
        </span>
      }
      footer={
        <span>
          Original complaint, translation, and voice transcript remain immutable and
          strictly separate from B02 AI-generated summaries.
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
                  <span>{detail.intake_channel}</span>
                </span>
              ),
            },
            {
              label: 'Submitted At (Local / UTC)',
              value: (
                <span className="block">
                  <time dateTime={detail.submitted_at}>{submittedTs.localDisplay}</time>
                  <span className="block font-mono text-[11px] text-[var(--cipher-text-secondary)]">
                    {submittedTs.utcIso}
                  </span>
                </span>
              ),
            },
            {
              label: 'Original Language',
              value:
                intake?.original_language ??
                'Not recorded (Awaits B01 /intake language metadata)',
            },
            {
              label: 'Translation Status',
              value: hasTranslation
                ? `${intake?.original_language ?? 'Source'} -> ${intake?.translation_target_language ?? 'Translated'} (${intake?.translation_method ?? 'Recorded'})`
                : 'Not available',
            },
          ]}
        />

        {/* Narrative & Translation Controls */}
        <div className="space-y-2 rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-border)] bg-[var(--cipher-bg)] p-3">
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[var(--cipher-border)] pb-2">
            <div className="flex items-center gap-1.5 text-xs font-semibold text-[var(--cipher-text-primary)]">
              <FileText
                className="h-3.5 w-3.5 text-[var(--cipher-accent)]"
                aria-hidden="true"
              />
              <span>
                {hasFullOriginalText
                  ? 'Immutable Original Complaint Narrative'
                  : 'Recorded Citizen Complaint Narrative (Summary Projection)'}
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

          {effectiveViewMode === 'side-by-side' && hasTranslation ? (
            <div className="grid gap-3 pt-1 md:grid-cols-2">
              <div className="rounded-[var(--cipher-radius-xs)] border border-[var(--cipher-border)] bg-[var(--cipher-surface)] p-2.5">
                <p className="mb-1 text-[11px] font-semibold uppercase tracking-wider text-[var(--cipher-text-secondary)]">
                  Original ({intake?.original_language ?? 'Source'})
                </p>
                <blockquote className="whitespace-pre-wrap text-sm text-[var(--cipher-text-primary)]">
                  {originalText}
                </blockquote>
              </div>
              <div className="rounded-[var(--cipher-radius-xs)] border border-[var(--cipher-info)]/35 bg-[var(--cipher-surface)] p-2.5">
                <p className="mb-1 text-[11px] font-semibold uppercase tracking-wider text-[var(--cipher-info)]">
                  Translated ({intake?.translation_target_language ?? 'Target'})
                </p>
                <p className="whitespace-pre-wrap text-sm text-[var(--cipher-text-primary)]">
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
              <p className="whitespace-pre-wrap text-sm text-[var(--cipher-text-primary)]">
                {intake?.translated_complaint_text}
              </p>
            </div>
          ) : (
            <blockquote className="whitespace-pre-wrap pt-1 text-sm text-[var(--cipher-text-primary)]">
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

        {!hasTranslation ? (
          <UnavailableState
            title="Translated Complaint (M03-02)"
            badgeText="Unavailable"
            reason="No translated text provided by the intake service (awaiting /intake schema extension or source matches operator language)."
          />
        ) : null}

        {/* Voice Recording & Transcription */}
        <div className="grid gap-3 md:grid-cols-2">
          {hasAuthorizedAudio && intake?.voice_media_stream_url ? (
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
                src={intake.voice_media_stream_url}
              />
            </div>
          ) : (
            <UnavailableState
              title="Original Voice Recording (M03-03)"
              badgeText={
                intake?.voice_recording_available ? 'Playback Unavailable' : 'Deferred'
              }
              reason={
                intake?.voice_recording_available
                  ? 'Voice attachment recorded, but authorized streaming media infrastructure is not yet active.'
                  : 'Audio intake recording and signed playback service are unavailable in this baseline build.'
              }
            />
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
            <UnavailableState
              title="Voice Transcription (M03-04)"
              badgeText="Unavailable"
              reason="No voice transcription record has been provided for this grievance."
            />
          )}
        </div>
      </div>
    </InformationCard>
  );
}
