import { QueryClient } from '@tanstack/react-query';
import { describe, expect, it, vi } from 'vitest';
import {
  cipherQueryKeys,
  invalidateCrossDashboardCaseQueries,
  sanitizeAdminReturnToPath,
} from '@/shared/api';

describe('Unified Dashboard integration compatibility helpers', () => {
  it('validates safe returnTo targets and rejects open-redirect / path-traversal payloads', () => {
    expect(sanitizeAdminReturnToPath('/dashboard/admin')).toBe('/dashboard/admin');
    expect(
      sanitizeAdminReturnToPath('/dashboard/admin?search=UPI&domain=CYBERCRIME'),
    ).toBe('/dashboard/admin?search=UPI&domain=CYBERCRIME');

    const unsafePayloads = [
      '//evil.com/dashboard/admin',
      'https://evil.com/dashboard/admin',
      '/dashboard/admin-evil',
      '/dashboard/admin/../cases/CIP-DEMO-2026-0042',
      '/dashboard/admin\\evil',
      '/dashboard/admin/%2e%2e/secret',
      'javascript:alert(1)',
      '/dashboard/admin\nLocation: https://evil.com',
      '',
      null,
      123,
    ];
    for (const candidate of unsafePayloads) {
      expect(sanitizeAdminReturnToPath(candidate)).toBe('/dashboard/admin');
    }
  });

  it('invalidates all cross-dashboard queue, overview, workload, case, and prediction keys', () => {
    const queryClient = new QueryClient();
    const spy = vi.spyOn(queryClient, 'invalidateQueries');

    invalidateCrossDashboardCaseQueries(queryClient, 'CIP-DEMO-2026-0043');

    const invalidatedKeys = spy.mock.calls.map((call) => call[0]?.queryKey);
    expect(invalidatedKeys).toContainEqual(cipherQueryKeys.grievanceLists);
    expect(invalidatedKeys).toContainEqual(cipherQueryKeys.overview);
    expect(invalidatedKeys).toContainEqual(cipherQueryKeys.adminOfficersPrefix);
    expect(invalidatedKeys).toContainEqual(
      cipherQueryKeys.grievanceDetail('CIP-DEMO-2026-0043'),
    );
    expect(invalidatedKeys).toContainEqual(
      cipherQueryKeys.caseDashboardDefinition('CIP-DEMO-2026-0043'),
    );
    expect(invalidatedKeys).toContainEqual(
      cipherQueryKeys.grievanceTimeline('CIP-DEMO-2026-0043'),
    );
    expect(invalidatedKeys).toContainEqual(
      cipherQueryKeys.grievanceLifecycle('CIP-DEMO-2026-0043'),
    );
    expect(invalidatedKeys).toContainEqual(
      cipherQueryKeys.grievanceAiIntelligence('CIP-DEMO-2026-0043'),
    );
    expect(invalidatedKeys).toContainEqual(
      cipherQueryKeys.grievancePriorityAssessment('CIP-DEMO-2026-0043'),
    );
    expect(invalidatedKeys).toContainEqual(
      cipherQueryKeys.resolutionPrediction('CIP-DEMO-2026-0043'),
    );
    expect(invalidatedKeys).toContainEqual(
      cipherQueryKeys.resolutionPredictionResearchPreviewPrefix('CIP-DEMO-2026-0043'),
    );
  });
});
