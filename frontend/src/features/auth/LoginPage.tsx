import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { Lock, ShieldAlert, ShieldCheck, UserCheck } from 'lucide-react';
import { useLocation, useNavigate } from 'react-router-dom';
import {
  ApiClientError,
  cipherQueryKeys,
  fetchDevPersonas,
  type DevelopmentPersonaOption,
} from '@/shared/api';
import { useAuthSession } from '@/shared/auth';
import { InformationCard } from '@/shared/components/data-display';
import {
  ErrorState,
  LoadingSkeleton,
  UnavailableState,
} from '@/shared/components/feedback';
import { PageContainer, PageHeader } from '@/shared/components/layout';
import { Button } from '@/shared/components/ui';

function extractRedirectTarget(state: unknown): string {
  if (typeof state === 'object' && state !== null && 'from' in state) {
    const candidate = (state as { from?: unknown }).from;
    if (
      typeof candidate === 'string' &&
      (candidate.startsWith('/dashboard') || candidate.startsWith('/preview'))
    ) {
      return candidate;
    }
  }
  return '/dashboard/admin';
}

export function LoginPage() {
  const navigate = useNavigate();
  const location = useLocation();
  const { status, user, loginWithPersona, logout } = useAuthSession();
  const [signingInId, setSigningInId] = useState<string | null>(null);
  const [loginError, setLoginError] = useState<string | null>(null);

  const devAuthUiAllowed = import.meta.env.DEV;
  const redirectTarget = extractRedirectTarget(location.state);

  const personasQuery = useQuery({
    queryKey: cipherQueryKeys.devPersonas,
    queryFn: ({ signal }) => fetchDevPersonas(signal),
    enabled: devAuthUiAllowed,
  });

  if (!devAuthUiAllowed) {
    return (
      <PageContainer>
        <PageHeader
          title="Institutional Authentication Required"
          subtitle="Development persona login is disabled in production builds."
          breadcrumbs={[{ label: 'Authentication' }]}
        />
        <UnavailableState
          title="Development Persona Login Disabled in Production Build"
          badgeText="Production Security Boundary"
          reason="Fictional development personas are compiled out and rejected outside development and test environments. Configure institutional SSO (D07/D08) for production sign-in."
        />
      </PageContainer>
    );
  }

  async function handleSelectPersona(persona: DevelopmentPersonaOption) {
    setLoginError(null);
    setSigningInId(persona.persona_id);
    try {
      await loginWithPersona(persona.persona_id);
      void navigate(redirectTarget, { replace: true });
    } catch (err) {
      if (err instanceof ApiClientError) {
        setLoginError(err.message);
      } else {
        setLoginError('Unable to sign in with selected development persona.');
      }
    } finally {
      setSigningInId(null);
    }
  }

  const personasError =
    personasQuery.error instanceof ApiClientError ? personasQuery.error : null;

  return (
    <div className="mx-auto w-full max-w-[780px] px-4 py-[7vh]">
      <header className="mb-6 border-b border-[var(--cipher-editorial-line)] pb-5">
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2.5">
            <span className="inline-flex h-8 w-8 items-center justify-center rounded-[var(--cipher-radius-sm)] bg-[var(--cipher-rail-bg)] font-[var(--cipher-font-heading)] text-sm font-bold text-[var(--cipher-rail-active-icon)]">
              C
            </span>
            <span className="text-xs font-semibold uppercase tracking-[0.08em] text-[var(--cipher-text-muted)]">
              CIPHER Grievance Workspace
            </span>
          </div>
          <span className="inline-flex items-center gap-1 rounded-[var(--cipher-radius-xs)] border border-[var(--cipher-notice-border)] bg-[var(--cipher-notice-bg)] px-2 py-0.5 text-xs font-medium text-[var(--cipher-notice-text)]">
            <ShieldAlert className="h-3.5 w-3.5" aria-hidden="true" />
            Dev / Test Only · Fictional Personas
          </span>
        </div>

        <div className="flex flex-wrap items-end justify-between gap-3">
          <div className="space-y-1">
            <h1 className="font-[var(--cipher-font-heading)] text-2xl font-bold tracking-tight text-[var(--cipher-text-primary)]">
              CIPHER Development Sign-In
            </h1>
            <p className="max-w-xl text-sm text-[var(--cipher-text-secondary)]">
              Select a fictional officer or supervisor persona to establish a
              server-verified HttpOnly session and inspect department queues under RBAC +
              ABAC policy.
            </p>
          </div>
          {status === 'authenticated' && user ? (
            <Button
              variant="secondary"
              size="sm"
              onClick={() => {
                void logout();
              }}
            >
              Sign Out ({user.persona_id})
            </Button>
          ) : null}
        </div>
      </header>

      <div
        role="note"
        className="mb-6 flex items-start gap-2.5 rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-notice-border)] bg-[var(--cipher-notice-bg)] px-3.5 py-3 text-xs text-[var(--cipher-notice-text)]"
      >
        <Lock className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
        <div>
          <p className="font-semibold">
            Security Notice: Isolated Development Authentication
          </p>
          <p className="mt-0.5 opacity-90">
            Sessions are issued server-side using HttpOnly cookies and verified CSRF
            tokens. Selecting a persona resets cached dashboard queries and enforces
            domain, category, jurisdiction, and sensitive-clearance boundaries.
          </p>
        </div>
      </div>

      {status === 'authenticated' && user ? (
        <div className="mb-6 rounded-[var(--cipher-radius-md)] border border-[var(--cipher-editorial-line)] bg-[var(--cipher-surface)] p-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <p className="text-sm font-semibold text-[var(--cipher-text-primary)]">
                Signed in as {user.display_name} ({user.role_label})
              </p>
              <p className="text-xs text-[var(--cipher-text-secondary)]">
                {user.department_name} · {user.workspace_ids.join(', ')}
              </p>
            </div>
            <Button
              size="sm"
              onClick={() => {
                void navigate(redirectTarget);
              }}
            >
              Continue to Queue
            </Button>
          </div>
        </div>
      ) : null}

      {loginError ? (
        <ErrorState
          title="Sign-In Rejected"
          description={loginError}
          className="mb-6"
          onRetry={() => {
            setLoginError(null);
          }}
        />
      ) : null}

      {personasQuery.isPending ? (
        <InformationCard title="Loading Development Personas">
          <LoadingSkeleton lines={5} label="Fetching development personas from backend" />
        </InformationCard>
      ) : null}

      {personasError ? (
        personasError.code === 'DEV_AUTH_DISABLED' ? (
          <UnavailableState
            title="Development Personas Disabled by Server"
            badgeText={personasError.code}
            reason={personasError.message}
          />
        ) : (
          <ErrorState
            title="Unable to Load Development Personas"
            description={personasError.message}
            onRetry={() => {
              void personasQuery.refetch();
            }}
          />
        )
      ) : null}

      {personasQuery.data ? (
        <section
          aria-label="Available personas"
          className="divide-y divide-[var(--cipher-editorial-line)] rounded-[var(--cipher-radius-md)] border border-[var(--cipher-editorial-line)] bg-[var(--cipher-surface)]"
        >
          {(personasQuery.data.personas ?? []).map((persona) => {
            const isSigningThis = signingInId === persona.persona_id;
            const isReadOnly = !persona.permissions.can_update_status;
            const workspaceList =
              (persona as { workspace_ids?: string[] }).workspace_ids ?? [];
            const jurisdictionList =
              (persona as { jurisdiction_scopes?: string[] }).jurisdiction_scopes ?? [];
            return (
              <div
                key={persona.persona_id}
                className="flex flex-col gap-3 px-5 py-4 sm:flex-row sm:items-center sm:justify-between"
              >
                <div className="min-w-0 space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <h2 className="text-sm font-semibold text-[var(--cipher-text-primary)]">
                      {persona.display_name}
                    </h2>
                    <span
                      className={
                        persona.sensitive_clearance
                          ? 'rounded-[var(--cipher-radius-xs)] border border-[var(--cipher-critical)]/40 bg-[var(--cipher-critical-bg)] px-2 py-0.5 text-[11px] font-semibold text-[var(--cipher-critical-text)]'
                          : 'rounded-[var(--cipher-radius-xs)] border border-[var(--cipher-editorial-line)] bg-[var(--cipher-bg)] px-2 py-0.5 text-[11px] font-medium text-[var(--cipher-text-secondary)]'
                      }
                    >
                      {persona.sensitive_clearance
                        ? 'Restricted Clearance'
                        : 'Standard Scope'}
                    </span>
                    {isReadOnly ? (
                      <span className="rounded-[var(--cipher-radius-xs)] border border-[var(--cipher-info)]/35 bg-[var(--cipher-info-subtle)] px-1.5 py-0.5 text-[11px] font-semibold text-[var(--cipher-info)]">
                        Read-Only
                      </span>
                    ) : (
                      <span className="inline-flex items-center gap-1 rounded-[var(--cipher-radius-xs)] border border-[var(--cipher-success-border)] bg-[var(--cipher-success-bg)] px-1.5 py-0.5 text-[11px] font-semibold text-[var(--cipher-success)]">
                        <ShieldCheck className="h-3 w-3" aria-hidden="true" />
                        Workflow Enabled
                      </span>
                    )}
                  </div>
                  <p className="text-xs text-[var(--cipher-text-secondary)]">
                    {persona.role_label} · {persona.department_name}
                  </p>
                  <p className="text-xs text-[var(--cipher-text-secondary)]">
                    {persona.summary}
                  </p>
                  <p className="font-mono text-[11px] text-[var(--cipher-text-muted)]">
                    {persona.persona_id} · {workspaceList.join(', ')}
                    {jurisdictionList.length > 0
                      ? ` · ${jurisdictionList.join(', ')}`
                      : ''}
                  </p>
                </div>

                <div className="shrink-0">
                  <Button
                    size="sm"
                    className="min-h-11 sm:min-h-9"
                    disabled={signingInId !== null}
                    onClick={() => {
                      void handleSelectPersona(persona);
                    }}
                  >
                    <UserCheck className="h-3.5 w-3.5" aria-hidden="true" />
                    {isSigningThis
                      ? 'Signing in...'
                      : `Sign In as ${persona.display_name}`}
                  </Button>
                </div>
              </div>
            );
          })}
        </section>
      ) : null}
    </div>
  );
}
