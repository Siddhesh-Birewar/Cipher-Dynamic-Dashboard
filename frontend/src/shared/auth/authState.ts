import { createContext, useContext } from 'react';
import type {
  AdministratorIdentity,
  ApiClientError,
  AuthSessionResponse,
} from '@/shared/api';

export type AuthStatus = 'loading' | 'authenticated' | 'unauthenticated';

export interface AuthContextValue {
  status: AuthStatus;
  session: AuthSessionResponse | null;
  user: AdministratorIdentity | null;
  authError: ApiClientError | null;
  isProviderMounted: boolean;
  loginWithPersona: (personaId: string) => Promise<AuthSessionResponse>;
  logout: () => Promise<void>;
  refreshSession: () => Promise<void>;
}

export const AuthContext = createContext<AuthContextValue | null>(null);

const FALLBACK_UNMOUNTED_CONTEXT: AuthContextValue = {
  status: 'unauthenticated',
  session: null,
  user: null,
  authError: null,
  isProviderMounted: false,
  loginWithPersona: () =>
    Promise.reject(new Error('AuthProvider is not mounted in this render tree.')),
  logout: () => Promise.resolve(),
  refreshSession: () => Promise.resolve(),
};

export function useAuthSession(): AuthContextValue {
  const ctx = useContext(AuthContext);
  return ctx ?? FALLBACK_UNMOUNTED_CONTEXT;
}
