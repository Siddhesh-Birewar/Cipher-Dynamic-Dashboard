import { lazy, Suspense } from 'react';
import { Navigate, Route, Routes } from 'react-router-dom';
import { AdminPreviewPage } from '@/features/admin-dashboard/AdminPreviewPage';
import { CasePreviewPage } from '@/features/case-dashboard/CasePreviewPage';
import { LoadingSkeleton, UnavailableState } from '@/shared/components/feedback';
import {
  AppShell,
  BackendConnectivityBadge,
  PageContainer,
} from '@/shared/components/layout';
import {
  buildSharedNavGroups,
  DEMO_NOTIFICATIONS,
  isDesignShowcaseEnabled,
} from './navigation';

// Statically gated behind import.meta.env.DEV so production builds omit the dev showcase chunk.
const DevDesignSystemShowcasePage = import.meta.env.DEV
  ? lazy(() =>
      import('@/features/design-system/DesignSystemShowcasePage').then((mod) => ({
        default: mod.DesignSystemShowcasePage,
      })),
    )
  : null;

function RestrictedDevRouteNotice() {
  return (
    <PageContainer>
      <UnavailableState
        title="Development Route Disabled"
        badgeText="Production Build"
        reason="The /dev/design-system showcase is excluded from production builds."
      />
    </PageContainer>
  );
}

export function AppRoutes() {
  const showcaseEnabled = isDesignShowcaseEnabled();
  const navGroups = buildSharedNavGroups(showcaseEnabled);

  return (
    <AppShell
      navGroups={navGroups}
      workspaceLabel="CIPHER Command Shell (D03 Foundation)"
      environmentTag="Fictional Demo"
      notifications={DEMO_NOTIFICATIONS}
      headerRightSlot={<BackendConnectivityBadge />}
      footerNote="CIPHER D03 · Shared Foundation"
    >
      <Routes>
        <Route
          path="/"
          element={
            <Navigate
              to={showcaseEnabled ? '/dev/design-system' : '/preview/admin'}
              replace
            />
          }
        />
        <Route
          path="/dev/design-system"
          element={
            DevDesignSystemShowcasePage ? (
              <Suspense
                fallback={
                  <PageContainer>
                    <LoadingSkeleton lines={4} label="Loading design showcase" />
                  </PageContainer>
                }
              >
                <DevDesignSystemShowcasePage />
              </Suspense>
            ) : (
              <RestrictedDevRouteNotice />
            )
          }
        />
        <Route path="/preview/admin" element={<AdminPreviewPage />} />
        <Route path="/preview/case/:caseId" element={<CasePreviewPage />} />
        <Route
          path="*"
          element={
            <PageContainer>
              <UnavailableState
                title="Route Not Implemented in D03"
                badgeText="D03 Scope"
                reason="Only the shared foundation, connectivity diagnostics, and layout previews exist in D03. Auth and operational routes arrive in D04–D08."
              />
            </PageContainer>
          }
        />
      </Routes>
    </AppShell>
  );
}
