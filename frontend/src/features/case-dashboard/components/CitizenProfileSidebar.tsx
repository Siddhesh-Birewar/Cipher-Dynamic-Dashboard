import { useState } from 'react';
import { Lock, User } from 'lucide-react';
import type {
  CaseCommunicationWorkspaceApiResponse,
  CaseIntakeResponse,
  GrievanceDetail,
} from '@/shared/api';
import { EditorialDrawer } from '@/shared/components/editorial';
import { Button } from '@/shared/components/ui';
import { formatRelativeElapsed } from '@/shared/utils/grievance-presentation';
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
    (detail.is_restricted ? 'Protected Identity' : 'Citizen Intake Profile');
  const citizenSubline = detail.is_restricted
    ? 'Restricted identity · masked'
    : 'Identity masked';
  const preferredLanguage =
    intake?.preferred_language ??
    (contactProfile?.preferred_language === 'en'
      ? 'English'
      : contactProfile?.preferred_language === 'hi'
        ? 'Hindi'
        : contactProfile?.preferred_language === 'mr'
          ? 'Marathi'
          : 'Not specified');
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
  const normalizedChannel =
    preferredChannel === 'INTERNAL_PORTAL'
      ? 'Citizen portal'
      : preferredChannel === 'WEB_PORTAL'
        ? 'Web portal'
        : preferredChannel;

  return (
    <div className="space-y-6 text-sm text-[var(--cipher-text-primary)]">
      <div className="space-y-2">
        <div className="flex h-11 w-11 items-center justify-center rounded-full border border-[var(--cipher-editorial-line)] bg-[var(--cipher-surface)] text-[var(--cipher-text-secondary)]">
          {detail.is_restricted ? (
            <Lock
              className="h-4 w-4 text-[var(--cipher-notice-text)]"
              aria-hidden="true"
            />
          ) : (
            <User className="h-4 w-4" aria-hidden="true" />
          )}
        </div>
        <div>
          <h2
            className={`break-words text-base font-semibold leading-snug text-[var(--cipher-text-primary)] ${
              hasDevanagari(citizenLabel) ? 'devanagari-safe' : ''
            }`}
          >
            {citizenLabel}
          </h2>
          <p className="mt-0.5 text-xs text-[var(--cipher-text-muted)]">
            {citizenSubline}
          </p>
        </div>
      </div>

      <dl className="space-y-4">
        <div>
          <dt className="text-xs text-[var(--cipher-text-muted)]">Phone</dt>
          <dd className="mt-0.5 break-words text-sm text-[var(--cipher-text-primary)]">
            {contactPhone || 'Masked'}
          </dd>
        </div>

        <div>
          <dt className="text-xs text-[var(--cipher-text-muted)]">Email</dt>
          <dd className="mt-0.5 break-words text-sm text-[var(--cipher-text-primary)]">
            {contactEmail ?? 'Not provided'}
          </dd>
        </div>

        <div>
          <dt className="text-xs text-[var(--cipher-text-muted)]">Contact preference</dt>
          <dd className="mt-0.5 text-sm text-[var(--cipher-text-primary)]">
            {normalizedChannel}
          </dd>
        </div>

        <div>
          <dt className="text-xs text-[var(--cipher-text-muted)]">Preferred language</dt>
          <dd className="mt-0.5 text-sm text-[var(--cipher-text-primary)]">
            {preferredLanguage}
          </dd>
        </div>

        <div>
          <dt className="text-xs text-[var(--cipher-text-muted)]">Jurisdiction</dt>
          <dd className="mt-0.5 break-words text-sm text-[var(--cipher-text-primary)]">
            {detail.jurisdiction_label}
          </dd>
        </div>

        <div>
          <dt className="text-xs text-[var(--cipher-text-muted)]">Registered</dt>
          <dd className="mt-0.5 text-sm text-[var(--cipher-text-primary)]">
            <time dateTime={intake?.submitted_at ?? detail.submitted_at}>
              {registered.localDisplay}
            </time>
          </dd>
          <dd className="text-xs text-[var(--cipher-text-muted)]">{elapsed}</dd>
        </div>
      </dl>

      {!intake && activeTab !== 'overview' ? (
        <p className="text-xs leading-relaxed text-[var(--cipher-text-secondary)]">
          Full intake record loads on demand in{' '}
          <button
            type="button"
            onClick={() => {
              onJumpTab('overview');
              onCloseMobileDrawer?.();
            }}
            className="cursor-pointer font-medium text-[var(--cipher-brass-link)] underline underline-offset-3"
          >
            Overview
          </button>
          .
        </p>
      ) : null}

      <div className="space-y-2 pt-1">
        <Button
          type="button"
          variant="primary"
          className="w-full justify-center"
          onClick={() => {
            onJumpTab('timeline');
            onCloseMobileDrawer?.();
          }}
        >
          Communication
        </Button>

        <div className="flex flex-col items-start gap-1.5 pt-1">
          <button
            type="button"
            onClick={() => {
              onJumpTab('timeline');
              onCloseMobileDrawer?.();
            }}
            className="cursor-pointer py-1 text-left text-xs font-medium text-[var(--cipher-brass-link)] underline underline-offset-3"
          >
            Contact permissions
          </button>
          <button
            type="button"
            onClick={() => {
              onJumpTab('prediction');
              onCloseMobileDrawer?.();
            }}
            className="cursor-pointer py-1 text-left text-xs font-medium text-[var(--cipher-brass-link)] underline underline-offset-3"
          >
            Timeline &amp; deadline history
          </button>
        </div>
      </div>

      {detail.is_restricted ? (
        <p className="border-t border-[var(--cipher-editorial-line)] pt-3 text-xs leading-relaxed text-[var(--cipher-notice-text)]">
          Protected category. Accesses are recorded in a tamper-evident audit log.
        </p>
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
          <div className="min-w-0 text-sm">
            <span className="font-semibold text-[var(--cipher-text-primary)]">
              {props.communications?.contact_profile.display_name_authorized ??
                props.communications?.contact_profile.display_name_masked ??
                'Citizen Profile'}
            </span>
            <span className="ml-2 text-xs text-[var(--cipher-text-secondary)]">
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
