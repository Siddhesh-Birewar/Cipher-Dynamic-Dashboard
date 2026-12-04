import { Languages, MapPin, Shield, UserCheck } from 'lucide-react';
import type { GrievanceDetail } from '@/shared/api';
import { InformationCard, KeyValueList } from '@/shared/components/data-display';
import { SensitiveDataPlaceholder } from '@/shared/components/grievance';
import { cn } from '@/shared/utils/cn';
import { type CaseIntakeDetails, extractAnonymizedCitizenLabel } from './caseIntakeTypes';

export interface ComplainantInformationProps {
  detail: GrievanceDetail;
  canViewSensitiveFields: boolean;
  intake?: CaseIntakeDetails | null;
  className?: string;
}

export function ComplainantInformation({
  detail,
  canViewSensitiveFields,
  intake,
  className,
}: ComplainantInformationProps) {
  const authorizedIdentityName =
    canViewSensitiveFields &&
    intake?.is_identity_masked === false &&
    intake.complainant_display_name
      ? intake.complainant_display_name
      : null;
  const showAuthorizedIdentity = Boolean(authorizedIdentityName);

  const citizenIdentity =
    authorizedIdentityName ??
    intake?.complainant_reference ??
    extractAnonymizedCitizenLabel(detail.citizen_contact_masked);

  const authorizedContact =
    canViewSensitiveFields && intake?.contact_authorized_detail
      ? intake.contact_authorized_detail
      : null;

  const preferredLanguage =
    intake?.preferred_language && intake.preferred_language.trim().length > 0
      ? intake.preferred_language
      : null;

  const maskingReason = !canViewSensitiveFields
    ? 'Masked server-side: current role lacks sensitive PII clearance (can_view_sensitive_fields: false).'
    : detail.is_restricted
      ? 'Restricted cell clearance verified; detailed intake contact awaits approved /intake endpoint.'
      : 'Standard PII masking active: unmasked contact requires approved /intake policy projection.';

  return (
    <InformationCard
      className={className}
      title="Complainant & Jurisdiction Information"
      description="Server-authorized identity masking, jurisdiction routing, and intake metadata (M02)"
      headerAction={
        <span
          className={cn(
            'inline-flex items-center gap-1 rounded-[var(--cipher-radius-xs)] border px-2 py-0.5 text-[11px] font-semibold',
            showAuthorizedIdentity
              ? 'border-[var(--cipher-success)]/45 bg-[var(--cipher-success-subtle)] text-[var(--cipher-success)]'
              : 'border-[var(--cipher-warning)]/45 bg-[var(--cipher-warning-subtle)] text-[var(--cipher-warning)]',
          )}
        >
          <Shield className="h-3 w-3" aria-hidden="true" />
          {showAuthorizedIdentity ? 'Authorized Identity' : 'Masked Server-Side'}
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
        <KeyValueList
          items={[
            {
              label: showAuthorizedIdentity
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
                  Unavailable — preferred language awaits intake contract (M02-03)
                </span>
              ),
            },
            {
              label: 'Jurisdiction',
              value: `${detail.jurisdiction_label} (${detail.jurisdiction_id})`,
            },
            {
              label: 'Reported Location',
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
            maskedPreview={detail.citizen_contact_masked}
            reason={maskingReason}
          />
        )}
      </div>
    </InformationCard>
  );
}
