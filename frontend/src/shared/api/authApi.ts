import type { components } from './types.generated';
import { apiRequest } from './client';

export type PermissionSummary = components['schemas']['PermissionSummary'];
export type DevelopmentPersonaOption = components['schemas']['DevelopmentPersonaOption'];
export type DevelopmentPersonasResponse =
  components['schemas']['DevelopmentPersonasResponse'];
export type AdministratorIdentity = components['schemas']['AdministratorIdentity'];
export type AuthSessionResponse = components['schemas']['AuthSessionResponse'];
export type LogoutResponse = components['schemas']['LogoutResponse'];

export function fetchDevPersonas(
  signal?: AbortSignal,
): Promise<DevelopmentPersonasResponse> {
  return apiRequest<DevelopmentPersonasResponse>('/api/v1/auth/personas', { signal });
}

export function loginDevPersona(personaId: string): Promise<AuthSessionResponse> {
  return apiRequest<AuthSessionResponse>('/api/v1/auth/login', {
    method: 'POST',
    body: { persona_id: personaId },
  });
}

export function logoutSession(): Promise<LogoutResponse> {
  return apiRequest<LogoutResponse>('/api/v1/auth/logout', {
    method: 'POST',
  });
}

export function fetchCurrentSession(signal?: AbortSignal): Promise<AuthSessionResponse> {
  return apiRequest<AuthSessionResponse>('/api/v1/auth/me', { signal });
}
