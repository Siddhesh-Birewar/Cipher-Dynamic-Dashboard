import { useEffect, useState, type SyntheticEvent } from 'react';
import { useQuery } from '@tanstack/react-query';
import {
  Lock,
  MoreVertical,
  Pencil,
  RotateCcw,
  ShieldAlert,
  UserCheck,
} from 'lucide-react';
import { useLocation, useNavigate } from 'react-router-dom';
import {
  ApiClientError,
  cipherQueryKeys,
  fetchDevPersonas,
  type DevelopmentPersonaOption,
} from '@/shared/api';
import {
  registerCanonicalPersonas,
  resetAdminNameOverride,
  resolveAdministratorName,
  setAdminNameOverride,
  useAdminNameOverrides,
  useAuthSession,
} from '@/shared/auth';
import { InformationCard } from '@/shared/components/data-display';
import {
  ErrorState,
  LoadingSkeleton,
  UnavailableState,
} from '@/shared/components/feedback';
import { PageContainer, PageHeader } from '@/shared/components/layout';
import {
  Button,
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
  Input,
  Label,
} from '@/shared/components/ui';
import {
  formatJurisdictionScopeLabel,
  formatWorkspaceHumanLabel,
} from '@/shared/utils/ds03-presentation';

const LAST_PERSONA_STORAGE_KEY = 'cipher.lastPersonaId';

function readStoredPersonaId(): string | null {
  try {
    return window.sessionStorage.getItem(LAST_PERSONA_STORAGE_KEY);
  } catch {
    return null;
  }
}

function writeStoredPersonaId(personaId: string): void {
  try {
    window.sessionStorage.setItem(LAST_PERSONA_STORAGE_KEY, personaId);
  } catch {
    // Ignore storage unavailability in restricted browser contexts.
  }
}

function extractRedirectTarget(state: unknown): string {
  if (typeof state === 'object' && state !== null) {
    if ('signedOut' in state && (state as { signedOut?: unknown }).signedOut === true) {
      return '/dashboard/admin';
    }
    if ('from' in state) {
      const candidate = (state as { from?: unknown }).from;
      if (
        typeof candidate === 'string' &&
        !candidate.startsWith('/dashboard/cases/CIP-DEMO-') &&
        (candidate.startsWith('/dashboard') || candidate.startsWith('/preview'))
      ) {
        return candidate;
      }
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
  const nameOverrides = useAdminNameOverrides();
  const [renameTarget, setRenameTarget] = useState<{
    personaId: string;
    canonicalName: string;
    roleLabel: string;
  } | null>(null);
  const [renameDraft, setRenameDraft] = useState('');
  const [renameError, setRenameError] = useState<string | null>(null);

  const devAuthUiAllowed = import.meta.env.DEV;
  const redirectTarget = extractRedirectTarget(location.state);

  const personasQuery = useQuery({
    queryKey: cipherQueryKeys.devPersonas,
    queryFn: ({ signal }) => fetchDevPersonas(signal),
    enabled: devAuthUiAllowed,
  });

  useEffect(() => {
    const personas = personasQuery.data?.personas;
    if (personas && personas.length > 0) {
      registerCanonicalPersonas(
        personas.map((p) => ({
          persona_id: p.persona_id,
          display_name: p.display_name,
        })),
      );
    }
  }, [personasQuery.data]);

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
      const previousPersonaId = readStoredPersonaId();
      await loginWithPersona(persona.persona_id);
      writeStoredPersonaId(persona.persona_id);
      const target =
        previousPersonaId &&
        previousPersonaId !== persona.persona_id &&
        redirectTarget.startsWith('/dashboard/cases/')
          ? '/dashboard/admin'
          : redirectTarget;
      void navigate(target, { replace: true });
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
              Select a fictional officer or supervisor account to open an authorized
              grievance workspace.
            </p>
          </div>
          {status === 'authenticated' && user ? (
            <Button
              variant="secondary"
              size="sm"
              aria-label={`Sign out ${user.display_name}`}
              onClick={() => {
                void logout();
              }}
            >
              Sign out
            </Button>
          ) : null}
        </div>
      </header>

      <div
        role="note"
        className="mb-5 rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-notice-border)] bg-[var(--cipher-notice-bg)] px-3.5 py-2.5 text-xs text-[var(--cipher-notice-text)]"
      >
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <Lock className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
            <span className="font-medium">
              Development session mode — fictional accounts with server-verified access
              boundaries.
            </span>
          </div>
          <details className="group">
            <summary className="cursor-pointer select-none font-medium underline underline-offset-2 opacity-85 hover:opacity-100">
              Session details
            </summary>
            <p className="mt-2 max-w-2xl leading-relaxed opacity-90">
              Sessions are issued server-side using HttpOnly cookies and verified CSRF
              tokens. Selecting a persona resets cached dashboard queries and enforces
              domain, category, jurisdiction, and sensitive-clearance boundaries.
            </p>
          </details>
        </div>
      </div>

      {status === 'authenticated' && user ? (
        <div className="mb-5 rounded-[var(--cipher-radius-md)] border border-[var(--cipher-editorial-line)] bg-[var(--cipher-surface)] px-4 py-3">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <p className="text-sm font-semibold text-[var(--cipher-text-primary)]">
                Signed in as {user.display_name} ({user.role_label})
              </p>
              <p className="text-xs text-[var(--cipher-text-secondary)]">
                {user.department_name} ·{' '}
                {user.workspace_ids.map(formatWorkspaceHumanLabel).join(', ')}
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
            const resolvedDisplayName = resolveAdministratorName(persona.display_name, {
              personaId: persona.persona_id,
            });
            const isOverridden = Boolean(nameOverrides[persona.persona_id]);
            const workspaceList =
              (persona as { workspace_ids?: string[] }).workspace_ids ?? [];
            const jurisdictionList =
              (persona as { jurisdiction_scopes?: string[] }).jurisdiction_scopes ?? [];
            const jurisdictionLabel = formatJurisdictionScopeLabel(jurisdictionList);
            return (
              <div
                key={persona.persona_id}
                className="flex flex-col gap-3 px-5 py-3.5 sm:flex-row sm:items-center sm:justify-between"
              >
                <div className="min-w-0 flex-1 space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <h2 className="text-sm font-semibold text-[var(--cipher-text-primary)]">
                      {resolvedDisplayName}
                    </h2>
                    {isOverridden ? (
                      <span className="text-[11px] text-[var(--cipher-text-muted)]">
                        (Renamed)
                      </span>
                    ) : null}
                    {persona.sensitive_clearance ? (
                      <span className="rounded-[var(--cipher-radius-xs)] border border-[var(--cipher-critical)]/35 bg-[var(--cipher-critical-bg)] px-2 py-0.5 text-[11px] font-semibold text-[var(--cipher-critical-text)]">
                        Restricted Clearance
                      </span>
                    ) : null}
                    {isReadOnly ? (
                      <span className="rounded-[var(--cipher-radius-xs)] border border-[var(--cipher-info)]/35 bg-[var(--cipher-info-subtle)] px-1.5 py-0.5 text-[11px] font-semibold text-[var(--cipher-info)]">
                        Read-Only
                      </span>
                    ) : null}
                  </div>
                  <p className="text-xs text-[var(--cipher-text-secondary)]">
                    {persona.role_label} · {persona.department_name} · {jurisdictionLabel}
                  </p>
                  <details className="pt-0.5">
                    <summary className="cursor-pointer select-none text-[11px] font-medium text-[var(--cipher-text-muted)] hover:text-[var(--cipher-text-primary)]">
                      Access scope
                    </summary>
                    <div className="mt-2 space-y-1.5 rounded-[var(--cipher-radius-xs)] bg-[var(--cipher-bg)] px-3 py-2 text-xs text-[var(--cipher-text-secondary)]">
                      <p>{persona.summary}</p>
                      <p className="text-[11px] text-[var(--cipher-text-primary)]">
                        Workspaces:{' '}
                        {workspaceList.map(formatWorkspaceHumanLabel).join(', ') ||
                          'Authorized workspace'}
                      </p>
                      <p className="font-mono text-[11px] text-[var(--cipher-text-muted)]">
                        {persona.persona_id}
                        {workspaceList.length > 0 ? ` · ${workspaceList.join(', ')}` : ''}
                        {jurisdictionList.length > 0
                          ? ` · ${jurisdictionList.join(', ')}`
                          : ''}
                      </p>
                    </div>
                  </details>
                </div>

                <div className="flex shrink-0 items-center gap-1.5">
                  <Button
                    size="sm"
                    className="min-h-11 sm:min-h-9"
                    disabled={signingInId !== null}
                    aria-label={`Sign in as ${resolvedDisplayName}`}
                    onClick={() => {
                      void handleSelectPersona(persona);
                    }}
                  >
                    <UserCheck className="h-3.5 w-3.5" aria-hidden="true" />
                    {isSigningThis ? 'Signing in...' : 'Sign in'}
                  </Button>

                  <DropdownMenu>
                    <DropdownMenuTrigger asChild>
                      <Button
                        type="button"
                        variant="ghost"
                        size="sm"
                        className="min-h-11 w-9 px-0 sm:min-h-9"
                        aria-label={`Administrator options for ${resolvedDisplayName}`}
                      >
                        <MoreVertical className="h-4 w-4" aria-hidden="true" />
                      </Button>
                    </DropdownMenuTrigger>
                    <DropdownMenuContent align="end">
                      <DropdownMenuItem
                        onSelect={() => {
                          setRenameTarget({
                            personaId: persona.persona_id,
                            canonicalName: persona.display_name,
                            roleLabel: persona.role_label,
                          });
                          setRenameDraft(resolvedDisplayName);
                          setRenameError(null);
                        }}
                      >
                        <Pencil className="h-3.5 w-3.5" aria-hidden="true" />
                        Rename administrator
                      </DropdownMenuItem>
                      {isOverridden ? (
                        <DropdownMenuItem
                          onSelect={() => {
                            resetAdminNameOverride(persona.persona_id);
                          }}
                        >
                          <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
                          Reset to default name
                        </DropdownMenuItem>
                      ) : null}
                    </DropdownMenuContent>
                  </DropdownMenu>
                </div>
              </div>
            );
          })}
        </section>
      ) : null}

      <Dialog
        open={renameTarget !== null}
        onOpenChange={(open) => {
          if (!open) {
            setRenameTarget(null);
            setRenameError(null);
          }
        }}
      >
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Rename administrator</DialogTitle>
            <DialogDescription>
              {renameTarget
                ? `Updates display name across login, queue, headers, assignments, timelines, and case activity for ${renameTarget.roleLabel}. Default: ${renameTarget.canonicalName}`
                : undefined}
            </DialogDescription>
          </DialogHeader>
          <form
            onSubmit={(event: SyntheticEvent) => {
              event.preventDefault();
              if (!renameTarget) return;
              const trimmed = renameDraft.trim();
              if (trimmed.length < 2) {
                setRenameError('Enter a display name of at least 2 characters.');
                return;
              }
              setAdminNameOverride(renameTarget.personaId, trimmed);
              setRenameTarget(null);
              setRenameError(null);
            }}
            className="space-y-3"
          >
            <div className="space-y-1.5">
              <Label htmlFor="admin-rename-input">Administrator Display Name</Label>
              <Input
                id="admin-rename-input"
                value={renameDraft}
                maxLength={80}
                onChange={(e) => {
                  setRenameDraft(e.target.value);
                  if (renameError) setRenameError(null);
                }}
                placeholder="Enter administrator display name..."
              />
              {renameError ? (
                <p role="alert" className="text-xs text-[var(--cipher-critical)]">
                  {renameError}
                </p>
              ) : null}
            </div>
            <DialogFooter>
              {renameTarget && nameOverrides[renameTarget.personaId] ? (
                <Button
                  type="button"
                  variant="ghost"
                  onClick={() => {
                    resetAdminNameOverride(renameTarget.personaId);
                    setRenameTarget(null);
                    setRenameError(null);
                  }}
                >
                  Reset to default
                </Button>
              ) : null}
              <Button
                type="button"
                variant="outline"
                onClick={() => {
                  setRenameTarget(null);
                  setRenameError(null);
                }}
              >
                Cancel
              </Button>
              <Button type="submit" variant="primary">
                Save name
              </Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>
    </div>
  );
}
