import { useState } from 'react';
import {
  ChevronLeft,
  ChevronRight,
  Eye,
  EyeOff,
  Lock,
  MessageSquare,
  User,
} from 'lucide-react';
import type {
  CaseCommunicationWorkspaceApiResponse,
  CaseIntakeResponse,
  GrievanceDetail,
} from '@/shared/api';
import { EditorialDrawer } from '@/shared/components/editorial';
import { Button } from '@/shared/components/ui';
import {
  formatJurisdictionCodeHuman,
  humanizeCommsChannel,
} from '@/shared/utils/ds03-presentation';
import { formatRelativeElapsed } from '@/shared/utils/grievance-presentation';
import type { CaseTabId } from './caseTabsMeta';
import { formatCaseTimestamp } from './formatCaseDate';

export interface CitizenProfileSidebarProps {
  detail: GrievanceDetail;
  intake?: CaseIntakeResponse | null;
  intakeErrorMessage?: string | null;
  onRetryIntake?: () => void;
  communications?: CaseCommunicationWorkspaceApiResponse | null;
  activeTab: CaseTabId;
  collapsed?: boolean;
  onToggleCollapse?: () => void;
  onJumpTab: (tab: CaseTabId) => void;
}

const DEVANAGARI_REGEX = /[\u0900-\u097F]/;

function hasDevanagari(text: string | null | undefined): boolean {
  return Boolean(text && DEVANAGARI_REGEX.test(text));
}

function SidebarContent({
  detail,
  intake,
  intakeErrorMessage,
  onRetryIntake,
  communications,
  activeTab,
  onToggleCollapse,
  onJumpTab,
  onCloseMobileDrawer,
}: CitizenProfileSidebarProps & { onCloseMobileDrawer?: () => void }) {
  const [privacyMasked, setPrivacyMasked] = useState(false);

  const registered = formatCaseTimestamp(intake?.submitted_at ?? detail.submitted_at);
  const elapsed = formatRelativeElapsed(intake?.submitted_at ?? detail.submitted_at);
  const contactProfile = communications?.contact_profile;

  const authorizedName =
    contactProfile?.display_name_authorized ?? intake?.complainant_display_name ?? null;
  const maskedName =
    contactProfile?.display_name_masked ??
    intake?.complainant_reference ??
    (detail.is_restricted ? 'Protected Identity' : 'Citizen Intake Profile');

  const citizenLabel = authorizedName && !privacyMasked ? authorizedName : maskedName;
  const hasAuthorizedPii = Boolean(
    authorizedName ||
    intake?.contact_authorized_detail ||
    contactProfile?.phone_authorized ||
    contactProfile?.email_authorized,
  );

  const citizenSubline = privacyMasked
    ? 'Temporarily masked on screen'
    : detail.is_restricted
      ? 'Restricted identity · masked'
      : authorizedName
        ? 'Authorized identity'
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
  const contactPhone = privacyMasked
    ? detail.citizen_contact_masked
    : (intake?.contact_authorized_detail ??
      intake?.contact_summary_masked ??
      contactProfile?.phone_authorized ??
      contactProfile?.phone_masked ??
      detail.citizen_contact_masked);
  const contactEmail = privacyMasked
    ? (contactProfile?.email_masked ?? null)
    : (contactProfile?.email_authorized ?? contactProfile?.email_masked ?? null);
  const preferredChannel =
    contactProfile?.preferred_channel ?? intake?.intake_channel ?? detail.intake_channel;
  const normalizedChannel = humanizeCommsChannel(preferredChannel);

  return (
    <div className="space-y-4 text-sm text-[var(--cipher-text-primary)]">
      <div className="flex items-start justify-between gap-2">
        <div className="min-w-0 space-y-1.5">
          <div className="flex h-9 w-9 items-center justify-center rounded-full border border-[var(--cipher-editorial-line)] bg-[var(--cipher-surface)] text-[var(--cipher-text-secondary)]">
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
              className={`break-words text-sm font-semibold leading-snug text-[var(--cipher-text-primary)] ${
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

        <div className="flex shrink-0 items-center gap-1">
          {hasAuthorizedPii ? (
            <button
              type="button"
              onClick={() => {
                setPrivacyMasked((prev) => !prev);
              }}
              aria-label={privacyMasked ? 'Reveal authorized identity' : 'Mask identity'}
              title={
                privacyMasked ? 'Reveal authorized identity' : 'Mask identity on screen'
              }
              className="inline-flex h-7 w-7 cursor-pointer items-center justify-center rounded-[var(--cipher-radius-xs)] text-[var(--cipher-text-muted)] hover:bg-[var(--cipher-surface)] hover:text-[var(--cipher-text-primary)] focus-visible:outline-2 focus-visible:outline-[var(--cipher-focus-ring)]"
            >
              {privacyMasked ? (
                <Eye className="h-3.5 w-3.5" aria-hidden="true" />
              ) : (
                <EyeOff className="h-3.5 w-3.5" aria-hidden="true" />
              )}
            </button>
          ) : null}
          {onToggleCollapse && !onCloseMobileDrawer ? (
            <button
              type="button"
              onClick={onToggleCollapse}
              aria-label="Collapse citizen profile sidebar"
              aria-expanded={true}
              title="Collapse citizen sidebar"
              className="hidden h-7 w-7 cursor-pointer items-center justify-center rounded-[var(--cipher-radius-xs)] text-[var(--cipher-text-muted)] hover:bg-[var(--cipher-surface)] hover:text-[var(--cipher-text-primary)] focus-visible:outline-2 focus-visible:outline-[var(--cipher-focus-ring)] lg:inline-flex"
            >
              <ChevronLeft className="h-4 w-4" aria-hidden="true" />
            </button>
          ) : null}
        </div>
      </div>

      {intakeErrorMessage ? (
        <div
          role="alert"
          className="space-y-1.5 rounded-[var(--cipher-radius-xs)] border border-[var(--cipher-critical)]/40 bg-[var(--cipher-critical-subtle)] px-2.5 py-2 text-xs text-[var(--cipher-critical)]"
        >
          <p className="font-semibold">Complainant Intake Service Unavailable</p>
          <p className="text-[11px] opacity-90">{intakeErrorMessage}</p>
          {onRetryIntake ? (
            <button
              type="button"
              onClick={onRetryIntake}
              className="cursor-pointer font-medium underline underline-offset-2"
            >
              Retry
            </button>
          ) : null}
        </div>
      ) : null}

      <dl className="space-y-2.5">
        <div>
          <dt className="text-[11px] text-[var(--cipher-text-muted)]">Phone</dt>
          <dd className="mt-0.5 break-words text-xs font-medium text-[var(--cipher-text-primary)]">
            {contactPhone || 'Masked'}
          </dd>
        </div>

        <div>
          <dt className="text-[11px] text-[var(--cipher-text-muted)]">
            Channel &amp; language
          </dt>
          <dd className="mt-0.5 text-xs text-[var(--cipher-text-primary)]">
            {normalizedChannel} · {preferredLanguage}
          </dd>
        </div>

        <div>
          <dt className="text-[11px] text-[var(--cipher-text-muted)]">Jurisdiction</dt>
          <dd className="mt-0.5 break-words text-xs text-[var(--cipher-text-primary)]">
            {detail.jurisdiction_label ||
              formatJurisdictionCodeHuman(detail.jurisdiction_id)}
          </dd>
        </div>

        <div>
          <dt className="text-[11px] text-[var(--cipher-text-muted)]">Registered</dt>
          <dd className="mt-0.5 text-xs text-[var(--cipher-text-primary)]">
            <time
              dateTime={registered.utcIso}
              title={`${registered.localDisplay} · UTC: ${registered.utcIso}`}
            >
              {registered.conciseDisplay}
            </time>
            <span className="ml-1.5 text-[11px] text-[var(--cipher-text-muted)]">
              ({elapsed})
            </span>
          </dd>
        </div>
      </dl>

      <div className="space-y-2 pt-1">
        <Button
          type="button"
          variant="primary"
          size="sm"
          className="w-full justify-center"
          onClick={() => {
            onJumpTab('timeline');
            onCloseMobileDrawer?.();
          }}
        >
          <MessageSquare className="h-3.5 w-3.5" aria-hidden="true" />
          Message citizen
        </Button>

        <div className="flex flex-col items-start gap-1">
          <button
            type="button"
            onClick={() => {
              onJumpTab('timeline');
              onCloseMobileDrawer?.();
            }}
            className="cursor-pointer py-0.5 text-left text-xs font-medium text-[var(--cipher-brass-link)] underline underline-offset-3"
          >
            Contact preferences
          </button>

          <details className="w-full pt-0.5">
            <summary className="cursor-pointer select-none py-0.5 text-xs font-medium text-[var(--cipher-text-secondary)] hover:text-[var(--cipher-text-primary)]">
              Identity details
            </summary>
            <dl className="mt-2 space-y-2 rounded-[var(--cipher-radius-xs)] border border-[var(--cipher-editorial-line)] bg-[var(--cipher-surface)] p-2.5 text-xs">
              <div>
                <dt className="text-[11px] text-[var(--cipher-text-muted)]">Email</dt>
                <dd className="break-words text-[var(--cipher-text-primary)]">
                  {contactEmail ?? 'Not provided'}
                </dd>
              </div>
              <div>
                <dt className="text-[11px] text-[var(--cipher-text-muted)]">
                  Exact timestamp
                </dt>
                <dd className="text-[var(--cipher-text-secondary)]">
                  {registered.localDisplay}
                </dd>
                <dd className="font-mono text-[10px] text-[var(--cipher-text-muted)]">
                  UTC: {registered.utcIso}
                </dd>
              </div>
              {!intake && activeTab !== 'overview' ? (
                <div>
                  <button
                    type="button"
                    onClick={() => {
                      onJumpTab('overview');
                      onCloseMobileDrawer?.();
                    }}
                    className="cursor-pointer font-medium text-[var(--cipher-brass-link)] underline underline-offset-2"
                  >
                    Load full intake in Overview
                  </button>
                </div>
              ) : null}
            </dl>
          </details>
        </div>
      </div>

      {detail.is_restricted ? (
        <p className="border-t border-[var(--cipher-editorial-line)] pt-2.5 text-[11px] leading-relaxed text-[var(--cipher-notice-text)]">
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
        {props.collapsed ? (
          <div className="flex flex-col items-center gap-3">
            <button
              type="button"
              onClick={props.onToggleCollapse}
              aria-label="Expand citizen profile sidebar"
              aria-expanded={false}
              title="Expand citizen profile sidebar"
              className="inline-flex h-8 w-8 cursor-pointer items-center justify-center rounded-[var(--cipher-radius-xs)] border border-[var(--cipher-editorial-line)] bg-[var(--cipher-surface)] text-[var(--cipher-text-secondary)] hover:text-[var(--cipher-text-primary)] focus-visible:outline-2 focus-visible:outline-[var(--cipher-focus-ring)]"
            >
              <ChevronRight className="h-4 w-4" aria-hidden="true" />
            </button>
            <div
              title={
                props.detail.is_restricted
                  ? 'Protected citizen identity'
                  : 'Citizen profile'
              }
              className="flex h-8 w-8 items-center justify-center rounded-full border border-[var(--cipher-editorial-line)] bg-[var(--cipher-surface)] text-[var(--cipher-text-muted)]"
            >
              {props.detail.is_restricted ? (
                <Lock className="h-3.5 w-3.5" aria-hidden="true" />
              ) : (
                <User className="h-3.5 w-3.5" aria-hidden="true" />
              )}
            </div>
          </div>
        ) : (
          <SidebarContent {...props} />
        )}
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
