import { lazy, Suspense } from 'react';
import { Navigate, Route, Routes } from 'react-router-dom';
import { AdminPreviewPage } from '@/features/admin-dashboard/AdminPreviewPage';
import { CasePreviewPage } from '@/features/case-dashboard/CasePreviewPage';
import { LoadingSkeleton, UnavailableState } from '@/shared/components/feedback';
import { AppShell, PageContainer } from '@/shared/components/layout';
import {
  buildSharedNavGroups,
  DEMO_NOTIFICATIONS,
  isDesignShowcaseEnabled,
} from './navigation';

const DesignSystemShowcasePage = lazy(() =>
  import('@/features/design-system/DesignSystemShowcasePage').then((mod) => ({
    default: mod.DesignSystemShowcasePage,
  })),
);

function RestrictedDevRouteNotice() {
  return (
    <PageContainer>
      <UnavailableState
        title="Design System Showcase Restricted"
        badgeText="Dev Only"
        reason="The /dev/design-system showcase is disabled in unrestricted production builds unless VITE_ENABLE_DESIGN_SHOWCASE=true is explicitly set."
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
      workspaceLabel="CIPHER Command Shell (D02 Preview)"
      environmentTag="Fictional Demo"
      notifications={DEMO_NOTIFICATIONS}
      footerNote="CIPHER D02 · Shared UI Foundation"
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
            showcaseEnabled ? (
              <Suspense
                fallback={
                  <PageContainer>
                    <LoadingSkeleton lines={4} label="Loading design showcase" />
                  </PageContainer>
                }
              >
                <DesignSystemShowcasePage />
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
                title="Route Not Implemented in D02"
                badgeText="D02 Scope"
                reason="Only the shared design showcase and layout previews exist in D02. Operational dashboard routes arrive in D04–D08."
              />
            </PageContainer>
          }
        />
      </Routes>
    </AppShell>
  );
}
