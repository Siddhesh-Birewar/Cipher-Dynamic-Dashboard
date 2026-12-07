import { Languages, MapPin, Shield, UserCheck } from 'lucide-react';
import type { CaseIntakeResponse, GrievanceDetail } from '@/shared/api';
import { InformationCard, KeyValueList } from '@/shared/components/data-display';
import { ErrorState, LoadingSkeleton } from '@/shared/components/feedback';
import { SensitiveDataPlaceholder } from '@/shared/components/grievance';
import { cn } from '@/shared/utils/cn';
import { extractAnonymizedCitizenLabel } from './caseIntakeTypes';

export interface ComplainantInformationProps {
  detail: GrievanceDetail;
  canViewSensitiveFields: boolean;
  intake?: CaseIntakeResponse | null;
  intakeLoading?: boolean;
  intakeErrorMessage?: string | null;
  onRetryIntake?: () => void;
  className?: string;
}

export function ComplainantInformation({
  detail,
  canViewSensitiveFields,
  intake,
  intakeLoading = false,
  intakeErrorMessage = null,
  onRetryIntake,
  className,
}: ComplainantInformationProps) {
  const fieldVisibility = intake?.field_visibility as
    Partial<CaseIntakeResponse['field_visibility']> | undefined;

  const authorizedIdentityName =
    canViewSensitiveFields &&
    fieldVisibility?.complainant_identity === 'VISIBLE' &&
    intake?.is_identity_masked === false &&
    intake.complainant_display_name
      ? intake.complainant_display_name
      : null;

  const citizenIdentity =
    authorizedIdentityName ??
    intake?.complainant_reference ??
    extractAnonymizedCitizenLabel(detail.citizen_contact_masked);

  const authorizedContact =
    canViewSensitiveFields &&
    fieldVisibility?.contact_details === 'VISIBLE' &&
    intake?.contact_authorized_detail
      ? intake.contact_authorized_detail
      : null;

  const authorizedPreciseLocation =
    canViewSensitiveFields &&
    fieldVisibility?.precise_location === 'VISIBLE' &&
    intake?.precise_location_label
      ? intake.precise_location_label
      : null;

  const preferredLanguage =
    intake?.preferred_language && intake.preferred_language.trim().length > 0
      ? intake.preferred_language
      : null;

  const maskingReason = intakeErrorMessage
    ? 'Intake service error: contact details remain masked per backend fail-closed policy.'
    : !intake?.intake_available
      ? 'No persistent intake record exists for this grievance; masked reference only.'
      : !canViewSensitiveFields
        ? `Server-enforced redaction (${fieldVisibility?.contact_details ?? 'MASKED'}): active role lacks sensitive PII clearance.`
        : 'Contact field masked or unavailable under current intake record policy.';

  const badgeLabel = authorizedIdentityName
    ? 'Authorized Identity'
    : fieldVisibility?.complainant_identity === 'REDACTED'
      ? 'Redacted Server-Side'
      : 'Masked Server-Side';

  return (
    <InformationCard
      className={className}
      title="Complainant & Jurisdiction Information"
      description="Server-authorized identity masking, jurisdiction routing, and intake metadata (M02)"
      headerAction={
        <span
          className={cn(
            'inline-flex items-center gap-1 rounded-[var(--cipher-radius-xs)] border px-2 py-0.5 text-[11px] font-semibold',
            authorizedIdentityName
              ? 'border-[var(--cipher-success)]/45 bg-[var(--cipher-success-subtle)] text-[var(--cipher-success)]'
              : 'border-[var(--cipher-warning)]/45 bg-[var(--cipher-warning-subtle)] text-[var(--cipher-warning)]',
          )}
        >
          <Shield className="h-3 w-3" aria-hidden="true" />
          {badgeLabel}
        </span>
      }
      footer={
        <span>
          Citizen communication history (<code className="font-mono">M02-05</code>) is
          scheduled for milestone <strong>B08</strong> in Comms &amp; Timeline.
        </span>
      }
    >
      <div className="space-y-4">
        {intakeLoading ? (
          <LoadingSkeleton
            lines={3}
            label="Loading authorized complainant intake metadata"
          />
        ) : null}

        {intakeErrorMessage ? (
          <ErrorState
            title="Complainant Intake Service Unavailable"
            description={intakeErrorMessage}
            onRetry={onRetryIntake}
          />
        ) : null}

        <KeyValueList
          items={[
            {
              label: authorizedIdentityName
                ? 'Authorized Complainant Identity'
                : 'Anonymized Citizen Reference',
              value: (
                <span className="inline-flex items-center gap-1.5 font-medium">
                  <UserCheck
                    className="h-3.5 w-3.5 text-[var(--cipher-accent)]"
                    aria-hidden="true"
                  />
                  <span>{citizenIdentity}</span>
                </span>
              ),
            },
            {
              label: 'Preferred Language',
              value: preferredLanguage ? (
                <span className="inline-flex items-center gap-1.5">
                  <Languages
                    className="h-3.5 w-3.5 text-[var(--cipher-info)]"
                    aria-hidden="true"
                  />
                  <span>{preferredLanguage}</span>
                </span>
              ) : (
                <span className="text-xs italic text-[var(--cipher-text-secondary)]">
                  Unavailable — preferred language not recorded
                </span>
              ),
            },
            {
              label: 'Jurisdiction',
              value: `${detail.jurisdiction_label} (${detail.jurisdiction_id})`,
            },
            {
              label: 'Reported Location (Coarse)',
              value: (
                <span className="inline-flex items-center gap-1.5">
                  <MapPin
                    className="h-3.5 w-3.5 shrink-0 text-[var(--cipher-info)]"
                    aria-hidden="true"
                  />
                  <span>
                    {detail.incident_location_label}
                    {detail.is_restricted ? ' · Coarse privacy scope' : ''}
                  </span>
                </span>
              ),
            },
            {
              label: 'Precise Location Detail',
              value: authorizedPreciseLocation ? (
                <span>{authorizedPreciseLocation}</span>
              ) : fieldVisibility?.precise_location === 'REDACTED' ? (
                <span className="text-xs italic text-[var(--cipher-warning)]">
                  Redacted — precise address requires sensitive clearance
                </span>
              ) : (
                <span className="text-xs italic text-[var(--cipher-text-secondary)]">
                  Unavailable
                </span>
              ),
            },
          ]}
        />

        {authorizedContact ? (
          <div
            role="group"
            aria-label="Authorized complainant contact"
            className="rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-success)]/35 bg-[var(--cipher-success-subtle)]/40 px-3 py-2"
          >
            <span className="block text-[11px] font-semibold uppercase tracking-wider text-[var(--cipher-success)]">
              Authorized Contact Detail (Clearance Verified)
            </span>
            <span className="font-mono text-xs text-[var(--cipher-text-primary)]">
              {authorizedContact}
            </span>
          </div>
        ) : (
          <SensitiveDataPlaceholder
            fieldLabel="Permission-Controlled Contact"
            maskedPreview={
              intake?.contact_summary_masked ?? detail.citizen_contact_masked
            }
            reason={maskingReason}
          />
        )}
      </div>
    </InformationCard>
  );
}
