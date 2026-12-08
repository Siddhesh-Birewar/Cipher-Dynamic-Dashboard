import { useState } from 'react';
import { Globe, Lock, Mail, MapPin, Phone, ShieldAlert, User } from 'lucide-react';
import type {
  CaseCommunicationWorkspaceApiResponse,
  CaseIntakeResponse,
  GrievanceDetail,
} from '@/shared/api';
import { EditorialDrawer } from '@/shared/components/editorial';
import { Button } from '@/shared/components/ui';
import {
  formatDepartmentLabel,
  formatRelativeElapsed,
} from '@/shared/utils/grievance-presentation';
import type { CaseTabId } from './caseTabsMeta';
import { formatCaseTimestamp } from './formatCaseDate';

export interface CitizenProfileSidebarProps {
  detail: GrievanceDetail;
  intake?: CaseIntakeResponse | null;
  communications?: CaseCommunicationWorkspaceApiResponse | null;
  activeTab: CaseTabId;
  onJumpTab: (tab: CaseTabId) => void;
}

const DEVANAGARI_REGEX = /[\u0900-\u097F]/;

function hasDevanagari(text: string | null | undefined): boolean {
  return Boolean(text && DEVANAGARI_REGEX.test(text));
}

function SidebarContent({
  detail,
  intake,
  communications,
  activeTab,
  onJumpTab,
  onCloseMobileDrawer,
}: CitizenProfileSidebarProps & { onCloseMobileDrawer?: () => void }) {
  const registered = formatCaseTimestamp(intake?.submitted_at ?? detail.submitted_at);
  const elapsed = formatRelativeElapsed(intake?.submitted_at ?? detail.submitted_at);
  const contactProfile = communications?.contact_profile;

  const citizenLabel =
    contactProfile?.display_name_authorized ??
    contactProfile?.display_name_masked ??
    (detail.is_restricted ? 'Protected Identity (Restricted)' : 'Citizen Intake Profile');
  const citizenSubline = intake?.complainant_reference
    ? `Ref: ${intake.complainant_reference}`
    : detail.is_restricted
      ? 'ABAC Sensitive Masking Active'
      : 'Standard Verification Scope';
  const preferredLanguage = intake?.preferred_language ?? 'Not specified';
  const contactPhone =
    intake?.contact_authorized_detail ??
    intake?.contact_summary_masked ??
    contactProfile?.phone_authorized ??
    contactProfile?.phone_masked ??
    detail.citizen_contact_masked;
  const contactEmail =
    contactProfile?.email_authorized ?? contactProfile?.email_masked ?? null;
  const preferredChannel =
    contactProfile?.preferred_channel ?? intake?.intake_channel ?? detail.intake_channel;

  return (
    <div className="space-y-5 text-xs">
      <div className="space-y-2 border-b border-[var(--cipher-editorial-line)] pb-4">
        <p className="text-[11px] font-semibold uppercase tracking-[0.08em] text-[var(--cipher-text-muted)]">
          Citizen Profile
        </p>
        <div className="flex items-start gap-2.5">
          <span className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-full border border-[var(--cipher-editorial-line)] bg-[var(--cipher-surface)] text-[var(--cipher-text-secondary)]">
            {detail.is_restricted ? (
              <Lock
                className="h-3.5 w-3.5 text-[var(--cipher-notice-text)]"
                aria-hidden="true"
              />
            ) : (
              <User className="h-3.5 w-3.5" aria-hidden="true" />
            )}
          </span>
          <div className="min-w-0">
            <p
              className={`break-words text-sm font-semibold text-[var(--cipher-text-primary)] ${
                hasDevanagari(citizenLabel) ? 'devanagari-safe' : ''
              }`}
            >
              {citizenLabel}
            </p>
            <p className="mt-0.5 text-[11px] text-[var(--cipher-text-secondary)]">
              {citizenSubline}
            </p>
          </div>
        </div>
      </div>

      <dl className="space-y-3 border-b border-[var(--cipher-editorial-line)] pb-4">
        <div className="space-y-0.5">
          <dt className="text-[11px] font-semibold uppercase tracking-[0.06em] text-[var(--cipher-text-muted)]">
            Contact &amp; Channel
          </dt>
          <dd className="flex items-center gap-1.5 text-[var(--cipher-text-primary)]">
            <Phone
              className="h-3.5 w-3.5 shrink-0 text-[var(--cipher-text-muted)]"
              aria-hidden="true"
            />
            <span className="font-mono text-[11px]">{contactPhone}</span>
          </dd>
          {contactEmail ? (
            <dd className="flex items-center gap-1.5 text-[var(--cipher-text-secondary)]">
              <Mail
                className="h-3.5 w-3.5 shrink-0 text-[var(--cipher-text-muted)]"
                aria-hidden="true"
              />
              <span className="truncate font-mono text-[11px]">{contactEmail}</span>
            </dd>
          ) : null}
          <dd className="text-[var(--cipher-text-secondary)]">Via {preferredChannel}</dd>
        </div>

        <div className="space-y-0.5">
          <dt className="text-[11px] font-semibold uppercase tracking-[0.06em] text-[var(--cipher-text-muted)]">
            Language &amp; Jurisdiction
          </dt>
          <dd className="flex items-center gap-1.5 text-[var(--cipher-text-primary)]">
            <Globe
              className="h-3.5 w-3.5 shrink-0 text-[var(--cipher-text-muted)]"
              aria-hidden="true"
            />
            <span>{preferredLanguage}</span>
          </dd>
          <dd className="flex items-center gap-1.5 text-[var(--cipher-text-secondary)]">
            <MapPin
              className="h-3.5 w-3.5 shrink-0 text-[var(--cipher-text-muted)]"
              aria-hidden="true"
            />
            <span>{detail.jurisdiction_label}</span>
          </dd>
        </div>

        <div className="space-y-0.5">
          <dt className="text-[11px] font-semibold uppercase tracking-[0.06em] text-[var(--cipher-text-muted)]">
            Submitted
          </dt>
          <dd className="text-[var(--cipher-text-primary)]">
            <time dateTime={intake?.submitted_at ?? detail.submitted_at}>
              {registered.localDisplay}
            </time>
          </dd>
          <dd className="text-[11px] text-[var(--cipher-text-muted)]">Age: {elapsed}</dd>
        </div>

        <div className="space-y-0.5">
          <dt className="text-[11px] font-semibold uppercase tracking-[0.06em] text-[var(--cipher-text-muted)]">
            Handling Unit
          </dt>
          <dd className="font-medium text-[var(--cipher-text-primary)]">
            {formatDepartmentLabel(detail.department_id)}
          </dd>
          <dd className="text-[var(--cipher-text-secondary)]">
            Officer: {detail.assigned_officer_name ?? 'Awaiting allocation'}
          </dd>
        </div>
      </dl>

      {!intake && activeTab !== 'overview' ? (
        <div className="rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-editorial-line)] bg-[var(--cipher-surface)] p-2.5 text-[11px] text-[var(--cipher-text-secondary)]">
          <p>Full citizen intake details load on demand in Overview.</p>
          <button
            type="button"
            onClick={() => {
              onJumpTab('overview');
              onCloseMobileDrawer?.();
            }}
            className="mt-1 cursor-pointer font-medium text-[var(--cipher-brass-link)] hover:underline"
          >
            View full profile on Overview
          </button>
        </div>
      ) : null}

      <div className="space-y-1.5">
        <p className="text-[11px] font-semibold uppercase tracking-[0.06em] text-[var(--cipher-text-muted)]">
          Quick Jump
        </p>
        <div className="flex flex-col items-start gap-1">
          <button
            type="button"
            onClick={() => {
              onJumpTab('prediction');
              onCloseMobileDrawer?.();
            }}
            className="cursor-pointer py-1 text-left font-medium text-[var(--cipher-brass-link)] hover:underline"
          >
            Timeline &amp; SLA history →
          </button>
          <button
            type="button"
            onClick={() => {
              onJumpTab('timeline');
              onCloseMobileDrawer?.();
            }}
            className="cursor-pointer py-1 text-left font-medium text-[var(--cipher-brass-link)] hover:underline"
          >
            Citizen communications →
          </button>
        </div>
      </div>

      {detail.is_restricted ? (
        <div className="flex items-start gap-1.5 rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-notice-border)] bg-[var(--cipher-notice-bg)] p-2.5 text-[11px] text-[var(--cipher-notice-text)]">
          <ShieldAlert className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
          <span>
            Protected category. Accesses are logged to the immutable audit trail.
          </span>
        </div>
      ) : null}
    </div>
  );
}

export function CitizenProfileSidebar(props: CitizenProfileSidebarProps) {
  const [mobileDrawerOpen, setMobileDrawerOpen] = useState(false);

  return (
    <>
      <aside aria-label="Citizen profile summary" className="cipher-profile-col">
        <SidebarContent {...props} />
      </aside>

      <div className="border-b border-[var(--cipher-editorial-line)] bg-[var(--cipher-bg)] px-4 py-2 min-[801px]:hidden">
        <div className="flex items-center justify-between gap-2">
          <div className="min-w-0 text-xs">
            <span className="font-semibold text-[var(--cipher-text-primary)]">
              {props.communications?.contact_profile.display_name_authorized ??
                props.communications?.contact_profile.display_name_masked ??
                'Citizen Profile'}
            </span>
            <span className="ml-2 text-[var(--cipher-text-secondary)]">
              · {props.detail.jurisdiction_label}
            </span>
          </div>
          <Button
            size="sm"
            variant="secondary"
            className="min-h-11"
            onClick={() => {
              setMobileDrawerOpen(true);
            }}
          >
            Citizen profile
          </Button>
        </div>
      </div>

      <EditorialDrawer
        open={mobileDrawerOpen}
        onOpenChange={setMobileDrawerOpen}
        title="Citizen Profile"
        description={`${props.detail.case_reference} · ${props.detail.jurisdiction_label}`}
      >
        <SidebarContent
          {...props}
          onCloseMobileDrawer={() => {
            setMobileDrawerOpen(false);
          }}
        />
      </EditorialDrawer>
    </>
  );
}
