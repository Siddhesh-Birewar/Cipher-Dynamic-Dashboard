import { useCallback, useEffect, useMemo, useState, type ReactNode } from 'react';
import { useQueryClient } from '@tanstack/react-query';
import {
  ApiClientError,
  fetchCurrentSession,
  isAbortLikeError,
  loginDevPersona,
  logoutSession,
  setCsrfToken,
  type AuthSessionResponse,
} from '@/shared/api';
import { AuthContext, type AuthContextValue, type AuthStatus } from './authState';
import {
  registerCanonicalPersonas,
  resolveAdministratorName,
  useAdminNameOverrides,
} from './administratorAliases';

export function AuthProvider({ children }: { children: ReactNode }) {
  const queryClient = useQueryClient();
  const nameOverrides = useAdminNameOverrides();
  const [status, setStatus] = useState<AuthStatus>('loading');
  const [session, setSession] = useState<AuthSessionResponse | null>(null);
  const [authError, setAuthError] = useState<ApiClientError | null>(null);

  const applyResolvedSession = useCallback((resolved: AuthSessionResponse) => {
    registerCanonicalPersonas([
      {
        persona_id: resolved.user.persona_id,
        actor_id: resolved.user.actor_id,
        display_name: resolved.user.display_name,
      },
    ]);
    setCsrfToken(resolved.csrf_token);
    setSession(resolved);
    setAuthError(null);
    setStatus('authenticated');
  }, []);

  const applySessionError = useCallback((err: unknown) => {
    setCsrfToken(null);
    setSession(null);
    if (err instanceof ApiClientError && (err.status === 401 || err.status === 403)) {
      setAuthError(null);
    } else if (err instanceof ApiClientError) {
      setAuthError(err);
    }
    setStatus('unauthenticated');
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    fetchCurrentSession(controller.signal)
      .then((resolved) => {
        if (!controller.signal.aborted) {
          applyResolvedSession(resolved);
        }
      })
      .catch((err: unknown) => {
        if (!controller.signal.aborted && !isAbortLikeError(err)) {
          applySessionError(err);
        }
      });
    return () => {
      controller.abort();
    };
  }, [applyResolvedSession, applySessionError]);

  const loginWithPersona = useCallback(
    async (personaId: string): Promise<AuthSessionResponse> => {
      // Wipe cached queries from any prior persona before setting the new session.
      queryClient.clear();
      const nextSession = await loginDevPersona(personaId);
      applyResolvedSession(nextSession);
      return nextSession;
    },
    [applyResolvedSession, queryClient],
  );

  const logout = useCallback(async () => {
    try {
      await logoutSession();
    } catch {
      // Always terminate local state even if the server session already expired.
    } finally {
      setCsrfToken(null);
      setSession(null);
      setAuthError(null);
      setStatus('unauthenticated');
      queryClient.clear();
    }
  }, [queryClient]);

  const refreshSession = useCallback(async () => {
    try {
      const resolved = await fetchCurrentSession();
      applyResolvedSession(resolved);
    } catch (err) {
      if (!isAbortLikeError(err)) {
        applySessionError(err);
      }
    }
  }, [applyResolvedSession, applySessionError]);

  const value = useMemo<AuthContextValue>(() => {
    const override = session?.user ? nameOverrides[session.user.persona_id] : undefined;
    const resolvedUser = session?.user
      ? {
          ...session.user,
          display_name:
            override ??
            resolveAdministratorName(session.user.display_name, {
              personaId: session.user.persona_id,
              actorId: session.user.actor_id,
            }),
        }
      : null;
    return {
      status,
      session,
      user: resolvedUser,
      authError,
      isProviderMounted: true,
      loginWithPersona,
      logout,
      refreshSession,
    };
  }, [
    authError,
    loginWithPersona,
    logout,
    nameOverrides,
    refreshSession,
    session,
    status,
  ]);

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}
