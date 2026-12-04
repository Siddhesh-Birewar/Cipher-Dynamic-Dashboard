/**
 * Optional read-only intake view contract accepted by ComplainantInformation and OriginalGrievance.
 * Populated safely from GET /api/v1/grievances/{grievance_id}/intake once shared contract approval lands;
 * UI components never fabricate unmasked contact info, translations, audio, or transcripts when absent.
 */
export interface CaseIntakeDetails {
  complainant_reference?: string | null;
  complainant_display_name?: string | null;
  is_identity_masked?: boolean;
  contact_authorized_detail?: string | null;
  preferred_language?: string | null;
  original_complaint_text?: string | null;
  original_language?: string | null;
  translated_complaint_text?: string | null;
  translation_target_language?: string | null;
  translation_method?: string | null;
  voice_recording_available?: boolean;
  voice_media_stream_url?: string | null;
  voice_recording_duration_seconds?: number | null;
  voice_transcript_text?: string | null;
  voice_transcript_language?: string | null;
}

/**
 * Extract the anonymized complainant reference token from a backend masked contact label
 * such as "Citizen-Demo-0042 (+91-XXXX-XX4210)" without inventing new identity strings.
 */
export function extractAnonymizedCitizenLabel(contactMasked: string): string {
  const trimmed = contactMasked.trim();
  if (!trimmed) {
    return 'Anonymized Citizen Reference';
  }
  const parenIndex = trimmed.indexOf('(');
  if (parenIndex > 0) {
    return trimmed.slice(0, parenIndex).trim();
  }
  return 'Anonymized (Masked Reference)';
}
