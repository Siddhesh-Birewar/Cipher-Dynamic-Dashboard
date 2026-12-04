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
import { ContentGrid, PageContainer, PageHeader } from '@/shared/components/layout';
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
    <PageContainer>
      <PageHeader
        title="CIPHER Development Sign-In"
        subtitle="Select an isolated fictional administrator persona to establish a server-verified HttpOnly session and test RBAC+ABAC policy enforcement."
        breadcrumbs={[{ label: 'Authentication' }]}
        badge={
          <span className="inline-flex items-center gap-1 rounded-[var(--cipher-radius-xs)] border border-[var(--cipher-warning)]/45 bg-[var(--cipher-warning-subtle)] px-2 py-0.5 text-xs font-semibold text-[var(--cipher-warning)]">
            <ShieldAlert className="h-3.5 w-3.5" aria-hidden="true" />
            Dev / Test Only · Fictional Personas
          </span>
        }
        actions={
          status === 'authenticated' && user ? (
            <Button
              variant="secondary"
              size="sm"
              onClick={() => {
                void logout();
              }}
            >
              Sign Out ({user.persona_id})
            </Button>
          ) : null
        }
      />

      <div
        role="note"
        className="flex items-start gap-2.5 rounded-[var(--cipher-radius-md)] border border-[var(--cipher-warning)]/45 bg-[var(--cipher-warning-subtle)] p-3 text-xs text-[var(--cipher-text-primary)]"
      >
        <Lock
          className="mt-0.5 h-4 w-4 shrink-0 text-[var(--cipher-warning)]"
          aria-hidden="true"
        />
        <div>
          <p className="font-semibold">
            Security Notice: Isolated Development Authentication
          </p>
          <p className="mt-0.5 text-[var(--cipher-text-secondary)]">
            Sessions are issued server-side using HttpOnly cookies and verified CSRF
            tokens. Selecting a persona resets cached dashboard queries and applies strict
            server-side domain, subdomain, jurisdiction, and sensitive-clearance
            boundaries.
          </p>
        </div>
      </div>

      {status === 'authenticated' && user ? (
        <InformationCard
          title="Current Active Session"
          description={`Signed in as ${user.display_name} (${user.role_label})`}
          headerAction={
            <Button
              size="sm"
              onClick={() => {
                void navigate(redirectTarget);
              }}
            >
              Continue to Queue
            </Button>
          }
        >
          <p className="text-xs text-[var(--cipher-text-secondary)]">
            Department: {user.department_name} · Workspaces:{' '}
            {user.workspace_ids.join(', ')}
          </p>
        </InformationCard>
      ) : null}

      {loginError ? (
        <ErrorState
          title="Sign-In Rejected"
          description={loginError}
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
        <ContentGrid columns={2}>
          {(personasQuery.data.personas ?? []).map((persona) => {
            const isSigningThis = signingInId === persona.persona_id;
            const isReadOnly = !persona.permissions.can_update_status;
            return (
              <InformationCard
                key={persona.persona_id}
                title={persona.display_name}
                description={`${persona.role_label} · ${persona.department_name}`}
                headerAction={
                  <span
                    className={
                      persona.sensitive_clearance
                        ? 'rounded-[var(--cipher-radius-xs)] border border-[var(--cipher-critical)]/45 bg-[var(--cipher-critical-subtle)] px-2 py-0.5 text-[11px] font-semibold text-[var(--cipher-critical)]'
                        : 'rounded-[var(--cipher-radius-xs)] border border-[var(--cipher-border)] bg-[var(--cipher-surface-elevated)] px-2 py-0.5 text-[11px] font-medium text-[var(--cipher-text-secondary)]'
                    }
                  >
                    {persona.sensitive_clearance
                      ? 'Restricted Clearance'
                      : 'Standard Scope'}
                  </span>
                }
              >
                <div className="space-y-3">
                  <p className="text-xs text-[var(--cipher-text-secondary)]">
                    {persona.summary}
                  </p>
                  <div className="flex flex-wrap gap-1.5 text-[11px]">
                    <span className="rounded-[var(--cipher-radius-xs)] border border-[var(--cipher-border)] px-1.5 py-0.5 font-mono text-[var(--cipher-text-primary)]">
                      {persona.persona_id}
                    </span>
                    <span className="rounded-[var(--cipher-radius-xs)] border border-[var(--cipher-border)] px-1.5 py-0.5 text-[var(--cipher-text-secondary)]">
                      Workspaces: {persona.workspace_ids.join(', ')}
                    </span>
                    <span className="rounded-[var(--cipher-radius-xs)] border border-[var(--cipher-border)] px-1.5 py-0.5 text-[var(--cipher-text-secondary)]">
                      Jurisdiction: {persona.jurisdiction_scopes.join(', ')}
                    </span>
                    {isReadOnly ? (
                      <span className="rounded-[var(--cipher-radius-xs)] border border-[var(--cipher-info)]/40 bg-[var(--cipher-info-subtle)] px-1.5 py-0.5 font-semibold text-[var(--cipher-info)]">
                        Read-Only
                      </span>
                    ) : (
                      <span className="inline-flex items-center gap-1 rounded-[var(--cipher-radius-xs)] border border-[var(--cipher-success)]/40 bg-[var(--cipher-success-subtle)] px-1.5 py-0.5 font-semibold text-[var(--cipher-success)]">
                        <ShieldCheck className="h-3 w-3" aria-hidden="true" />
                        Workflow Updates Enabled
                      </span>
                    )}
                  </div>
                  <div className="pt-1">
                    <Button
                      size="sm"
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
              </InformationCard>
            );
          })}
        </ContentGrid>
      ) : null}
    </PageContainer>
  );
}
